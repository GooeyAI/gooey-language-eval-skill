"""
LLM-WER for one language's ASR runs (EVAL_LANG), after Sarvam's method (github.com/sarvamai/llm_wer):

1. Normalize reference (Question_Target) and ASR output (lowercase, no punctuation) and align
   them word by word with difflib.SequenceMatcher.
2. Send every mismatched segment (reference words vs predicted words) to an LLM judge with
   strict equivalence rules for that language (the config's llm_wer.prompt file). It defaults to "not equivalent".
3. Put the reference words back wherever the judge said "equivalent", and recompute WER.
   Same WER formula as run_eval.py (edits / reference words), so WER and LLM-WER compare directly.

Judge: Gemini 3.8 Flash via Gooey's Compare LLM workflow, 25 segments per call. Verdicts are
cached in llm_wer_cache.jsonl (keyed by the segment pair), so reruns only judge new segments.
Writes llm_wer.csv (one row per ASR run) and llm_wer_by_model.csv.

    EVAL_LANG=hausa python -u llm_wer.py --dry-run                        # count segments only (free)
    EVAL_LANG=hausa python -u llm_wer.py --dry-run --show 40              # also print 40 mismatched segments
    EVAL_LANG=hausa GOOEY_API_KEY=... python -u llm_wer.py                # judge finished ASR runs
"""

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import lang_config as lc  # noqa: E402
import run_eval as ev  # noqa: E402

LW = lc.CFG["llm_wer"]
JUDGE_MODEL = LW.get("judge_model", "gemini_3_8_flash")
BATCH = LW.get("batch", 25)
PROMPT = (lc.PROJECT / LW["prompt"]).read_text(encoding="utf-8")
if "{{" in PROMPT:
    raise SystemExit(f"{LW['prompt']} still has {{{{...}}}} placeholders: fill them in for {lc.CFG['lang']} first")
VERDICTS = lc.WORKDIR / "llm_wer_cache.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--workdir", type=Path, default=lc.WORKDIR)
    parser.add_argument("--show", type=int, default=0, help="with --dry-run, print this many mismatched segments")
    args = parser.parse_args()
    ev.WORKDIR = args.workdir

    questions = lc.load_questions()
    by_row = {int(q.sno): q for q in questions.itertuples()}
    cache = ev.load_cache()

    runs = []
    for e in cache.values():
        if e["kind"] != "asr" or e.get("state") != "done" or e.get("error"):
            continue
        q = by_row[e["sno"]]
        ref = ev.normalize_for_wer(q.Question_Target)
        hyp = ev.normalize_for_wer(e.get("output_text") or "")
        runs.append({"row": e["sno"], "q": q, "asr_model": e["asr_model"], "ref": ref, "hyp": hyp,
                     "segments": segments(ref, hyp)})

    verdicts = load_verdicts()
    pairs = {}
    for r in runs:
        for s in r["segments"]:
            if s["tag"] != "equal":
                pairs.setdefault(pair_key(s["reference"], s["prediction"]), s)
    todo = [s for k, s in pairs.items() if k not in verdicts]
    print(f"{len(runs)} ASR runs, {len(pairs)} unique mismatched segments, {len(todo)} to judge "
          f"({-(-len(todo) // BATCH)} judge calls)", flush=True)
    if args.dry_run:
        for s_ in todo[:args.show]:
            print(f"  {s_['reference']!r:40} vs {s_['prediction']!r}")
        return

    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {os.environ['GOOEY_API_KEY']}"
    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    with ThreadPoolExecutor(args.workers) as pool:
        for n, result in enumerate(pool.map(lambda b: judge(session, b), batches), 1):
            for v in result:
                save_verdict(verdicts, v)
            print(f"judged batch {n}/{len(batches)}", flush=True)

    rows = []
    for r in runs:
        ref_parts, hyp_parts, forgiven = [], [], []
        for s in r["segments"]:
            v = verdicts.get(pair_key(s["reference"], s["prediction"]), {})
            ok = s["tag"] == "equal" or v.get("equivalence") is True
            ref_parts.append(s["reference"])
            hyp_parts.append(s["reference"] if ok else s["prediction"])
            if s["tag"] != "equal" and ok:
                forgiven.append(f'{s["reference"]} = {s["prediction"]}')
        q = r["q"]
        rows.append({
            "row": r["row"], "sno": q.question_no, "Person": q.Person,
            "audio_filename": q.audio_filename, "ASR Model": r["asr_model"],
            "ASR WER": ev.word_error_rate(" ".join(r["ref"]), " ".join(r["hyp"])),
            "ASR LLM-WER": ev.word_error_rate(" ".join(ref_parts), " ".join(p for p in hyp_parts if p)),
            "Forgiven Differences": "; ".join(forgiven),
        })
    df = pd.DataFrame(rows)
    df.to_csv(args.workdir / "llm_wer.csv", index=False)
    summary = (df.groupby("ASR Model")[["ASR WER", "ASR LLM-WER"]].mean()
               .sort_values("ASR LLM-WER").round(4))
    summary["runs"] = df.groupby("ASR Model").size()
    summary.to_csv(args.workdir / "llm_wer_by_model.csv")
    print(summary, flush=True)


def segments(ref, hyp):
    m = SequenceMatcher(None, ref, hyp, autojunk=False)
    return [{"tag": tag, "reference": " ".join(ref[i1:i2]), "prediction": " ".join(hyp[j1:j2])}
            for tag, i1, i2, j1, j2 in m.get_opcodes()]


def pair_key(reference, prediction):
    return hashlib.sha1(f"{reference}\x00{prediction}".encode()).hexdigest()[:16]


def load_verdicts():
    out = {}
    if VERDICTS.exists():
        for line in VERDICTS.read_text().splitlines():
            try:
                v = json.loads(line)
            except json.JSONDecodeError:
                continue
            out[v["key"]] = v
    return out


def save_verdict(verdicts, v):
    verdicts[v["key"]] = v
    with open(VERDICTS, "a") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")


def judge(session, batch):
    """One Compare LLM call for up to BATCH segment pairs. A pair the judge skips, or a
    failed call, gets no verdict (so it counts as an error and is retried on the next run)."""
    items = [{"index": i, "reference": s["reference"], "prediction": s["prediction"]}
             for i, s in enumerate(batch)]
    payload = {
        "input_prompt": PROMPT + "\n\n**INPUT:**\n" + json.dumps(items, ensure_ascii=False, indent=1),
        "selected_models": [JUDGE_MODEL],
        "response_format_type": "json_object",
        "sampling_temperature": 0,
        "num_outputs": 1,
    }
    try:
        r = ev.submit_with_retries(lambda: session.post(
            f"{ev.API_BASE}/v3/compare-large-language-models/async", json=payload, timeout=120))
        status_url = r.json()["status_url"]
        deadline = time.time() + 600
        while time.time() < deadline:
            time.sleep(3)
            s = session.get(status_url, timeout=60)
            if not s.ok:
                continue
            d = s.json()
            if d["status"] == "failed":
                print(f"judge run failed: {d.get('detail')} {d.get('web_url')}", flush=True)
                return []
            if d["status"] == "completed":
                text = ev.first_text((d["output"]["output_text"] or {}).get(JUDGE_MODEL))
                results = json.loads(text)["results"]
                out = []
                for res in results:
                    s_ = batch[int(res["index"])]
                    out.append({"key": pair_key(s_["reference"], s_["prediction"]),
                                "reference": s_["reference"], "prediction": s_["prediction"],
                                "equivalence": res.get("equivalence") is True,
                                "reasoning": res.get("reasoning", ""), "judge": JUDGE_MODEL,
                                "run_url": d.get("web_url")})
                return out
    except Exception as e:  # noqa: BLE001
        print(f"judge batch error: {e!r}", flush=True)
    return []


if __name__ == "__main__":
    main()

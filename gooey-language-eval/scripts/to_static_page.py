"""
Write a language's eval (top N chains by overall /100) into gooey-static-pages' data layout for /language/<slug>,
as snapshot SNAP: language/data/<code>/{evaluation-latest.csv, evaluation-SNAP.csv, summary-SNAP.csv,
pricing-SNAP.json, ecocost-SNAP.json, workflows-SNAP.json, samples.json}. Settings: the config's "static" block.
Pricing and EcoCost are written as "coming soon" stubs; make_static_pages_costs.py (run where the prod admin is
reachable) replaces them with the exact numbers.

Index (the page's "Accuracy (mean)") = mean overall score / 100, where overall = 75% semantic similarity (Gooey eval
5fj4hfnnto0i, GPT-6 Luna judge) + 25% transcript accuracy (1 - LLM-WER). Cost and EcoCost are left "coming soon".

    EVAL_LANG=hausa python to_static_page.py ~/gooey-static-pages
"""

import csv
import json
import os
import statistics
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402

HERE = lc.WORKDIR
CFG, ST = lc.CFG, lc.CFG["static"]
SNAP = ST["snapshot"]
EVAL_RUN = f"https://gooey.ai/eval/?run_id={CFG['eval']['run_id']}&uid={CFG['eval']['uid']}"
SHARED_AGENT = CFG["agent_url"]
LANG = CFG["lang"]
CODE = CFG["static_code"]
LLM = {"claude_fable_5_2": "Claude Fable 5.2", "gpt_6_3_astra": "GPT-6.3 Astra", "ergo_1_0": "Ergo 1.0",
       "deepseek_v_4_1_flash": "DeepSeek V4.1 Flash", "deepseek_v4_1_flash_1214": "DeepSeek V4.1 Flash 1214", "kimi_k_3_1_pro": "Kimi K3.1 Pro", "minimax_m4": "MiniMax M4",
       "gemini_4_neon": "Gemini 4 Neon"}
ASR = {"intron": "Intron", "mansa": "Mansa", "meta_omnilingual_asr_llm_7b": "Omnilingual",
       "gpt_transcribe": "GPT Transcribe", "gemini_transcribe_1": "Gemini Transcribe",
       "mai_transcribe_2_5": "MAI Transcribe", "elevenlabs_scribe_v3": "ElevenLabs"}
# names in weighted_scores.csv / the eval sheet -> CSV-key names above
ASR_FROM_EVAL = {"Intron": "intron", "Mansa": "mansa", "Omnilingual": "meta_omnilingual_asr_llm_7b",
                 "GPT-Transcribe": "gpt_transcribe", "Gemini-Transcribe": "gemini_transcribe_1",
                 "MAI-Transcribe": "mai_transcribe_2_5", "ElevenLabs": "elevenlabs_scribe_v3"}
# config "display_names" adds new models (ASR names lose their hyphen on the page: "Gemini Transcribe")
for _k, _v in CFG.get("display_names", {}).items():
    if _k in CFG["asr_models"]:
        ASR[_k] = _v.replace("-", " ")
        ASR_FROM_EVAL[_v] = _k
    else:
        LLM[_k] = _v
LLM_FROM_EVAL = {v: k for k, v in LLM.items()}
SAMPLE_QUESTIONS = ST["sample_questions"]  # rows (1..N) in the input sheet


def main(repo):
    out = Path(repo) / "language" / "data" / CODE
    W = pd.read_csv(HERE / "weighted_scores.csv")
    W = W[W["ASR Model"] != "(raw audio, no ASR)"]
    rank = (W.groupby(["LLM", "ASR Model"])["Overall Score (/100)"].mean().sort_values(ascending=False).head(ST.get("top_n", 20)))
    chains = [(LLM_FROM_EVAL[l], ASR_FROM_EVAL[a]) for l, a in rank.index]
    names = [f"{LLM[l]} + {ASR[a]}" for l, a in chains]

    res = pd.read_csv(HERE / "results.csv")
    sem = W.set_index(["row", "LLM", "ASR Model"])
    q = lc.load_questions()
    rows = []
    for i, r in enumerate(q.itertuples(), 1):
        rec = {"ID": i, "Person": r.Person, "Domain": r.Domain, "input_audio": r.input_audio,
               "Question_Audio_Target": r.audio_filename, "Question_Source": r.Question_Source,
               "Question_Target": r.Question_Target, "Prompt_Target": r.Question_Target,
               "reference_answer": r.reference_answer}
        for n, ((l, a), name) in enumerate(zip(chains, names)):
            x = res[(res.row == i) & (res.LLM == l) & (res["ASR Model"] == a)].iloc[0]
            col = f"({n} {name} - {LANG})"
            rec[f"{col} Run URL"] = x["LLM Run URL"]
            rec[f"{col} Run Time"] = round(float(x["ASR Run Time (s)"]) + float(x["LLM Run Time (s)"]), 3)
            rec[f"{col} Output Text"] = x["Output LLM Text"] if isinstance(x["Output LLM Text"], str) else ""
        for n, ((l, a), name) in enumerate(zip(chains, names)):
            s = sem.loc[(i, LLM[l], {v: k for k, v in ASR_FROM_EVAL.items()}[a])]
            rec[f"Compare Semantics Similarity - Output Text - {n} {name} - {LANG}"] = s["Semantic Score (0-1)"]
            rec[f"Overall Score - Output Text - {n} {name} - {LANG}"] = round(s["Overall Score (/100)"] / 100, 4)
        rows.append(rec)
    df = pd.DataFrame(rows)

    # keep the old evaluation for the archived snapshot, then write the new one
    old, prev = out / "evaluation-latest.csv", ST.get("old_snapshot")
    if old.exists() and prev and not (out / f"evaluation-{prev}.csv").exists():
        old.rename(out / f"evaluation-{prev}.csv")  # the previous snapshot's evaluation, for page.json "archive"
    df.to_csv(out / "evaluation-latest.csv", index=False)
    df.to_csv(out / f"evaluation-{SNAP}.csv", index=False)

    # summary: Index = mean overall / 100, latency = median whole-chain run time
    lines, mx = [], 0
    for n, name in enumerate(names):
        acc = df[f"Overall Score - Output Text - {n} {name} - {LANG}"].mean()
        lat = statistics.median(df[f"({n} {name} - {LANG}) Run Time"])
        mx = max(mx, lat)
        lines.append(f"{name},{acc:.8f},{lat:.3f}")
    top = 2 * (int(mx // 2) + 1)
    head = [f"# title: {LANG} Evaluation of Audio AI Models", f"# country: {CFG['country']}", "# byline: Gooey.AI", f"# date: {SNAP}",
            f"# url: Gooey.AI/language/{CFG['slug']}", "# x: Accuracy, 0, 1, 0.1", f"# y: Latency, 0, {top}, 2",
            "Workflow,Accuracy (mean),Latency (median)"]
    (out / f"summary-{SNAP}.csv").write_text("\n".join(head + lines) + "\n", encoding="utf-8")

    # cost and EcoCost: not published yet ("coming soon" on the page)
    reason = "EcoCost for this snapshot is coming soon; the runs' recorded token counts have not been published yet."
    wf = [{"workflow": nm, "sample_size": 0, "currency": "USD", "cost_usd_per_1000": 0.0,
           "note": "Pricing for this snapshot is coming soon."} for nm in names]
    (out / f"pricing-{SNAP}.json").write_text(json.dumps({
        "schema_version": 1, "benchmark_date": SNAP, "snapshot_date": SNAP, "source_csv": "evaluation-latest.csv",
        "status": "coming_soon", "currency": "USD",
        "note": "Observed run charges for this snapshot are not published yet; the page shows pricing as coming soon.",
        "workflows": wf}, indent=2, ensure_ascii=False) + "\n")
    eco = [{"workflow": nm, "source_run_count": len(df), "sample_size": 0, "coverage": "not_covered", "reason": reason}
           for nm in names]
    (out / f"ecocost-{SNAP}.json").write_text(json.dumps({
        "schema_version": 1, "benchmark_date": SNAP, "snapshot_date": SNAP, "source_csv": "evaluation-latest.csv",
        "status": "coming_soon", "scope": "Text-model inference only.", "workflows": eco}, indent=2, ensure_ascii=False) + "\n")

    # workflows: every chain ran the same saved agent with its model swapped in, so pages link each chain's own
    # evaluation run of question 1 (retitled), which shows the model that was scored
    (out / f"workflows-{SNAP}.json").write_text(json.dumps({
        "source": EVAL_RUN, "fetched": SNAP,
        "note": f"Every chain ran the saved {LANG} Eval agent with its model and speech recognizer set per run, so the "
                "saved workflow does not show the chain's model; pages link eval_run (the chain's run of question 1).",
        "workflows": [{"tested_as": f"{n} {nm} - {LANG}", "title_now": f"{LANG} Eval", "retitled": True,
                       "url": SHARED_AGENT, "eval_run": df.loc[0, f"({n} {nm} - {LANG}) Run URL"]}
                      for n, nm in enumerate(names)]}, indent=2, ensure_ascii=False) + "\n")

    # sample cards: the top chain's answers to three questions. Drive links can't play in an <audio> tag, so (as
    # scripts/build_language_data.py does) host an MP3 copy of each clip in data/<code>/audio/
    import subprocess
    n0, nm0 = 0, names[0]
    (out / "audio").mkdir(exist_ok=True)
    samples = []
    for qn in SAMPLE_QUESTIONS:
        r = df.iloc[qn - 1]
        mp3 = out / "audio" / f"{CFG['slug']}-q{qn}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(HERE / "audio" / r["Question_Audio_Target"]),
                        "-ac", "1", "-b:a", "48k", str(mp3)], check=True)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(mp3)], capture_output=True, text=True).stdout.strip())
        samples.append({
            "questionNumber": qn, "category": r["Domain"], "audioUrl": f"data/{CODE}/audio/{mp3.name}",
            "audioDurationSeconds": round(dur, 3), "transcript": r["Question_Target"], "questionEnglish": r["Question_Source"],
            "answer": r[f"({n0} {nm0} - {LANG}) Output Text"], "expertAnswer": r["reference_answer"],
            "score": round(float(r[f"Overall Score - Output Text - {n0} {nm0} - {LANG}"]) * 100),
            "runtimeSeconds": float(r[f"({n0} {nm0} - {LANG}) Run Time"]),
            "runUrl": r[f"({n0} {nm0} - {LANG}) Run URL"]})
    (out / "samples.json").write_text(json.dumps({
        "language": LANG, "evaluationDate": SNAP, "source": "evaluation-latest.csv", "workflow": nm0,
        "totalQuestions": len(df), "samples": samples}, indent=2, ensure_ascii=False) + "\n")
    print("top 20:", *[f"{i + 1}. {n} {rank.iloc[i]:.1f}" for i, n in enumerate(names)], sep="\n  ")


if __name__ == "__main__":
    main(sys.argv[1])

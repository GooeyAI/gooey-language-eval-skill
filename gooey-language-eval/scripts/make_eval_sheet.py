"""
Wide sheet for the Gooey "Compare Audio Responses" eval (gooey.ai/eval/compare-audio-responses-yd06ct12jxmn),
in the Bulk Runner layout: one row per audio clip, and for each ASR + LLM combination the columns
"(N name) Run URL", "(N name) Run Time", "(N name) Output Text", plus, once per ASR model, its
transcript and WER / LLM-WER against Question_Target. The eval's judge compares each Output Text to reference_answer.

    EVAL_LANG=hausa python make_eval_sheet.py --rows 1,2,47 --out eval_pilot.csv        # pilot sheet
    EVAL_LANG=hausa python make_eval_sheet.py --exclude-llm muse_wonder --out eval_full.csv
Output paths are relative to runs/<lang>/.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import lang_config as lc  # noqa: E402
import run_eval as ev  # noqa: E402

SHORT = {
    "intron": "Intron", "mansa": "Mansa", "meta_omnilingual_asr_llm_7b": "Omnilingual",
    "gpt_transcribe": "GPT-Transcribe", "gemini_transcribe_1": "Gemini-Transcribe",
    "mai_transcribe_2_5": "MAI-Transcribe", "elevenlabs_scribe_v3": "ElevenLabs",
    "claude_fable_5_2": "Claude Fable 5.2", "gpt_6_3_astra": "GPT-6.3 Astra",
    "muse_wonder": "Muse Wonder", "ergo_1_0": "Ergo 1.0", "deepseek_v_4_1_flash": "DeepSeek V4.1 Flash", "deepseek_v4_1_flash_1214": "DeepSeek V4.1 Flash 1214",
    "kimi_k_3_1_pro": "Kimi K3.1 Pro", "minimax_m4": "MiniMax M4", "gemini_4_neon": "Gemini 4 Neon",
}
SHORT.update(lc.CFG.get("display_names", {}))  # config names for new models


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--rows", help="comma-separated row numbers (1..184); default all complete rows")
    p.add_argument("--out", required=True)
    p.add_argument("--exclude-llm", action="append", default=list(lc.CFG.get("skip_llms", [])),
                   help="LLM key to leave out of the sheet, e.g. muse_wonder")
    args = p.parse_args()
    ev.WORKDIR = lc.WORKDIR

    questions = lc.load_questions()
    text_jobs = [{"kind": "llm", "sno": int(r), "asr_model": m, "llm": l}
                 for r in questions.sno for m in ev.ASR_MODELS for l in ev.TEXT_LLMS]
    audio_jobs = [{"kind": "llm", "sno": int(r), "asr_model": None, "llm": l}
                  for r in questions.sno for l in ev.AUDIO_LLMS]
    tmp = lc.WORKDIR / "_long_tmp.csv"
    ev.write_results_csv(questions, text_jobs + audio_jobs, ev.load_cache(), tmp, quiet=True)
    long = pd.read_csv(tmp)
    tmp.unlink()

    combos = [(a, l) for a in ev.ASR_MODELS for l in ev.TEXT_LLMS] + [(None, l) for l in ev.AUDIO_LLMS]
    labels = {}
    for i, (a, l) in enumerate(combos):
        labels[(a or "(audio input to LLM)", l)] = (
            f"{i} {SHORT[l]} + {SHORT[a]}" if a else f"{i} {SHORT[l]} audio input")

    wanted = [int(x) for x in args.rows.split(",")] if args.rows else list(questions.sno)
    out = []
    for r in wanted:
        q = questions[questions.sno == r].iloc[0]
        g = long[(long.row == r) & ~long.LLM.isin(args.exclude_llm)]
        # an LLM run that finished but returned nothing counts as an answer (scored as such);
        # a run that never happened (no run URL) makes the row incomplete
        empty = g["Output LLM Text"].fillna("").eq("")
        if (empty & g["LLM Run URL"].fillna("").eq("")).any():
            if args.rows:
                sys.exit(f"row {r} is missing LLM answers")
            continue
        rec = {
            "ID": r,
            "Question_No": q.question_no,
            "Person": q.Person,
            "Question_Source": q.Question_Source,
            "Question_Target": q.Question_Target,
            "input_audio": q.input_audio,
            "Question_Audio_Target": q["audio_filename"],
            "reference_answer": q["reference_answer"],
        }
        # ASR quality depends only on the ASR model, so it appears once per ASR model,
        # as plain columns (not "(name) ..." headers, which the eval would read as candidates)
        for a in ev.ASR_MODELS:
            x = g[g["ASR Model"] == a].iloc[0]
            rec[f"{SHORT[a]} ASR Output"] = x["Output ASR"]
            rec[f"{SHORT[a]} ASR WER"] = x["ASR WER"]
            rec[f"{SHORT[a]} ASR LLM-WER"] = x["ASR LLM-WER"]
        for _, x in g.iterrows():
            lab = labels[(x["ASR Model"], x["LLM"])]
            rec[f"({lab}) Run URL"] = x["LLM Run URL"]
            rec[f"({lab}) Run Time"] = x["LLM Run Time (s)"]
            rec[f"({lab}) Output Text"] = x["Output LLM Text"] if isinstance(x["Output LLM Text"], str) and x["Output LLM Text"] else "(empty response)"
        out.append(rec)
    df = pd.DataFrame(out)
    out = lc.WORKDIR / args.out
    df.to_csv(out, index=False)
    print(f"wrote {len(df)} rows x {len(df.columns)} columns -> {out}")


if __name__ == "__main__":
    main()

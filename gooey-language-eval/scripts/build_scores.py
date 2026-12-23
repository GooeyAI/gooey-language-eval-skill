"""
Rebuild every score file and dashboard data file from one Gooey eval output (Compare Semantics
Similarity scores per answer):

  eval score (0-1)  -> progress/eval_llm.json, eval_asr.json, eval_grid.json
  overall /100 = 100 x (0.75 x eval score + 0.25 x (1 - LLM-WER)); raw-audio runs: 100 x eval score
                    -> weighted_scores*.csv, progress/w_llm.json, w_asr.json, w_grid.json
  top 20 combos with median run time, estimated credits (combo_time_price.csv) and
  ecocost estimates (ecocost_estimates.csv) -> weighted_top20.csv, progress/w_top20.json

    EVAL_LANG=hausa python build_scores.py eval_full_scores.csv      (a file in runs/<lang>/)
Weights come from the config's "weights" (default 0.75 semantic, 0.25 transcript).
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402

HERE = lc.WORKDIR  # every input and output of this script is in runs/<lang>/
OUT = HERE / "progress"
W_SEM = lc.CFG.get("weights", {}).get("semantic", 0.75)
W_ASR = lc.CFG.get("weights", {}).get("transcript", 0.25)
SH = {
    "intron": "Intron", "mansa": "Mansa", "meta_omnilingual_asr_llm_7b": "Omnilingual",
    "gpt_transcribe": "GPT-Transcribe", "gemini_transcribe_1": "Gemini-Transcribe",
    "mai_transcribe_2_5": "MAI-Transcribe", "elevenlabs_scribe_v3": "ElevenLabs",
    "claude_fable_5_2": "Claude Fable 5.2", "gpt_6_3_astra": "GPT-6.3 Astra", "ergo_1_0": "Ergo 1.0",
    "deepseek_v_4_1_flash": "DeepSeek V4.1 Flash", "deepseek_v4_1_flash_1214": "DeepSeek V4.1 Flash 1214", "kimi_k_3_1_pro": "Kimi K3.1 Pro",
    "minimax_m4": "MiniMax M4", "gemini_4_neon": "Gemini 4 Neon",
}
SH.update(lc.CFG.get("display_names", {}))  # config names for new models
RAW = "(raw audio, no ASR)"


def ci(x):
    x = np.asarray(x, dtype=float)
    rng = np.random.default_rng(0)
    b = [rng.choice(x, len(x)).mean() for _ in range(2000)]
    return float(x.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def main(scores_csv):
    d = pd.read_csv(HERE / scores_csv)
    sc = [c for c in d.columns if c.startswith("Compare Semantics Similarity - Output Text - ")]
    rows = []
    for c in sc:
        n = re.search(r"Output Text - (\d+ .+)$", c).group(1)
        name = n.split(" ", 1)[1]
        audio = "audio input" in name
        llm = name.replace(" audio input", "") if audio else name.split(" + ")[0]
        asr = None if audio else name.split(" + ")[1]
        for _, r in d.iterrows():
            sem = float(r[c])
            lw = None if audio else float(r[f"{asr} ASR LLM-WER"])
            overall = 100 * sem if audio else 100 * (W_SEM * sem + W_ASR * min(max(1 - lw, 0), 1))
            rows.append({"row": r["ID"], "Question_No": r["Question_No"], "Person": r["Person"],
                         "LLM": llm, "ASR Model": asr or RAW, "Semantic Score (0-1)": sem,
                         "ASR LLM-WER": lw, "Overall Score (/100)": round(overall, 1),
                         "Run URL": r[f"({n}) Run URL"]})
    L = pd.DataFrame(rows)
    L.to_csv(HERE / "weighted_scores.csv", index=False)
    text = L[L["ASR Model"] != RAW]
    audio = L[L["ASR Model"] == RAW]

    def summary(col, scale):
        llm, asr = [], []
        for l, g in text.groupby("LLM"):
            m, lo, hi = ci(g[col])
            llm.append({"llm": l, "input": "ASR transcript", "mean_score": m, "ci_low": lo, "ci_high": hi, "answers": len(g)})
        for l, g in audio.groupby("LLM"):
            m, lo, hi = ci(g[col])
            label = f"{l} (raw audio)" if scale == 1 else f"{l} (raw audio, semantic only)"
            llm.append({"llm": label, "input": "raw audio", "mean_score": m, "ci_low": lo, "ci_high": hi, "answers": len(g)})
        for a, g in text.groupby("ASR Model"):
            m, lo, hi = ci(g[col])
            asr.append({"asr": a, "mean_score": m, "ci_low": lo, "ci_high": hi, "answers": len(g)})
        nd = 4 if scale == 1 else 1
        for r in llm + asr:
            for k in ("mean_score", "ci_low", "ci_high"):
                r[k] = round(r[k], nd)
        grid = [{"llm": l, "asr": a, "mean_score": round(g[col].mean(), nd)} for (l, a), g in text.groupby(["LLM", "ASR Model"])]
        return sorted(llm, key=lambda r: -r["mean_score"]), sorted(asr, key=lambda r: -r["mean_score"]), grid

    OUT.mkdir(exist_ok=True)
    for prefix, col, scale in [("eval", "Semantic Score (0-1)", 1), ("w", "Overall Score (/100)", 100)]:
        llm, asr, grid = summary(col, scale)
        json.dump(llm, open(OUT / f"{prefix}_llm.json", "w"))
        json.dump(asr, open(OUT / f"{prefix}_asr.json", "w"))
        json.dump(grid, open(OUT / f"{prefix}_grid.json", "w"))
        if prefix == "w":
            pd.DataFrame([{"by": "LLM", "name": r["llm"], "mean": r["mean_score"], "ci_low": r["ci_low"], "ci_high": r["ci_high"], "answers": r["answers"]} for r in llm]
                         + [{"by": "ASR", "name": r["asr"], "mean": r["mean_score"], "ci_low": r["ci_low"], "ci_high": r["ci_high"], "answers": r["answers"]} for r in asr]
                         ).to_csv(HERE / "weighted_scores_summary.csv", index=False)
            text.pivot_table(index="LLM", columns="ASR Model", values=col).round(1).to_csv(HERE / "weighted_scores_llm_by_asr.csv")

    # top 20 with time, price and ecocost (per-combination averages from their own files)
    g = text.groupby(["LLM", "ASR Model"]).agg(
        overall=("Overall Score (/100)", "mean"), semv=("Semantic Score (0-1)", "mean"), werv=("ASR LLM-WER", "mean")
    ).reset_index().sort_values("overall", ascending=False).head(lc.CFG.get('static', {}).get('top_n', 20)).reset_index(drop=True)
    # time: median ASR + LLM run time per answer, from results.csv. Credits and EcoCost: from the exact-cost files
    # written on a machine with prod-admin access (combo_time_price.csv, ecocost_exact.csv), when they exist.
    res = pd.read_csv(HERE / "results.csv")
    res["l"], res["a"] = res.LLM.map(SH), res["ASR Model"].map(SH).fillna("(raw audio)")
    res["t"] = res["ASR Run Time (s)"].fillna(0) + res["LLM Run Time (s)"]
    med_time = res.groupby(["l", "a"])["t"].median()
    tp = pd.read_csv(HERE / "combo_time_price.csv").set_index(["llm_s", "asr_s"]) if (HERE / "combo_time_price.csv").exists() else None
    eco_file = next((HERE / f for f in ("ecocost_exact.csv", "ecocost_estimates.csv") if (HERE / f).exists()), None)
    eco = None
    if eco_file is not None:
        e = pd.read_csv(eco_file)
        if {"LLM", "ASR Model", "co2e_mg", "water_ml"} <= set(e.columns):
            e["l"], e["a"] = e.LLM.map(SH).fillna(e.LLM), e["ASR Model"].map(SH).fillna("(raw audio)")
            eco = e.groupby(["l", "a"])[["co2e_mg", "water_ml"]].mean()
        else:
            print(f"note: {eco_file.name} lacks LLM / ASR Model / co2e_mg / water_ml columns; CO2e left out of the top 20")
    if tp is None:
        print("note: no combo_time_price.csv (exact credits); credits left out of the top 20")
    top = []
    for i, r in g.iterrows():
        k = (r["LLM"], r["ASR Model"])
        rec = {"rank": i + 1, "combination": f"{k[0]} + {k[1]}", "llm": k[0], "asr": k[1],
               "overall": round(r["overall"], 1), "answer_quality": round(100 * r["semv"], 1),
               "transcript_accuracy": round(100 * (1 - r["werv"]), 1),
               "median_time_s": round(float(med_time.loc[k]), 1)}
        if tp is not None and k in tp.index:
            rec["est_credits"] = round(float(tp.loc[k].credits), 1)
        if eco is not None and k in eco.index:
            rec["co2e_mg"] = round(float(eco.loc[k].co2e_mg), 1)
            rec["water_ml"] = round(float(eco.loc[k].water_ml), 2)
        top.append(rec)
    json.dump(top, open(OUT / "w_top20.json", "w"))
    pd.DataFrame(top).to_csv(HERE / "weighted_top20.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "eval_full_scores.csv")

"""
Write runs/<lang>/combo_time_price.csv (credits per answer and run times per LLM + ASR chain) from results.csv,
for build_scores.py's top N. Uses recorded prices where results.csv has them (run_eval.py's price phase, or the
exact-cost step), and an estimate otherwise:

    credits per answer = ASR credits + agent credits
    ASR credits   = config estimate.asr_credits[<asr key>]  (default 1; Swahili: Intron ~2.8, the rest ~1)
    agent credits = config estimate.agent_credits[<llm key>] (default 4: the 3-credit run fee plus tokens)

    EVAL_LANG=hausa python estimate_costs.py

Estimates are flagged in the "credits_source" column. Replace them with exact prices (references/costs.md) before
publishing. EcoCost is not estimated here: text-based token estimates undercount reasoning models 6 to 8x.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402
from build_scores import SH  # noqa: E402

EST = lc.CFG.get("estimate", {})


def main():
    res = pd.read_csv(lc.WORKDIR / "results.csv")
    res = res[res["ASR Model"].isin(lc.CFG["asr_models"])]
    asr_c = res["ASR Model"].map(lambda a: EST.get("asr_credits", {}).get(a, 1))
    llm_c = res["LLM"].map(lambda m: EST.get("agent_credits", {}).get(m, 4))
    res["credits"] = res["Total Price (credits)"]
    est = res["credits"].isna()
    res.loc[est, "credits"] = (asr_c + llm_c)[est]
    res["src"] = est.map({True: "estimate", False: "recorded"})
    g = res.groupby(["LLM", "ASR Model"]).agg(
        asr_time=("ASR Run Time (s)", "mean"), llm_time=("LLM Run Time (s)", "mean"),
        credits=("credits", "mean"), n_est=("src", lambda s: (s == "estimate").sum())).reset_index()
    g["total_time"] = g.asr_time + g.llm_time
    g["llm_s"], g["asr_s"] = g.LLM.map(SH).fillna(g.LLM), g["ASR Model"].map(SH).fillna(g["ASR Model"])
    g["credits_source"] = g.n_est.map(lambda n: "estimate" if n else "recorded")
    out = lc.WORKDIR / "combo_time_price.csv"
    g[["llm_s", "asr_s", "asr_time", "llm_time", "total_time", "credits", "credits_source"]].to_csv(out, index=False)
    print(f"wrote {out}: {len(g)} chains, {int((g.n_est > 0).sum())} with estimated credits")


if __name__ == "__main__":
    main()

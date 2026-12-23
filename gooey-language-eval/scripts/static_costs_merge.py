"""
Put exact cost and EcoCost into a language's static-page snapshot, after to_static_page.py (which writes
"coming soon" placeholders). Chains with exact figures get them; chains without get an estimated cost
(cost_source "estimate", from runs/<lang>/combo_time_price.csv) and EcoCost "not_covered" (pending).

    EVAL_LANG=swahili python static_costs_merge.py ~/gooey-static-pages \
        --pricing exact/pricing-2026-12-21.json --ecocost exact/ecocost-2026-12-21.json

--pricing / --ecocost are snapshot JSONs in the static-page schema that hold exact per-chain figures (from the cost
step, references/costs.md, or a previous commit of the same files). Afterwards set "show_pricing": true in the
language's page.json if every chain is exact or you accept the marked estimates, and rebuild the pages.
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("--pricing", required=True)
    p.add_argument("--ecocost", required=True)
    a = p.parse_args()
    st = lc.CFG["static"]
    out = Path(a.repo).expanduser() / "language" / "data" / lc.CFG["static_code"]
    snap = st["snapshot"]
    names = [w["workflow"] for w in json.loads((out / f"pricing-{snap}.json").read_text())["workflows"]]
    pe, ee = json.loads(Path(a.pricing).read_text()), json.loads(Path(a.ecocost).read_text())
    P = {w["workflow"]: w for w in pe["workflows"] if w.get("observed_run_cost_usd")}
    E = {w["workflow"]: w for w in ee["workflows"]}
    est = {}
    ct_path = lc.WORKDIR / "combo_time_price.csv"
    if ct_path.exists():
        ct = pd.read_csv(ct_path)
        est = {f"{r.llm_s} + {r.asr_s.replace('-', ' ')}": float(r.credits) for r in ct.itertuples()}
    pw, ew, estimated = [], [], []
    for n in names:
        if n in P:
            pw.append(P[n])
        else:
            if n not in est:
                sys.exit(f"{n}: no exact price and no estimate in {ct_path}")
            estimated.append(n)
            pw.append({"workflow": n, "sample_size": len(lc.load_questions()), "currency": "USD",
                       "cost_usd_per_1000": round(est[n] * 10, 4), "cost_source": "estimate",
                       "note": "Estimated: speech-recognition price from audio length plus the agent run's typical "
                               "charge. The recorded run charges for this chain have not been fetched yet."})
        ew.append(E[n] if n in E and E[n].get("coverage") != "not_covered" else
                  {"workflow": n, "source_run_count": len(lc.load_questions()), "sample_size": 0,
                   "coverage": "not_covered",
                   "reason": "EcoCost for this chain is pending: its runs' billed token counts have not been fetched yet."})
    pe["workflows"], ee["workflows"] = pw, ew
    for d in (pe, ee):
        d.pop("status", None)
        d["benchmark_date"] = d["snapshot_date"] = snap
    for name, d in ((f"pricing-{snap}.json", pe), (f"ecocost-{snap}.json", ee)):
        (out / name).write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"exact: {len(names) - len(estimated)} chains; estimated: {estimated or 'none'}")


if __name__ == "__main__":
    main()

"""
Run a sheet through the Gooey Bulk Eval workflow and download the scored CSV.

    EVAL_LANG=hausa python gooey_eval.py eval_pilot.csv --out eval_pilot_scores.csv   # pilot (5 rows ~ 5 credits)
    EVAL_LANG=hausa python gooey_eval.py eval_full.csv  --out eval_full_scores.csv    # full sheet (~1 credit / row)

Paths are relative to runs/<lang>/. Uses the eval workflow in the config ("eval.example_id", default yd06ct12jxmn,
"Compare Audio Responses") with its saved judge. Needs GOOEY_API_KEY. Prints the run URL; put the run id in the
config's eval.run_id if this is the main run.
"""

import argparse
import os
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402

API = os.environ.get("GOOEY_API_BASE", "https://api.gooey.ai")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sheet")
    p.add_argument("--out", required=True)
    p.add_argument("--timeout-min", type=int, default=60)
    a = p.parse_args()
    key = os.environ.get("GOOEY_API_KEY") or sys.exit("GOOEY_API_KEY is not set")
    h = {"Authorization": f"Bearer {key}"}
    ex = lc.CFG.get("eval", {}).get("example_id", "yd06ct12jxmn")
    sheet = lc.WORKDIR / a.sheet
    with open(sheet, "rb") as f:
        r = requests.post(f"{API}/v3/eval/async/form/?example_id={ex}", headers=h,
                          files={"documents": (sheet.name, f, "text/csv")}, data={"json": "{}"}, timeout=120)
    r.raise_for_status()
    sub = r.json()
    print("run:", sub["web_url"], flush=True)
    end = time.time() + a.timeout_min * 60
    while time.time() < end:
        s = requests.get(sub["status_url"], headers=h, timeout=60)
        if s.status_code == 500:
            sys.exit("status 500: the run failed (open the run URL to see why)")
        s.raise_for_status()
        d = s.json()
        if d["status"] in ("completed", "failed"):
            break
        time.sleep(15)
    else:
        sys.exit(f"still running after {a.timeout_min} min; rerun later with the run URL above")
    if d["status"] != "completed":
        sys.exit(f"eval failed: {d.get('detail')}")
    docs = (d.get("output") or {}).get("output_documents") or []
    if not docs:
        sys.exit("completed but no output CSV")
    out = lc.WORKDIR / a.out
    out.write_bytes(requests.get(docs[0], timeout=300).content)
    print(f"run_id: {sub['run_id']}  ({d.get('run_time_sec', 0):.0f}s)\nwrote {out}")


if __name__ == "__main__":
    main()

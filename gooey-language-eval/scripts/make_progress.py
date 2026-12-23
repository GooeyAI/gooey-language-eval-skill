"""Snapshot of the eval's progress for the dashboard: reads cache.jsonl and run.log,
writes progress/phases.json, progress/asr_wer.json, progress/status.json."""

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402

HERE = lc.WORKDIR
import pandas as pd  # noqa: E402

import run_eval as ev  # noqa: E402

ev.WORKDIR = HERE
OUT = HERE / "progress"
OUT.mkdir(exist_ok=True)

questions = lc.load_questions()
cache = ev.load_cache()
entries = list(cache.values())

asr = [e for e in entries if e["kind"] == "asr"]
asr_done = sum(e.get("state") == "done" and not e.get("error") for e in asr)
asr_err = sum(e.get("state") == "done" and bool(e.get("error")) for e in asr)
asr_total = len(questions) * len(ev.ASR_MODELS)

# LLM total: unique (row, transcript, LLM) runs once every ASR run is in, + audio runs
text_jobs = [
    {"kind": "llm", "sno": int(r), "asr_model": m, "llm": l}
    for r in questions.sno
    for m in ev.ASR_MODELS
    for l in ev.TEXT_LLMS
]
unique_text = len(ev.dedupe_text_llm_jobs(text_jobs, cache))
asr_pending = asr_total - asr_done - asr_err
# rows whose ASR is not in yet: count them at the pilot's dedup rate (77 of 98)
llm_total = unique_text + round(asr_pending * len(ev.TEXT_LLMS) * 77 / 98)
llm_total += len(questions) * len(ev.AUDIO_LLMS)
llm = [e for e in entries if e["kind"] == "llm"]
llm_done = sum(e.get("state") == "done" and not e.get("error") for e in llm)
llm_err = sum(e.get("state") == "done" and bool(e.get("error")) for e in llm)

phases = [
    {"phase": "ASR", "total": asr_total, "done": asr_done, "errors": asr_err,
     "in_flight": sum(e.get("state") == "submitted" for e in asr)},
    {"phase": "LLM", "total": llm_total, "done": llm_done, "errors": llm_err,
     "in_flight": sum(e.get("state") == "submitted" for e in llm)},
]

by_row = {int(q.sno): q.Question_Target for q in questions.itertuples()}
wer = {}
for e in asr:
    if e.get("state") == "done" and not e.get("error"):
        w = ev.word_error_rate(by_row[e["sno"]], e.get("output_text"))
        if w is not None:
            wer.setdefault(e["asr_model"], []).append(w)
llm = {}
if (HERE / "llm_wer_by_model.csv").exists():
    for r in pd.read_csv(HERE / "llm_wer_by_model.csv").itertuples():
        llm[r[1]] = round(float(r[3]), 4)
asr_wer = sorted(
    ({"model": m, "mean_wer": round(sum(v) / len(v), 4), "mean_llm_wer": llm.get(m), "runs": len(v)}
     for m, v in wer.items()),
    key=lambda r: (r["mean_llm_wer"] is None, r["mean_llm_wer"] or 0, r["mean_wer"]),
)

log = (HERE / "run.log").read_text().splitlines()
beats = [l for l in log if re.search(r"\] (ASR|LLM): \d+/\d+ done", l)]
last = beats[-1] if beats else ""
m = re.search(r"([\d.]+) run/s.*ETA ([^,]+)", last)
running = subprocess.run(["pgrep", "-f", "run_eval.py --run"], capture_output=True).returncode == 0
status = [{
    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "running": "running" if running else "stopped",
    "rate_runs_per_s": float(m.group(1)) if m else None,
    "eta": m.group(2).strip() if m else None,
}]

for name, rows in [("phases", phases), ("asr_wer", asr_wer), ("status", status)]:
    (OUT / f"{name}.json").write_text(json.dumps(rows))
print(json.dumps({"phases": phases, "asr_wer": asr_wer, "status": status}, indent=1))

"""
Per-language settings for the ASR x LLM eval scripts.

Pick the language with the EVAL_LANG environment variable (default: swahili). Everything lives in a project
folder, EVAL_HOME (default: the current directory): settings come from EVAL_HOME/languages/<EVAL_LANG>.json,
and every output for that language goes to EVAL_HOME/runs/<EVAL_LANG>/. Create one with init_project.py.

    EVAL_LANG=hausa python -u run_eval.py          # dry run for Hausa

load_questions() reads the language's input CSV, renames its columns to the names the scripts use
(see "columns" in the JSON), keeps the CSV's own question number as question_no, and numbers the rows
1..N as sno. The CSV's sno often repeats once per speaker, so it can't be the cache key.
"""

import json
import os
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent  # the scripts
PROJECT = Path(os.environ.get("EVAL_HOME") or os.getcwd()).resolve()  # languages/, inputs/, prompts/, runs/
SLUG = os.environ.get("EVAL_LANG", "swahili")
_path = PROJECT / "languages" / f"{SLUG}.json"
if not _path.exists():
    raise SystemExit(f"no config for EVAL_LANG={SLUG!r} in {PROJECT}: run init_project.py there, then copy "
                     f"languages/_template.json to languages/{SLUG}.json (or set EVAL_HOME to your project folder)")
CFG = json.loads(_path.read_text(encoding="utf-8"))
WORKDIR = PROJECT / "runs" / SLUG

# canonical column name -> what the scripts call it
CANONICAL = ["question_id", "domain", "speaker", "question_english", "question_target", "reference_answer",
             "audio_url", "audio_filename"]
RENAME_TO = {"question_id": "sno", "domain": "Domain", "speaker": "Person", "question_english": "Question_Source",
             "question_target": "Question_Target", "reference_answer": "reference_answer",
             "audio_url": "input_audio", "audio_filename": "audio_filename"}


def load_questions() -> pd.DataFrame:
    df = pd.read_csv(PROJECT / CFG["input_csv"])
    cols = CFG["columns"]
    missing = [cols[k] for k in CANONICAL if cols.get(k) and cols[k] not in df.columns]
    if missing:
        raise SystemExit(f"{CFG['input_csv']}: columns {missing} not found; fix 'columns' in {_path.name}")
    df = df.rename(columns={cols[k]: RENAME_TO[k] for k in CANONICAL if cols.get(k)})
    for k in CANONICAL:  # optional columns (domain, speaker) default to blank
        if RENAME_TO[k] not in df.columns:
            df[RENAME_TO[k]] = ""
    df["question_no"] = df["sno"]
    df["sno"] = range(1, len(df) + 1)
    return df

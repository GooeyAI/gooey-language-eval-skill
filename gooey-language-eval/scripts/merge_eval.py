"""
Swap one LLM's candidates in a full eval scores CSV for a rerun's (e.g. a new model version), without
re-evaluating every other chain.

    EVAL_LANG=swahili python merge_eval.py eval_full_scores.csv eval_ds1214_scores.csv \
        --old "DeepSeek V4.1 Flash" --new "DeepSeek V4.1 Flash 1214" --out eval_v3_scores.csv

--old / --new are the display names in the column labels (make_eval_sheet.py SHORT names). Every column of the
old LLM's candidates ("(N Old + ASR) ...", "... - N Old + ASR") is dropped and the new file's columns for --new are
added, matched on ID. Paths are relative to runs/<lang>/. Then: build_scores.py <out>.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import lang_config as lc  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("full")
    p.add_argument("rerun")
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    full = pd.read_csv(lc.WORKDIR / a.full)
    new = pd.read_csv(lc.WORKDIR / a.rerun)
    old_cols = [c for c in full.columns if f" {a.old} + " in c or f" {a.old} audio input" in c]
    new_cols = [c for c in new.columns if f" {a.new} + " in c or f" {a.new} audio input" in c]
    if not old_cols or not new_cols:
        sys.exit(f"found {len(old_cols)} columns for --old and {len(new_cols)} for --new: check the names")
    score = [c for c in new_cols if c.startswith("Compare Semantics Similarity - Output Text")]
    if new[score].isna().any().any():
        sys.exit("the rerun has empty scores: rerun those rows before merging")
    m = full.drop(columns=old_cols).merge(new[["ID", *new_cols]], on="ID", how="left", validate="one_to_one")
    if m[score].isna().any().any():
        sys.exit("some IDs in the full file have no rerun scores")
    rat = [c for c in m.columns if c.endswith("- rationale")]
    m = m[[c for c in m.columns if c not in rat] + rat]
    m.to_csv(lc.WORKDIR / a.out, index=False)
    o = full[[c for c in old_cols if c.startswith("Compare Semantics")]].stack().mean()
    print(f"replaced {len(old_cols)} columns with {len(new_cols)}; mean semantic {o:.3f} -> "
          f"{new[score].stack().mean():.3f}\nwrote {lc.WORKDIR / a.out}")


if __name__ == "__main__":
    main()

"""
Create (or top up) an eval project folder: languages/, inputs/, prompts/, runs/.

    python init_project.py ~/lang-evals            # new project
    python init_project.py ~/lang-evals --example  # also copy the Swahili config and LLM-WER prompt as a worked example

Then run every other script from that folder (or set EVAL_HOME to it). Existing files are never overwritten.
"""

import argparse
import shutil
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def copy(src: Path, dst: Path):
    if dst.exists():
        print(f"kept     {dst}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dst)
    print(f"created  {dst}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project")
    p.add_argument("--example", action="store_true", help="also copy the Swahili example config and prompt")
    a = p.parse_args()
    root = Path(a.project).expanduser().resolve()
    for d in ("languages", "inputs", "prompts", "runs"):
        (root / d).mkdir(parents=True, exist_ok=True)
    copy(ASSETS / "languages" / "_template.json", root / "languages" / "_template.json")
    copy(ASSETS / "prompts" / "llm_wer_template.txt", root / "prompts" / "llm_wer_template.txt")
    if a.example:
        copy(ASSETS / "languages" / "swahili.json", root / "languages" / "swahili.json")
        copy(ASSETS / "prompts" / "llm_wer_swahili.txt", root / "prompts" / "llm_wer_swahili.txt")
    gi = root / ".gitignore"
    if not gi.exists():
        gi.write_text("runs/*/audio/\n.env\n*.key\n")
        print(f"created  {gi}")
    print(f"\nproject ready: {root}\nnext: put the question CSV in inputs/, copy languages/_template.json to "
          f"languages/<slug>.json and fill it in, then: cd {root} && EVAL_LANG=<slug> python <skill>/scripts/run_eval.py")


if __name__ == "__main__":
    main()

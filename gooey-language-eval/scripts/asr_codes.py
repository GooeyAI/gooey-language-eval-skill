"""
Find the language code each Gooey ASR model expects for a language, from Gooey's own lists in
gooey-server's daras_ai_v2/asr.py (asr_supported_languages), so the config's "asr_models" is right.

Codes differ per model (Swahili: intron "sw", omnilingual "swh_Latn", gemini_transcribe_1 "sw-KE",
elevenlabs_scribe_v3 "swa"), and a model may not support the language at all.

    python asr_codes.py --repo ~/gooey-server --codes ha,hau          # Hausa: ISO 639-1 and 639-3
    python asr_codes.py --repo ~/gooey-server --codes sw,swa,swh      # Swahili
    python asr_codes.py --repo ~/gooey-server --codes ha,hau --all    # every ASR model, not just the config's

Matches a code whose base (before "-" or "_") is one of --codes, or whose name contains --name. Prints each model's
candidates and a suggested "asr_models" block. Pick by hand when a model lists several (e.g. a region), and check
the provider's docs when in doubt: these lists are what Gooey sends, not a test of quality.
"""

import argparse
import ast
import json
import os
import re
from pathlib import Path

DEFAULT_MODELS = ["intron", "mansa", "meta_omnilingual_asr_llm_7b", "gpt_transcribe", "gemini_transcribe_1",
                  "mai_transcribe_2_5", "elevenlabs_scribe_v3"]


def load_lists(asr_py: Path) -> dict[str, object]:
    """Module-level NAME = <literal> assignments, and the model -> list mapping in asr_supported_languages."""
    tree = ast.parse(asr_py.read_text(encoding="utf-8"))
    consts, mapping = {}, {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "asr_supported_languages" and isinstance(node.value, ast.Dict):
                for k, v in zip(node.value.keys, node.value.values):
                    model = k.attr if isinstance(k, ast.Attribute) else None
                    if model is None:
                        continue
                    if isinstance(v, ast.Name):
                        mapping[model] = v.id
                    else:
                        try:
                            mapping[model] = ast.literal_eval(v)
                        except ValueError:
                            mapping[model] = None
            else:
                try:
                    consts[name] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return {m: (consts.get(v) if isinstance(v, str) else v) for m, v in mapping.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=Path(os.environ.get("GOOEY_SERVER", "~/gooey-server")).expanduser(),
                    help="gooey-server checkout (GooeyAI/gooeyai)")
    ap.add_argument("--codes", required=True, help="comma-separated ISO codes, e.g. ha,hau")
    ap.add_argument("--name", help="also match a language name in lists that carry names, e.g. Hausa")
    ap.add_argument("--all", action="store_true", help="check every ASR model Gooey knows")
    args = ap.parse_args()
    lists = load_lists(args.repo / "daras_ai_v2" / "asr.py")
    want = {c.strip().lower() for c in args.codes.split(",")}
    models = sorted(lists) if args.all else DEFAULT_MODELS
    suggestion = {}
    for m in models:
        langs = lists.get(m)
        if langs is None:
            print(f"{m:32s} ?  (no literal list in asr.py; check by hand)")
            continue
        items = langs.items() if isinstance(langs, dict) else ((c, "") for c in langs)
        hits = [c for c, label in items
                if re.split(r"[-_]", c.strip().lower())[0] in want or (args.name and args.name.lower() in str(label).lower())]
        print(f"{m:32s} {', '.join(hits) if hits else '-- not supported'}")
        if hits:
            suggestion[m] = hits[0]
    print("\nsuggested \"asr_models\" (first match each; review before using):")
    print(json.dumps(suggestion, indent=2))


if __name__ == "__main__":
    main()

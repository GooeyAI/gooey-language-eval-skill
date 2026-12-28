---
name: gooey-language-eval
description: Benchmark speech-to-answer AI chains (ASR model + LLM, and raw-audio LLMs) for a spoken language on Gooey.AI. Runs every recording through each ASR model and each LLM, scores transcripts with WER and Sarvam-style LLM-WER, scores answers with the Gooey Bulk Eval judge, ranks chains by a weighted /100 Index, adds price and EcoCost, and publishes the gooey.ai/language/<slug> page. Use when asked to evaluate or benchmark ASR/LLM models for a language (Swahili, Hausa, Kikuyu, Kinyarwanda, Yoruba...), add a language to the leaderboard, rerun or swap one model in an existing eval, or rebuild the scores, top-N or language page.
license: Internal (Gooey.AI)
compatibility: Python 3.11+ with pandas, requests, tqdm (ffmpeg for the page's audio clips). Needs network access to api.gooey.ai and drive.google.com, and a Gooey API key in GOOEY_API_KEY. Works in any agent harness that runs shell commands.
metadata:
  version: "1.0"
  origin: Swahili eval, Dec 2026 (184 recordings x 7 ASR x 7 LLMs + 2 audio LLMs)
---

# Gooey language eval (ASR x LLM)

A pipeline of plain Python scripts in `scripts/`. Every step costs Gooey credits except the dry runs, so the rule
throughout is: **dry run → small pilot → show the user → full run.** Ask before every paid step, and say how many
runs and roughly how many credits it will take.

## Ground rules

- **Never write the API key into a file, config, commit or message.** Read it from `GOOEY_API_KEY`. If the user pastes
  one in chat, use it only through the environment and suggest they rotate it.
- **Dry run first, every time.** `run_eval.py` without `--run` and `llm_wer.py --dry-run` are free.
- **Pilot before full:** `--limit 1` or `--limit 2` for runs, 5 rows for the eval. Open a few run URLs and check the
  output before going on.
- **Results are resumable.** Rerunning the same command skips finished runs, re-polls in-flight ones and retries
  failed ones. A run is never paid twice, so if a process dies, simply rerun it.
- **Be gentle with Gooey:** 8 workers is the default. Don't raise it when Gooey is slow; a backed-up queue gets worse.
- Ask the user, don't guess, when a model key, eval workflow or scoring choice is unclear. Model keys come from
  Gooey (`https://api.gooey.ai/openapi.json` lists most of them, but new ones may only be in the UI).

## Setup (once per machine)

```bash
pip install pandas requests tqdm
SKILL=<path to this skill folder>
python $SKILL/scripts/init_project.py ~/lang-evals --example    # project folder: languages/ inputs/ prompts/ runs/
cd ~/lang-evals                                                   # run every script from here (or set EVAL_HOME)
export EVAL_LANG=<slug> GOOEY_API_KEY=...                         # key from gooey.ai/account/api-keys
```

All scripts read `languages/$EVAL_LANG.json` and write to `runs/$EVAL_LANG/`. Run them as
`python $SKILL/scripts/<script>.py`. Each script's docstring has its full usage.

## The pipeline

| # | Step | Command (from the project folder) | Cost |
|---|---|---|---|
| 1 | Config: question CSV in `inputs/`, copy `languages/_template.json` to `languages/<slug>.json`, fill every `<...>` | n/a | free |
| 2 | ASR language codes per model | `asr_codes.py --repo ~/gooey-server --codes ha,hau --name Hausa` | free |
| 3 | LLM-WER prompt for the language: fill `prompts/llm_wer_template.txt`, have a native speaker review it | n/a | free |
| 4 | ASR + LLM runs | `run_eval.py` (dry) → `--run --limit 2` (pilot) → `--run` | ~5 credits/answer |
| 5 | LLM-WER | `llm_wer.py --dry-run --show 40` → `llm_wer.py` | ~35 credits |
| 6 | Answer quality (Gooey Bulk Eval judge) | `make_eval_sheet.py --rows 1,2,3,4,5 --out eval_pilot.csv` → `gooey_eval.py eval_pilot.csv --out eval_pilot_scores.csv` → same for the full sheet | ~1 credit/row |
| 7 | Scores, ranking, top N, dashboard JSON | `build_scores.py eval_full_scores.csv` | free |
| 8 | Exact price and EcoCost | from a bulk run's cost dialog, or prod admin access: see `references/costs.md` | free |
| 9 | Static page `gooey.ai/language/<slug>` | `to_static_page.py ~/gooey-static-pages` then page edits | free |

Read the reference for a step before doing it:

- `references/pipeline.md`: steps 1, 2, 4, 6 and 7 in detail (input sheet, agent workflow, scale, eval sheet rules)
- `references/llm-wer.md`: steps 3 and 5, the language-specific part
- `references/costs.md`: step 8, price and EcoCost methods, and estimates
- `references/static-page.md`: step 9, gooey-static-pages edits, checks and PR
- `references/swap-model.md`: rerun or replace one model (e.g. a new version) in a finished eval
- `references/pitfalls.md`: errors already hit and how the scripts handle them; read it when anything fails

## Scoring (same for every language)

- **WER / LLM-WER** compare each ASR transcript with the ground-truth transcript. They depend on the ASR model
  only, so report them per ASR model, not per chain.
- **Semantic score (0-1)**: the Gooey eval's saved judge compares every chain's English answer with
  `reference_answer`.
- **Index /100** = 100 × (0.75 × semantic + 0.25 × clamp(1 − LLM-WER, 0, 1)). Weights live in the config's
  `weights`. Raw-audio LLMs have no transcript: their score is semantic only and they're left out of the top N.
- **Run time** = median ASR + LLM run time. **Price** = ASR run + agent run credits (1 credit = $0.01).
  **EcoCost** = text-model inference only, from billed tokens.

## Long runs

A full language is thousands of runs and several hours. Run it on a machine that stays awake, in the background,
with output appended to a log:

```bash
nohup python -u $SKILL/scripts/run_eval.py --run >> runs/$EVAL_LANG/run.out 2>&1 &
tail -f runs/$EVAL_LANG/run.log
```

Cloud or sandboxed agent sessions often kill background processes when the session idles or restarts, and many
harnesses cap a background command at 1 to 2 hours. Check on it regularly and rerun the same command if it stopped:
resuming is safe. `make_progress.py` writes `runs/<slug>/progress/*.json` for a progress dashboard.

## Report back

After each step, tell the user in a few bullets: what ran, counts (done, failed, skipped), credits spent, and the
numbers that matter (WER by ASR model, Index by LLM, the top 5 chains). Link run URLs, not local paths, when sharing
with teammates. Flag anything estimated rather than measured.

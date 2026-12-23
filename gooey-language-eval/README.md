# gooey-language-eval (Agent Skill)

Benchmarks speech-to-answer chains (ASR + LLM) for a spoken language on Gooey.AI, scores them (WER, LLM-WER,
Gooey Bulk Eval judge, a 75/25 /100 Index), adds price and EcoCost, and publishes the `gooey.ai/language/<slug>`
page. `SKILL.md` is what the agent reads; `references/` has the details per step.

## Install

The folder follows the open Agent Skills format (a `SKILL.md` with `name` and `description`, plus `scripts/`,
`references/`, `assets/`). Copy or symlink the whole `gooey-language-eval/` folder into your harness's skills folder:

| Harness | Personal | Per project (shared through git) |
|---|---|---|
| Claude Code | `~/.claude/skills/gooey-language-eval/` | `.claude/skills/gooey-language-eval/` |
| OpenCode | `~/.config/opencode/skills/gooey-language-eval/` | `.opencode/skills/gooey-language-eval/` (it also reads `.claude/skills/`) |
| Other harnesses | see their docs for the skills folder | many read `.claude/skills/` or `.agents/skills/` |
| Claude apps (claude.ai / desktop) | zip the folder and upload it under Settings → Capabilities → Skills | n/a |

Folder names change between versions of these tools, so check your harness's docs if the skill isn't picked up.
The Claude apps' sandbox must be allowed to reach `api.gooey.ai` and `drive.google.com`, or the paid steps won't
run there; a terminal harness on your own machine is the easiest place to run it.

Then ask the agent something like "Run the language eval for Hausa" or "Swap DeepSeek for its new version in the
Swahili eval".

## Requirements

- Python 3.11+: `pip install pandas requests tqdm` (and `ffmpeg` for the page's audio clips)
- A Gooey API key in `GOOEY_API_KEY` (gooey.ai/account/api-keys). Never commit it.
- For ASR language codes: a gooey-server checkout. For the page: a gooey-static-pages checkout.
- For exact price and EcoCost: Gooey prod admin access (`references/costs.md`).

## Without an agent

Every step is a plain script; the table in `SKILL.md` lists the commands in order:

```bash
python scripts/init_project.py ~/lang-evals --example && cd ~/lang-evals
EVAL_LANG=swahili python <skill>/scripts/run_eval.py       # dry run
```

## Contents

| Script | Step |
|---|---|
| `init_project.py` | Create a project folder (languages/, inputs/, prompts/, runs/) |
| `asr_codes.py` | Each ASR model's code for the language, from gooey-server |
| `run_eval.py` | ASR then LLM runs; dry run by default, resumable |
| `llm_wer.py` | Sarvam-style LLM-WER |
| `make_eval_sheet.py`, `gooey_eval.py` | Sheet for the Gooey Bulk Eval and running it |
| `merge_eval.py` | Swap one model's eval columns for a rerun's |
| `build_scores.py`, `make_progress.py` | Index /100, ranking, top N, dashboard JSON |
| `estimate_costs.py` | Credits per chain (recorded or estimated) |
| `to_static_page.py`, `static_costs_merge.py` | gooey-static-pages data and cost snapshots |

Built from the Swahili evaluation of Dec 2026. Its outputs were reproduced file for file with these scripts.

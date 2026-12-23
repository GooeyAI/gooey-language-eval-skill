# Gooey language eval skill

An [Agent Skill](https://agentskills.io) that benchmarks speech-to-answer AI chains (ASR model + LLM) for a spoken
language on Gooey.AI: runs, WER and LLM-WER, the Gooey Bulk Eval judge, a 75/25 Index /100, price, EcoCost, and the
`gooey.ai/language/<slug>` page. The skill itself is the [`gooey-language-eval/`](gooey-language-eval/) folder; its
[`README.md`](gooey-language-eval/README.md) has the details and [`SKILL.md`](gooey-language-eval/SKILL.md) is what
the agent reads.

## Install

```bash
git clone https://github.com/GooeyAI/gooey-language-eval-skill ~/gooey-language-eval-skill
```

Then link the skill folder into your harness's skills folder (a link keeps it current with `git pull`):

```bash
mkdir -p ~/.claude/skills && ln -s ~/gooey-language-eval-skill/gooey-language-eval ~/.claude/skills/gooey-language-eval                  # Claude Code
```

```bash
mkdir -p ~/.config/opencode/skills && ln -s ~/gooey-language-eval-skill/gooey-language-eval ~/.config/opencode/skills/gooey-language-eval   # OpenCode
```

Other harnesses: link or copy `gooey-language-eval/` into their skills folder (many read `.claude/skills/` or
`.agents/skills/`). For the Claude apps, zip `gooey-language-eval/` and upload it under Settings → Capabilities →
Skills.

Requirements: Python 3.11+ with `pandas requests tqdm`, and a Gooey API key in `GOOEY_API_KEY`. Never commit keys.

## Use

Ask your agent, for example: "Run the language eval for Hausa, dry run first", or "Swap DeepSeek for its new
version in the Swahili eval". Every paid step starts with a free dry run and a small pilot.

## Contributing

Change the scripts in `gooey-language-eval/scripts/` and the docs next to them, and test on an existing language's
`runs/` folder before opening a PR: the outputs should not change unless you meant them to.

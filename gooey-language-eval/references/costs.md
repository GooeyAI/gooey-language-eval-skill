# Price and EcoCost (step 8)

## What is measured

- **Price per answer** = the ASR run's charge + the agent run's charge, in Gooey credits (1 credit = $0.01).
  - Agent run: a 3-credit run fee plus the LLM's tokens, usually 4 to 5 credits in total (DeepSeek V4.1 Flash 1214:
    8). Raw-audio LLMs have no ASR run.
  - ASR run: audio duration × the model's rate (Intron about 17 credits a minute, so ~2.8 for a 10 s clip; most
    others about 1). Models without a rate fall back to a per-word charge.
- **EcoCost per answer** = CO₂e, energy and water of the text-model inference only, computed with the `ecocost`
  package (pinned `0.2.16`) on each agent run's **billed** tokens, thinking tokens included, routed the way
  gooey-server's `usage_costs.eco` does. ASR records no tokens, so it's excluded. The page reports per 1,000
  questions.

## Exact figures need prod admin access

Gooey's public API does not return a run's price or token counts. Exact numbers come from the prod Django admin:
`SavedRun.price` for credits and `UsageCost` rows for billed tokens. That needs a Gooey staff login (Cloudflare
Access + admin credentials), so this step runs on a staff machine, not in a shared or cloud agent session.

- Do not put admin credentials in chat, in this skill or in the project folder.
- Options, in order of preference:
  1. `run_eval.py`'s price phase: set `GOOEY_ADMIN_CURL` to the staff admin-curl script and rerun
     `run_eval.py --run` (finished runs are skipped; only prices are fetched). Prices land in `cache.jsonl` and
     `results.csv`.
  2. The Swahili cost scripts (`prod_admin.py`, `fetch_exact_costs.py`, `apply_exact_costs.py`,
     `make_static_pages_costs.py`), kept on a staff machine. They read `runs/<slug>/cache.jsonl` for run ids and
     write `combo_time_price.csv`, `ecocost_exact.csv` and the static page's `pricing-<date>.json` /
     `ecocost-<date>.json`. Run them with
     `uv run --no-project --with requests --with ecocost==0.2.16 python <script>`. Ask the teammate who has them
     to add them to `scripts/` here once their paths are generalized.

## Estimates (before exact figures exist)

```bash
python $SKILL/scripts/estimate_costs.py    # combo_time_price.csv: recorded prices where present, else estimates
python $SKILL/scripts/build_scores.py eval_full_scores.csv
```

Set per-model rates in the config's `estimate.asr_credits` / `estimate.agent_credits`. Estimates are marked
`credits_source: estimate`. **Don't estimate EcoCost from text length**: it undercounted reasoning models 6 to 8×
for Swahili (Kimi 44 → 274 mg CO₂e per answer, Ergo 21 → 147 mg). Show EcoCost as pending instead.

## Checking spend

Read the "credits spent this session" line in `run.log`, or `GET https://api.gooey.ai/v1/balance/` before and
after. The balance also moves with other activity on the account, so use run prices for reporting.

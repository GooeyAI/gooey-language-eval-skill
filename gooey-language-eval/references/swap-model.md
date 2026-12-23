# Rerun or replace one model in a finished eval

For a new model version (e.g. `deepseek_v_4_1_flash` → `deepseek_v4_1_flash_1214`), a model that failed, or adding
one LLM, without paying for everything again. ASR, WER and LLM-WER are unaffected: they don't depend on the LLM.

1. **Confirm the exact model key** with the user (the Gooey UI or an API payload shows `selected_model`).
2. **Back up** `runs/<slug>/results.csv` and `cache.jsonl`.
3. **Config:** replace the key in `text_llms` (and `audio_llms` if it takes audio). If the scripts don't know its
   display name, add it to `display_names` (e.g. `"deepseek_v4_1_flash_1214": "DeepSeek V4.1 Flash 1214"`).
4. **Dry run** `run_eval.py`: the plan shows how many runs are new (Swahili: 1,288 rows → 960 unique runs).
5. **Pilot** `run_eval.py --run --limit 1` and read "credits spent" to re-estimate the full cost (it was 8 credits a
   run, double the usual). Note: `--limit` rewrites `results.csv` with only those rows; the full run rewrites it
   again, or restore the backup.
6. **Full run** `run_eval.py --run`. Old cache entries stay; `results.csv` only includes the configured models.
7. **Eval only the new model:**
   ```bash
   X=""; for m in <every other LLM key, text and audio>; do X="$X --exclude-llm $m"; done
   python $SKILL/scripts/make_eval_sheet.py $X --rows 1,2,3,4,5 --out eval_new_pilot.csv
   python $SKILL/scripts/gooey_eval.py eval_new_pilot.csv --out eval_new_pilot_scores.csv
   python $SKILL/scripts/make_eval_sheet.py $X --out eval_new.csv
   python $SKILL/scripts/gooey_eval.py eval_new.csv --out eval_new_scores.csv
   ```
   Excluding an audio LLM also drops its text chains, and the reverse; that's fine here.
8. **Merge** into the full scores and rescore:
   ```bash
   python $SKILL/scripts/merge_eval.py eval_full_scores.csv eval_new_scores.csv \
       --old "<old display name>" --new "<new display name>" --out eval_v2_scores.csv
   python $SKILL/scripts/build_scores.py eval_v2_scores.csv
   ```
   The judge varies a little between runs; mean scores are comparable, single rows less so. Say this when
   reporting.
9. **Report** the change in the model's mean Index and which chains entered or left the top N, before touching the
   page. Chains that newly enter the top N have no exact costs yet (`costs.md`).
10. **Page:** `to_static_page.py`, then `static_costs_merge.py` with the previous exact pricing/ecocost JSONs, then
    update picks, `agent.json` and the board note as needed (`static-page.md`).

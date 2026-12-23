# Pipeline: steps 1, 2, 4, 6, 7

Commands run from the project folder, with `SKILL` set to the skill folder and `EVAL_LANG` / `GOOEY_API_KEY`
exported. Swahili's numbers are given for scale.

## 1. Input sheet and config

1. Put the question sheet in `inputs/<slug>_questions.csv`, one row per recording:
   - an id (it may repeat once per speaker; rows are renumbered 1..N and the id is kept as `question_no`)
   - the English question
   - **the ground-truth transcript in the language** (WER needs it)
   - the reference answer, in English
   - the audio: a Google Drive share link works
   - the audio file name
   - speaker and domain (optional)
2. `cp languages/_template.json languages/<slug>.json` and fill every `<...>`. `columns` maps the sheet's own column
   names, so the sheet doesn't need renaming. `languages/swahili.json` (from `init_project.py --example`) is a
   complete example.
3. **System prompt:** keep the Swahili wording and change the language, country and audience. Keep "reply in
   English": the reference answers are in English, and the judge compares in English.
4. **Agent workflow:** duplicate the Swahili Eval agent (`gooey.ai/agent/swahili-eval-15etb0o5amki`), save it, and
   put its example id and URL in `agent_example_id` / `agent_url`. Every run overrides the model, the prompt and the
   input, so the copy only needs no documents and no TTS.
5. **Models:** `text_llms` get the ASR transcript; `audio_llms` get the raw audio. Use Gooey model keys exactly
   (e.g. `deepseek_v4_1_flash_1214`). If unsure, ask the user for the key shown in the Gooey UI or API payload.
   `skip_llms` leaves a model out of the run and the eval sheet without deleting its config.

## 2. ASR models and language codes

```bash
python $SKILL/scripts/asr_codes.py --repo ~/gooey-server --codes ha,hau --name Hausa
```

Give the ISO 639-1 and 639-3 codes. It reads gooey-server's own `asr_supported_languages`. Each model wants a
different code (Swahili: `sw`, `swh_Latn`, `sw-KE`, `swa`), and some don't support the language (Hausa:
GPT-Transcribe, MAI Transcribe). Copy the supported ones into `asr_models`. `--all` lists every ASR model Gooey has.
Needs a gooey-server checkout (`git clone https://github.com/GooeyAI/gooey-server`).

## 4. ASR and LLM runs

```bash
python -u $SKILL/scripts/run_eval.py                     # dry run: plan, sample payloads, dry_run_plan.csv; no key
python -u $SKILL/scripts/run_eval.py --run --limit 2     # pilot: 2 recordings through everything
python -u $SKILL/scripts/run_eval.py --run               # full run / resume
```

- **Show the user the dry-run plan and the pilot** before the full run: number of runs, credits, a few run URLs.
  Check the ASR output is in the right language and the LLM answers in English.
- **Scale (Swahili):** 184 recordings × 7 ASR × 7 LLMs + 2 audio LLMs = 10,672 rows. Identical transcripts share
  one LLM run, which brought it to about 7,100 runs, about 4 hours at 8 workers and about 32k credits: roughly
  5 credits per answer, mostly the 3-credit per-run fee. Some models cost more (DeepSeek V4.1 Flash 1214: 8 credits
  per agent run), so read the pilot's "credits spent" line and re-estimate.
- **Outputs** in `runs/<slug>/`: `cache.jsonl` (every run, the source of truth), `results.csv` (one row per
  recording × ASR × LLM, with run URLs, times, prices, transcripts, answers, WER), `run.log`.
- **Prices:** the last phase reads exact prices from the prod admin if `GOOEY_ADMIN_CURL` points to the admin
  script; otherwise it's skipped (see `costs.md`). `--skip-prices` skips it explicitly.
- **Resume** by rerunning the same command. `--skip-llm <key>` leaves a blocked model out of this session.

## 6. Answer quality (Gooey Bulk Eval)

```bash
python $SKILL/scripts/make_eval_sheet.py --rows 1,2,3,4,5 --out eval_pilot.csv
python $SKILL/scripts/gooey_eval.py eval_pilot.csv --out eval_pilot_scores.csv     # ~5 credits
python $SKILL/scripts/make_eval_sheet.py --out eval_full.csv                        # all complete rows
python $SKILL/scripts/gooey_eval.py eval_full.csv --out eval_full_scores.csv       # ~1 credit per row
```

- The eval workflow is `gooey.ai/eval/compare-audio-responses-yd06ct12jxmn` with its saved judge (GPT-6 Luna,
  temperature 0.1, "Compare Semantics Similarity", 0 to 1). It compares each "(N name) Output Text" with
  `reference_answer`. Don't swap in another judge (or Claude) unless the user asks.
- The sheet has one row per recording; per ASR model its transcript, WER and LLM-WER; per chain its Run URL, Run
  Time and Output Text. Run LLM-WER (step 5) first so its columns are filled.
- Rules the judge's sheet parser needs (the script handles them): every candidate has every column; the text
  "n/a" is read as empty, so raw-audio candidates get a placeholder; `reference_answer` must be the only column with
  "answer" in its name.
- The judge varies between runs (22% of individual scores changed between two Swahili pilots), but means over all
  rows are stable. Put the main run's id in the config's `eval.run_id`.
- You can also upload the sheet in the Gooey UI and download the result as `runs/<slug>/eval_full_scores.csv`.

## 7. Scores

```bash
python $SKILL/scripts/build_scores.py eval_full_scores.csv
python $SKILL/scripts/make_progress.py          # optional: run progress + WER JSON for a dashboard
```

Writes `weighted_scores.csv` (every answer), `weighted_scores_summary.csv`, `weighted_scores_llm_by_asr.csv`,
`weighted_top20.csv` (top N chains with median time, credits, CO₂e, water) and `progress/*.json` (dashboard data:
`eval_*` semantic only, `w_*` weighted). Credits and CO₂e come from `combo_time_price.csv` and
`ecocost_exact.csv` (or `ecocost_estimates.csv`) when present (`costs.md`).

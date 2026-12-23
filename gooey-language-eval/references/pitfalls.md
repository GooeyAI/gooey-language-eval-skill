# Pitfalls already hit

Most are handled in the scripts; this says what you'll see and what to do.

## Gooey API

- **Every ASR run fails** (non-Whisper models): ASR requests must send `translation_model: null` and
  `translation_target: null`. Otherwise prod falls back to the ASR page's saved `whisper_large_v3` translation.
  Agent calls also send `user_language: null`. Handled; keep it if you edit payloads.
- **Status returns HTTP 500** (`ResponseValidationError`) for runs that failed with an error message (a prod bug in
  `routers/api.py`). Recorded as failed. To see the real error, rerun one synchronously:
  `POST /v2/<slug>/form/` with the same payload.
- **Provider refusals** come back as 4xx with `detail.error` and are recorded as failed (Muse Wonder: "access
  restricted due to repeated policy violations"). Add the model to `skip_llms` and tell the user.
- **HTTP 403 "Invalid API Key"**: the key was rotated. Ask the user for a new one (through the harness's secret
  store if it has one, never pasted into a file). Failed entries retry on the next run.
- **Runs stuck at "Starting..."** for many minutes: Gooey's queue is backed up. Wait; don't add workers. The script
  times out after 15 minutes and retries on resume.
- **Raw-audio LLMs** take audio only when `asr_model` is null and the model supports audio input; otherwise the
  agent runs its own ASR. Check `raw_input_text` is empty in a pilot run.
- **Model keys**: the API's `openapi.json` may not list a brand-new model. Ask for the key; don't guess from the
  display name.

## Data

- **Repeating ids:** the sheet's id repeats per speaker, so rows are renumbered 1..N (`sno`) and the original is kept
  as `question_no`. Cache keys use `sno`; never reorder the input CSV mid-run.
- **Google Drive audio** must be shared "anyone with the link". Clips are downloaded once to `runs/<slug>/audio/`.
- **Eval sheet:** "n/a" is read as empty, every candidate needs every column, and only `reference_answer` may
  contain "answer" in its name (`make_eval_sheet.py` handles all three).
- **Account balance** moves with other activity on the account. Use run prices for costs.

## Long runs

- Background processes die when a cloud agent session idles or restarts (every 10 to 15 minutes in some
  harnesses), and harness-managed background commands can hit a 1 to 2 hour cap. Rerun the same command to
  resume; nothing is paid twice. For multi-hour runs prefer the user's own machine, `tmux`/`screen`, or a scheduled
  check that resumes the run.
- `run_eval.py --run` ends with the price phase. Without admin access it now logs "prices: skipped"; older copies
  crashed there after all runs had finished, which was harmless.

## Results

- **Judge variance:** 22% of single scores changed between two Swahili pilots; means over all rows were stable.
  Compare models on means, and say so when only part of the grid was re-judged.
- **Text-estimated EcoCost** undercounts reasoning models 6 to 8×. Use billed tokens (`costs.md`).

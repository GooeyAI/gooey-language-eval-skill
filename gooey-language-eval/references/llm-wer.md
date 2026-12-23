# LLM-WER (steps 3 and 5): the language-specific part

Plain WER counts every word difference. LLM-WER, following Sarvam's method
(github.com/sarvamai/llm_wer), forgives differences that mean and sound the same and keeps real errors:

1. Normalize reference and transcript, align their words with `difflib.SequenceMatcher`.
2. Send every mismatched chunk to an LLM judge, 25 per call, JSON out, temperature 0 (Gooey Compare LLM,
   `gemini_3_8_flash` by default). The default verdict is "not equivalent".
3. Recompute WER counting only the chunks the judge rejected.

Verdicts are cached per unique segment (`runs/<slug>/llm_wer_cache.jsonl`), so reruns only pay for new segments.
LLM-WER depends on the ASR model only, never on the LLM.

## 3. Write the prompt for the language

1. `cp prompts/llm_wer_template.txt prompts/llm_wer_<slug>.txt` and point `llm_wer.prompt` in the config at it.
2. Fill every `{{...}}` with real examples from the language: numbers as words vs digits, hyphenation and spacing,
   loanword spellings, contractions, acronyms, currency, dates. Delete the "How to fill" section. `llm_wer.py`
   refuses to run while a `{{` is left.
3. **Script and diacritics:** decide which marks matter, and write the rule in `{{SCRIPT_RULE}}`. Hausa's hooked
   letters (ɓ ɗ ƙ) are different sounds, so not equivalent. Yoruba tone marks change the word, so keep them; vowel
   length usually isn't written, so ignore it.
4. **NOT-equivalent examples matter most.** A lenient judge inflates the scores of weak ASR models.
5. **Have a native speaker review the filled prompt** before the judge runs. `prompts/llm_wer_swahili.txt` (from
   `init_project.py --example`) is a worked example.

Other things that move LLM-WER:

- **Plain WER normalization** (`normalize_for_wer` in `run_eval.py`): lowercase, Unicode NFKC, strip punctuation.
  Diacritics are kept, so a missing tone mark is a plain-WER error and LLM-WER decides whether to forgive it.
- **Ground-truth style:** if the transcripts write numbers as digits (Swahili's do), ASR models that write words get
  high plain WER. LLM-WER fixes that: Intron was best on WER and 4th on LLM-WER.
- **Judge quality:** check its verdicts for lower-resource languages. If poor, set `llm_wer.judge_model` to a
  stronger model.
- **Languages without spaces between words:** WER needs word segmentation first; use CER instead.

## 5. Run it

```bash
python -u $SKILL/scripts/llm_wer.py --dry-run --show 40    # free: segment count and 40 examples
python -u $SKILL/scripts/llm_wer.py
```

Swahili: 409 unique mismatched segments, 17 judge calls, about 35 credits. Then **spot-check about 30 verdicts** in
`llm_wer_cache.jsonl`, forgiven and rejected, with a native speaker if possible. If the judge is wrong, fix the
prompt, delete `llm_wer_cache.jsonl` and rerun. Outputs: `llm_wer.csv` (per transcript) and
`llm_wer_by_model.csv`. `make_eval_sheet.py` reads them directly; `results.csv` gets its "ASR LLM-WER" column the
next time `run_eval.py --run` writes it.

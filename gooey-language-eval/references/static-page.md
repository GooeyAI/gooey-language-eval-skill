# Static page `gooey.ai/language/<slug>` (step 9)

The page lives in `GooeyAI/gooey-static-pages`. Read its `AGENTS.md` first; it is the authority on builds and checks.
Work on a branch, `git pull` before editing (others may have pushed), and open a PR; never push to `main`.

## 1. Data

```bash
python $SKILL/scripts/to_static_page.py ~/gooey-static-pages       # language/data/<code>/ for the top N chains
python $SKILL/scripts/static_costs_merge.py ~/gooey-static-pages \
    --pricing <exact pricing-<date>.json> --ecocost <exact ecocost-<date>.json>    # when exact costs exist
```

`to_static_page.py` writes `evaluation-latest.csv`, `evaluation-<snapshot>.csv`, `summary-<snapshot>.csv`,
`workflows-<snapshot>.json`, `samples.json` + MP3 clips, and **placeholder** ("coming soon") `pricing-` and
`ecocost-<snapshot>.json`. It renames the previous `evaluation-latest.csv` to `evaluation-<old_snapshot>.csv` for
the archive. `static_costs_merge.py` replaces the placeholders with exact figures, and marks chains without them
as estimated cost / pending EcoCost. If the snapshot JSONs already hold exact figures (a rerun), copy them aside
first and pass the copies.

## 2. Page sources: `language/_src/<slug>/`

- **`page.json`:**
  - `snapshot`, `updated`, `questions`, `hero.bulk_url` (the eval run URL works).
  - `archive` entry for the previous snapshot.
  - `index_method` and `scoring`, so the FAQ explains the 75/25 Index.
  - `sovereign_models`: the open-weight LLMs. `sovereign_speech`: every recognizer, so all open-weight chains are
    blue.
  - `show_pricing: true` once the pricing snapshot holds real run charges (otherwise "Coming soon").
  - `board.note`: what the board shows; say which figures are estimates.
  - `scatter.x` = `[x0, t0, px_per_s]`: the slowest chain must fit, `x0 + (t − t0) × px_per_s ≤ 657`.
  - `geometry.pitch` (46 px fits 20 columns in the wide layout) and `geometry.carbon` (CO₂e chart scale).
  - `samples_intro`.
- **`agent.json`:** `snapshot` and 4 featured models. Every model listed must have a chain in the top N.
- **`picks.frag`:** a Private API column and a Sovereign-deployable column, each with a "Voice calls" card (best
  chain under 10 s) and a "WhatsApp" card (best chain). Update chain counts (`<small>N chains</small>`), scores
  (Index rounded) and times. Ask the user which chain to feature when it isn't clear-cut.
- **`faq.json`:** dataset description and limitations.

New models or speech engines:
- `language/_src/models.json`: maker, kind, open, `made_in` (the ecocost package's records have creator and
  open-weights flag).
- `language/assets/language-page.js`: `LOGO_FILES`, `MAKERS`, `SHORT`, `RING`, `LABEL_BOX`; speech engines in
  `SPEECH_FILES`; plus `SHORT_MODEL` in `scripts/build_language_pages.py`.
- Logos (MIT): npm package `@lobehub/icons-static-svg`. Mansa has none and uses `icon-mic-legend`.

## 3. Every chart shows the same chains

**The language's Index picks the chains, and every other chart shows only those.** Rank all tested chains by the Index
and keep the top 20 (or all, if fewer). Response time, cost and CO₂e show the same chains from the same runs, each
sorted best first on its own measure: the order differs, the set doesn't. Say "top 20 of 30" on the page, so "fastest"
and "cheapest" read as among those shown.

Before showing or publishing the page, compare the set of chains in every chart. If they differ, don't fix it yourself:
tell the user which chart has which chains missing or extra, and ask how they want it fixed.

## 4. Build and check

```bash
python scripts/build_language_pages.py && python scripts/build_model_pages.py
OG_BROWSER=<chromium> python scripts/build_og_images.py   # as root, a wrapper that adds --no-sandbox
python scripts/build_sitemap.py && python scripts/build_static_seo.py
for c in check_og_images.py "build_sitemap.py --check" "build_static_seo.py --check" check_site_header.py \
         check_language_pages.py test_language_faq.py "check_links.py --offline" check_route_clashes.py; do
  python scripts/$c || break; done
```

- `test_language_faq.py` expects 10 FAQ questions. The cost question appears only when every chain has a recorded
  charge or is marked `cost_source: "estimate"`.
- Other languages' pages must not change: check `git status` for files outside your language.
- Look at the page in a browser (`python -m http.server` in the repo, open `/language/<slug>/`), especially the
  picks and the leaderboard's right edge.
- Model pages (`models/<model>/<slug>/`) are generated only for models in the top N. A model that drops out keeps
  its old page file, unlinked; ask the user whether to keep or delete it.

## 5. PR

- Commit message and PR description: what changed, the eval run link, the top chains, and anything estimated or
  pending.
- **Make the Gooey runs public before merging.** The page links each chain's run of question 1 and the eval run;
  private runs show "You need access".
- The Cloudflare preview is at `https://<branch>.gooey-static-pages.pages.dev/language/<slug>/`.

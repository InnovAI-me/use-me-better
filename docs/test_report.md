# Test Report

Last run: 2026-12-03, on the real sample in `data/wildchat_sample.jsonl` (streamed from
`allenai/WildChat-1M`, 1,775 conversations, 496 users), the pipeline outputs it produced
in `results/` and `paper/generated|figures/`, and a live Ecosystem Trend Watch snapshot in
`data/trending_tools.json` (GitHub Search API, all 9 domains populated).

```bash
python -m pytest -v tests
```

## Result

```
collected 47 items

tests/test_patterns.py::test_p1_repasted_context PASSED                  [  2%]
tests/test_patterns.py::test_p2_correction_loop PASSED                   [  4%]
tests/test_patterns.py::test_p3_vague_first_request PASSED               [  6%]
tests/test_patterns.py::test_p4_paste_everything PASSED                  [  8%]
tests/test_patterns.py::test_p5_piecemeal_building PASSED                [ 10%]
tests/test_patterns.py::test_p6_cross_session PASSED                     [ 12%]
tests/test_patterns.py::test_p7_premium_simple_task PASSED               [ 14%]
tests/test_patterns.py::test_p8_full_regeneration PASSED                 [ 17%]
tests/test_patterns.py::test_p9_to_p12_flags PASSED                      [ 19%]
tests/test_patterns.py::test_clean_conversation_has_no_patterns PASSED   [ 21%]
tests/test_patterns.py::test_p9_ignores_prose_and_code PASSED            [ 23%]
tests/test_pipeline.py::test_inefficiency_index_bounds PASSED            [ 25%]
tests/test_pipeline.py::test_one_recommendation_highest_waste PASSED     [ 27%]
tests/test_pipeline.py::test_domain_classifier PASSED                    [ 29%]
tests/test_pipeline.py::test_analyze_end_to_end PASSED                   [ 31%]
tests/test_pipeline.py::test_user_complete_sampling PASSED               [ 34%]
tests/test_real_data.py::test_sample_file_nonempty PASSED                [ 36%]
tests/test_real_data.py::test_sample_respects_configured_cap PASSED      [ 38%]
tests/test_real_data.py::test_every_conversation_has_required_fields PASSED [ 40%]
tests/test_real_data.py::test_every_conversation_has_a_user_turn PASSED  [ 42%]
tests/test_real_data.py::test_turn_content_is_text PASSED                [ 44%]
tests/test_real_data.py::test_conversation_ids_unique PASSED             [ 46%]
tests/test_real_data.py::test_user_complete_sampling_holds PASSED        [ 48%]
tests/test_real_data.py::test_real_tokenizer_is_exact_not_heuristic PASSED [ 51%]
tests/test_real_data.py::test_domain_classifier_covers_every_conversation PASSED [ 53%]
tests/test_real_data.py::test_pipeline_runs_on_real_data_without_error PASSED [ 55%]
tests/test_real_data.py::test_pipeline_outputs_are_in_bounds PASSED      [ 57%]
tests/test_real_data.py::test_pipeline_prevalence_has_all_twelve_patterns PASSED [ 59%]
tests/test_real_data.py::test_recommendation_is_always_a_known_pattern_or_none PASSED [ 61%]
tests/test_real_data.py::test_summary_json_matches_sample_size PASSED    [ 63%]
tests/test_real_data.py::test_results_csvs_well_formed PASSED            [ 65%]
tests/test_real_data.py::test_report_generated_tex_and_figures_exist PASSED [ 68%]
tests/test_real_data.py::test_results_macros_have_no_placeholder_values PASSED [ 70%]
tests/test_trends.py::test_domain_topics_covers_every_classifier_domain_plus_other PASSED [ 72%]
tests/test_trends.py::test_domain_topics_queries_are_non_empty_strings PASSED [ 74%]
tests/test_trends.py::test_build_snapshot_uses_fetch_trending_repos_per_domain PASSED [ 76%]
tests/test_trends.py::test_build_snapshot_records_errors_without_crashing PASSED [ 78%]
tests/test_trends.py::test_recommend_trending_tool_picks_top_starred_entry PASSED [ 80%]
tests/test_trends.py::test_recommend_trending_tool_falls_back_to_other PASSED [ 82%]
tests/test_trends.py::test_recommend_trending_tool_returns_none_when_nothing_available PASSED [ 85%]
tests/test_trends.py::test_snapshot_round_trips_through_disk PASSED      [ 87%]
tests/test_trends.py::test_authorization_header_uses_actual_token PASSED [ 89%]
tests/test_trends.py::test_real_snapshot_on_disk_has_every_domain_populated PASSED [ 91%]
tests/test_trends.py::test_process_catalog_entries_have_at_least_one_implementation PASSED [ 93%]
tests/test_trends.py::test_recommend_process_returns_curated_entry_for_known_pattern PASSED [ 95%]
tests/test_trends.py::test_recommend_process_returns_none_for_uncurated_pattern PASSED [ 97%]
tests/test_trends.py::test_pipeline_attaches_process_recommendation_when_curated PASSED [100%]

47 passed in 49.99s
```

**47/47 passed, 0 failed, 0 skipped.** (`test_real_data.py`'s 17 tests only skip when
`data/wildchat_sample.jsonl` or `results/summary.json` are absent; `test_trends.py`'s one
on-disk check only skips when `data/trending_tools.json` is absent; here all existed.)

## What each suite covers

| Suite | Tests | Data | Covers |
|---|---|---|---|
| `test_patterns.py` | 11 | synthetic, positive/negative + regression cases | Each of P1–P12 fires on its designed positive case and not on its negative case; a clean conversation triggers nothing; P9 ignores multi-comma prose and tab-indented code. |
| `test_pipeline.py` | 5 | synthetic | Inefficiency Index bounds and the `T=0` edge case; single-highest-waste recommendation rule; domain classifier (including assembly-code regression); `analyze()`/`summarize()` end-to-end including user-cluster bootstrap CIs and user-level stats; user-complete sampler bucket-completeness. |
| `test_real_data.py` | 17 | **real** WildChat-1M sample + real pipeline outputs | See below. |
| `test_trends.py` | 14 | offline/mocked GitHub API responses + live snapshot & process catalog | Ecosystem Trend Watch + curated process recommendations (`recommend_process`). |

### `test_real_data.py` detail — real-data quality and regression checks

**Raw sample integrity** (`data/wildchat_sample.jsonl`):
- Non-empty; respects the configured `max_conversations` cap.
- Every conversation has `id, user, model, timestamp, language, turns`, with ≥1 turn.
- Every conversation has at least one `user` turn; roles are only `user`/`assistant`.
- Turn `content` is always a string.
- Conversation ids are unique (no duplicate rows from the streaming reader).
- **User-complete sampling holds**: every kept user's `md5(hashed_ip) mod N` falls in the
  same bucket (0), i.e. no user is partially represented — the property Section 5.1 and
  `sample_wildchat()` are designed to guarantee.
- The tokenizer actually used is `tiktoken:cl100k_base`, not the char/4 heuristic fallback
  (required by `docs/preprint_checklist.md` before any number is reported).
- The domain classifier labels every conversation and does not collapse the whole sample
  into a single domain.

**Full pipeline on the real sample** (`analyze()` + `summarize()`):
- Runs end-to-end on all 1,775 conversations without raising.
- Every conversation's Inefficiency Index, token/cost/waste columns are non-negative and
  the Index is ≤ 1.
- Corpus-level `token_waste_share`, `share_with_any_pattern`, `mean_inefficiency_index` all
  stay in `[0, 1]`.
- `summarize()`'s prevalence dict always contains exactly the twelve pattern keys P1–P12,
  each a share in `[0, 1]`.
- Every assigned recommendation is one of the twelve known pattern ids (or `None`).

**Persisted results and report artifacts** (`results/`, `paper/generated/`, `paper/figures/`):
- `results/summary.json`'s `conversations` count matches the number of lines in
  `wildchat_sample.jsonl`; `tokenizer` is `tiktoken:cl100k_base`; waste share and mean index
  are in bounds; `total_tokens > 0`.
- `results/conversations.csv` and `results/hits.csv` parse, every hit's conversation id
  exists in `conversations.csv`, and `inefficiency_index` is in `[0, 1]` for every row.
- `paper/generated/{results_macros,table_prevalence,table_domains}.tex` and
  `paper/figures/{fig_prevalence_heatmap,fig_waste_by_pattern,fig_index_distribution}.pdf`
  all exist and are non-empty.
- `results_macros.tex` has no leftover `[TBD]` placeholders, i.e. the paper's numbers are
  real, not defaults.

### `test_trends.py` detail — Ecosystem Trend Watch (offline, mocked GitHub API)

- `DOMAIN_TOPICS` covers every domain in `umb.domains.DOMAINS` plus the `other` fallback,
  and every query string is non-empty (otherwise `recommend_trending_tool` would silently
  have nothing to suggest for a real conversation's domain).
- `build_snapshot()` calls the (monkeypatched) fetcher once per domain and assembles a
  JSON-serializable snapshot with a `generated_at` timestamp.
- `build_snapshot()` degrades gracefully on a simulated GitHub API error (`HTTPError`,
  e.g. rate limiting): the affected domain gets an empty list and a recorded error message,
  rather than the whole refresh crashing.
- `recommend_trending_tool()` picks the top-starred entry for a domain, falls back to the
  `other` bucket for an unmapped domain, and returns `None` when nothing is available.
- A snapshot round-trips byte-for-byte through `write_snapshot()`/`load_snapshot()`.
- **Regression test** `test_authorization_header_uses_actual_token`: catches a real bug
  found during development where the GitHub `Authorization` header was built from a
  placeholder string instead of the actual token, which would have silently broken every
  authenticated refresh (falling back to a much lower unauthenticated rate limit, or
  outright 401 errors). This test mocks `urllib.request.urlopen` and asserts the header
  sent is `Bearer <token>` with the real token value.
- One test (`test_real_snapshot_on_disk_has_every_domain_populated`) is skipped unless
  `data/trending_tools.json` already exists; when it does (as in this run), it asserts every
  domain in `DOMAIN_TOPICS` resolved to at least one real repository in the live snapshot.

## Reproducing this run

```bash
make sample   # data/wildchat_sample.jsonl  (real WildChat-1M, user-complete sample)
make analyze  # results/{conversations.csv,hits.csv,summary.json}
make report   # paper/generated/*.tex, paper/figures/*.pdf
$env:GH_TOKEN = (gh auth token); make trends  # data/trending_tools.json (live GitHub snapshot, optional)
python -m pytest -v tests
```

If `data/` or `results/` are missing (e.g. a fresh clone, or a CI runner without network
access to Hugging Face or GitHub), the 15 synthetic tests in
`test_patterns.py`/`test_pipeline.py` and the 9 offline `test_trends.py` tests still run
and pass; the 17 real-data tests in `test_real_data.py` and the one on-disk check in
`test_trends.py` are skipped with an explicit reason rather than failing.

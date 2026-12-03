# Use Me Better — Framework Proposal and Pilot Results

This is a standalone summary of the proposal in `paper/sections/04_framework.tex` and the
pilot in `paper/sections/06_results.tex`, with the actual numbers produced by this
repository's pipeline on a real, user-complete sample of WildChat-1M. See
`docs/test_report.md` for the tests that back these numbers.

## 1. Problem

AI assistants answer *what* a user asks, not *how* they ask it. Twelve recurring,
domain-agnostic usage patterns (re-pasting context, correction loops, vague first
requests, pasting everything, piecemeal building, repeating work across sessions, premium
model for a simple task, regenerating output in full, ignoring built-in features, facts
without sources, calculations in chat, unstructured learning — P1–P12, catalogued in
`paper/sections/03_patterns.tex`) degrade performance, reliability, and cost without the
assistant ever surfacing that to the user.

## 2. Proposed Framework

Five layers turn raw interaction logs into one recommendation per session (see
`Fig. 1 / fig:arch` in the paper, TikZ source in `paper/sections/04_framework.tex`):

1. **Data sources** — WildChat-1M, LMSYS-Chat-1M, DevGPT, live sessions.
2. **Ingestion and sessionization** — normalize turns, assign one of 8 task domains.
3. **Behavioral analytics** — turn-, session- and user-level features (token counts, error
   phrases, correction phrases, requirement additions, regeneration requests, repeated
   content, cross-session similarity).
4. **Pattern detection** — twelve transparent, rule-based detectors (P1–P12) plus the
   **Inefficiency Index**:

   I_s = min(1, (Σ_{h in H_s} w_h) / T_s)

   the share of a session's tokens attributable to detected, quantified waste.
5. **Adaptive optimization** — selects *one* highest-waste recommendation per session
   (never more, to avoid nagging), logs acceptance/outcome, and feeds that signal back to
   recalibrate thresholds and which patterns are surfaced to a given user.

Two algorithms formalize the proposal (full pseudocode in
`paper/sections/04_framework.tex`, Algorithms 1–2):

- **Algorithm 1 — Session-Level Pattern Detection and Index**: run detectors P1–P5,
  P7–P12 on one conversation, sum quantified waste, compute `I_s`.
- **Algorithm 2 — Cross-Session Repeats and Recommendation Selection**: TF-IDF cosine
  similarity between a user's opening requests within a time window (P6), then pick the
  single highest-waste hit as the session's recommendation.

Implementation: `src/umb/{data,domains,patterns,pipeline,report}.py`; rule-based (not
learned) so every recommendation is auditable and explainable in one sentence.

## 3. Pilot Results (real data, not synthetic)

Data: a **user-complete** sample of `allenai/WildChat-1M` (ODC-BY) — every conversation of
a pseudo-random bucket of users, so cross-session behavior (P6) stays observable. Streamed
with `make sample`, analyzed with `make analyze` (tokenizer: `tiktoken:cl100k_base`, not the
heuristic fallback). Source numbers: `results/summary.json`.

| Metric | Value |
|---|---|
| Conversations | 1,775 |
| Users | 496 |
| Total tokens | 3,320,350 |
| Conversations with ≥1 pattern | 45.2% |
| Token waste share (quantified patterns) | 54.9% |
| Mean Inefficiency Index | 0.278 (median 0.000) |
| Total cost at list prices | $35.60 |
| Total estimated waste | $27.32 |
| Most frequent recommendation | P6 (repeating work across sessions) |

### Pattern prevalence and estimated waste (`paper/generated/table_prevalence.tex`)

| ID | Pattern | Conversations | Waste (k tokens) |
|---|---|---|---|
| P1 | Re-pasting context | 2.9% | 114.1 |
| P2 | Correction loop | 0.3% | 7.6 |
| P3 | Vague first request | 0.3% | 5.4 |
| P4 | Pasting everything for a narrow question | 4.2% | 688.1 |
| P5 | Piecemeal building, no brief | 0.3% | 35.4 |
| P6 | Repeating work across sessions | 28.2% | 971.1 |
| P7 | Premium model for a simple task | 0.5% | 2.6 |
| P8 | Regenerating everything for a small edit | 0.0% | — |
| P9 | Ignoring built-in features | 33.2% | — (not token-quantified) |
| P10 | Facts without sources | 0.0% | — |
| P11 | Calculations in chat | 3.2% | — (not token-quantified) |
| P12 | Unstructured learning | 0.8% | — (not token-quantified) |

### By domain (`paper/generated/table_domains.tex`)

| Domain | Conv. | Mean Index | Waste share |
|---|---|---|---|
| Creative | 508 | 0.581 | 87.0% |
| Communication | 55 | 0.239 | 86.0% |
| Data analysis | 34 | 0.281 | 65.3% |
| Coding | 132 | 0.191 | 40.9% |
| Business | 47 | 0.180 | 40.6% |
| Writing/editing | 86 | 0.107 | 39.9% |
| Research/learning | 291 | 0.130 | 38.4% |
| Other | 611 | 0.153 | 36.1% |
| Translation | 11 | 0.070 | 24.8% |

### Reading the numbers

This is a **user-complete** sample, which over-represents users who return to the service
repeatedly — hence cross-session repetition (P6) and unused built-in features (P9)
dominate prevalence. Within-session patterns (P1–P5, P7, P8) are individually rarer but
carry most of the quantified token waste, led by P4 (pasting everything for a narrow
question) and P6 itself. Creative and communication conversations show the highest mean
Inefficiency Index, consistent with longer, iterative exchanges in those domains. The
median index is 0.000 — most conversations show no quantified waste, while a minority show
a great deal, which is why the mean (0.278) is well above the median.

These are **pilot, RQ1-only** numbers from unvalidated detection rules (prevalence/scale,
not final measurements). RQ2 (detector accuracy against human labels), RQ3 (replay
experiment), and RQ4 (controlled user study) are specified in
`paper/sections/05_method.tex` and still to be run — see `docs/preprint_checklist.md`.

## 4. Ecosystem Trend Watch: Recommending Tools, Not Just Patterns

P1–P12 detect *that* a session was inefficient; they do not say *which tool* would have
helped, because the best tool for a task domain changes far faster than the patterns
themselves (new coding assistants and agent frameworks routinely gain thousands of GitHub
stars in a 30-day window, and top-tool leaderboards reshuffle within days). Merging a
point-in-time "best tool" ranking into the P1–P12 catalog would make the catalog
non-reproducible, so this is implemented as a **separate, dated advisory layer**
(`src/umb/trends.py`, `scripts/04_refresh_trending_tools.py`), not a thirteenth pattern:

- A fixed mapping from each of the 8 task domains (plus "other") to a GitHub topic search
  query, e.g. `coding → topic:ai-coding-assistant`.
- `build_snapshot()` queries the GitHub Search API per domain for repositories with a
  minimum star count and a push date within a recency window (default 180 days), filtering
  out abandoned-but-historically-popular repos, and writes a timestamped JSON snapshot to
  `data/trending_tools.json` (git-ignored, regenerate any time).
- `recommend_trending_tool(domain, snapshot)` returns the single top-ranked repository for
  a domain, to be surfaced *alongside*, never instead of, the Inefficiency Index
  recommendation, always labeled with the snapshot's generation date.

Live validation (run 2026-12-03, `$env:GH_TOKEN = (gh auth token)` for the authenticated
rate limit): a refresh returned non-empty results for **all 9 domains** (41 repositories
total, e.g. 5 each for coding, research/learning, business, creative, translation, writing,
data analysis; 1 for the niche "communication/email-assistant" topic at a lower star
threshold). Because these rankings are intentionally live, no specific repository name or
star count is reported as a fixed result — only the design and that the live query path
works end-to-end. `tests/test_trends.py` (10 tests, all offline/mocked, no live network
calls so `make test` stays fast) covers domain-query completeness, snapshot building,
error handling on API failures, recommendation selection, snapshot round-tripping to disk,
and a regression test for a real bug caught during development — the GitHub API
`Authorization` header was being sent as a literal placeholder string instead of the real
token, which would have silently broken every authenticated refresh.

## 5. Validation

All of the above is exercised by automated tests, not just inspected by hand:
`python -m pytest -v tests` → **42/42 passed** (15 synthetic unit tests for the detectors,
pipeline and sampler; 17 tests against this real sample and its pipeline outputs; 10 offline
tests for the Ecosystem Trend Watch module). Details and full test list:
`docs/test_report.md`.

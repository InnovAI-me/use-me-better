"""Tests against the real, downloaded WildChat-1M sample and the pipeline
outputs derived from it (``data/wildchat_sample.jsonl``, ``results/*``,
``paper/generated/*.tex``, ``paper/figures/*``).

These are *data-quality and regression* tests, distinct from the synthetic
unit tests in ``test_patterns.py`` / ``test_pipeline.py``: they check that the
actual sampled corpus is well-formed and that running the full pipeline on it
produces internally consistent, in-bounds statistics. They skip (not fail)
when the real data/results have not been pulled yet, e.g. in a fresh clone or
a CI runner without network access to Hugging Face -- run ``make sample
analyze report`` first to exercise them.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ROOT

from umb.data import read_jsonl
from umb.domains import DOMAINS, classify
from umb.patterns import PATTERNS
from umb.pipeline import analyze, summarize
from umb.text import TOKENIZER, count_tokens

DATA_PATH = ROOT / "data" / "wildchat_sample.jsonl"
RESULTS_DIR = ROOT / "results"
GENERATED_DIR = ROOT / "paper" / "generated"
FIGURES_DIR = ROOT / "paper" / "figures"

requires_real_data = pytest.mark.skipif(
    not DATA_PATH.exists(), reason="data/wildchat_sample.jsonl not present; run `make sample` first"
)
requires_results = pytest.mark.skipif(
    not (RESULTS_DIR / "summary.json").exists(), reason="results/summary.json not present; run `make analyze` first"
)


@pytest.fixture(scope="module")
def real_convs():
    return read_jsonl(DATA_PATH)


@pytest.fixture(scope="module")
def real_config():
    return json.loads((ROOT / "configs" / "config.json").read_text())


# ---------------------------------------------------------------- raw data quality
@requires_real_data
def test_sample_file_nonempty(real_convs):
    assert len(real_convs) > 0


@requires_real_data
def test_sample_respects_configured_cap(real_convs, real_config):
    cap = real_config["sampling"]["max_conversations"]
    assert len(real_convs) <= cap


@requires_real_data
def test_every_conversation_has_required_fields(real_convs):
    required = {"id", "user", "model", "timestamp", "language", "turns"}
    for c in real_convs:
        assert required.issubset(c.keys()), f"conversation {c.get('id')} missing fields"
        assert isinstance(c["turns"], list) and len(c["turns"]) > 0


@requires_real_data
def test_every_conversation_has_a_user_turn(real_convs):
    for c in real_convs:
        roles = {t["role"] for t in c["turns"]}
        assert "user" in roles, f"conversation {c['id']} has no user turn"
        assert roles <= {"user", "assistant"}


@requires_real_data
def test_turn_content_is_text(real_convs):
    for c in real_convs[:500]:  # bound cost on very large samples
        for t in c["turns"]:
            assert isinstance(t["content"], str)


@requires_real_data
def test_conversation_ids_unique(real_convs):
    ids = [c["id"] for c in real_convs]
    assert len(ids) == len(set(ids)), "duplicate conversation ids in the sample"


@requires_real_data
def test_user_complete_sampling_holds(real_convs, real_config):
    """Every kept user's conversations should all share the same hash bucket,
    i.e. no user appears partially sampled (the point of user-complete sampling,
    see Section 5.1 and umb.data.sample_wildchat)."""
    from umb.data import _user_bucket

    modulus = real_config["sampling"]["user_hash_modulus"]
    buckets = {_user_bucket(c["user"], modulus) for c in real_convs if c.get("user")}
    assert buckets == {0}, f"sample mixes hash buckets: {buckets}"


@requires_real_data
def test_real_tokenizer_is_exact_not_heuristic():
    """The pilot must use tiktoken, not the char/4 heuristic fallback
    (docs/preprint_checklist.md requires this before reporting numbers)."""
    assert TOKENIZER == "tiktoken:cl100k_base"
    assert count_tokens("hello world") > 0


@requires_real_data
def test_domain_classifier_covers_every_conversation(real_convs):
    labels = {classify(c) for c in real_convs}
    assert labels <= set(DOMAINS) | {"other"}
    assert len(labels) > 1, "classifier should not collapse a real sample to one domain"


# ---------------------------------------------------------------- full pipeline on real data
@pytest.fixture(scope="module")
def real_pipeline(real_convs, real_config):
    """Run the pipeline once per test module and reuse it; P6's cross-session
    TF-IDF pass is the expensive step and need not be repeated per assertion."""
    conv_df, hit_df = analyze(real_convs, real_config)
    summary = summarize(conv_df, hit_df)
    return conv_df, hit_df, summary


@requires_real_data
def test_pipeline_runs_on_real_data_without_error(real_convs, real_pipeline):
    conv_df, hit_df, summary = real_pipeline
    assert len(conv_df) == len(real_convs)
    assert summary["conversations"] == len(real_convs)


@requires_real_data
def test_pipeline_outputs_are_in_bounds(real_pipeline):
    conv_df, hit_df, summary = real_pipeline
    assert (conv_df["inefficiency_index"] >= 0).all()
    assert (conv_df["inefficiency_index"] <= 1).all()
    assert (conv_df["total_tokens"] >= 0).all()
    assert (conv_df["waste_tokens"] >= 0).all()
    assert (conv_df["cost_usd"] >= 0).all()
    assert (conv_df["waste_usd"] >= 0).all()
    # waste can exceed a single conversation's own tokens only for P7's
    # cost-equivalent-token estimate; the Inefficiency Index itself must not.
    assert 0 <= summary["token_waste_share"] <= 1
    assert 0 <= summary["share_with_any_pattern"] <= 1
    assert 0 <= summary["mean_inefficiency_index"] <= 1


@requires_real_data
def test_pipeline_prevalence_has_all_twelve_patterns(real_pipeline):
    _, _, summary = real_pipeline
    assert set(summary["prevalence"].keys()) == set(PATTERNS.keys())
    for p, share in summary["prevalence"].items():
        assert 0 <= share <= 1, f"{p} prevalence out of bounds: {share}"


@requires_real_data
def test_recommendation_is_always_a_known_pattern_or_none(real_pipeline):
    conv_df, _, _ = real_pipeline
    recs = set(conv_df["recommendation"].dropna())
    assert recs <= set(PATTERNS.keys())


# ---------------------------------------------------------------- persisted results / report artifacts
@requires_results
def test_summary_json_matches_sample_size():
    summary = json.loads((RESULTS_DIR / "summary.json").read_text())
    if DATA_PATH.exists():
        n_lines = sum(1 for _ in DATA_PATH.open(encoding="utf-8") if _.strip())
        assert summary["conversations"] == n_lines
    assert summary["tokenizer"] == "tiktoken:cl100k_base"
    assert 0 <= summary["token_waste_share"] <= 1
    assert 0 <= summary["mean_inefficiency_index"] <= 1
    assert summary["total_tokens"] > 0


@requires_results
def test_results_csvs_well_formed():
    import pandas as pd

    conv_df = pd.read_csv(RESULTS_DIR / "conversations.csv")
    hit_df = pd.read_csv(RESULTS_DIR / "hits.csv")
    assert len(conv_df) > 0
    assert set(conv_df["id"]) >= set(hit_df["id"])  # every hit belongs to a known conversation
    assert conv_df["inefficiency_index"].between(0, 1).all()


@requires_results
def test_report_generated_tex_and_figures_exist():
    for name in ("results_macros.tex", "table_prevalence.tex", "table_domains.tex"):
        path = GENERATED_DIR / name
        assert path.exists() and path.stat().st_size > 0, f"missing or empty {path}"
    for name in ("fig_prevalence_heatmap.pdf", "fig_waste_by_pattern.pdf", "fig_index_distribution.pdf"):
        path = FIGURES_DIR / name
        assert path.exists() and path.stat().st_size > 0, f"missing or empty {path}"


@requires_results
def test_results_macros_have_no_placeholder_values():
    text = (GENERATED_DIR / "results_macros.tex").read_text()
    assert "[TBD]" not in text, "results_macros.tex still has placeholder values"

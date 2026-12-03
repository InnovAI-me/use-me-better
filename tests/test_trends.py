"""Offline unit tests for the Ecosystem Trend Watch module (src/umb/trends.py).

No live network calls here (keeps `make test` fast and runnable without GitHub
access) -- fetch_trending_repos is monkeypatched to return fixed fixtures.
Live verification of the real GitHub API integration is done manually via
`python scripts/04_refresh_trending_tools.py` (see docs/test_report.md).
"""

import json

import pytest

from umb import trends
from umb.domains import DOMAINS
from umb.trends import (
    DOMAIN_TOPICS,
    PROCESS_CATALOG,
    ProcessRecommendation,
    TrendingRepo,
    build_snapshot,
    load_snapshot,
    recommend_process,
    recommend_trending_tool,
    write_snapshot,
)


def test_domain_topics_covers_every_classifier_domain_plus_other():
    """Every domain the classifier can emit (umb.domains.DOMAINS, plus the
    fallback "other") must have a trend-watch query, or recommend_trending_tool
    would silently have nothing to recommend for a real conversation domain."""
    assert set(DOMAIN_TOPICS) == set(DOMAINS) | {"other"}


def test_domain_topics_queries_are_non_empty_strings():
    for domain, query in DOMAIN_TOPICS.items():
        assert isinstance(query, str) and query.strip(), f"{domain} has an empty query"


def _fake_repo(name: str, stars: int, pushed_at: str = "2026-12-01T00:00:00Z") -> TrendingRepo:
    return TrendingRepo(
        full_name=name,
        html_url=f"https://github.com/{name}",
        description=f"fixture repo {name}",
        stars=stars,
        pushed_at=pushed_at,
    )


def test_build_snapshot_uses_fetch_trending_repos_per_domain(monkeypatch):
    calls = []

    def fake_fetch(topic_query, *, min_stars, active_within_days, per_page, token):
        calls.append(topic_query)
        return [_fake_repo(f"org/{topic_query.split(':')[-1]}-tool", 1000)]

    monkeypatch.setattr(trends, "fetch_trending_repos", fake_fetch)
    snapshot = build_snapshot({"coding": "topic:ai-coding-assistant", "other": "topic:llm-agent"})

    assert sorted(calls) == ["topic:ai-coding-assistant", "topic:llm-agent"]
    assert set(snapshot["by_domain"]) == {"coding", "other"}
    assert snapshot["by_domain"]["coding"][0]["full_name"] == "org/ai-coding-assistant-tool"
    assert "generated_at" in snapshot and isinstance(snapshot["generated_at"], str)


def test_build_snapshot_records_errors_without_crashing(monkeypatch):
    import urllib.error

    def failing_fetch(topic_query, *, min_stars, active_within_days, per_page, token):
        raise urllib.error.HTTPError(trends.API_URL, 403, "rate limited", {}, None)

    monkeypatch.setattr(trends, "fetch_trending_repos", failing_fetch)
    snapshot = build_snapshot({"coding": "topic:ai-coding-assistant"})

    assert snapshot["by_domain"]["coding"] == []
    assert any("coding" in msg for msg in snapshot["by_domain"]["_errors"])


def test_recommend_trending_tool_picks_top_starred_entry():
    snapshot = {
        "by_domain": {
            "coding": [
                _fake_repo("org/top", 5000).to_dict(),
                _fake_repo("org/second", 1000).to_dict(),
            ]
        }
    }
    rec = recommend_trending_tool("coding", snapshot)
    assert isinstance(rec, TrendingRepo)
    assert rec.full_name == "org/top"


def test_recommend_trending_tool_falls_back_to_other():
    snapshot = {"by_domain": {"other": [_fake_repo("org/generic-agent", 2000).to_dict()]}}
    rec = recommend_trending_tool("unmapped_domain", snapshot)
    assert rec is not None
    assert rec.full_name == "org/generic-agent"


def test_recommend_trending_tool_returns_none_when_nothing_available():
    assert recommend_trending_tool("coding", {"by_domain": {}}) is None


def test_snapshot_round_trips_through_disk(tmp_path):
    snapshot = {
        "generated_at": "2026-12-03T00:00:00+00:00",
        "min_stars": 100,
        "active_within_days": 180,
        "by_domain": {"coding": [_fake_repo("org/x", 42).to_dict()]},
    }
    path = tmp_path / "trending_tools.json"
    write_snapshot(snapshot, path)

    assert path.exists()
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    assert on_disk == snapshot

    loaded = load_snapshot(path)
    assert loaded == snapshot


def test_authorization_header_uses_actual_token(monkeypatch):
    """Regression test: _github_request must send the real bearer token, not a
    placeholder string, or authenticated requests would silently fail/rate-limit."""
    captured = {}

    class _FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"items": []}'

    def fake_urlopen(req, timeout=20):
        captured["authorization"] = req.headers.get("Authorization")
        return _FakeResponse()

    monkeypatch.setattr(trends.urllib.request, "urlopen", fake_urlopen)
    trends._github_request("https://api.github.com/search/repositories?q=x", token="my-secret-token")

    assert captured["authorization"] == "Bearer my-secret-token"


@pytest.mark.skipif(
    not __import__("pathlib").Path("data/trending_tools.json").exists(),
    reason="data/trending_tools.json not generated yet; run scripts/04_refresh_trending_tools.py",
)
def test_real_snapshot_on_disk_has_every_domain_populated():
    """If a real snapshot has been fetched, every domain should resolve to at
    least one repository -- an empty domain means its DOMAIN_TOPICS query is
    too narrow and should be broadened (see trends.py DOMAIN_TOPICS comment)."""
    snapshot = load_snapshot("data/trending_tools.json")
    for domain in DOMAIN_TOPICS:
        assert snapshot["by_domain"].get(domain), f"domain '{domain}' returned no trending repos"


def test_process_catalog_entries_have_at_least_one_implementation():
    for pattern, proc in PROCESS_CATALOG.items():
        assert isinstance(proc, ProcessRecommendation)
        assert proc.pattern == pattern
        assert proc.name and proc.description
        assert proc.implementations, f"{pattern} has no implementations"
        for impl in proc.implementations:
            assert impl["full_name"] and impl["html_url"] and impl["stars"] > 0


def test_recommend_process_returns_curated_entry_for_known_pattern():
    proc = recommend_process("P3")
    assert proc is not None
    assert proc.name == "Spec-driven development"
    assert any(i["full_name"] == "github/spec-kit" for i in proc.implementations)


def test_recommend_process_returns_none_for_uncurated_pattern():
    # P2 (correction loop) has no curated named-process recommendation (yet).
    assert recommend_process("P2") is None


def test_pipeline_attaches_process_recommendation_when_curated(config):
    """End-to-end: a conversation whose top recommendation is P3/P5/P1/P6 gets
    a named process recommendation attached; conversations with no quantified
    hits do not."""
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "src"))
    from umb.pipeline import analyze

    long_paste = " ".join(f"line{i} some filler content here" for i in range(400))
    convs = [
        {
            "id": "vague1", "user": "u1", "model": "gpt-4", "timestamp": "2024-01-01T10:00:00",
            "language": "English",
            "turns": [
                {"role": "user", "content": "help me build something"},
                {"role": "assistant", "content": "Sure, can you clarify the goal?"},
                {"role": "user", "content": "no, I meant a web scraper, not what I asked for"},
                {"role": "assistant", "content": "Got it, here is a web scraper."},
            ],
        },
    ]
    conv_df, _ = analyze(convs, config)
    row = conv_df.iloc[0]
    if row["recommendation"] in PROCESS_CATALOG:
        assert row["recommendation_process"] == PROCESS_CATALOG[row["recommendation"]].name
        assert row["recommendation_process_repo"] is not None
    else:
        assert row["recommendation_process"] is None

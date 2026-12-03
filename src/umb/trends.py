"""Ecosystem Trend Watch: a live GitHub signal for *which tool or process* to
recommend for a task domain, separate from the twelve usage-inefficiency
patterns (P1-P12).

Why this is a separate module, not a thirteenth pattern:
  - P1-P12 are reproducible, rule-based detectors over a fixed conversation;
    re-running the pipeline on the same data always gives the same hits, which
    is what makes the Inefficiency Index auditable (Section 3 of the paper).
  - "Which tool is best right now" changes weekly -- new agent frameworks and
    coding assistants launch constantly and reshuffle star/growth leaderboards
    (e.g. community trackers such as the "AI Agent Framework Leaderboard" and
    "awesome-ai-agents" lists reported the top open-source agent frameworks
    gaining 500-3,500 GitHub stars in a single 30-day window as of early
    December 2026). Baking a point-in-time snapshot into the detectors would
    make P1-P12 non-reproducible and would go stale the moment it ships.

Instead, this module fetches a dated snapshot on demand (``scripts/04_refresh_trending_tools.py``)
and exposes it as a separate, explicitly time-stamped advisory layer that a
deployment can combine with the Inefficiency Index recommendation (see
"Ecosystem Trend Watch" in paper/sections/04_framework.tex).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

API_URL = "https://api.github.com/search/repositories"

# Starting heuristics mapping each of umb.domains.DOMAINS to a GitHub topic
# search query for "a tool or process that helps this kind of task". Tune
# these the same way pattern thresholds are tuned (configs/config.json):
# they are a starting point, not a validated taxonomy.
DOMAIN_TOPICS: dict[str, str] = {
    "coding": "topic:ai-coding-assistant",
    "data_analysis": "topic:data-analysis",
    "writing_editing": "topic:writing-assistant",
    "communication": "topic:email-assistant",
    "research_learning": "topic:rag",
    "business": "topic:business-intelligence",
    "creative": "topic:generative-ai",
    "translation": "topic:machine-translation",
    "other": "topic:llm-agent",
}


@dataclass
class ProcessRecommendation:
    """A named *methodology*, as distinct from a single tool: e.g. "adopt
    spec-driven development" rather than "use repository X". Several named
    tools may implement the same methodology; ``implementations`` lists the
    ones verified to exist and be actively maintained as of ``verified_at``."""
    pattern: str
    name: str
    description: str
    implementations: list[dict]  # [{"full_name", "html_url", "stars"}]
    verified_at: str

    def to_dict(self) -> dict:
        return asdict(self)


# Named process/methodology recommendations, keyed by the P1-P12 pattern they
# address. Unlike DOMAIN_TOPICS (a query template re-run live), this is a
# small, hand-curated, dated catalog: "spec-driven development" or "persistent
# context" are not single repositories but *practices* with several competing
# implementations. Star counts and repository existence were verified live via
# the GitHub API on the date in ``verified_at``; re-verify before citing them
# again, since both the practice's popularity and which tool leads it can
# change. This is intentionally small and manually curated rather than
# queried per pattern, because "is P3/P5 best addressed by spec-driven
# development" is an editorial judgment, not something a topic search can
# decide on its own.
_VERIFIED_AT = "2026-12-03"
PROCESS_CATALOG: dict[str, ProcessRecommendation] = {
    "P3": ProcessRecommendation(
        pattern="P3",
        name="Spec-driven development",
        description=(
            "Before asking the assistant to build anything, write a short spec "
            "(goal, constraints, acceptance criteria) and have the assistant turn "
            "it into a plan and task list before writing code. This directly "
            "targets a vague first request: the spec step forces the missing "
            "detail out before the assistant guesses at it."
        ),
        implementations=[
            {"full_name": "github/spec-kit", "html_url": "https://github.com/github/spec-kit",
             "stars": 153657},
            {"full_name": "Fission-AI/OpenSpec", "html_url": "https://github.com/Fission-AI/OpenSpec",
             "stars": 76353},
            {"full_name": "bmad-code-org/BMAD-METHOD",
             "html_url": "https://github.com/bmad-code-org/BMAD-METHOD", "stars": 56125},
        ],
        verified_at=_VERIFIED_AT,
    ),
    "P5": ProcessRecommendation(
        pattern="P5",
        name="Spec-driven development",
        description=(
            "Piecemeal requirement-adding (\"also add X\", \"now make it Y\") is "
            "the symptom spec-driven development is built to prevent: capture every "
            "requirement in one spec/plan pass, then implement once, instead of "
            "patching the brief turn by turn."
        ),
        implementations=[
            {"full_name": "github/spec-kit", "html_url": "https://github.com/github/spec-kit",
             "stars": 153657},
            {"full_name": "Fission-AI/OpenSpec", "html_url": "https://github.com/Fission-AI/OpenSpec",
             "stars": 76353},
            {"full_name": "bmad-code-org/BMAD-METHOD",
             "html_url": "https://github.com/bmad-code-org/BMAD-METHOD", "stars": 56125},
        ],
        verified_at=_VERIFIED_AT,
    ),
    "P1": ProcessRecommendation(
        pattern="P1",
        name="Persistent context / session memory",
        description=(
            "Instead of re-pasting the same material into a new chat, use a tool "
            "that persists project context across sessions so the assistant "
            "already has it."
        ),
        implementations=[
            {"full_name": "thedotmack/claude-mem", "html_url": "https://github.com/thedotmack/claude-mem",
             "stars": 121529},
        ],
        verified_at=_VERIFIED_AT,
    ),
    "P6": ProcessRecommendation(
        pattern="P6",
        name="Persistent context / session memory",
        description=(
            "Cross-session repeat work is the same root cause as P1 at a longer "
            "time horizon: persist project context/memory once instead of "
            "reconstructing it in each new session."
        ),
        implementations=[
            {"full_name": "thedotmack/claude-mem", "html_url": "https://github.com/thedotmack/claude-mem",
             "stars": 121529},
        ],
        verified_at=_VERIFIED_AT,
    ),
}


def recommend_process(pattern: str) -> ProcessRecommendation | None:
    """Named methodology recommendation for a pattern, if one is curated
    (currently P1, P3, P5, P6 -- see PROCESS_CATALOG). Returns None otherwise,
    distinguishing "no process recommendation exists" from an empty list."""
    return PROCESS_CATALOG.get(pattern)



@dataclass
class TrendingRepo:
    full_name: str
    html_url: str
    description: str
    stars: int
    pushed_at: str

    def to_dict(self) -> dict:
        return asdict(self)


def _github_request(url: str, token: str | None) -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "use-me-better-trend-watch"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_trending_repos(
    topic_query: str,
    *,
    min_stars: int = 100,
    active_within_days: int = 180,
    per_page: int = 5,
    token: str | None = None,
) -> list[TrendingRepo]:
    """Top starred, recently active repositories matching ``topic_query``.

    ``active_within_days`` filters out high-star but abandoned repositories so
    the result reflects tools still being maintained, a closer proxy for
    "trending" than raw star count alone.
    """
    since = (datetime.now(timezone.utc) - timedelta(days=active_within_days)).strftime("%Y-%m-%d")
    q = f"{topic_query} stars:>={min_stars} pushed:>={since}"
    url = f"{API_URL}?q={urllib.parse.quote(q)}&sort=stars&order=desc&per_page={per_page}"
    data = _github_request(url, token)
    return [
        TrendingRepo(
            full_name=item["full_name"],
            html_url=item["html_url"],
            description=(item.get("description") or "").strip(),
            stars=item["stargazers_count"],
            pushed_at=item["pushed_at"],
        )
        for item in data.get("items", [])
    ]


def build_snapshot(
    domain_topics: dict[str, str] | None = None,
    *,
    min_stars: int = 100,
    active_within_days: int = 180,
    per_page: int = 5,
    token: str | None = None,
) -> dict:
    """Fetch one snapshot across every domain. Returns a JSON-serializable dict
    with a generation timestamp, so every recommendation can be labeled with
    the date the signal was current (never silently stale)."""
    domain_topics = domain_topics or DOMAIN_TOPICS
    by_domain: dict[str, list[dict]] = {}
    for domain, query in domain_topics.items():
        try:
            repos = fetch_trending_repos(
                query, min_stars=min_stars, active_within_days=active_within_days,
                per_page=per_page, token=token,
            )
        except urllib.error.HTTPError as e:  # rate limit or transient error
            repos = []
            by_domain.setdefault("_errors", []).append(f"{domain}: {e}")
        by_domain[domain] = [r.to_dict() for r in repos]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "min_stars": min_stars,
        "active_within_days": active_within_days,
        "by_domain": by_domain,
    }


def recommend_trending_tool(domain: str, snapshot: dict) -> TrendingRepo | None:
    """Pick the single top-starred repo for ``domain`` from a snapshot built
    by ``build_snapshot`` (or loaded from ``data/trending_tools.json``)."""
    repos = snapshot.get("by_domain", {}).get(domain) or snapshot.get("by_domain", {}).get("other", [])
    if not repos:
        return None
    top = repos[0]
    return TrendingRepo(**{k: top[k] for k in ("full_name", "html_url", "description", "stars", "pushed_at")})


def load_snapshot(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_snapshot(snapshot: dict, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

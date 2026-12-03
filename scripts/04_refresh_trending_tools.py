"""Refresh the Ecosystem Trend Watch snapshot: for each task domain, fetch the
top starred, recently active GitHub repositories matching a topic query, and
write a dated snapshot to data/trending_tools.json.

This is explicitly separate from sampling/analyzing conversations (steps 01-03):
it queries GitHub's API, not WildChat, and its output changes every time you
run it (that is the point -- see src/umb/trends.py for why this is kept out
of the reproducible P1-P12 detectors).

Usage:
    python scripts/04_refresh_trending_tools.py --out data/trending_tools.json
Uses GITHUB_TOKEN / GH_TOKEN from the environment if set, for the higher
authenticated GitHub API rate limit (30 search requests/min vs. 10 unauthenticated).
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.trends import DOMAIN_TOPICS, build_snapshot, write_snapshot  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/trending_tools.json")
    ap.add_argument("--min-stars", type=int, default=100)
    ap.add_argument("--active-within-days", type=int, default=180)
    ap.add_argument("--per-domain", type=int, default=5)
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    snapshot = build_snapshot(
        DOMAIN_TOPICS,
        min_stars=args.min_stars,
        active_within_days=args.active_within_days,
        per_page=args.per_domain,
        token=token,
    )
    write_snapshot(snapshot, args.out)
    n = sum(len(v) for k, v in snapshot["by_domain"].items() if k != "_errors")
    print(f"wrote {n} trending-tool entries across {len(DOMAIN_TOPICS)} domains to {args.out} "
          f"(generated_at={snapshot['generated_at']})")
    if snapshot["by_domain"].get("_errors"):
        print("warnings:", snapshot["by_domain"]["_errors"], file=sys.stderr)


if __name__ == "__main__":
    main()

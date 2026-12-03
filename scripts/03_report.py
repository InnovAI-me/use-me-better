"""Build figures, LaTeX tables and result macros for the paper.

Usage:
    python scripts/03_report.py --results results/ --paper paper/
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.report import build_all  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--paper", default="paper")
    args = ap.parse_args()
    build_all(args.results, args.paper)
    print(f"figures -> {args.paper}/figures, tables and macros -> {args.paper}/generated")


if __name__ == "__main__":
    main()

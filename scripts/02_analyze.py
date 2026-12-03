"""Run domain tagging, pattern detection and the Inefficiency Index.

Usage:
    python scripts/02_analyze.py --input data/wildchat_sample.jsonl --out results/
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.data import read_jsonl  # noqa: E402
from umb.pipeline import analyze, summarize, write_outputs  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/wildchat_sample.jsonl")
    ap.add_argument("--out", default="results")
    ap.add_argument("--config", default="configs/config.json")
    args = ap.parse_args()

    config = json.loads(Path(args.config).read_text())
    convs = read_jsonl(args.input)
    conv_df, hit_df = analyze(convs, config)
    summary = summarize(conv_df, hit_df)
    write_outputs(conv_df, hit_df, summary, args.out)
    print(json.dumps({k: v for k, v in summary.items() if k != "by_domain"}, indent=2))


if __name__ == "__main__":
    main()

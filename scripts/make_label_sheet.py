"""Create a blank labeling sheet for two annotators (see docs/labeling_guide.md).

Usage:
    python scripts/make_label_sheet.py --input data/wildchat_sample.jsonl --n 300 --out labels/sheet.csv
Each annotator fills a copy of the sheet independently (1 = pattern present, 0 = absent).
"""

import argparse
import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.data import read_jsonl  # noqa: E402
from umb.patterns import PATTERNS  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/wildchat_sample.jsonl")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="labels/sheet.csv")
    args = ap.parse_args()

    convs = read_jsonl(args.input)
    random.Random(args.seed).shuffle(convs)
    rows = []
    for c in convs[: args.n]:
        text = "\n\n".join(f"[{i}] {t['role'].upper()}: {t['content'][:1500]}" for i, t in enumerate(c["turns"]))
        rows.append({"id": c["id"], "transcript": text, "domain": "",
                     **{p: "" for p in PATTERNS}, "notes": ""})
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.out, index=False)
    print(f"wrote {len(rows)} rows to {args.out}")


if __name__ == "__main__":
    main()

"""Inter-rater agreement (Cohen's kappa) and detector precision/recall/F1.

Usage:
    python scripts/evaluate_labels.py --a labels/annotator_a.csv --b labels/annotator_b.csv \
        --hits results/hits.csv --out results/label_eval.csv
Ground truth = items where both annotators agree; disagreements are reported, then
resolved by discussion before the final evaluation.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score, precision_recall_fscore_support

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.patterns import PATTERNS  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--hits", default="results/hits.csv")
    ap.add_argument("--out", default="results/label_eval.csv")
    args = ap.parse_args()

    a = pd.read_csv(args.a).set_index("id")
    b = pd.read_csv(args.b).set_index("id").loc[a.index]
    hits = pd.read_csv(args.hits)
    rows = []
    for p in PATTERNS:
        ya, yb = a[p].fillna(0).astype(int), b[p].fillna(0).astype(int)
        kappa = cohen_kappa_score(ya, yb) if ya.nunique() + yb.nunique() > 2 else float("nan")
        agree = ya == yb
        truth = ya[agree]
        pred = truth.index.isin(set(hits.loc[hits["pattern"] == p, "id"])).astype(int)
        pr, rc, f1, _ = precision_recall_fscore_support(truth, pred, average="binary", zero_division=0)
        rows.append({"pattern": p, "name": PATTERNS[p], "kappa": kappa, "positives": int(truth.sum()),
                     "precision": pr, "recall": rc, "f1": f1, "disagreements": int((~agree).sum())})
    df = pd.DataFrame(rows)
    df.to_csv(args.out, index=False)
    print(df.to_string(index=False, float_format=lambda x: f"{x:.2f}"))


if __name__ == "__main__":
    main()

"""Stream WildChat-1M from Hugging Face and write a user-complete sample.

Usage:
    python scripts/01_sample_wildchat.py --out data/wildchat_sample.jsonl
Requires: pip install datasets  (and `huggingface-cli login` if the dataset asks you to accept terms)
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.data import sample_wildchat, write_jsonl  # noqa: E402


def main() -> None:
    cfg = json.loads(Path("configs/config.json").read_text())["sampling"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/wildchat_sample.jsonl")
    ap.add_argument("--max", type=int, default=cfg["max_conversations"])
    ap.add_argument("--modulus", type=int, default=cfg["user_hash_modulus"])
    args = ap.parse_args()

    from datasets import load_dataset

    rows = load_dataset(cfg["dataset"], split="train", streaming=True)
    n = write_jsonl(sample_wildchat(rows, args.modulus, args.max, cfg["drop_toxic"], cfg["languages"]),
                    args.out)
    print(f"wrote {n} conversations to {args.out}")


if __name__ == "__main__":
    main()

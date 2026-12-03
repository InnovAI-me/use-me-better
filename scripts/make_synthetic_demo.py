"""Generate a small SYNTHETIC conversation set to smoke-test the pipeline.

These conversations are invented. Never report results computed on them.

Usage:
    python scripts/make_synthetic_demo.py --out data/synthetic_demo.jsonl
"""

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from umb.data import write_jsonl  # noqa: E402

TEMPLATES = [
    [("user", "translate 'see you tomorrow' to German"), ("assistant", "Bis morgen")],
    [("user", "write email"), ("assistant", "Dear team, " * 40),
     ("user", "no, I meant an email to my landlord about the heater"), ("assistant", "Dear landlord, ...")],
    [("user", "write a python script to parse logs"), ("assistant", "```python\nprint(1)\n```"),
     ("user", "Traceback: ValueError"), ("assistant", "try this"),
     ("user", "still not working"), ("assistant", "try that"),
     ("user", "same error"), ("assistant", "final fix")],
    [("user", "explain photosynthesis"), ("assistant", "..."), ("user", "what is chlorophyll"), ("assistant", "..."),
     ("user", "how does the Calvin cycle work"), ("assistant", "..."), ("user", "explain ATP"), ("assistant", "...")],
    [("user", "Write a 120-word LinkedIn post announcing our meetup on AI careers, upbeat tone"),
     ("assistant", "Excited to announce...")],
    [("user", "calculate the average of 12, 18, 25, 31, 40 and 52"), ("assistant", "The average is 29.67")],
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/synthetic_demo.jsonl")
    ap.add_argument("--n", type=int, default=300)
    args = ap.parse_args()
    rng = random.Random(1)
    convs = []
    for i in range(args.n):
        t = rng.choice(TEMPLATES)
        convs.append({"id": f"syn{i}", "user": f"synuser{i % 40}",
                      "model": rng.choice(["gpt-3.5-turbo", "gpt-4-0314"]),
                      "timestamp": f"2024-01-{1 + i % 28:02d}T10:00:00", "language": "English",
                      "turns": [{"role": r, "content": c} for r, c in t]})
    print(f"wrote {write_jsonl(convs, args.out)} SYNTHETIC conversations to {args.out}")


if __name__ == "__main__":
    main()

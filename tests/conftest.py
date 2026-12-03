import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(scope="session")
def config():
    return json.loads((ROOT / "configs" / "config.json").read_text())


def conv(*turns, model="gpt-3.5-turbo", cid="c1", user="u1", ts="2024-01-01T10:00:00"):
    """Build a synthetic conversation from alternating ("user"|"assistant", text) pairs."""
    return {"id": cid, "user": user, "model": model, "timestamp": ts, "language": "English",
            "turns": [{"role": r, "content": c} for r, c in turns]}


def long_text(n_words: int, seed: str = "alpha") -> str:
    return " ".join(f"{seed}{i % 97} word{i}" for i in range(n_words))

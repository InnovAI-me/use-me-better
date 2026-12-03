"""Loading, sampling and normalizing conversations.

Every conversation is normalized to a plain dict:

    {
      "id": str, "user": str | None, "model": str, "timestamp": str | None,
      "language": str | None,
      "turns": [{"role": "user" | "assistant", "content": str}, ...]
    }
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable, Iterator


def normalize_wildchat(row: dict) -> dict:
    turns = [
        {"role": t.get("role"), "content": t.get("content") or ""}
        for t in row.get("conversation", [])
        if t.get("role") in ("user", "assistant")
    ]
    ts = row.get("timestamp")
    return {
        "id": row.get("conversation_hash") or row.get("id"),
        "user": row.get("hashed_ip"),
        "model": row.get("model") or "",
        "timestamp": ts.isoformat() if hasattr(ts, "isoformat") else ts,
        "language": row.get("language"),
        "turns": turns,
    }


def _user_bucket(user: str | None, modulus: int) -> int:
    if not user:
        return -1
    return int(hashlib.md5(user.encode()).hexdigest(), 16) % modulus


def sample_wildchat(
    rows: Iterable[dict],
    user_hash_modulus: int = 200,
    max_conversations: int = 5000,
    drop_toxic: bool = True,
    languages: list[str] | None = None,
) -> Iterator[dict]:
    """User-complete sampling: keep every conversation of a fixed pseudo-random
    subset of users (bucket 0 of md5(hashed_ip) mod N). This keeps cross-session
    behavior (pattern P6) observable, unlike sampling conversations at random."""
    kept = 0
    for row in rows:
        if drop_toxic and row.get("toxic"):
            continue
        if languages and row.get("language") not in languages:
            continue
        if _user_bucket(row.get("hashed_ip"), user_hash_modulus) != 0:
            continue
        conv = normalize_wildchat(row)
        if not any(t["role"] == "user" for t in conv["turns"]):
            continue
        yield conv
        kept += 1
        if kept >= max_conversations:
            return


def read_jsonl(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(items: Iterable[dict], path: str | Path) -> int:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False, default=str) + "\n")
            n += 1
    return n

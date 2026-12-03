"""Text utilities: token counting, shingling and overlap measures."""

from __future__ import annotations

import re

_WORD = re.compile(r"\w+|[^\w\s]")

try:  # Exact counts when tiktoken is installed; heuristic otherwise.
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")
    TOKENIZER = "tiktoken:cl100k_base"

    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text or "", disallowed_special=()))

except Exception:  # pragma: no cover - depends on environment
    TOKENIZER = "heuristic:chars/4"

    def count_tokens(text: str) -> int:
        text = text or ""
        return max(1, round(len(text) / 4)) if text else 0


def words(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def shingles(text: str, k: int = 8) -> set[tuple[str, ...]]:
    w = words(text)
    if len(w) < k:
        return {tuple(w)} if w else set()
    return {tuple(w[i : i + k]) for i in range(len(w) - k + 1)}


def containment(a: set, b: set) -> float:
    """Share of shingles in ``a`` that also appear in ``b``."""
    if not a:
        return 0.0
    return len(a & b) / len(a)


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def has_code_block(text: str) -> bool:
    return "```" in (text or "")

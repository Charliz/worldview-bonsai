from __future__ import annotations

import re
from collections import Counter

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def term_counts(text: str) -> Counter[str]:
    return Counter(tokenize(text))


def windows(tokens: list[str], size: int, overlap: int) -> list[list[str]]:
    if size <= 0:
        raise ValueError("size must be positive")
    if overlap < 0:
        raise ValueError("overlap cannot be negative")
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")

    if not tokens:
        return []

    out: list[list[str]] = []
    step = size - overlap
    start = 0
    while start < len(tokens):
        end = min(start + size, len(tokens))
        out.append(tokens[start:end])
        if end >= len(tokens):
            break
        start += step
    return out

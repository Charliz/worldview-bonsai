from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    pack_id: str
    source_id: str
    text: str
    score: float
    title: Optional[str] = None
    author: Optional[str] = None
    year: Optional[int] = None
    chapter: Optional[str] = None


@dataclass(frozen=True)
class StyleDriftResult:
    modern_leak_flags: list[str]
    heuristic_score: int
    london_judge_score: Optional[float]

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.worldview.paths import resolve_pack_dir
from app.worldview.retrieval.base import RetrievalStore
from app.worldview.text_utils import tokenize
from app.worldview.types import RetrievedChunk


@dataclass
class _ChunkRecord:
    chunk_id: str
    pack_id: str
    source_id: str
    title: str | None
    author: str | None
    year: int | None
    chapter: str | None
    text: str


class KeywordRetrievalStore(RetrievalStore):
    """Deterministic BM25 retrieval over prebuilt chunk JSON caches."""

    def __init__(self) -> None:
        self._chunks: dict[str, list[_ChunkRecord]] = {}
        self._bm25_indexes: dict[str, BM25Okapi] = {}

    def retrieve(self, pack_id: str, query: str, k: int) -> list[RetrievedChunk]:
        if k <= 0:
            return []
        self._ensure_loaded(pack_id)

        chunks = self._chunks[pack_id]
        bm25 = self._bm25_indexes[pack_id]

        query_terms = tokenize(query)
        if not query_terms:
            return []

        raw_scores = bm25.get_scores(query_terms)
        scores = [
            (float(score), idx)
            for idx, score in enumerate(raw_scores)
            if float(score) > 0.0
        ]

        scores.sort(key=lambda pair: (-pair[0], chunks[pair[1]].chunk_id))

        results: list[RetrievedChunk] = []
        for score, idx in scores[:k]:
            chunk = chunks[idx]
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    pack_id=chunk.pack_id,
                    source_id=chunk.source_id,
                    title=chunk.title,
                    author=chunk.author,
                    year=chunk.year,
                    chapter=chunk.chapter,
                    text=chunk.text,
                    score=round(score, 6),
                )
            )
        return results

    def _ensure_loaded(self, pack_id: str) -> None:
        if pack_id in self._chunks:
            return

        pack_dir = resolve_pack_dir(pack_id)
        chunks_path = pack_dir / "index" / "chunks.json"
        if not chunks_path.exists():
            raise FileNotFoundError(
                f"Chunk cache not found for pack '{pack_id}' at {chunks_path}. "
                "Run index build script first."
            )

        parsed = json.loads(chunks_path.read_text(encoding="utf-8"))
        chunk_records = [
            _ChunkRecord(
                chunk_id=item["chunk_id"],
                pack_id=item["pack_id"],
                source_id=item["source_id"],
                title=item.get("title"),
                author=item.get("author"),
                year=item.get("year"),
                chapter=item.get("chapter"),
                text=item["text"],
            )
            for item in parsed
        ]
        self._chunks[pack_id] = chunk_records

        tokenized_corpus = [tokenize(chunk.text) for chunk in chunk_records]
        self._bm25_indexes[pack_id] = BM25Okapi(tokenized_corpus)


def save_chunks(path: Path, chunks: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")

from __future__ import annotations

from app.worldview.retrieval.base import RetrievalStore
from app.worldview.types import RetrievedChunk


class RaptorIndexBuilder:
    """Placeholder for V2 RAPTOR hierarchical indexing."""

    def build(self, pack_id: str) -> None:
        raise NotImplementedError("RAPTOR index builder is planned for V2")


class RaptorRetriever(RetrievalStore):
    """Placeholder for V2 RAPTOR retrieval."""

    def retrieve(self, pack_id: str, query: str, k: int) -> list[RetrievedChunk]:
        raise NotImplementedError("RAPTOR retriever is planned for V2")

from __future__ import annotations

from abc import ABC, abstractmethod

from app.worldview.types import RetrievedChunk


class RetrievalStore(ABC):
    @abstractmethod
    def retrieve(self, pack_id: str, query: str, k: int) -> list[RetrievedChunk]:
        """Retrieve top-k chunks for a pack and query."""

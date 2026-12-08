from __future__ import annotations

import json
from typing import Any

from app.schemas.flavor import FlavorResponse
from app.worldview.bonsai_prompts import (
    build_flavor_system_prompt,
    build_flavor_user_prompt,
)
from app.worldview.llm_client import generate_text
from app.worldview.npc_registry import get_npc_registry
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore
from app.worldview.types import RetrievedChunk


class NpcFlavorModule:
    def __init__(self, *, retrieval_store: KeywordRetrievalStore | None = None) -> None:
        self.retrieval_store = retrieval_store or KeywordRetrievalStore()

    async def read_full_debate(self, *, thesis: str) -> FlavorResponse:
        context = self._build_context(thesis=thesis)
        raw = await generate_text(
            build_flavor_system_prompt(),
            build_flavor_user_prompt(thesis=thesis, context=context),
            response_format={"type": "json_object"},
            max_tokens=600,
        )
        parsed = _parse_json_object(raw)
        return FlavorResponse(
            cambridge=_clean_text(parsed.get("cambridge")),
            heidelberg=_clean_text(parsed.get("heidelberg")),
            moderator=_clean_text(parsed.get("moderator")),
        )

    def _build_context(self, *, thesis: str) -> str:
        registry = get_npc_registry()
        blocks: list[str] = []
        for agent_id in ["cambridge", "heidelberg"]:
            profile = registry.get(agent_id)
            chunks = self.retrieval_store.retrieve(profile.pack_id, thesis, k=3)
            blocks.append(_format_agent_context(agent_id=agent_id, chunks=chunks))
        return "\n\n".join(blocks)


def _format_agent_context(*, agent_id: str, chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return f"{agent_id}: no chunks retrieved."
    chunk_lines = "\n".join(
        f"- {chunk.source_id}/{chunk.chunk_id}: {chunk.text}" for chunk in chunks
    )
    return f"{agent_id} context:\n{chunk_lines}"


def _parse_json_object(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw.strip())
    except json.JSONDecodeError as exc:
        raise ValueError("Flavor module returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Flavor module returned non-object JSON")
    return parsed


def _clean_text(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError("Flavor module returned an empty field")
    return text


npc_flavor_module = NpcFlavorModule()

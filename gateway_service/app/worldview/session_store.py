from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from app.worldview.npc_registry import get_npc_registry

VALID_PERIOD_HINTS = {"mid_19c", "late_19c", "early_20c", None}
DEFAULT_SESSION_NPC_IDS = ["cambridge", "heidelberg"]


@dataclass
class SessionRecord:
    id: str
    npc_ids: list[str]
    period_hint: str | None


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionRecord] = {}

    def create(
        self, npc_ids: list[str] | None, period_hint: str | None
    ) -> SessionRecord:
        if period_hint not in VALID_PERIOD_HINTS:
            raise ValueError(f"Unsupported period_hint: {period_hint}")

        resolved_npc_ids = self._resolve_npc_ids(npc_ids)
        session_id = uuid4().hex
        session = SessionRecord(
            id=session_id, npc_ids=resolved_npc_ids, period_hint=period_hint
        )
        self._sessions[session_id] = session
        return session

    @staticmethod
    def _resolve_npc_ids(npc_ids: list[str] | None) -> list[str]:
        chosen = npc_ids if npc_ids is not None else DEFAULT_SESSION_NPC_IDS
        cleaned = [str(item).strip() for item in chosen if str(item).strip()]
        if len(cleaned) != 2:
            raise ValueError("Sessions must include exactly 2 NPC IDs.")
        if len(set(cleaned)) != 2:
            raise ValueError("Sessions must include 2 distinct NPC IDs.")

        registry = get_npc_registry()
        enabled_ids = {npc.npc_id for npc in registry.list_enabled()}
        missing = [npc_id for npc_id in cleaned if npc_id not in enabled_ids]
        if missing:
            raise ValueError(f"Unsupported or disabled NPC IDs: {missing}")
        return cleaned

    def get(self, session_id: str) -> SessionRecord | None:
        return self._sessions.get(session_id)


session_store = SessionStore()

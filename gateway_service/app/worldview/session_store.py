from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

VALID_PACK_IDS = {"cambridge", "heidelberg", "both"}
VALID_PERIOD_HINTS = {"mid_19c", "late_19c", "early_20c", None}


@dataclass
class SessionRecord:
    id: str
    pack_id: str
    period_hint: str | None


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionRecord] = {}

    def create(self, pack_id: str, period_hint: str | None) -> SessionRecord:
        if pack_id not in VALID_PACK_IDS:
            raise ValueError(f"Unsupported pack_id: {pack_id}")
        if period_hint not in VALID_PERIOD_HINTS:
            raise ValueError(f"Unsupported period_hint: {period_hint}")

        session_id = uuid4().hex
        session = SessionRecord(id=session_id, pack_id=pack_id, period_hint=period_hint)
        self._sessions[session_id] = session
        return session

    def get(self, session_id: str) -> SessionRecord | None:
        return self._sessions.get(session_id)


session_store = SessionStore()

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DialogueTurn:
    npc_id: str
    display_name: str
    message_text: str


@dataclass
class DialogueStateStore:
    """In-memory bounded dialogue memory keyed by session+artifact."""

    turns: dict[tuple[str, str], list[DialogueTurn]] = field(default_factory=dict)
    max_turns_per_thread: int = 24

    def get_recent_turns(self, session_id: str, artifact_id: str, limit: int) -> list[DialogueTurn]:
        key = (session_id, artifact_id)
        history = self.turns.get(key, [])
        if limit <= 0:
            return []
        return list(history[-limit:])

    def append_turn(self, session_id: str, artifact_id: str, turn: DialogueTurn) -> None:
        key = (session_id, artifact_id)
        history = self.turns.setdefault(key, [])
        history.append(turn)
        if len(history) > self.max_turns_per_thread:
            del history[:-self.max_turns_per_thread]

    def reset_thread(self, session_id: str, artifact_id: str) -> None:
        self.turns.pop((session_id, artifact_id), None)

    def reset_session(self, session_id: str) -> None:
        stale_keys = [key for key in self.turns if key[0] == session_id]
        for key in stale_keys:
            self.turns.pop(key, None)


dialogue_state_store = DialogueStateStore()

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CounterfactualStateStore:
    """In-memory counterfactual clarification state keyed by session+artifact."""

    clarification_attempted: dict[tuple[str, str], bool] = field(default_factory=dict)
    last_artifact_id: dict[str, str] = field(default_factory=dict)

    def note_artifact(self, session_id: str, artifact_id: str) -> None:
        previous = self.last_artifact_id.get(session_id)
        if previous is not None and previous != artifact_id:
            self.clarification_attempted.pop((session_id, previous), None)
        self.last_artifact_id[session_id] = artifact_id

    def should_request_clarification(
        self, session_id: str, artifact_id: str, modern_terms_detected: bool
    ) -> bool:
        self.note_artifact(session_id, artifact_id)
        if not modern_terms_detected:
            return False

        key = (session_id, artifact_id)
        if not self.clarification_attempted.get(key, False):
            self.clarification_attempted[key] = True
            return True
        return False

    def reset_thread(self, session_id: str, artifact_id: str) -> None:
        self.clarification_attempted.pop((session_id, artifact_id), None)
        if self.last_artifact_id.get(session_id) == artifact_id:
            self.last_artifact_id.pop(session_id, None)

    def reset_session(self, session_id: str) -> None:
        self.last_artifact_id.pop(session_id, None)
        stale_keys = [key for key in self.clarification_attempted if key[0] == session_id]
        for key in stale_keys:
            self.clarification_attempted.pop(key, None)


counterfactual_state_store = CounterfactualStateStore()

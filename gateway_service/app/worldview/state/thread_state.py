from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.worldview import ThreadStatus


@dataclass
class DebateThreadState:
    speaker_order: list[str]
    round_index: int = 0
    max_rounds: int = 4
    counterfactuals_used: int = 0
    max_counterfactuals: int = 2
    status: ThreadStatus = ThreadStatus.ready
    last_prompt_kind: str = "none"
    last_user_prompt: str | None = None


@dataclass
class ThreadStateStore:
    threads: dict[tuple[str, str], DebateThreadState] = field(default_factory=dict)
    default_max_rounds: int = 4
    default_max_counterfactuals: int = 2

    def get_or_create(self, *, session_id: str, artifact_id: str, speaker_order: list[str]) -> DebateThreadState:
        key = (session_id, artifact_id)
        state = self.threads.get(key)
        if state is None:
            state = DebateThreadState(
                speaker_order=list(speaker_order),
                max_rounds=self.default_max_rounds,
                max_counterfactuals=self.default_max_counterfactuals,
            )
            self.threads[key] = state
        return state

    def reset_thread(self, *, session_id: str, artifact_id: str, speaker_order: list[str]) -> DebateThreadState:
        key = (session_id, artifact_id)
        state = DebateThreadState(
            speaker_order=list(speaker_order),
            max_rounds=self.default_max_rounds,
            max_counterfactuals=self.default_max_counterfactuals,
            status=ThreadStatus.reset,
        )
        self.threads[key] = state
        return state

    def mark_started(self, *, state: DebateThreadState, prompt_kind: str, user_prompt: str) -> None:
        state.last_prompt_kind = prompt_kind
        state.last_user_prompt = user_prompt

    def consume_counterfactual(self, *, state: DebateThreadState, user_prompt: str) -> None:
        state.counterfactuals_used += 1
        state.last_prompt_kind = "counterfactual"
        state.last_user_prompt = user_prompt

    def complete_round(self, *, state: DebateThreadState) -> None:
        state.round_index += 1
        state.status = (
            ThreadStatus.completed
            if state.round_index >= state.max_rounds
            else ThreadStatus.awaiting_user
        )

    def set_status(self, *, state: DebateThreadState, status: ThreadStatus) -> None:
        state.status = status

    def reset_session(self, session_id: str) -> None:
        stale = [key for key in self.threads if key[0] == session_id]
        for key in stale:
            self.threads.pop(key, None)


thread_state_store = ThreadStateStore()

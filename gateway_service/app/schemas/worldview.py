from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class PeriodHint(str, Enum):
    mid_19c = "mid_19c"
    late_19c = "late_19c"
    early_20c = "early_20c"


class ArenaAction(str, Enum):
    start = "start"
    continue_round = "continue"
    counterfactual = "counterfactual"
    reset = "reset"


class ThreadStatus(str, Enum):
    ready = "ready"
    awaiting_user = "awaiting_user"
    awaiting_clarification = "awaiting_clarification"
    completed = "completed"
    reset = "reset"


class SessionCreateRequest(BaseModel):
    npc_ids: list[str] | None = None
    period_hint: PeriodHint | None = None


class SessionCreateResponse(BaseModel):
    session_id: str
    npc_ids: list[str]
    period_hint: PeriodHint | None = None


class ArtifactSummary(BaseModel):
    id: str
    pack_id: str
    title: str
    teaser: str
    tags: list[str]


class SessionArtifactsResponse(BaseModel):
    session_id: str
    artifacts: list[ArtifactSummary]


class UserArtifactInput(BaseModel):
    title: str | None = None
    text: str
    tags: list[str] = Field(default_factory=list)
    source_label: str | None = None


class EvidenceRef(BaseModel):
    artifact_id: str | None = None
    chunk_id: str | None = None
    source_id: str | None = None
    pack_id: str | None = None
    kind: Literal["artifact", "native_chunk", "comparative_chunk"]


class StyleDriftPayload(BaseModel):
    modern_leak_flags: list[str] = Field(default_factory=list)
    heuristic_score: int
    london_judge_score: float | None = None


class NPCPayload(BaseModel):
    message_text: str
    evidence: list[EvidenceRef] = Field(default_factory=list)
    style_drift: StyleDriftPayload


class NPCTurnPayload(NPCPayload):
    npc_id: str
    display_name: str | None = None
    pack_id: str | None = None


class ModeratorPayload(BaseModel):
    agreement: str | None = None
    disagreement_axis: str | None = None
    npc_assumptions: dict[str, str] = Field(default_factory=dict)
    next_question_to_user: str | None = None
    suggested_counterfactual_prompt: str | None = None


class ArenaRespondRequest(BaseModel):
    artifact_id: str | None = None
    action: ArenaAction
    user_message: str | None = None
    user_artifact: UserArtifactInput | None = None

    @model_validator(mode="after")
    def validate_action_inputs(self) -> "ArenaRespondRequest":
        has_message = bool(self.user_message and self.user_message.strip())
        if self.action in {ArenaAction.start, ArenaAction.counterfactual} and not has_message:
            raise ValueError(f"user_message is required for action '{self.action.value}'")
        if self.action in {ArenaAction.continue_round, ArenaAction.reset} and has_message:
            raise ValueError(f"user_message must be omitted for action '{self.action.value}'")
        if self.action != ArenaAction.start and self.user_artifact is not None:
            raise ValueError("user_artifact is only valid for action 'start'")
        if self.action != ArenaAction.start and not self.artifact_id:
            raise ValueError(f"artifact_id is required for action '{self.action.value}'")
        if self.action == ArenaAction.start and self.artifact_id and self.user_artifact is not None:
            raise ValueError("Provide either artifact_id or user_artifact for action 'start', not both")
        return self


class ArenaRespondResponse(BaseModel):
    session_id: str
    artifact_id: str
    action: ArenaAction
    status: ThreadStatus
    round_index: int
    max_rounds: int
    counterfactuals_used: int
    max_counterfactuals: int
    remaining_rounds: int
    remaining_counterfactuals: int
    needs_clarification: bool
    moderator_translation: str | None = None
    translated_counterfactual: str | None = None
    npc_turns: list[NPCTurnPayload] = Field(default_factory=list)
    moderator: ModeratorPayload
    first_order_effects: list[str] | None = None
    second_order_effects: list[str] | None = None
    failure_point: str | None = None
    plausibility_score: int | None = None
    reset_applied: bool = False


class HealthResponse(BaseModel):
    status: str


class PacksResponse(BaseModel):
    packs: list[dict[str, str | None]]

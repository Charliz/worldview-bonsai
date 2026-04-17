from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class PackId(str, Enum):
    cambridge = "cambridge"
    heidelberg = "heidelberg"
    both = "both"


class PeriodHint(str, Enum):
    mid_19c = "mid_19c"
    late_19c = "late_19c"
    early_20c = "early_20c"


class ArenaMode(str, Enum):
    debate = "debate"
    counterfactual = "counterfactual"


class SessionCreateRequest(BaseModel):
    pack_id: PackId
    period_hint: PeriodHint | None = None


class SessionCreateResponse(BaseModel):
    session_id: str
    pack_id: PackId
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
    assumption: str | None = None
    question_to_opponent: str | None = None
    question_to_user: str | None = None
    style_drift: StyleDriftPayload
    stance: str | None = None
    disagreement_axis: str | None = None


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
    artifact_id: str
    user_message: str
    mode: ArenaMode = ArenaMode.debate


class ArenaRespondResponse(BaseModel):
    session_id: str
    artifact_id: str
    mode: ArenaMode
    period_hint: PeriodHint | None = None
    needs_clarification: bool
    moderator_translation: str | None = None
    translated_counterfactual: str | None = None

    npc_turns: list[NPCTurnPayload] = Field(default_factory=list)
    moderator: ModeratorPayload

    first_order_effects: list[str] | None = None
    second_order_effects: list[str] | None = None
    failure_point: str | None = None
    plausibility_score: int | None = None


class HealthResponse(BaseModel):
    status: str


class PacksResponse(BaseModel):
    packs: list[dict[str, str | None]]

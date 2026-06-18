from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class PeriodHint(str, Enum):
    mid_19c = "mid_19c"
    late_19c = "late_19c"
    early_20c = "early_20c"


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


class HealthResponse(BaseModel):
    status: str


class PacksResponse(BaseModel):
    packs: list[dict[str, str | None]]

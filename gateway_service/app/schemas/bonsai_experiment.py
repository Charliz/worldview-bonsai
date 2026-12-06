from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.bonsai import BonsaiNode
from app.schemas.bonsai_analysis import (
    BonsaiAnalysis,
    BonsaiSearchPolicy,
    BonsaiSearchSuggestion,
    BonsaiTreeMetrics,
)


class BonsaiExperimentStatus(str, Enum):
    pending = "pending"
    sprouting = "sprouting"
    evaluating = "evaluating"
    complete = "complete"
    failed = "failed"


class BonsaiExperimentStopReason(str, Enum):
    budget_exhausted = "budget_exhausted"
    frontier_exhausted = "frontier_exhausted"
    lineage_exhausted = "lineage_exhausted"


class BonsaiExperimentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed_thesis: str
    policy: BonsaiSearchPolicy
    node_budget: int = Field(ge=3, le=60)

    @field_validator("seed_thesis")
    @classmethod
    def validate_seed_thesis(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("seed_thesis cannot be empty")
        return cleaned

    @field_validator("node_budget")
    @classmethod
    def validate_node_budget(cls, value: int) -> int:
        if value % 3 != 0:
            raise ValueError("node_budget must be a multiple of three")
        return value


class BonsaiExperimentTraceStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_index: int = Field(ge=1)
    selection: BonsaiSearchSuggestion
    created_node_ids: list[str] = Field(min_length=3, max_length=3)
    created_nodes: list[BonsaiNode] = Field(min_length=3, max_length=3)
    tree_metrics: BonsaiTreeMetrics


class BonsaiExperiment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experiment_id: str
    session_id: str
    tree_id: str
    seed_thesis: str
    policy: BonsaiSearchPolicy
    node_budget: int = Field(ge=3)
    status: BonsaiExperimentStatus = BonsaiExperimentStatus.pending
    generated_node_count: int = Field(default=0, ge=0)
    active_selection: BonsaiSearchSuggestion | None = None
    trace: list[BonsaiExperimentTraceStep] = Field(default_factory=list)
    next_choice: BonsaiSearchSuggestion | None = None
    final_analysis: BonsaiAnalysis | None = None
    stop_reason: BonsaiExperimentStopReason | None = None
    error: str | None = None

    @field_validator("node_budget")
    @classmethod
    def validate_node_budget(cls, value: int) -> int:
        if value % 3 != 0:
            raise ValueError("node_budget must be a multiple of three")
        return value

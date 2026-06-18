from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


AgentId = Literal["cambridge", "heidelberg"]


class EvaluationAction(str, Enum):
    keep = "keep"
    prune = "prune"
    skipped = "skipped"


class BonsaiEvaluationStatus(str, Enum):
    idle = "idle"
    evaluating = "evaluating"
    complete = "complete"
    failed = "failed"


class EvaluationReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    action: EvaluationAction
    rule_applied: str | None = None
    evidence_quote: str | None = None
    log: str


class NodeEvaluations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cambridge: EvaluationReceipt | None = None
    heidelberg: EvaluationReceipt | None = None


class BonsaiNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str
    parent_id: str | None = None
    thesis: str
    depth: int
    children_ids: list[str] = Field(default_factory=list)
    evaluations: NodeEvaluations = Field(default_factory=NodeEvaluations)


class BonsaiEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    target: str


class BonsaiTree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tree_id: str
    session_id: str
    root_node_id: str
    nodes: list[BonsaiNode]
    edges: list[BonsaiEdge]
    evaluation_status: BonsaiEvaluationStatus = BonsaiEvaluationStatus.idle
    evaluation_errors: list[str] = Field(default_factory=list)


class BonsaiTreeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed_thesis: str

    @field_validator("seed_thesis")
    @classmethod
    def validate_seed_thesis(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("seed_thesis cannot be empty")
        return cleaned


class BonsaiGrowResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tree: BonsaiTree
    created_node_ids: list[str]

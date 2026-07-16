from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_validator


AgentId = Literal["cambridge", "heidelberg"]


class EvaluationDecision(str, Enum):
    keep = "keep"
    prune = "prune"
    skipped = "skipped"


class BonsaiEvaluationStatus(str, Enum):
    idle = "idle"
    evaluating = "evaluating"
    complete = "complete"
    failed = "failed"


class GeneratorStatus(str, Enum):
    success = "success"
    anachronism_error = "anachronism_error"


class AgentEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    decision: EvaluationDecision
    rule: str | None = None
    evidence_snippet: str | None = None
    reason: str


class NodeEvaluations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cambridge: AgentEvaluation | None = None
    heidelberg: AgentEvaluation | None = None


class GeneratedChildNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_text: str
    bm25_keywords: list[str] = Field(min_length=3, max_length=5)

    @field_validator("display_text")
    @classmethod
    def validate_display_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("display_text cannot be empty")
        return cleaned

    @field_validator("bm25_keywords")
    @classmethod
    def validate_bm25_keywords(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        if len(cleaned) != len(value):
            raise ValueError("bm25_keywords cannot contain empty strings")
        return cleaned


class GeneratorSuccessResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    error_message: None = None
    child_nodes: list[GeneratedChildNode] = Field(min_length=3, max_length=3)


class GeneratorAnachronismResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["anachronism_error"]
    error_message: str = Field(min_length=1)
    child_nodes: list[GeneratedChildNode] = Field(default_factory=list, max_length=0)


GeneratorResult = Annotated[
    GeneratorSuccessResult | GeneratorAnachronismResult,
    Field(discriminator="status"),
]


class GeneratorResultSchema(RootModel[GeneratorResult]):
    pass


class BonsaiNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str
    parent_id: str | None = None
    thesis: str
    bm25_keywords: list[str] = Field(default_factory=list)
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
    status: GeneratorStatus = GeneratorStatus.success
    error_message: str | None = None

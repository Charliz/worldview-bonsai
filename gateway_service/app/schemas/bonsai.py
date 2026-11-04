from __future__ import annotations

from enum import Enum
import math
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    field_validator,
    model_validator,
)

from app.schemas.principles import PrincipleAnnotation
from app.worldview.principle_scoring import score_annotation


AgentId = Literal["cambridge", "heidelberg"]
EVALUATOR_REASON_MAX_WORDS = 25
EVALUATOR_REASON_MAX_CHARS = 1200
EVALUATOR_MAX_TOKENS = 2000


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


class DebatePosition(str, Enum):
    supports = "supports"
    challenges = "challenges"
    qualifies = "qualifies"


class EvaluationStance(str, Enum):
    support = "support"
    undecided = "undecided"
    oppose = "oppose"


STANCE_ALIGNMENT = {
    EvaluationStance.support: 1.0,
    EvaluationStance.undecided: 0.0,
    EvaluationStance.oppose: -1.0,
}


class EvaluatorResult(BaseModel):
    """The model judges stance; the backend owns pruning and numerical values."""

    model_config = ConfigDict(extra="forbid")

    stance: EvaluationStance
    candidate_basis: str = Field(max_length=700)
    reason: str = Field(min_length=1, max_length=EVALUATOR_REASON_MAX_CHARS)
    principle_annotation: PrincipleAnnotation

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason cannot be blank")
        return value.strip()


class AgentEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    decision: EvaluationDecision
    stance: EvaluationStance | None = None
    candidate_basis: str = ""
    grounding_corrected: bool = False
    alignment_score: float | None = Field(default=None, ge=-1.0, le=1.0)
    principle_annotation: PrincipleAnnotation | None
    worldview_alignment: float | None = Field(ge=0.0, le=1.0)
    principle_coverage: float | None = Field(ge=0.0, le=1.0)
    corpus_resonance: float | None = Field(default=None, ge=0.0, le=1.0)
    reason: str

    @model_validator(mode="after")
    def validate_backend_derived_fields(self) -> AgentEvaluation:
        if self.decision == EvaluationDecision.skipped:
            if (
                self.stance is not None
                or self.candidate_basis
                or self.grounding_corrected
                or self.alignment_score is not None
                or self.corpus_resonance is not None
                or self.principle_annotation is not None
                or self.worldview_alignment is not None
                or self.principle_coverage is not None
            ):
                raise ValueError(
                    "skipped evaluations cannot contain a stance or scores"
                )
            return self
        if self.stance is None or self.corpus_resonance is None:
            raise ValueError(
                "completed evaluations require stance and corpus resonance"
            )
        if self.alignment_score != STANCE_ALIGNMENT[self.stance]:
            raise ValueError("alignment score must match stance")
        if self.principle_annotation is None or self.principle_coverage is None:
            raise ValueError("completed evaluations require principle annotations and coverage")
        score = score_annotation(self.agent_id, self.principle_annotation.model_dump())
        expected_alignment = score["alignment_score"]
        if ((self.worldview_alignment is None) != (expected_alignment is None)
                or (expected_alignment is not None and not math.isclose(
                    self.worldview_alignment, expected_alignment, abs_tol=1e-12))
                or not math.isclose(self.principle_coverage, score["coverage"], abs_tol=1e-12)):
            raise ValueError("worldview alignment and coverage must match principle annotations")
        expected = (
            EvaluationDecision.prune
            if self.stance == EvaluationStance.oppose
            else EvaluationDecision.keep
        )
        if self.decision != expected:
            raise ValueError("decision must be derived from stance")
        if (
            self.stance != EvaluationStance.undecided
            and not self.candidate_basis.strip()
        ):
            raise ValueError("support and opposition require a candidate basis")
        if self.grounding_corrected and self.stance != EvaluationStance.undecided:
            raise ValueError("corrected evaluations must be undecided")
        return self


class NodeEvaluations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cambridge: AgentEvaluation | None = None
    heidelberg: AgentEvaluation | None = None


GENERATOR_CONTRIBUTION_MAX_CHARS = 180
GENERATOR_THESIS_MAX_CHARS = 700


class GeneratedChildNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    debate_position: DebatePosition
    new_contribution: str = Field(
        min_length=1, max_length=GENERATOR_CONTRIBUTION_MAX_CHARS
    )
    display_text: str = Field(min_length=1, max_length=GENERATOR_THESIS_MAX_CHARS)
    bm25_keywords: list[str] = Field(min_length=3, max_length=5)

    @field_validator("new_contribution")
    @classmethod
    def validate_new_contribution(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("new_contribution cannot be empty")
        return cleaned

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

    @model_validator(mode="after")
    def validate_distinct_branches(self) -> GeneratorSuccessResult:
        positions = [child.debate_position for child in self.child_nodes]
        if set(positions) != set(DebatePosition):
            raise ValueError(
                "child_nodes must contain each debate position exactly once"
            )

        contributions = {
            " ".join(child.new_contribution.casefold().split())
            for child in self.child_nodes
        }
        if len(contributions) != len(self.child_nodes):
            raise ValueError("child_nodes must contain distinct new contributions")

        theses = {
            " ".join(child.display_text.casefold().split())
            for child in self.child_nodes
        }
        if len(theses) != len(self.child_nodes):
            raise ValueError("child_nodes must contain distinct display text")
        return self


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
    debate_position: DebatePosition | None = None
    new_contribution: str | None = None
    bm25_keywords: list[str] = Field(default_factory=list)
    depth: int
    children_ids: list[str] = Field(default_factory=list)
    evaluations: NodeEvaluations = Field(default_factory=NodeEvaluations)

    @model_validator(mode="after")
    def validate_generation_metadata(self) -> BonsaiNode:
        metadata = (self.debate_position, self.new_contribution)
        if self.parent_id is None:
            if any(value is not None for value in metadata):
                raise ValueError("root nodes cannot contain generation metadata")
        elif any(value is None for value in metadata):
            raise ValueError("child nodes require debate position and new contribution")
        return self


class BonsaiEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    target: str


class BonsaiGrowthOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: str
    parent_id: str
    node_ids: list[str] = Field(min_length=3, max_length=3)
    status: Literal["generating", "evaluating", "complete", "failed"] = "generating"
    completed: int = 0
    total: int = 0
    agent_status: dict[AgentId, Literal["evaluating", "complete", "skipped", "failed"]] = Field(default_factory=dict)
    error: str | None = None


class BonsaiTree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tree_id: str
    session_id: str
    root_node_id: str
    nodes: list[BonsaiNode]
    edges: list[BonsaiEdge]
    evaluation_status: BonsaiEvaluationStatus = BonsaiEvaluationStatus.idle
    evaluation_errors: list[str] = Field(default_factory=list)
    candidate_pool_runs: list[dict] = Field(default_factory=list)
    growth_operation: BonsaiGrowthOperation | None = None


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

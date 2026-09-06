from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    field_validator,
    model_validator,
)


AgentId = Literal["cambridge", "heidelberg"]
RuleScoreValue = Literal[-1, 0, 1]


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


class BranchRole(str, Enum):
    mechanism = "mechanism"
    consequence = "consequence"
    countercondition = "countercondition"


class AgentRuleScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule: str
    score: RuleScoreValue
    reason: str


class EvaluatorResult(BaseModel):
    """Strict shape returned by an evaluator LLM.

    Agent identity, keep/prune, alignment, resonance, and skipped evaluations
    are deliberately absent because the backend owns those values.
    """

    model_config = ConfigDict(extra="forbid")

    rule_scores: list[AgentRuleScore] = Field(min_length=3, max_length=3)
    reason: str


class AgentEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    decision: EvaluationDecision
    alignment_score: float | None = Field(default=None, ge=-1.0, le=1.0)
    rule_scores: list[AgentRuleScore] = Field(default_factory=list)
    corpus_resonance: float | None = Field(default=None, ge=0.0, le=1.0)
    reason: str

    @model_validator(mode="after")
    def validate_backend_derived_fields(self) -> AgentEvaluation:
        if self.decision == EvaluationDecision.skipped:
            if (
                self.rule_scores
                or self.alignment_score is not None
                or self.corpus_resonance is not None
            ):
                raise ValueError(
                    "skipped evaluations cannot contain scores or corpus resonance"
                )
            return self

        if len(self.rule_scores) != 3:
            raise ValueError(
                "completed evaluations must contain exactly three rule scores"
            )
        if len({item.rule for item in self.rule_scores}) != 3:
            raise ValueError("completed evaluations must contain three distinct rules")
        if self.alignment_score is None or self.corpus_resonance is None:
            raise ValueError(
                "completed evaluations require alignment score and corpus resonance"
            )

        expected_alignment = round(
            sum(item.score for item in self.rule_scores) / len(self.rule_scores),
            6,
        )
        if abs(self.alignment_score - expected_alignment) > 0.000001:
            raise ValueError("alignment score must equal the average rule score")

        expected_decision = (
            EvaluationDecision.prune
            if any(item.score == -1 for item in self.rule_scores)
            else EvaluationDecision.keep
        )
        if self.decision != expected_decision:
            raise ValueError("decision must be derived from the rule scores")
        return self


class NodeEvaluations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cambridge: AgentEvaluation | None = None
    heidelberg: AgentEvaluation | None = None


GENERATOR_CONTRIBUTION_MAX_CHARS = 180
GENERATOR_THESIS_MAX_CHARS = 700


class GeneratedChildNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    branch_role: BranchRole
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
        roles = [child.branch_role for child in self.child_nodes]
        if set(roles) != set(BranchRole):
            raise ValueError("child_nodes must contain each branch role exactly once")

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
    branch_role: BranchRole | None = None
    new_contribution: str | None = None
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

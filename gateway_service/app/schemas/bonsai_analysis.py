from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class BonsaiNodeMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str
    cambridge_alignment: float | None = Field(default=None, ge=-1.0, le=1.0)
    heidelberg_alignment: float | None = Field(default=None, ge=-1.0, le=1.0)
    alignment_gap: float | None = Field(default=None, ge=0.0, le=2.0)
    worldview_tension: float | None = Field(default=None, ge=0.0, le=1.0)
    parent_divergence: float = Field(ge=0.0, le=1.0)
    sibling_divergence: float = Field(ge=0.0, le=1.0)
    novelty: float = Field(ge=0.0, le=1.0)
    corpus_resonance: float | None = Field(default=None, ge=0.0, le=1.0)
    master_survivor: bool


class BonsaiTreeMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_node_count: int = Field(ge=0)
    evaluated_node_count: int = Field(ge=0)
    master_survivor_count: int = Field(ge=0)
    cambridge_only_survivor_count: int = Field(ge=0)
    heidelberg_only_survivor_count: int = Field(ge=0)
    rejected_by_both_count: int = Field(ge=0)
    maximum_master_depth: int = Field(ge=0)
    generator_calls_made: int = Field(ge=0)
    evaluator_calls_made: int = Field(ge=0)
    evaluator_calls_skipped: int = Field(ge=0)
    total_llm_calls: int = Field(ge=0)
    cambridge_prune_rate: float = Field(ge=0.0, le=1.0)
    heidelberg_prune_rate: float = Field(ge=0.0, le=1.0)
    agent_disagreement_rate: float = Field(ge=0.0, le=1.0)
    average_worldview_tension: float = Field(ge=0.0, le=1.0)
    maximum_worldview_tension: float = Field(ge=0.0, le=1.0)
    tension_per_llm_call: float = Field(ge=0.0)
    average_parent_child_divergence: float | None = Field(default=None, ge=0.0, le=1.0)
    minimum_parent_child_divergence: float | None = Field(default=None, ge=0.0, le=1.0)


class BonsaiAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tree_id: str
    node_metrics: list[BonsaiNodeMetrics]
    tree_metrics: BonsaiTreeMetrics


class BonsaiSearchPolicy(str, Enum):
    breadth_first = "breadth_first"
    tension_first = "tension_first"
    consensus_first = "consensus_first"
    greedy_tension = "greedy_tension"


class BonsaiSearchScoreComponents(BaseModel):
    model_config = ConfigDict(extra="forbid")

    master_frontier_tension: float = Field(ge=0.0, le=1.0)
    average_alignment: float = Field(ge=-1.0, le=1.0)
    shared_alignment: float = Field(ge=0.0, le=1.0)
    novelty: float = Field(ge=0.0, le=1.0)
    corpus_resonance: float = Field(ge=0.0, le=1.0)


class BonsaiSearchCandidateScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str
    depth: int = Field(ge=0)
    priority_score: float | None = Field(default=None, ge=0.0, le=1.0)
    components: BonsaiSearchScoreComponents | None = None


class BonsaiSearchSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tree_id: str
    policy: BonsaiSearchPolicy
    node_id: str | None
    frontier_size: int = Field(ge=0)
    priority_score: float | None = Field(default=None, ge=0.0, le=1.0)
    components: BonsaiSearchScoreComponents | None = None
    ranked_candidates: list[BonsaiSearchCandidateScore] = Field(default_factory=list)
    reason: str

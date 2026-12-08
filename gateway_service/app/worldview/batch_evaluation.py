"""Six independent judgments from one NPC, with per-candidate validation."""

import json

from app.schemas.bonsai import AgentEvaluation, AgentId, EvaluatorResult
from app.worldview.bonsai_engine import parse_agent_evaluation
from pydantic import BaseModel, ConfigDict, Field

BATCH_EVALUATOR_MAX_TOKENS = 8000


class CandidateJudgment(EvaluatorResult):
    candidate_id: str


class BatchEvaluatorResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evaluations: list[CandidateJudgment] = Field(min_length=6, max_length=6)


def batch_user_prompt(inputs: list[dict], *, parent_thesis: str) -> str:
    snippets = {}
    snippet_ids = {}
    candidates = []
    for item in inputs:
        references = []
        for snippet in item["retrieved_snippets"]:
            # Scores are query-specific; only source identity and text are shared.
            key = tuple(
                snippet[field]
                for field in ("pack_id", "source_id", "chunk_id", "snippet_id", "text")
            )
            if key not in snippet_ids:
                identifier = f"S{len(snippets) + 1}"
                snippet_ids[key] = identifier
                snippets[identifier] = {
                    field: snippet[field]
                    for field in ("snippet_id", "source_id", "chunk_id", "text")
                }
            references.append(
                {"id": snippet_ids[key], "score": snippet["snippet_score"]}
            )
        candidates.append(
            {
                "candidate_id": item["id"],
                "thesis": item["thesis"],
                "snippets": references,
            }
        )
    return json.dumps(
        {
            "parent_thesis": parent_thesis,
            "snippets": snippets,
            "candidates": candidates,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_batch_evaluations(
    *, raw: str, agent_id: AgentId, inputs: list[dict]
) -> dict[str, AgentEvaluation]:
    result = BatchEvaluatorResult.model_validate_json(raw)
    ids = [item.candidate_id for item in result.evaluations]
    expected = {item["id"] for item in inputs}
    if len(expected) != 6 or len(set(ids)) != 6 or set(ids) != expected:
        raise ValueError(
            "Evaluator must return each of the six candidate IDs exactly once"
        )
    by_id = {item.candidate_id: item for item in result.evaluations}
    # Validate the whole batch before publishing any of its judgments. Never match by position.
    return {
        item["id"]: parse_agent_evaluation(
            agent_id=agent_id,
            raw=json.dumps(
                by_id[item["id"]].model_dump(mode="json", exclude={"candidate_id"})
            ),
            candidate_thesis=item["thesis"],
            corpus_resonance=item["corpus_resonance"],
        )
        for item in inputs
    }

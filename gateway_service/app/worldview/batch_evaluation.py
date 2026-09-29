"""Six independent judgments from one NPC, with per-candidate validation."""
import json

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.bonsai import AgentId, AgentEvaluation, EvaluatorResult
from app.worldview.bonsai_engine import parse_agent_evaluation

BATCH_EVALUATOR_MAX_TOKENS = 4000


class CandidateJudgment(EvaluatorResult):
    candidate_id: str


class BatchEvaluatorResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evaluations: list[CandidateJudgment] = Field(min_length=6, max_length=6)


def batch_user_prompt(inputs: list[dict]) -> str:
    return json.dumps({"candidates": [
        {"candidate_id": item["id"], "context": item["prompt"]} for item in inputs
    ]}, ensure_ascii=False)


def parse_batch_evaluations(*, raw: str, agent_id: AgentId, inputs: list[dict]) -> dict[str, AgentEvaluation]:
    result = BatchEvaluatorResult.model_validate_json(raw)
    ids = [item.candidate_id for item in result.evaluations]
    expected = {item["id"] for item in inputs}
    if len(expected) != 6 or len(set(ids)) != 6 or set(ids) != expected:
        raise ValueError("Evaluator must return each of the six candidate IDs exactly once")
    by_id = {item.candidate_id: item for item in result.evaluations}
    # Validate the whole batch before publishing any of its judgments. Never match by position.
    return {item["id"]: parse_agent_evaluation(
        agent_id=agent_id,
        raw=json.dumps(by_id[item["id"]].model_dump(mode="json", exclude={"candidate_id"})),
        candidate_thesis=item["thesis"], corpus_resonance=item["corpus_resonance"],
    ) for item in inputs}

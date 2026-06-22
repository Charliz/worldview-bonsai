from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from collections.abc import Awaitable, Callable
from typing import Any

from app.schemas.bonsai import (
    AgentId,
    EvaluationDecision,
    AgentEvaluation,
    GeneratedChildNode,
    GeneratorAnachronismResult,
    GeneratorResultSchema,
    GeneratorStatus,
    GeneratorSuccessResult,
)
from app.worldview.bonsai_retrieval import (
    BonsaiRetrievalService,
    RetrievedSnippet,
    meaningful_terms,
    normalize_for_contains,
)
from app.worldview.bonsai_prompts import (
    build_evaluator_system_prompt,
    build_evaluator_user_prompt,
    build_generator_system_prompt,
    build_generator_user_prompt,
)
from app.worldview.bonsai_state import BonsaiStateStore, bonsai_state_store
from app.worldview.llm_client import generate_text, json_schema_response_format
from app.worldview.npc_registry import get_npc_registry
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore

logger = logging.getLogger(__name__)

JsonGenerator = Callable[..., Awaitable[str]]


@dataclass(frozen=True)
class BonsaiGrowResult:
    created_node_ids: list[str]
    child_nodes: list[GeneratedChildNode]
    status: GeneratorStatus
    error_message: str | None = None


class BonsaiEngine:
    def __init__(
        self,
        *,
        state_store: BonsaiStateStore | None = None,
        retrieval_store: KeywordRetrievalStore | None = None,
        generator: JsonGenerator = generate_text,
    ) -> None:
        self.state_store = state_store or bonsai_state_store
        self.retrieval_store = retrieval_store or KeywordRetrievalStore()
        self.bonsai_retrieval = BonsaiRetrievalService(retrieval_store=self.retrieval_store)
        self.generator = generator

    async def grow(
        self,
        *,
        session_id: str,
        tree_id: str,
        node_id: str,
        schedule_evaluation: bool = True,
    ) -> BonsaiGrowResult:
        tree = self.state_store.get_tree(session_id=session_id, tree_id=tree_id)
        if tree is None:
            raise ValueError("Tree not found")
        parent = next((node for node in tree.nodes if node.node_id == node_id), None)
        if parent is None:
            raise ValueError("Node not found")

        generator_result = await self._generate_child_nodes(parent_thesis=parent.thesis, depth=parent.depth)
        if generator_result.status == "anachronism_error":
            return BonsaiGrowResult(
                created_node_ids=[],
                child_nodes=[],
                status=GeneratorStatus.anachronism_error,
                error_message=generator_result.error_message,
            )

        updated_tree, created_ids = self.state_store.add_children(
            session_id=session_id,
            tree_id=tree_id,
            parent_id=node_id,
            child_nodes=generator_result.child_nodes,
        )
        if updated_tree is None:
            raise ValueError("Tree or node not found")

        if schedule_evaluation and created_ids:
            asyncio.create_task(
                self.evaluate_nodes(
                    session_id=session_id,
                    tree_id=tree_id,
                    node_ids=created_ids,
                )
            )

        return BonsaiGrowResult(
            created_node_ids=created_ids,
            child_nodes=generator_result.child_nodes,
            status=GeneratorStatus.success,
            error_message=None,
        )

    async def evaluate_nodes(self, *, session_id: str, tree_id: str, node_ids: list[str]) -> None:
        try:
            await asyncio.gather(
                *[
                    self._evaluate_node(session_id=session_id, tree_id=tree_id, node_id=node_id)
                    for node_id in node_ids
                ]
            )
        except Exception as exc:  # pragma: no cover - defensive logging path
            logger.warning("bonsai_evaluation_failed tree_id=%s error=%s", tree_id, exc)
            self.state_store.mark_evaluation_failed(session_id=session_id, tree_id=tree_id, error=str(exc))
            return

        self.state_store.mark_evaluation_complete(session_id=session_id, tree_id=tree_id)

    async def _generate_child_nodes(
        self,
        *,
        parent_thesis: str,
        depth: int,
    ) -> GeneratorSuccessResult | GeneratorAnachronismResult:
        raw = await self.generator(
            build_generator_system_prompt(),
            build_generator_user_prompt(parent_thesis=parent_thesis, depth=depth),
            response_format=json_schema_response_format(GeneratorResultSchema, name="GeneratorResult"),
            max_tokens=700,
        )
        parsed = _parse_json_object(raw)
        return GeneratorResultSchema.model_validate(parsed).root

    async def _evaluate_node(self, *, session_id: str, tree_id: str, node_id: str) -> None:
        tree = self.state_store.get_tree(session_id=session_id, tree_id=tree_id)
        if tree is None:
            raise ValueError("Tree not found")

        node = next((item for item in tree.nodes if item.node_id == node_id), None)
        if node is None:
            raise ValueError("Node not found")
        if node.parent_id is None:
            return

        parent = next((item for item in tree.nodes if item.node_id == node.parent_id), None)
        if parent is None:
            raise ValueError("Parent node not found")

        await asyncio.gather(
            self._evaluate_agent_for_node(
                session_id=session_id,
                tree_id=tree_id,
                parent_thesis=parent.thesis,
                parent_evaluation=parent.evaluations.cambridge,
                candidate_node_id=node.node_id,
                candidate_thesis=node.thesis,
                candidate_bm25_keywords=node.bm25_keywords,
                agent_id="cambridge",
            ),
            self._evaluate_agent_for_node(
                session_id=session_id,
                tree_id=tree_id,
                parent_thesis=parent.thesis,
                parent_evaluation=parent.evaluations.heidelberg,
                candidate_node_id=node.node_id,
                candidate_thesis=node.thesis,
                candidate_bm25_keywords=node.bm25_keywords,
                agent_id="heidelberg",
            ),
        )

    async def _evaluate_agent_for_node(
        self,
        *,
        session_id: str,
        tree_id: str,
        parent_thesis: str,
        parent_evaluation: AgentEvaluation | None,
        candidate_node_id: str,
        candidate_thesis: str,
        candidate_bm25_keywords: list[str],
        agent_id: AgentId,
    ) -> None:
        if parent_evaluation is not None and parent_evaluation.decision in {
            EvaluationDecision.prune,
            EvaluationDecision.skipped,
        }:
            evaluation = AgentEvaluation(
                agent_id=agent_id,
                decision=EvaluationDecision.skipped,
                rule=None,
                evidence_snippet=None,
                reason=f"Branch pruned upstream by {agent_id.capitalize()}.",
            )
            self.state_store.set_evaluation(
                session_id=session_id,
                tree_id=tree_id,
                node_id=candidate_node_id,
                agent_id=agent_id,
                evaluation=evaluation,
            )
            return

        profile = get_npc_registry().get(agent_id)
        retrieval_query = " ".join(candidate_bm25_keywords).strip() or candidate_thesis
        retrieved_snippets = self.bonsai_retrieval.retrieve_snippets(
            pack_id=profile.pack_id,
            agent_id=agent_id,
            parent_thesis=parent_thesis,
            candidate_thesis=candidate_thesis,
            retrieval_query=retrieval_query,
        )
        raw = await self.generator(
            build_evaluator_system_prompt(agent_id=agent_id),
            build_evaluator_user_prompt(
                parent_thesis=parent_thesis,
                candidate_thesis=candidate_thesis,
                retrieved_snippets=retrieved_snippets,
            ),
            response_format={"type": "json_object"},
            max_tokens=300,
        )
        evaluation = self._parse_evaluation(
            agent_id=agent_id,
            raw=raw,
            candidate_thesis=candidate_thesis,
            parent_thesis=parent_thesis,
            retrieved_snippets=retrieved_snippets,
        )
        self.state_store.set_evaluation(
            session_id=session_id,
            tree_id=tree_id,
            node_id=candidate_node_id,
            agent_id=agent_id,
            evaluation=evaluation,
        )

    @staticmethod
    def _parse_evaluation(
        *,
        agent_id: AgentId,
        raw: str,
        candidate_thesis: str = "",
        parent_thesis: str = "",
        retrieved_snippets: list[RetrievedSnippet] | None = None,
    ) -> AgentEvaluation:
        parsed = _parse_json_object(raw)
        decision = str(parsed.get("decision", "")).strip().lower()
        if decision not in {"keep", "prune"}:
            raise ValueError("Evaluator decision must be keep or prune")

        rule = str(parsed.get("rule", "")).strip()
        reason = str(parsed.get("reason", "")).strip()
        if not rule or not reason:
            raise ValueError("Evaluator evaluation missing rule or reason")

        evidence_value = parsed.get("evidence_snippet")
        evidence_snippet = str(evidence_value).strip() if evidence_value is not None else None
        if evidence_snippet == "":
            evidence_snippet = None
        evidence_snippet = _validated_evidence_snippet(
            evidence_snippet=evidence_snippet,
            candidate_thesis=candidate_thesis,
            parent_thesis=parent_thesis,
            retrieved_snippets=retrieved_snippets or [],
        )

        words = reason.split()
        if len(words) > 15:
            reason = " ".join(words[:15])

        return AgentEvaluation(
            agent_id=agent_id,
            decision=EvaluationDecision(decision),
            rule=rule,
            evidence_snippet=evidence_snippet,
            reason=reason,
        )


def _parse_json_object(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw.strip())
    except json.JSONDecodeError as exc:
        raise ValueError("LLM returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise ValueError("LLM returned non-object JSON")
    return parsed


def _validated_evidence_snippet(
    *,
    evidence_snippet: str | None,
    candidate_thesis: str,
    parent_thesis: str,
    retrieved_snippets: list[RetrievedSnippet],
) -> str | None:
    if evidence_snippet is None:
        return None

    normalized_snippet = normalize_for_contains(evidence_snippet)
    if not normalized_snippet:
        return None

    if normalized_snippet in normalize_for_contains(candidate_thesis):
        return None
    if parent_thesis and normalized_snippet in normalize_for_contains(parent_thesis):
        return None

    snippet_match = next(
        (
            snippet
            for snippet in retrieved_snippets
            if normalized_snippet in normalize_for_contains(snippet.text)
        ),
        None,
    )
    if snippet_match is None:
        return None

    thesis_terms = meaningful_terms(candidate_thesis)
    snippet_terms = meaningful_terms(evidence_snippet)
    selected_terms = meaningful_terms(snippet_match.text)
    overlap = thesis_terms & snippet_terms

    if len(overlap) >= 2:
        return evidence_snippet
    if len(thesis_terms & selected_terms) >= 4 and len(snippet_terms) >= 6:
        return evidence_snippet
    return None


bonsai_engine = BonsaiEngine()

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.schemas.bonsai import (
    EVALUATOR_MAX_TOKENS,
    STANCE_ALIGNMENT,
    AgentEvaluation,
    AgentId,
    BonsaiGrowthOperation,
    BonsaiTree,
    EvaluationDecision,
    EvaluationStance,
    EvaluatorResult,
    GeneratedChildNode,
    GeneratorResultSchema,
    GeneratorStatus,
)
from app.worldview.bonsai_prompts import (
    build_evaluator_system_prompt,
    build_evaluator_user_prompt,
    build_generator_system_prompt,
    build_generator_user_prompt,
)
from app.worldview.bonsai_retrieval import (
    BonsaiRetrievalService,
    calculate_corpus_resonance,
)
from app.worldview.bonsai_state import BonsaiStateStore, bonsai_state_store
from app.worldview.llm_client import generate_text, json_schema_response_format
from app.worldview.npc_registry import get_npc_registry
from app.worldview.principle_scoring import score_annotation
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
        self.bonsai_retrieval = BonsaiRetrievalService(
            retrieval_store=self.retrieval_store
        )
        self.generator = generator
        self._cultivator_busy: set[tuple[str, str]] = set()
        self._growth_tasks: dict[tuple[str, str], asyncio.Task] = {}

    def start_cultivator_growth(
        self, *, session_id: str, tree_id: str, node_id: str
    ) -> BonsaiTree:
        from app.worldview.cultivator_pool import growth_context, new_growth_operation

        key = (session_id, tree_id)
        tree = self.state_store.get_tree(session_id=session_id, tree_id=tree_id)
        if tree is None:
            raise ValueError("Tree not found")
        existing = tree.growth_operation
        # Repeated requests for the same batch reuse the operation, including a lost response.
        if existing and existing.parent_id == node_id and existing.status != "failed":
            return tree
        if key in self._growth_tasks or key in self._cultivator_busy:
            raise ValueError("Growth already in progress")
        _, _, active = growth_context(
            self, session_id=session_id, tree_id=tree_id, node_id=node_id
        )
        operation = new_growth_operation(node_id, len(active))
        self.state_store.set_growth_operation(
            session_id=session_id, tree_id=tree_id, operation=operation
        )

        async def run():
            try:
                await self.grow_pool(
                    session_id=session_id,
                    tree_id=tree_id,
                    node_id=node_id,
                    operation=operation,
                )
            except (Exception, asyncio.CancelledError) as exc:
                operation.status = "failed"
                operation.error = (
                    str(exc) or "Growth was interrupted. Please retry Grow."
                )
                self.state_store.set_growth_operation(
                    session_id=session_id, tree_id=tree_id, operation=operation
                )
            finally:
                self._growth_tasks.pop(key, None)

        self._growth_tasks[key] = asyncio.create_task(run())
        tree.growth_operation = operation.model_copy(deep=True)
        return tree

    async def grow_pool(
        self,
        *,
        session_id: str,
        tree_id: str,
        node_id: str,
        operation: BonsaiGrowthOperation | None = None,
        on_evaluating: Callable[[], None] | None = None,
    ) -> BonsaiGrowResult:
        from app.worldview.cultivator_pool import grow_candidate_pool

        key = (session_id, tree_id)
        if key in self._cultivator_busy:
            raise ValueError("Growth already in progress")
        self._cultivator_busy.add(key)
        try:
            return await grow_candidate_pool(
                self,
                session_id=session_id,
                tree_id=tree_id,
                node_id=node_id,
                operation=operation,
                on_evaluating=on_evaluating,
            )
        finally:
            self._cultivator_busy.discard(key)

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
        if parent.children_ids:
            raise ValueError("Node has already been expanded")

        generator_result = await self._generate_child_nodes(
            seed_thesis=next(
                node.thesis for node in tree.nodes if node.node_id == tree.root_node_id
            ),
            parent_thesis=parent.thesis,
            depth=parent.depth,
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

    async def evaluate_nodes(
        self, *, session_id: str, tree_id: str, node_ids: list[str]
    ) -> None:
        try:
            await asyncio.gather(
                *[
                    self._evaluate_node(
                        session_id=session_id, tree_id=tree_id, node_id=node_id
                    )
                    for node_id in node_ids
                ]
            )
        except Exception as exc:  # pragma: no cover - defensive logging path
            logger.warning("bonsai_evaluation_failed tree_id=%s error=%s", tree_id, exc)
            self.state_store.mark_evaluation_failed(
                session_id=session_id, tree_id=tree_id, error=str(exc)
            )
            return

        self.state_store.mark_evaluation_complete(
            session_id=session_id, tree_id=tree_id
        )

    async def _generate_child_nodes(
        self,
        *,
        seed_thesis: str,
        parent_thesis: str,
        depth: int,
    ) -> GeneratorResultSchema:
        raw = await self.generator(
            build_generator_system_prompt(),
            build_generator_user_prompt(
                seed_thesis=seed_thesis, parent_thesis=parent_thesis, depth=depth
            ),
            response_format=json_schema_response_format(
                GeneratorResultSchema, name="GeneratorResult"
            ),
            max_tokens=1200,
            operation_name="Generator",
        )
        parsed = _parse_json_object(raw)
        return GeneratorResultSchema.model_validate(parsed)

    async def _evaluate_node(
        self, *, session_id: str, tree_id: str, node_id: str
    ) -> None:
        tree = self.state_store.get_tree(session_id=session_id, tree_id=tree_id)
        if tree is None:
            raise ValueError("Tree not found")

        node = next((item for item in tree.nodes if item.node_id == node_id), None)
        if node is None:
            raise ValueError("Node not found")
        if node.parent_id is None:
            return

        parent = next(
            (item for item in tree.nodes if item.node_id == node.parent_id), None
        )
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
    ) -> AgentEvaluation:
        if parent_evaluation is not None and parent_evaluation.decision in {
            EvaluationDecision.prune,
            EvaluationDecision.skipped,
        }:
            evaluation = AgentEvaluation(
                agent_id=agent_id,
                decision=EvaluationDecision.skipped,
                principle_annotation=None,
                worldview_alignment=None,
                principle_coverage=None,
                reason=f"Branch pruned upstream by {agent_id.capitalize()}.",
            )
            self.state_store.set_evaluation(
                session_id=session_id,
                tree_id=tree_id,
                node_id=candidate_node_id,
                agent_id=agent_id,
                evaluation=evaluation,
            )
            return evaluation

        context = self.prepare_evaluation_context(
            agent_id=agent_id,
            parent_thesis=parent_thesis,
            candidate_thesis=candidate_thesis,
            candidate_bm25_keywords=candidate_bm25_keywords,
        )
        raw = await self.generator(
            build_evaluator_system_prompt(agent_id=agent_id),
            build_evaluator_user_prompt(
                parent_thesis=parent_thesis,
                candidate_thesis=candidate_thesis,
                retrieved_snippets=context["retrieved_snippets"],
            ),
            response_format=json_schema_response_format(
                EvaluatorResult, name="EvaluatorResult"
            ),
            max_tokens=EVALUATOR_MAX_TOKENS,
        )
        evaluation = parse_agent_evaluation(
            agent_id=agent_id,
            raw=raw,
            candidate_thesis=candidate_thesis,
            corpus_resonance=context["corpus_resonance"],
        )
        self.state_store.set_evaluation(
            session_id=session_id,
            tree_id=tree_id,
            node_id=candidate_node_id,
            agent_id=agent_id,
            evaluation=evaluation,
        )
        return evaluation

    def prepare_evaluation_context(
        self,
        *,
        agent_id: AgentId,
        parent_thesis: str,
        candidate_thesis: str,
        candidate_bm25_keywords: list[str],
    ) -> dict:
        """Use identical per-thesis retrieval for individual and batched judgments."""
        profile = get_npc_registry().get(agent_id)
        retrieval_query = " ".join(candidate_bm25_keywords).strip() or candidate_thesis
        retrieved_snippets = self.bonsai_retrieval.retrieve_snippets(
            pack_id=profile.pack_id,
            agent_id=agent_id,
            parent_thesis=parent_thesis,
            candidate_thesis=candidate_thesis,
            retrieval_query=retrieval_query,
        )
        corpus_resonance = calculate_corpus_resonance(
            bm25_keywords=candidate_bm25_keywords,
            snippets=retrieved_snippets,
        )
        return {
            "retrieved_snippets": retrieved_snippets,
            "corpus_resonance": corpus_resonance,
        }


def _parse_json_object(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw.strip())
    except json.JSONDecodeError as exc:
        raise ValueError("LLM returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise ValueError("LLM returned non-object JSON")
    return parsed


def _normalized_quote(value: str) -> str:
    return " ".join(value.casefold().split())


def parse_agent_evaluation(
    *,
    agent_id: AgentId,
    raw: str,
    candidate_thesis: str,
    corpus_resonance: float = 0.0,
) -> AgentEvaluation:
    result = EvaluatorResult.model_validate(_parse_json_object(raw))
    annotation = result.principle_annotation.model_dump()
    principle_score = score_annotation(agent_id, annotation)
    normalized_basis = _normalized_quote(result.candidate_basis)
    corrected = result.stance != EvaluationStance.undecided and (
        not normalized_basis
        or normalized_basis not in _normalized_quote(candidate_thesis)
        or len(result.candidate_basis.split()) > 40
    )
    stance = EvaluationStance.undecided if corrected else result.stance
    if corrected:
        logger.warning(
            "Evaluator returned an ungrounded stance; treating it as undecided"
        )
    return AgentEvaluation(
        agent_id=agent_id,
        decision=(
            EvaluationDecision.prune
            if stance == EvaluationStance.oppose
            else EvaluationDecision.keep
        ),
        stance=stance,
        candidate_basis=(
            result.candidate_basis.strip()
            if not corrected and normalized_basis in _normalized_quote(candidate_thesis)
            else ""
        ),
        grounding_corrected=corrected,
        alignment_score=STANCE_ALIGNMENT[stance],
        principle_annotation=result.principle_annotation,
        worldview_alignment=principle_score["alignment_score"],
        principle_coverage=principle_score["coverage"],
        corpus_resonance=corpus_resonance,
        reason=(
            "No matching thesis quote supplied; judgment left undecided."
            if corrected
            else result.reason
        ),
    )


bonsai_engine = BonsaiEngine()

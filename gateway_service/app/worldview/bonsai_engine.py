from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from app.schemas.bonsai import AgentId, EvaluationAction, EvaluationReceipt
from app.worldview.bonsai_prompts import (
    build_evaluator_system_prompt,
    build_evaluator_user_prompt,
    build_generator_system_prompt,
    build_generator_user_prompt,
)
from app.worldview.bonsai_state import BonsaiStateStore, bonsai_state_store
from app.worldview.llm_client import generate_text
from app.worldview.npc_registry import get_npc_registry
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore
from app.worldview.types import RetrievedChunk

logger = logging.getLogger(__name__)

JsonGenerator = Callable[..., Awaitable[str]]

_QUOTE_MIN_OVERLAP_TERMS = 2
_STOPWORDS = {
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "each",
    "for",
    "from",
    "had",
    "has",
    "have",
    "having",
    "he",
    "her",
    "his",
    "how",
    "in",
    "into",
    "is",
    "it",
    "its",
    "must",
    "not",
    "of",
    "on",
    "or",
    "our",
    "over",
    "own",
    "should",
    "so",
    "such",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "will",
    "with",
}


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
        self.generator = generator

    async def grow(
        self,
        *,
        session_id: str,
        tree_id: str,
        node_id: str,
        schedule_evaluation: bool = True,
    ) -> tuple[list[str], list[str]]:
        tree = self.state_store.get_tree(session_id=session_id, tree_id=tree_id)
        if tree is None:
            raise ValueError("Tree not found")
        parent = next((node for node in tree.nodes if node.node_id == node_id), None)
        if parent is None:
            raise ValueError("Node not found")

        theses = await self._generate_child_theses(parent_thesis=parent.thesis, depth=parent.depth)
        updated_tree, created_ids = self.state_store.add_children(
            session_id=session_id,
            tree_id=tree_id,
            parent_id=node_id,
            theses=theses,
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

        return created_ids, theses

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

    async def _generate_child_theses(self, *, parent_thesis: str, depth: int) -> list[str]:
        raw = await self.generator(
            build_generator_system_prompt(),
            build_generator_user_prompt(parent_thesis=parent_thesis, depth=depth),
            response_format={"type": "json_object"},
            max_tokens=500,
        )
        parsed = _parse_json_object(raw)
        raw_children = parsed.get("children") or parsed.get("theses")
        if not isinstance(raw_children, list):
            raise ValueError("Generator returned invalid children payload")

        theses = [str(item).strip() for item in raw_children if str(item).strip()]
        if len(theses) < 2 or len(theses) > 3:
            raise ValueError("Generator must return 2-3 child theses")
        return theses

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
                parent_receipt=parent.evaluations.cambridge,
                candidate_node_id=node.node_id,
                candidate_thesis=node.thesis,
                agent_id="cambridge",
            ),
            self._evaluate_agent_for_node(
                session_id=session_id,
                tree_id=tree_id,
                parent_thesis=parent.thesis,
                parent_receipt=parent.evaluations.heidelberg,
                candidate_node_id=node.node_id,
                candidate_thesis=node.thesis,
                agent_id="heidelberg",
            ),
        )

    async def _evaluate_agent_for_node(
        self,
        *,
        session_id: str,
        tree_id: str,
        parent_thesis: str,
        parent_receipt: EvaluationReceipt | None,
        candidate_node_id: str,
        candidate_thesis: str,
        agent_id: AgentId,
    ) -> None:
        if parent_receipt is not None and parent_receipt.action in {
            EvaluationAction.prune,
            EvaluationAction.skipped,
        }:
            receipt = EvaluationReceipt(
                agent_id=agent_id,
                action=EvaluationAction.skipped,
                rule_applied=None,
                evidence_quote=None,
                log=f"Branch pruned upstream by {agent_id.capitalize()}.",
            )
            self.state_store.set_evaluation(
                session_id=session_id,
                tree_id=tree_id,
                node_id=candidate_node_id,
                agent_id=agent_id,
                receipt=receipt,
            )
            return

        profile = get_npc_registry().get(agent_id)
        retrieved = self.retrieval_store.retrieve(profile.pack_id, candidate_thesis, k=4)
        raw = await self.generator(
            build_evaluator_system_prompt(agent_id=agent_id),
            build_evaluator_user_prompt(
                parent_thesis=parent_thesis,
                candidate_thesis=candidate_thesis,
                retrieved_chunks=retrieved,
            ),
            response_format={"type": "json_object"},
            max_tokens=300,
        )
        receipt = self._parse_evaluation(
            agent_id=agent_id,
            raw=raw,
            candidate_thesis=candidate_thesis,
            parent_thesis=parent_thesis,
            retrieved_chunks=retrieved,
        )
        self.state_store.set_evaluation(
            session_id=session_id,
            tree_id=tree_id,
            node_id=candidate_node_id,
            agent_id=agent_id,
            receipt=receipt,
        )

    @staticmethod
    def _parse_evaluation(
        *,
        agent_id: AgentId,
        raw: str,
        candidate_thesis: str = "",
        parent_thesis: str = "",
        retrieved_chunks: list[RetrievedChunk] | None = None,
    ) -> EvaluationReceipt:
        parsed = _parse_json_object(raw)
        action = str(parsed.get("action", "")).strip().lower()
        if action not in {"keep", "prune"}:
            raise ValueError("Evaluator action must be keep or prune")

        rule_applied = str(parsed.get("rule_applied", "")).strip()
        log = str(parsed.get("log", "")).strip()
        if not rule_applied or not log:
            raise ValueError("Evaluator receipt missing rule_applied or log")

        evidence_value = parsed.get("evidence_quote")
        evidence_quote = str(evidence_value).strip() if evidence_value is not None else None
        if evidence_quote == "":
            evidence_quote = None
        evidence_quote = _validated_evidence_quote(
            evidence_quote=evidence_quote,
            candidate_thesis=candidate_thesis,
            parent_thesis=parent_thesis,
            retrieved_chunks=retrieved_chunks or [],
        )

        words = log.split()
        if len(words) > 15:
            log = " ".join(words[:15])

        return EvaluationReceipt(
            agent_id=agent_id,
            action=EvaluationAction(action),
            rule_applied=rule_applied,
            evidence_quote=evidence_quote,
            log=log,
        )


def _parse_json_object(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw.strip())
    except json.JSONDecodeError as exc:
        raise ValueError("LLM returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise ValueError("LLM returned non-object JSON")
    return parsed


def _validated_evidence_quote(
    *,
    evidence_quote: str | None,
    candidate_thesis: str,
    parent_thesis: str,
    retrieved_chunks: list[RetrievedChunk],
) -> str | None:
    if evidence_quote is None:
        return None

    normalized_quote = _normalize_for_contains(evidence_quote)
    if not normalized_quote:
        return None

    if normalized_quote in _normalize_for_contains(candidate_thesis):
        return None
    if parent_thesis and normalized_quote in _normalize_for_contains(parent_thesis):
        return None

    chunk_match = next(
        (
            chunk
            for chunk in retrieved_chunks
            if normalized_quote in _normalize_for_contains(chunk.text)
        ),
        None,
    )
    if chunk_match is None:
        return None

    thesis_terms = _meaningful_terms(candidate_thesis)
    quote_terms = _meaningful_terms(evidence_quote)
    chunk_terms = _meaningful_terms(chunk_match.text)
    overlap = thesis_terms & quote_terms

    # Short random snippets from retrieved chunks often share only one generic word.
    # Keep them only when the quote is clearly anchored in the candidate's vocabulary,
    # or when the whole retrieved chunk strongly overlaps the candidate.
    if len(overlap) >= _QUOTE_MIN_OVERLAP_TERMS:
        return evidence_quote
    if len(thesis_terms & chunk_terms) >= 4 and len(quote_terms) >= 6:
        return evidence_quote
    return None


def _normalize_for_contains(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9']+", value.lower()))


def _meaningful_terms(value: str) -> set[str]:
    terms: set[str] = set()
    for raw in re.findall(r"[a-z0-9']+", value.lower()):
        term = _stem_lightly(raw)
        if len(term) >= 4 and term not in _STOPWORDS:
            terms.add(term)
    return terms


def _stem_lightly(term: str) -> str:
    if len(term) > 5 and term.endswith("ies"):
        return f"{term[:-3]}y"
    if len(term) > 5 and term.endswith("ing"):
        return term[:-3]
    if len(term) > 4 and term.endswith("ed"):
        return term[:-2]
    if len(term) > 4 and term.endswith("s"):
        return term[:-1]
    return term


bonsai_engine = BonsaiEngine()

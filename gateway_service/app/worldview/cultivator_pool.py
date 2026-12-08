"""Prepare a Cultivator batch off-tree, then publish three evaluated children."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from app.schemas.bonsai import (
    AgentEvaluation,
    BonsaiEvaluationStatus,
    BonsaiGrowthOperation,
    EvaluationDecision,
    GeneratedChildNode,
    GeneratorStatus,
    NodeEvaluations,
)
from app.worldview.batch_evaluation import (
    BATCH_EVALUATOR_MAX_TOKENS,
    BatchEvaluatorResult,
    batch_user_prompt,
    parse_batch_evaluations,
)
from app.worldview.bonsai_prompts import build_evaluator_system_prompt
from app.worldview.candidate_pool import (
    AGENTS,
    GENERATOR_CONTRASTS,
    GENERATOR_INSTRUCTION,
    GENERATOR_TOKENS,
    Candidate,
    Pool,
    normalized,
    select_candidates,
)
from app.worldview.llm_client import json_schema_response_format
from pydantic import Field, field_validator

PROFILES = json.loads(Path(__file__).with_name("cultivator_profiles.json").read_text())
POSITIONS = {"develop": "supports", "challenge": "challenges", "boundary": "qualifies"}


class CultivatorCandidate(Candidate):
    new_contribution: str = Field(min_length=1, max_length=180)
    bm25_keywords: list[str] = Field(min_length=3, max_length=5)

    @field_validator("bm25_keywords")
    @classmethod
    def keywords(cls, value):
        return GeneratedChildNode.validate_bm25_keywords(value)


class CultivatorPool(Pool):
    candidates: list[CultivatorCandidate] = Field(min_length=6, max_length=6)


def growth_context(engine, *, session_id: str, tree_id: str, node_id: str):
    store = engine.state_store
    tree = store.get_tree(session_id=session_id, tree_id=tree_id)
    if tree is None:
        raise ValueError("Tree not found")
    parent = next((n for n in tree.nodes if n.node_id == node_id), None)
    if parent is None:
        raise ValueError("Node not found")
    if parent.children_ids:
        raise ValueError("Node has already been expanded")
    if tree.evaluation_status in {
        BonsaiEvaluationStatus.evaluating,
        BonsaiEvaluationStatus.failed,
    }:
        raise ValueError("Tree not ready for growth")
    active = [
        a
        for a in AGENTS
        if parent.parent_id is None
        or (
            (e := getattr(parent.evaluations, a)) is not None
            and e.decision == EvaluationDecision.keep
        )
    ]
    if not active or (
        parent.parent_id is not None
        and any(getattr(parent.evaluations, a) is None for a in AGENTS)
    ):
        raise ValueError("Node not ready: select a kept leaf")
    return tree, parent, active


def new_growth_operation(parent_id: str, agent_count: int) -> BonsaiGrowthOperation:
    return BonsaiGrowthOperation(
        operation_id=uuid4().hex,
        parent_id=parent_id,
        node_ids=[f"node_{uuid4().hex}" for _ in range(3)],
        total=agent_count,
    )


async def grow_candidate_pool(
    engine,
    *,
    session_id: str,
    tree_id: str,
    node_id: str,
    operation=None,
    on_evaluating: Callable[[], None] | None = None,
):
    from app.worldview.bonsai_engine import BonsaiGrowResult

    store = engine.state_store
    tree, parent, active = growth_context(
        engine, session_id=session_id, tree_id=tree_id, node_id=node_id
    )
    if operation is None:
        operation = new_growth_operation(node_id, len(active))

    seed = next(n.thesis for n in tree.nodes if n.node_id == tree.root_node_id)
    system = GENERATOR_INSTRUCTION.replace(
        "within 200 characters", "within 180 characters"
    )
    system += "\n" + GENERATOR_CONTRASTS + "\nNPC profiles:\n" + json.dumps(PROFILES)
    system += "\nAlso supply 3 to 5 short bm25_keywords per candidate for historical context. Keep the original seed's question in view as you develop the selected parent."
    record = {
        "run_id": operation.operation_id,
        "parent_id": node_id,
        "status": "preparing",
        "profile_sha256": hashlib.sha256(
            json.dumps(PROFILES, sort_keys=True).encode()
        ).hexdigest(),
        "generator_calls": 0,
        "evaluator_calls": 0,
        "selected_evaluations": 0,
        "evaluation_mode": "npc_batch",
        "agent_seconds": {},
        "batch_raw": {},
        "candidates": [],
        "selected_node_ids": [],
    }

    def save():
        store.record_candidate_pool(
            session_id=session_id, tree_id=tree_id, record=record
        )
        store.set_growth_operation(
            session_id=session_id, tree_id=tree_id, operation=operation
        )

    try:
        record["generator_calls"] = 1
        save()
        generation_started = perf_counter()
        raw = await engine.generator(
            system,
            json.dumps({"seed": seed, "parent": parent.thesis, "depth": parent.depth}),
            response_format=json_schema_response_format(CultivatorPool),
            max_tokens=GENERATOR_TOKENS,
            operation_name="Candidate pool",
            max_retries=0,
        )
        record["generation_raw"] = raw
        record["generation_seconds"] = perf_counter() - generation_started
        save()
        pool = CultivatorPool.model_validate_json(raw)
        if any(
            normalized(c.thesis) == normalized(parent.thesis) for c in pool.candidates
        ):
            raise ValueError("A candidate repeats the parent")
        rows = [
            {"id": str(i), **c.model_dump(), "evaluations": {}, "errors": {}}
            for i, c in enumerate(pool.candidates)
        ]
        record["candidates"] = rows
        operation.status = "evaluating"
        operation.agent_status = {
            a: "evaluating" if a in active else "skipped" for a in AGENTS
        }
        save()
        if on_evaluating is not None:
            on_evaluating()

        async def evaluate(agent):
            if agent not in active:
                for row in rows:
                    row["evaluations"][agent] = AgentEvaluation(
                        agent_id=agent,
                        decision="skipped",
                        principle_annotation=None,
                        worldview_alignment=None,
                        principle_coverage=None,
                        reason=f"Branch pruned upstream by {agent.capitalize()}.",
                    ).model_dump(mode="json")
                save()
                return
            started = perf_counter()
            try:
                inputs = []
                for row in rows:
                    context = engine.prepare_evaluation_context(
                        agent_id=agent,
                        parent_thesis=parent.thesis,
                        candidate_thesis=row["thesis"],
                        candidate_bm25_keywords=row["bm25_keywords"],
                    )
                    context["retrieved_snippets"] = [
                        asdict(snippet) for snippet in context["retrieved_snippets"]
                    ]
                    row.setdefault("evaluation_inputs", {})[agent] = context
                    inputs.append({"id": row["id"], "thesis": row["thesis"], **context})
                record["evaluator_calls"] += 1
                save()
                raw = await engine.generator(
                    build_evaluator_system_prompt(
                        agent_id=agent, profile=PROFILES[agent], batch=True
                    ),
                    batch_user_prompt(inputs, parent_thesis=parent.thesis),
                    response_format=json_schema_response_format(BatchEvaluatorResult),
                    max_tokens=BATCH_EVALUATOR_MAX_TOKENS,
                    max_retries=0,
                    operation_name="NPC batch evaluation",
                )
                record["batch_raw"][agent] = raw
                evaluations = parse_batch_evaluations(
                    raw=raw, agent_id=agent, inputs=inputs
                )
                for row in rows:
                    row["evaluations"][agent] = evaluations[row["id"]].model_dump(
                        mode="json"
                    )
                operation.agent_status[agent] = "complete"
            except Exception as exc:
                for row in rows:
                    row["errors"][agent] = str(exc)
                operation.agent_status[agent] = "failed"
            finally:
                record["agent_seconds"][agent] = perf_counter() - started
                operation.completed += 1
                save()

        evaluation_started = perf_counter()
        await asyncio.gather(*(evaluate(agent) for agent in AGENTS))
        record["evaluation_seconds"] = perf_counter() - evaluation_started
        if any(row["errors"] for row in rows):
            raise ValueError(
                "Candidate evaluation failed; no branches added. Please retry Grow."
            )
        selection = select_candidates(rows)
        record["selection"] = selection
        if not selection["selected_ids"]:
            raise ValueError(
                "No reliable candidate for every role; no branches added. Please retry Grow."
            )
        chosen = [
            next(r for r in rows if r["id"] == cid) for cid in selection["selected_ids"]
        ]
        children = [
            GeneratedChildNode(
                debate_position=POSITIONS[r["role"]],
                new_contribution=r["new_contribution"],
                display_text=r["thesis"],
                bm25_keywords=r["bm25_keywords"],
            )
            for r in chosen
        ]
        evaluations = [NodeEvaluations.model_validate(r["evaluations"]) for r in chosen]
        updated, ids = store.add_children(
            session_id=session_id,
            tree_id=tree_id,
            parent_id=node_id,
            child_nodes=children,
            evaluations=evaluations,
            node_ids=operation.node_ids,
        )
        if updated is None:
            raise ValueError("Tree not found")
        record.update(
            status="committed",
            selected_node_ids=ids,
            selected_evaluations=3 * len(active),
        )
        operation.status = "complete"
        return BonsaiGrowResult(
            created_node_ids=ids, child_nodes=children, status=GeneratorStatus.success
        )
    except BaseException as exc:
        record.update(status="failed", error=str(exc) or type(exc).__name__)
        operation.status = "failed"
        operation.error = (
            "Growth was interrupted. Please retry Grow."
            if isinstance(exc, asyncio.CancelledError)
            else str(exc)
        )
        raise
    finally:
        save()

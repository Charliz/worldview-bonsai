import asyncio
import json
import unittest
from unittest.mock import patch

from app.schemas.bonsai import AgentEvaluation
from app.schemas.bonsai_experiment import BonsaiExperimentCreateRequest
from app.worldview.batch_evaluation import BATCH_EVALUATOR_MAX_TOKENS
from app.worldview.bonsai_engine import BonsaiEngine
from app.worldview.bonsai_experiment import BonsaiExperimentRunner
from app.worldview.bonsai_experiment_state import BonsaiExperimentStateStore
from app.worldview.bonsai_metrics import analyze_bonsai_tree
from app.worldview.bonsai_retrieval import RetrievedSnippet
from app.worldview.bonsai_state import BonsaiStateStore
from app.worldview.cultivator_pool import PROFILES
from principle_fixtures import empty_annotation, principle_fields


class EmptyRetrieval:
    def retrieve(self, pack_id, query, k):
        return []


class TestCultivatorPool(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = BonsaiStateStore()
        self.tree = self.store.create_tree(
            session_id="s", seed_thesis="Free study matters."
        )
        self.calls = []
        self.bad = False
        self.ungrounded = False
        self.engine = BonsaiEngine(
            state_store=self.store,
            retrieval_store=EmptyRetrieval(),
            generator=self.generate,
        )

    async def generate(self, system, user, **kwargs):
        self.calls.append((system, user, kwargs))
        self.assertEqual(kwargs["max_retries"], 0)
        if kwargs["response_format"]["json_schema"]["name"] == "CultivatorPool":
            self.assertIn("compact JSON without indentation", system)
            self.assertIn("ideally 3-8 words, rather than a full sentence", system)
            self.assertIn(
                PROFILES["cambridge"],
                json.loads(
                    system.split("NPC profiles:\n")[1].split("\nAlso supply")[0]
                )["cambridge"],
            )
            depth = json.loads(user)["depth"]
            return json.dumps(
                {
                    "candidates": [
                        dict(
                            role=role,
                            thesis=f"{role} idea {i} at depth {depth}.",
                            new_contribution=f"Contribution {role} {i}",
                            bm25_keywords=["study", "freedom", "standards"],
                        )
                        for role in ("develop", "challenge", "boundary")
                        for i in range(2)
                    ]
                }
            )
        if self.bad:
            raise ValueError("Offline evaluator failure")
        self.assertNotIn("Contribution", user)
        agent = (
            "cambridge" if system.startswith("You are the Cambridge") else "heidelberg"
        )
        self.assertIn(PROFILES[agent], system)
        self.assertEqual(kwargs["max_tokens"], BATCH_EVALUATOR_MAX_TOKENS)

        def annotation(item):
            result = empty_annotation(agent)
            result["readings"][next(iter(result["readings"]))] = 1
            return result

        return json.dumps(
            {
                "evaluations": [
                    {
                        "candidate_id": item["candidate_id"],
                        "stance": "support",
                        "candidate_basis": (
                            "wrong quote" if self.ungrounded else item["thesis"]
                        ),
                        "reason": "This agrees with my priorities.",
                        "principle_annotation": annotation(item),
                    }
                    for item in json.loads(user)["candidates"]
                ]
            }
        )

    async def grow(self, node=None):
        return await self.engine.grow_pool(
            session_id="s",
            tree_id=self.tree.tree_id,
            node_id=node or self.tree.root_node_id,
        )

    async def test_experiment_budget_counts_published_children_only(self):
        runner = BonsaiExperimentRunner(
            experiment_store=BonsaiExperimentStateStore(),
            tree_store=self.store,
            engine=self.engine,
        )
        experiment = runner.create_experiment(
            session_id="s",
            request=BonsaiExperimentCreateRequest(
                seed_thesis="Free study matters.",
                policy="tension_first",
                node_budget=12,
            ),
        )
        key = dict(session_id="s", experiment_id=experiment.experiment_id)
        await runner.run_experiment(**key)
        result = runner.get_experiment(**key)
        tree = self.store.get_tree(session_id="s", tree_id=experiment.tree_id)
        self.assertEqual(result.status, "complete", result)
        self.assertEqual(result.generated_node_count, 12)
        self.assertEqual(len(self.calls), 12)
        self.assertEqual(len(tree.candidate_pool_runs), 4)
        self.assertEqual(len(result.trace), 4)
        for step, pool in zip(result.trace, tree.candidate_pool_runs):
            self.assertEqual(len(pool["candidates"]), 6)
            self.assertEqual(len(step.created_node_ids), 3)
            self.assertEqual(step.created_node_ids, pool["selected_node_ids"])
        self.assertEqual(result.trace[-1].tree_metrics.total_llm_calls, 12)

    def current(self):
        return self.store.get_tree(session_id="s", tree_id=self.tree.tree_id)

    def start(self, node=None):
        return self.engine.start_cultivator_growth(
            session_id="s",
            tree_id=self.tree.tree_id,
            node_id=node or self.tree.root_node_id,
        )

    async def finish(self):
        await self.engine._growth_tasks[("s", self.tree.tree_id)]

    async def test_background_returns_before_generation_and_reuses_ids(self):
        release = asyncio.Event()
        started = asyncio.Event()

        async def delayed(*args, **kwargs):
            started.set()
            await release.wait()
            return await self.generate(*args, **kwargs)

        self.engine.generator = delayed
        initial = self.start()
        operation = initial.growth_operation
        self.assertEqual(operation.status, "generating")
        self.assertEqual(len(initial.nodes), 1)
        self.assertEqual(self.calls, [])
        await started.wait()
        repeated = self.start()
        self.assertEqual(repeated.growth_operation.operation_id, operation.operation_id)
        self.assertEqual(len(self.engine._growth_tasks), 1)
        with self.assertRaisesRegex(ValueError, "in progress"):
            self.start("other")
        release.set()
        await self.finish()
        tree = self.current()
        self.assertEqual(tree.growth_operation.status, "complete")
        self.assertEqual(tree.growth_operation.completed, 2)
        self.assertEqual(tree.nodes[0].children_ids, operation.node_ids)
        self.assertEqual(
            self.start().growth_operation.operation_id, operation.operation_id
        )
        self.assertEqual(len(self.calls), 3)
        for node in tree.nodes[1:]:
            for evaluation in (node.evaluations.cambridge, node.evaluations.heidelberg):
                self.assertGreater(evaluation.worldview_alignment, 0.5)
                self.assertGreater(evaluation.principle_coverage, 0)
        self.assertGreaterEqual(tree.candidate_pool_runs[0]["generation_seconds"], 0)
        self.assertGreaterEqual(tree.candidate_pool_runs[0]["evaluation_seconds"], 0)

    async def test_background_failure_and_retry(self):
        self.bad = True
        first = self.start().growth_operation
        await self.finish()
        self.assertEqual(self.current().growth_operation.status, "failed")
        self.assertIn("retry Grow", self.current().growth_operation.error)
        self.assertEqual(len(self.current().nodes), 1)
        self.bad = False
        second = self.start().growth_operation
        self.assertNotEqual(first.operation_id, second.operation_id)
        self.assertNotEqual(first.node_ids, second.node_ids)
        await self.finish()
        self.assertEqual(self.current().growth_operation.status, "complete")
        self.assertEqual(len(self.current().nodes), 4)

    async def test_shared_retrieval_is_sent_once_per_npc_and_saved_as_data(self):
        snippet = RetrievedSnippet(
            snippet_id="s1",
            chunk_id="c1",
            pack_id="pack",
            source_id="book",
            text="A source passage about study and freedom.",
            chunk_score=1,
            snippet_score=0.8,
            overlap_terms=("study", "freedom"),
        )
        with patch.object(
            self.engine.bonsai_retrieval, "retrieve_snippets", return_value=[snippet]
        ):
            await self.grow()
        self.assertEqual(len(self.calls), 3)
        for _, raw, _ in self.calls[1:]:
            payload = json.loads(raw)
            self.assertEqual(payload["parent_thesis"], "Free study matters.")
            self.assertEqual(len(payload["snippets"]), 1)
            self.assertEqual(raw.count(snippet.text), 1)
            self.assertEqual(len(payload["candidates"]), 6)
            for candidate in payload["candidates"]:
                self.assertEqual(candidate["snippets"], [{"id": "S1", "score": 0.8}])
        saved = json.loads(self.current().model_dump_json())["candidate_pool_runs"][0]
        for candidate in saved["candidates"]:
            for context in candidate["evaluation_inputs"].values():
                self.assertEqual(context["retrieved_snippets"][0]["text"], snippet.text)
                self.assertNotIn("prompt", context)

    async def test_background_generation_failure_leaves_no_nodes(self):
        async def broken(*args, **kwargs):
            raise ValueError("Offline generator failure")

        self.engine.generator = broken
        self.start()
        await self.finish()
        self.assertEqual(self.current().growth_operation.status, "failed")
        self.assertEqual(self.current().growth_operation.completed, 0)
        self.assertEqual(len(self.current().nodes), 1)
        self.assertEqual(self.current().evaluation_status, "idle")

    async def test_two_batches_run_concurrently_and_report_each_npc(self):
        release = {agent: asyncio.Event() for agent in ("cambridge", "heidelberg")}
        both_started = asyncio.Event()
        cambridge_finished = asyncio.Event()
        active = 0
        peak = 0
        agents = set()

        async def delayed(system, user, **kwargs):
            nonlocal active, peak
            if kwargs["response_format"]["json_schema"]["name"] == "CultivatorPool":
                return await self.generate(system, user, **kwargs)
            active += 1
            peak = max(peak, active)
            agent = (
                "cambridge"
                if system.startswith("You are the Cambridge")
                else "heidelberg"
            )
            agents.add(agent)
            if active == 2:
                both_started.set()
            await release[agent].wait()
            try:
                return await self.generate(system, user, **kwargs)
            finally:
                active -= 1
                if agent == "cambridge":
                    cambridge_finished.set()

        self.engine.generator = delayed
        self.start()
        await asyncio.wait_for(both_started.wait(), 2)
        self.assertEqual(agents, {"cambridge", "heidelberg"})
        self.assertEqual(self.current().growth_operation.status, "evaluating")
        self.assertEqual(self.current().growth_operation.completed, 0)
        self.assertEqual(self.current().growth_operation.total, 2)
        self.assertEqual(len(self.current().nodes), 1)
        release["cambridge"].set()
        await asyncio.wait_for(cambridge_finished.wait(), 2)
        self.assertEqual(
            self.current().growth_operation.agent_status,
            {"cambridge": "complete", "heidelberg": "evaluating"},
        )
        self.assertEqual(self.current().growth_operation.completed, 1)
        self.assertEqual(len(self.current().nodes), 1)
        release["heidelberg"].set()
        await self.finish()
        self.assertEqual(peak, 2)
        self.assertEqual(self.current().growth_operation.completed, 2)

    async def test_background_cancellation_is_retryable(self):
        started = asyncio.Event()

        async def blocked(*args, **kwargs):
            started.set()
            await asyncio.Event().wait()

        self.engine.generator = blocked
        self.start()
        await started.wait()
        task = self.engine._growth_tasks[("s", self.tree.tree_id)]
        task.cancel()
        await task
        self.assertEqual(self.current().growth_operation.status, "failed")
        self.assertFalse(self.engine._growth_tasks)
        self.engine.generator = self.generate
        self.start()
        await self.finish()
        self.assertEqual(self.current().growth_operation.status, "complete")

    async def test_atomic_children_reuse_evaluations_and_count_full_pool(self):
        result = await self.grow()
        tree = self.current()
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(len(tree.nodes), 4)
        self.assertEqual(tree.evaluation_status, "complete")
        self.assertEqual(
            {n.debate_position for n in tree.nodes[1:]},
            {"supports", "challenges", "qualifies"},
        )
        self.assertTrue(
            all(
                n.evaluations.cambridge is not None
                and n.evaluations.heidelberg is not None
                for n in tree.nodes[1:]
            )
        )
        self.assertEqual(len(tree.candidate_pool_runs[0]["candidates"]), 6)
        self.assertEqual(
            tree.candidate_pool_runs[0]["selected_node_ids"], result.created_node_ids
        )
        self.assertEqual(analyze_bonsai_tree(tree).tree_metrics.total_llm_calls, 3)
        with self.assertRaisesRegex(ValueError, "already"):
            await self.grow()
        self.assertEqual(len(self.calls), 3)

    async def test_failed_batch_keeps_tree_retryable_and_counts_spend(self):
        self.bad = True
        with self.assertRaisesRegex(ValueError, "evaluation failed"):
            await self.grow()
        self.assertEqual(len(self.current().nodes), 1)
        self.assertEqual(self.current().evaluation_status, "idle")
        self.assertEqual(
            analyze_bonsai_tree(self.current()).tree_metrics.total_llm_calls, 3
        )
        self.bad = False
        await self.grow()
        self.assertEqual(
            analyze_bonsai_tree(self.current()).tree_metrics.total_llm_calls, 6
        )

    async def test_pruned_agent_is_skipped_without_extra_calls(self):
        first = await self.grow()
        parent = first.created_node_ids[0]
        self.store.set_evaluation(
            session_id="s",
            tree_id=self.tree.tree_id,
            node_id=parent,
            agent_id="heidelberg",
            evaluation=AgentEvaluation(
                agent_id="heidelberg",
                stance="oppose",
                **principle_fields("heidelberg"),
                decision="prune",
                alignment_score=-1,
                corpus_resonance=0,
                candidate_basis="develop",
                reason="Opposed",
            ),
        )
        operation = self.start(parent).growth_operation
        await self.finish()
        self.assertEqual(self.current().growth_operation.total, 1)
        self.assertEqual(self.current().growth_operation.completed, 1)
        self.assertEqual(
            self.current().growth_operation.agent_status["heidelberg"], "skipped"
        )
        self.assertEqual(len(self.calls), 5)
        for node in self.current().nodes:
            if node.node_id in operation.node_ids:
                self.assertEqual(node.evaluations.heidelberg.decision, "skipped")
                self.assertEqual(node.evaluations.cambridge.stance, "support")
        self.assertEqual(
            analyze_bonsai_tree(self.current()).tree_metrics.total_llm_calls, 5
        )

    async def test_missing_reliable_role_never_adds_partial_children(self):
        self.ungrounded = True
        with self.assertRaisesRegex(ValueError, "No reliable candidate"):
            await self.grow()
        self.assertEqual(len(self.current().nodes), 1)
        self.assertEqual(
            self.current().candidate_pool_runs[0]["selection"]["missing_roles"],
            ["develop", "challenge", "boundary"],
        )

    async def test_concurrent_growth_rejected_and_cancel_releases_guard(self):
        started = asyncio.Event()

        async def blocked(*args, **kwargs):
            started.set()
            await asyncio.Event().wait()

        self.engine.generator = blocked
        task = asyncio.create_task(self.grow())
        await started.wait()
        with self.assertRaisesRegex(ValueError, "in progress"):
            await self.grow()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(len(self.current().nodes), 1)
        self.engine.generator = self.generate
        await self.grow()

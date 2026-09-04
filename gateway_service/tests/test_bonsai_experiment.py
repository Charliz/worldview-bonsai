import sys
import unittest
from pathlib import Path

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import (
    AgentEvaluation,
    AgentRuleScore,
    EvaluationDecision,
    GeneratedChildNode,
    GeneratorStatus,
)
from app.schemas.bonsai_analysis import BonsaiSearchPolicy
from app.schemas.bonsai_experiment import (
    BonsaiExperimentCreateRequest,
    BonsaiExperimentStatus,
    BonsaiExperimentStopReason,
)
from app.worldview.bonsai_engine import BonsaiGrowResult
from app.worldview.bonsai_experiment import BonsaiExperimentRunner
from app.worldview.bonsai_experiment_state import BonsaiExperimentStateStore
from app.worldview.bonsai_state import BonsaiStateStore


AGENT_RULES = {
    "cambridge": [
        "Empirical_Verification",
        "Logical_Sequencing",
        "Semantic_Precision",
    ],
    "heidelberg": [
        "Systemic_Unity",
        "Teleological_Purpose",
        "Anti_Reductionism",
    ],
}


def evaluation(agent_id: str, scores: tuple[int, int, int]) -> AgentEvaluation:
    rule_scores = [
        AgentRuleScore(rule=rule, score=score, reason=f"{rule} receives score {score}.")
        for rule, score in zip(AGENT_RULES[agent_id], scores)
    ]
    return AgentEvaluation(
        agent_id=agent_id,
        decision=EvaluationDecision.prune if -1 in scores else EvaluationDecision.keep,
        alignment_score=round(sum(scores) / len(scores), 6),
        rule_scores=rule_scores,
        corpus_resonance=0.5,
        reason="Controlled experiment evaluation.",
    )


class FakeExperimentEngine:
    def __init__(
        self,
        tree_store: BonsaiStateStore,
        *,
        prune_all: bool = False,
        prune_on_evaluation_calls: set[int] | None = None,
        fail_evaluation: bool = False,
        anachronism_error: bool = False,
    ) -> None:
        self.tree_store = tree_store
        self.prune_all = prune_all
        self.prune_on_evaluation_calls = prune_on_evaluation_calls or set()
        self.fail_evaluation = fail_evaluation
        self.anachronism_error = anachronism_error
        self.grow_calls: list[dict] = []
        self.evaluation_calls: list[list[str]] = []

    async def grow(self, **kwargs) -> BonsaiGrowResult:
        self.grow_calls.append(kwargs)
        if self.anachronism_error:
            return BonsaiGrowResult(
                created_node_ids=[],
                child_nodes=[],
                status=GeneratorStatus.anachronism_error,
                error_message="Reframe the seed around communication or public discourse.",
            )

        call_number = len(self.grow_calls)
        children = [
            GeneratedChildNode(
                branch_role=("mechanism", "consequence", "countercondition")[index - 1],
                new_contribution=f"Branch {call_number}.{index} adds a distinct idea.",
                display_text=f"Branch {call_number}.{index} develops historical education.",
                bm25_keywords=[
                    "historical education",
                    f"branch {index}",
                    "public discipline",
                ],
            )
            for index in range(1, 4)
        ]
        _, created_ids = self.tree_store.add_children(
            session_id=kwargs["session_id"],
            tree_id=kwargs["tree_id"],
            parent_id=kwargs["node_id"],
            child_nodes=children,
        )
        return BonsaiGrowResult(
            created_node_ids=created_ids,
            child_nodes=children,
            status=GeneratorStatus.success,
        )

    async def evaluate_nodes(
        self, *, session_id: str, tree_id: str, node_ids: list[str]
    ) -> None:
        self.evaluation_calls.append(node_ids)
        if self.fail_evaluation:
            self.tree_store.mark_evaluation_failed(
                session_id=session_id,
                tree_id=tree_id,
                error="Evaluator unavailable",
            )
            return

        for node_id in node_ids:
            should_prune = (
                self.prune_all
                or len(self.evaluation_calls) in self.prune_on_evaluation_calls
            )
            self.tree_store.set_evaluation(
                session_id=session_id,
                tree_id=tree_id,
                node_id=node_id,
                agent_id="cambridge",
                evaluation=evaluation(
                    "cambridge",
                    (-1, 0, 0) if should_prune else (1, 0, 1),
                ),
            )
            self.tree_store.set_evaluation(
                session_id=session_id,
                tree_id=tree_id,
                node_id=node_id,
                agent_id="heidelberg",
                evaluation=evaluation("heidelberg", (1, 0, 1)),
            )
        self.tree_store.mark_evaluation_complete(session_id=session_id, tree_id=tree_id)


class TestBonsaiExperimentRunner(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.tree_store = BonsaiStateStore()
        self.experiment_store = BonsaiExperimentStateStore()

    async def test_runner_uses_budget_and_records_replayable_trace(self) -> None:
        engine = FakeExperimentEngine(self.tree_store)
        runner = self._runner(engine)
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(policy="breadth_first", node_budget=6),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        completed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert completed is not None
        self.assertEqual(completed.status, BonsaiExperimentStatus.complete)
        self.assertEqual(
            completed.stop_reason, BonsaiExperimentStopReason.budget_exhausted
        )
        self.assertEqual(completed.generated_node_count, 6)
        self.assertEqual(len(completed.trace), 2)
        self.assertEqual([step.step_index for step in completed.trace], [1, 2])
        self.assertEqual(
            completed.trace[0].selection.node_id, self._root_id(completed.tree_id)
        )
        self.assertEqual(len(completed.trace[0].created_node_ids), 3)
        self.assertEqual(len(completed.trace[0].created_nodes), 3)
        self.assertTrue(
            all(
                node.evaluations.cambridge is not None
                for node in completed.trace[0].created_nodes
            )
        )
        self.assertEqual(completed.trace[1].tree_metrics.generated_node_count, 6)
        self.assertIsNotNone(completed.final_analysis)
        self.assertTrue(
            all(call["schedule_evaluation"] is False for call in engine.grow_calls)
        )
        self.assertEqual(len(engine.grow_calls), 2)
        self.assertEqual(len(engine.evaluation_calls), 2)
        self.assertIsNotNone(completed.next_choice)

    async def test_runner_stops_when_master_frontier_is_exhausted(self) -> None:
        engine = FakeExperimentEngine(self.tree_store, prune_all=True)
        runner = self._runner(engine)
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(policy="tension_first", node_budget=6),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        completed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert completed is not None
        self.assertEqual(completed.status, BonsaiExperimentStatus.complete)
        self.assertEqual(
            completed.stop_reason, BonsaiExperimentStopReason.frontier_exhausted
        )
        self.assertEqual(completed.generated_node_count, 3)
        self.assertEqual(len(completed.trace), 1)
        self.assertEqual(len(engine.grow_calls), 1)
        self.assertIsNone(completed.next_choice)

    async def test_trace_keeps_policy_selection_reason_and_scores(self) -> None:
        runner = self._runner(FakeExperimentEngine(self.tree_store))
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(policy="consensus_first", node_budget=6),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        completed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert completed is not None
        ranked_selection = completed.trace[1].selection
        self.assertEqual(ranked_selection.policy, BonsaiSearchPolicy.consensus_first)
        self.assertIn("strongest shared alignment", ranked_selection.reason)
        self.assertIsNotNone(ranked_selection.priority_score)
        self.assertIsNotNone(ranked_selection.components)

    async def test_greedy_tension_follows_one_parent_child_lineage(self) -> None:
        engine = FakeExperimentEngine(self.tree_store)
        runner = self._runner(engine)
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(policy="greedy_tension", node_budget=9),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        completed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert completed is not None
        tree = self.tree_store.get_tree(session_id="s1", tree_id=completed.tree_id)
        assert tree is not None
        nodes_by_id = {node.node_id: node for node in tree.nodes}
        selected_ids = [step.selection.node_id for step in completed.trace]

        self.assertEqual(completed.status, BonsaiExperimentStatus.complete)
        self.assertEqual(
            completed.stop_reason, BonsaiExperimentStopReason.budget_exhausted
        )
        self.assertEqual(len(selected_ids), 3)
        self.assertEqual(nodes_by_id[selected_ids[1]].parent_id, selected_ids[0])
        self.assertEqual(nodes_by_id[selected_ids[2]].parent_id, selected_ids[1])
        self.assertEqual(
            completed.trace[1].selection.policy,
            BonsaiSearchPolicy.greedy_tension,
        )
        next_choice = completed.next_choice
        assert next_choice is not None and next_choice.node_id is not None
        self.assertEqual(
            nodes_by_id[next_choice.node_id].parent_id,
            selected_ids[-1],
        )
        self.assertEqual(len(next_choice.ranked_candidates), 3)
        self.assertEqual(len(engine.grow_calls), 3)
        self.assertEqual(len(engine.evaluation_calls), 3)

    async def test_greedy_tension_stops_without_backtracking_to_siblings(self) -> None:
        engine = FakeExperimentEngine(
            self.tree_store,
            prune_on_evaluation_calls={2},
        )
        runner = self._runner(engine)
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(policy="greedy_tension", node_budget=9),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        completed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert completed is not None
        tree = self.tree_store.get_tree(session_id="s1", tree_id=completed.tree_id)
        assert tree is not None
        selected_child_id = completed.trace[1].selection.node_id
        unexpanded_root_siblings = [
            node
            for node in tree.nodes
            if node.parent_id == tree.root_node_id
            and node.node_id != selected_child_id
            and not node.children_ids
        ]

        self.assertEqual(completed.status, BonsaiExperimentStatus.complete)
        self.assertEqual(
            completed.stop_reason, BonsaiExperimentStopReason.lineage_exhausted
        )
        self.assertEqual(completed.generated_node_count, 6)
        self.assertEqual(len(completed.trace), 2)
        self.assertEqual(len(engine.grow_calls), 2)
        self.assertEqual(len(unexpanded_root_siblings), 2)
        self.assertIsNone(completed.next_choice)

    async def test_runner_records_evaluation_failure(self) -> None:
        runner = self._runner(
            FakeExperimentEngine(self.tree_store, fail_evaluation=True)
        )
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(node_budget=3),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        failed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert failed is not None
        self.assertEqual(failed.status, BonsaiExperimentStatus.failed)
        self.assertEqual(failed.generated_node_count, 3)
        self.assertEqual(failed.trace, [])
        self.assertIn("Evaluator unavailable", failed.error)
        self.assertIsNotNone(failed.final_analysis)

    async def test_runner_records_generator_anachronism_error(self) -> None:
        runner = self._runner(
            FakeExperimentEngine(self.tree_store, anachronism_error=True)
        )
        experiment = runner.create_experiment(
            session_id="s1",
            request=self._request(node_budget=3),
        )

        await runner.run_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )

        failed = runner.get_experiment(
            session_id="s1",
            experiment_id=experiment.experiment_id,
        )
        assert failed is not None
        self.assertEqual(failed.status, BonsaiExperimentStatus.failed)
        self.assertEqual(failed.generated_node_count, 0)
        self.assertIn("Reframe", failed.error)

    def test_budget_must_be_a_multiple_of_three(self) -> None:
        with self.assertRaisesRegex(ValidationError, "multiple of three"):
            self._request(node_budget=5)

    def test_each_experiment_owns_a_separate_tree(self) -> None:
        runner = self._runner(FakeExperimentEngine(self.tree_store))
        first = runner.create_experiment(session_id="s1", request=self._request())
        second = runner.create_experiment(session_id="s1", request=self._request())

        self.assertNotEqual(first.experiment_id, second.experiment_id)
        self.assertNotEqual(first.tree_id, second.tree_id)

    def _runner(self, engine: FakeExperimentEngine) -> BonsaiExperimentRunner:
        return BonsaiExperimentRunner(
            experiment_store=self.experiment_store,
            tree_store=self.tree_store,
            engine=engine,
        )

    def _root_id(self, tree_id: str) -> str:
        tree = self.tree_store.get_tree(session_id="s1", tree_id=tree_id)
        assert tree is not None
        return tree.root_node_id

    @staticmethod
    def _request(
        *,
        policy: str = "breadth_first",
        node_budget: int = 3,
    ) -> BonsaiExperimentCreateRequest:
        return BonsaiExperimentCreateRequest(
            seed_thesis="Education shapes civic judgment.",
            policy=policy,
            node_budget=node_budget,
        )


if __name__ == "__main__":
    unittest.main()

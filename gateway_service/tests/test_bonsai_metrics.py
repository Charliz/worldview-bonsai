import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import (
    AgentEvaluation,
    BonsaiNode,
    EvaluationDecision,
    GeneratedChildNode,
    NodeEvaluations,
)
from app.worldview.bonsai_metrics import analyze_bonsai_tree, calculate_node_metrics
from app.worldview.bonsai_state import BonsaiStateStore
from principle_fixtures import empty_annotation, principle_fields


def evaluation(
    agent_id: str, stance: str, *, resonance: float = 0.5
) -> AgentEvaluation:
    return AgentEvaluation(
        **principle_fields(
            agent_id,
            ratings={
                identifier: 1 if stance == "support" else -1
                for identifier in empty_annotation(agent_id)["readings"]
            },
        ),
        agent_id=agent_id,
        decision=(
            EvaluationDecision.prune if stance == "oppose" else EvaluationDecision.keep
        ),
        stance=stance,
        candidate_basis="Test claim",
        alignment_score={"support": 1, "undecided": 0, "oppose": -1}[stance],
        corpus_resonance=resonance,
        reason="Controlled worldview judgment.",
    )


def skipped(agent_id: str) -> AgentEvaluation:
    return AgentEvaluation(
        agent_id=agent_id,
        decision=EvaluationDecision.skipped,
        **principle_fields(agent_id, skipped=True),
        reason=f"Branch pruned upstream by {agent_id.capitalize()}.",
    )


def generated_child(
    *, display_text: str, bm25_keywords: list[str]
) -> GeneratedChildNode:
    return GeneratedChildNode(
        debate_position="supports",
        new_contribution=f"New reasoning for: {display_text}",
        display_text=display_text,
        bm25_keywords=bm25_keywords,
    )


class TestBonsaiMetrics(unittest.TestCase):
    def test_unaddressed_principles_leave_gap_missing_despite_complete_stances(self):
        cambridge = evaluation("cambridge", "support")
        heidelberg = evaluation("heidelberg", "support").model_dump()
        heidelberg.update(principle_fields("heidelberg"))
        node = BonsaiNode(
            node_id="child",
            parent_id="root",
            thesis="A thesis",
            depth=1,
            debate_position="supports",
            new_contribution="A new reason",
            evaluations=NodeEvaluations(
                cambridge=cambridge,
                heidelberg=AgentEvaluation.model_validate(heidelberg),
            ),
        )
        metrics = calculate_node_metrics(node=node, parent=None, siblings=[])
        self.assertEqual(metrics.cambridge_alignment, 1)
        self.assertIsNone(metrics.heidelberg_alignment)
        self.assertIsNone(metrics.alignment_gap)
        self.assertTrue(metrics.master_survivor)

    def test_root_only_tree_has_zero_cost_and_full_novelty(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Education shapes civic judgment."
        )

        analysis = analyze_bonsai_tree(tree)

        self.assertEqual(analysis.tree_id, tree.tree_id)
        self.assertEqual(len(analysis.node_metrics), 1)
        self.assertEqual(analysis.node_metrics[0].parent_divergence, 1.0)
        self.assertEqual(analysis.node_metrics[0].sibling_divergence, 1.0)
        self.assertEqual(analysis.node_metrics[0].novelty, 1.0)
        self.assertIsNone(analysis.node_metrics[0].alignment_gap)
        self.assertEqual(analysis.tree_metrics.generated_node_count, 0)
        self.assertEqual(analysis.tree_metrics.total_llm_calls, 0)
        self.assertEqual(analysis.tree_metrics.cambridge_prune_rate, 0.0)
        self.assertEqual(analysis.tree_metrics.heidelberg_prune_rate, 0.0)
        self.assertEqual(analysis.tree_metrics.agent_disagreement_rate, 0.0)
        self.assertEqual(analysis.tree_metrics.average_worldview_tension, 0.0)
        self.assertIsNone(analysis.tree_metrics.average_parent_child_divergence)
        self.assertIsNone(analysis.tree_metrics.minimum_parent_child_divergence)

    def test_alignment_gap_uses_full_weighted_range_without_halving(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Education shapes civic judgment."
        )
        _, children = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                generated_child(
                    display_text="Instruction joins civic discipline to freedom.",
                    bm25_keywords=["instruction", "discipline", "freedom"],
                )
            ],
        )
        self._set_pair(
            store,
            tree.tree_id,
            children[0],
            cambridge=evaluation("cambridge", "support", resonance=0.5),
            heidelberg=evaluation("heidelberg", "oppose", resonance=0.5),
        )
        completed_tree = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert completed_tree is not None

        analysis = analyze_bonsai_tree(completed_tree)
        child_metrics = next(
            item for item in analysis.node_metrics if item.node_id == children[0]
        )

        self.assertEqual(child_metrics.alignment_gap, 1.0)
        self.assertFalse(child_metrics.master_survivor)

    def test_tree_metrics_measure_survival_tension_and_call_cost(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Education shapes civic judgment."
        )
        _, children = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                generated_child(
                    display_text="College discipline shapes civic obedience.",
                    bm25_keywords=["college", "discipline", "obedience"],
                ),
                generated_child(
                    display_text="Industrial discipline shapes civic obedience.",
                    bm25_keywords=["industry", "discipline", "obedience"],
                ),
                generated_child(
                    display_text="Spirit realizes freedom through national education.",
                    bm25_keywords=["spirit", "freedom", "education"],
                ),
            ],
        )

        self._set_pair(
            store,
            tree.tree_id,
            children[0],
            cambridge=evaluation("cambridge", "support", resonance=0.5),
            heidelberg=evaluation("heidelberg", "support", resonance=0.25),
        )
        self._set_pair(
            store,
            tree.tree_id,
            children[1],
            cambridge=evaluation("cambridge", "support", resonance=0.75),
            heidelberg=evaluation("heidelberg", "oppose", resonance=0.5),
        )
        self._set_pair(
            store,
            tree.tree_id,
            children[2],
            cambridge=evaluation("cambridge", "oppose", resonance=0.0),
            heidelberg=evaluation("heidelberg", "oppose", resonance=0.25),
        )

        _, grandchildren = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=children[1],
            child_nodes=[
                generated_child(
                    display_text="Factory instruction preserves ordered civic habits.",
                    bm25_keywords=["factory", "instruction", "order"],
                )
            ],
        )
        self._set_pair(
            store,
            tree.tree_id,
            grandchildren[0],
            cambridge=evaluation("cambridge", "support", resonance=0.5),
            heidelberg=skipped("heidelberg"),
        )

        completed_tree = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert completed_tree is not None
        analysis = analyze_bonsai_tree(completed_tree)
        metrics = analysis.tree_metrics

        self.assertEqual(metrics.generated_node_count, 4)
        self.assertEqual(metrics.evaluated_node_count, 4)
        self.assertEqual(metrics.master_survivor_count, 1)
        self.assertEqual(metrics.cambridge_only_survivor_count, 2)
        self.assertEqual(metrics.heidelberg_only_survivor_count, 0)
        self.assertEqual(metrics.rejected_by_both_count, 1)
        self.assertEqual(metrics.maximum_master_depth, 1)
        self.assertEqual(metrics.generator_calls_made, 2)
        self.assertEqual(metrics.evaluator_calls_made, 7)
        self.assertEqual(metrics.evaluator_calls_skipped, 1)
        self.assertEqual(metrics.total_llm_calls, 9)
        self.assertEqual(metrics.cambridge_prune_rate, 0.25)
        self.assertEqual(metrics.heidelberg_prune_rate, 0.666667)
        self.assertEqual(metrics.agent_disagreement_rate, 0.333333)
        self.assertEqual(metrics.average_worldview_tension, 0.333333)
        self.assertEqual(metrics.maximum_worldview_tension, 1.0)
        self.assertEqual(metrics.tension_per_llm_call, 0.111111)

        by_id = {item.node_id: item for item in analysis.node_metrics}
        self.assertEqual(by_id[children[0]].parent_divergence, 0.714286)
        self.assertEqual(by_id[children[0]].sibling_divergence, 0.333333)
        self.assertEqual(by_id[children[0]].novelty, 0.48795)
        self.assertEqual(by_id[children[0]].corpus_resonance, 0.375)
        self.assertEqual(by_id[children[0]].alignment_gap, 0.0)
        self.assertTrue(by_id[children[0]].master_survivor)
        self.assertIsNone(by_id[grandchildren[0]].heidelberg_alignment)
        self.assertIsNone(by_id[grandchildren[0]].alignment_gap)

    def test_branch_novelty_penalizes_parent_and_sibling_repetition(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1",
            seed_thesis="Private tutors and inherited estates enable intellectual leisure.",
        )
        _, children = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                generated_child(
                    display_text="Inherited estates and private tutors enable intellectual leisure.",
                    bm25_keywords=["private tutors", "inherited estates", "leisure"],
                ),
                generated_child(
                    display_text="Public examinations redirect ambition toward civic service.",
                    bm25_keywords=["public examination", "civic service", "ambition"],
                ),
            ],
        )
        updated_tree = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated_tree is not None

        analysis = analyze_bonsai_tree(updated_tree)
        by_id = {item.node_id: item for item in analysis.node_metrics}

        self.assertEqual(by_id[children[0]].parent_divergence, 0.0)
        self.assertEqual(by_id[children[0]].sibling_divergence, 1.0)
        self.assertEqual(by_id[children[0]].novelty, 0.0)
        self.assertEqual(by_id[children[1]].parent_divergence, 1.0)
        self.assertEqual(by_id[children[1]].sibling_divergence, 1.0)
        self.assertEqual(by_id[children[1]].novelty, 1.0)
        self.assertEqual(analysis.tree_metrics.average_parent_child_divergence, 0.5)
        self.assertEqual(analysis.tree_metrics.minimum_parent_child_divergence, 0.0)

    def test_branch_novelty_penalizes_repeated_siblings(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Industrial labor changes public life."
        )
        _, children = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                generated_child(
                    display_text="College discipline shapes civic conduct.",
                    bm25_keywords=["college", "discipline", "conduct"],
                ),
                generated_child(
                    display_text="College discipline shapes civic conduct.",
                    bm25_keywords=["college", "discipline", "conduct"],
                ),
            ],
        )
        updated_tree = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated_tree is not None

        analysis = analyze_bonsai_tree(updated_tree)
        by_id = {item.node_id: item for item in analysis.node_metrics}

        self.assertEqual(by_id[children[0]].parent_divergence, 1.0)
        self.assertEqual(by_id[children[0]].sibling_divergence, 0.0)
        self.assertEqual(by_id[children[0]].novelty, 0.0)

    def test_analysis_is_deterministic_and_does_not_mutate_tree(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Universities shape civic judgment."
        )
        before = tree.model_dump()

        first = analyze_bonsai_tree(tree)
        second = analyze_bonsai_tree(tree)

        self.assertEqual(first, second)
        self.assertEqual(tree.model_dump(), before)

    @staticmethod
    def _set_pair(
        store: BonsaiStateStore,
        tree_id: str,
        node_id: str,
        *,
        cambridge: AgentEvaluation,
        heidelberg: AgentEvaluation,
    ) -> None:
        store.set_evaluation(
            session_id="s1",
            tree_id=tree_id,
            node_id=node_id,
            agent_id="cambridge",
            evaluation=cambridge,
        )
        store.set_evaluation(
            session_id="s1",
            tree_id=tree_id,
            node_id=node_id,
            agent_id="heidelberg",
            evaluation=heidelberg,
        )


if __name__ == "__main__":
    unittest.main()

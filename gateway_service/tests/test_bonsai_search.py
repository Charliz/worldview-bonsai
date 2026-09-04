import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import (
    AgentEvaluation,
    AgentRuleScore,
    EvaluationDecision,
    GeneratedChildNode,
)
from app.schemas.bonsai_analysis import BonsaiSearchPolicy
from app.worldview.bonsai_search import suggest_next_node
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


def evaluation(
    agent_id: str,
    scores: tuple[int, int, int],
    *,
    resonance: float = 0.5,
) -> AgentEvaluation:
    rule_scores = [
        AgentRuleScore(rule=rule, score=score, reason=f"{rule} receives score {score}.")
        for rule, score in zip(AGENT_RULES[agent_id], scores)
    ]
    return AgentEvaluation(
        agent_id=agent_id,
        decision=EvaluationDecision.prune if -1 in scores else EvaluationDecision.keep,
        alignment_score=round(sum(scores) / len(scores), 6),
        rule_scores=rule_scores,
        corpus_resonance=resonance,
        reason="Calculated search test evaluation.",
    )


def generated_child(
    *, display_text: str, bm25_keywords: list[str]
) -> GeneratedChildNode:
    return GeneratedChildNode(
        branch_role="mechanism",
        new_contribution=f"New reasoning for: {display_text}",
        display_text=display_text,
        bm25_keywords=bm25_keywords,
    )


class TestBonsaiSearch(unittest.TestCase):
    def test_unexpanded_root_is_initial_suggestion_for_every_policy(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Education shapes civic judgment."
        )

        for policy in BonsaiSearchPolicy:
            suggestion = suggest_next_node(tree, policy)
            self.assertEqual(suggestion.node_id, tree.root_node_id)
            self.assertEqual(suggestion.frontier_size, 1)
            self.assertIsNone(suggestion.priority_score)
            self.assertIsNone(suggestion.components)
            self.assertEqual(
                [candidate.node_id for candidate in suggestion.ranked_candidates],
                [tree.root_node_id],
            )

    def test_policies_rank_the_same_master_frontier_differently(self) -> None:
        store, tree_id, children = self._evaluated_tree()
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        assert tree is not None

        breadth = suggest_next_node(tree, BonsaiSearchPolicy.breadth_first)
        tension = suggest_next_node(tree, BonsaiSearchPolicy.tension_first)
        consensus = suggest_next_node(tree, BonsaiSearchPolicy.consensus_first)

        self.assertEqual(breadth.node_id, children[0])
        self.assertEqual(tension.node_id, children[0])
        self.assertEqual(consensus.node_id, children[1])
        self.assertEqual(breadth.frontier_size, 2)
        self.assertEqual(tension.frontier_size, 2)
        self.assertEqual(consensus.frontier_size, 2)
        self.assertIsNone(breadth.priority_score)
        self.assertEqual(tension.priority_score, 0.910702)
        self.assertEqual(consensus.priority_score, 0.525)
        self.assertEqual(
            [candidate.node_id for candidate in tension.ranked_candidates],
            [children[0], children[1]],
        )
        self.assertEqual(
            [candidate.node_id for candidate in consensus.ranked_candidates],
            [children[1], children[0]],
        )
        self.assertTrue(
            all(
                candidate.components is not None
                for candidate in breadth.ranked_candidates
            )
        )
        assert tension.components is not None
        self.assertEqual(tension.components.master_frontier_tension, 1.0)
        self.assertEqual(tension.components.average_alignment, 0.5)
        self.assertEqual(tension.components.shared_alignment, 0.0)
        self.assertEqual(tension.components.novelty, 0.942809)
        self.assertEqual(tension.components.corpus_resonance, 0.5)
        assert consensus.components is not None
        self.assertEqual(consensus.components.average_alignment, 0.333333)
        self.assertEqual(consensus.components.shared_alignment, 0.333333)

    def test_expanded_nodes_leave_the_search_frontier(self) -> None:
        store, tree_id, children = self._evaluated_tree()
        store.add_children(
            session_id="s1",
            tree_id=tree_id,
            parent_id=children[0],
            child_nodes=[
                generated_child(
                    display_text="College habits continue through public administration.",
                    bm25_keywords=["college", "habit", "administration"],
                )
            ],
        )
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        assert tree is not None

        suggestion = suggest_next_node(tree, BonsaiSearchPolicy.breadth_first)

        self.assertEqual(suggestion.node_id, children[1])
        self.assertEqual(suggestion.frontier_size, 1)

    def test_greedy_tension_ranks_only_children_in_the_active_lineage(self) -> None:
        store, tree_id, children = self._evaluated_tree()
        _, descendants = store.add_children(
            session_id="s1",
            tree_id=tree_id,
            parent_id=children[0],
            child_nodes=[
                generated_child(
                    display_text="Local custom preserves established collegiate order.",
                    bm25_keywords=["custom", "college", "order"],
                ),
                generated_child(
                    display_text="Empirical discipline conflicts with speculative unity.",
                    bm25_keywords=["discipline", "speculation", "unity"],
                ),
                generated_child(
                    display_text="Mechanical instruction reduces education to utility.",
                    bm25_keywords=["mechanical", "instruction", "utility"],
                ),
            ],
        )
        descendant_evaluations = [
            (
                evaluation("cambridge", (0, 0, 0)),
                evaluation("heidelberg", (0, 0, 0)),
            ),
            (
                evaluation("cambridge", (1, 1, 1)),
                evaluation("heidelberg", (0, 0, 0)),
            ),
            (
                evaluation("cambridge", (1, 0, 0)),
                evaluation("heidelberg", (1, -1, 0)),
            ),
        ]
        for node_id, (cambridge, heidelberg) in zip(
            descendants, descendant_evaluations
        ):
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
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        assert tree is not None

        suggestion = suggest_next_node(
            tree,
            BonsaiSearchPolicy.greedy_tension,
            lineage_parent_id=children[0],
        )

        self.assertEqual(suggestion.node_id, descendants[1])
        self.assertEqual(suggestion.frontier_size, 2)
        self.assertEqual(
            [candidate.node_id for candidate in suggestion.ranked_candidates],
            [descendants[1], descendants[0]],
        )
        self.assertNotIn(
            children[1],
            [candidate.node_id for candidate in suggestion.ranked_candidates],
        )

    def test_greedy_tension_stops_when_its_lineage_has_no_master_child(self) -> None:
        store, tree_id, children = self._evaluated_tree()
        _, descendants = store.add_children(
            session_id="s1",
            tree_id=tree_id,
            parent_id=children[0],
            child_nodes=[
                generated_child(
                    display_text="A rejected continuation.",
                    bm25_keywords=["rejected", "continuation", "education"],
                )
            ],
        )
        store.set_evaluation(
            session_id="s1",
            tree_id=tree_id,
            node_id=descendants[0],
            agent_id="cambridge",
            evaluation=evaluation("cambridge", (-1, 0, 0)),
        )
        store.set_evaluation(
            session_id="s1",
            tree_id=tree_id,
            node_id=descendants[0],
            agent_id="heidelberg",
            evaluation=evaluation("heidelberg", (1, 0, 0)),
        )
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        assert tree is not None

        suggestion = suggest_next_node(
            tree,
            BonsaiSearchPolicy.greedy_tension,
            lineage_parent_id=children[0],
        )

        self.assertIsNone(suggestion.node_id)
        self.assertEqual(suggestion.frontier_size, 0)
        self.assertIn("active Greedy Tension lineage", suggestion.reason)

    def test_pending_nodes_do_not_enter_master_frontier(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Education shapes civic judgment."
        )
        store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                generated_child(
                    display_text="College discipline orders civic conduct.",
                    bm25_keywords=["college", "discipline", "conduct"],
                )
            ],
        )
        pending_tree = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert pending_tree is not None

        suggestion = suggest_next_node(pending_tree, BonsaiSearchPolicy.tension_first)

        self.assertIsNone(suggestion.node_id)
        self.assertEqual(suggestion.frontier_size, 0)
        self.assertIn("No unexpanded", suggestion.reason)

    def test_suggestion_is_deterministic_and_does_not_mutate_tree(self) -> None:
        store, tree_id, _ = self._evaluated_tree()
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        assert tree is not None
        before = tree.model_dump()

        first = suggest_next_node(tree, BonsaiSearchPolicy.tension_first)
        second = suggest_next_node(tree, BonsaiSearchPolicy.tension_first)

        self.assertEqual(first, second)
        self.assertEqual(tree.model_dump(), before)

    def test_equal_policy_scores_use_creation_order_without_changing_the_score(
        self,
    ) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Industrial change reshapes social order."
        )
        _, children = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                generated_child(
                    display_text="Guild institutions mediate industrial change.",
                    bm25_keywords=["guild", "institution", "industry"],
                ),
                generated_child(
                    display_text="Craft institutions mediate industrial change.",
                    bm25_keywords=["craft", "institution", "mechanism"],
                ),
            ],
        )
        for node_id in children:
            for agent_id in ("cambridge", "heidelberg"):
                store.set_evaluation(
                    session_id="s1",
                    tree_id=tree.tree_id,
                    node_id=node_id,
                    agent_id=agent_id,
                    evaluation=evaluation(agent_id, (1, 1, 0), resonance=0.0),
                )
        evaluated_tree = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert evaluated_tree is not None

        for policy in (
            BonsaiSearchPolicy.tension_first,
            BonsaiSearchPolicy.consensus_first,
        ):
            suggestion = suggest_next_node(evaluated_tree, policy)
            scores = [
                candidate.priority_score for candidate in suggestion.ranked_candidates
            ]
            self.assertEqual(suggestion.node_id, children[0])
            self.assertEqual(scores[0], scores[1])

    @staticmethod
    def _evaluated_tree() -> tuple[BonsaiStateStore, str, list[str]]:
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
                    display_text="Empirical college discipline orders civic conduct.",
                    bm25_keywords=["college", "discipline", "conduct"],
                ),
                generated_child(
                    display_text="Philosophical spirit unifies historical freedom.",
                    bm25_keywords=["spirit", "history", "freedom"],
                ),
                generated_child(
                    display_text="Industrial mechanism narrows human education.",
                    bm25_keywords=["industry", "mechanism", "education"],
                ),
            ],
        )

        evaluations = [
            (
                evaluation("cambridge", (1, 1, 1)),
                evaluation("heidelberg", (0, 0, 0)),
            ),
            (
                evaluation("cambridge", (1, 0, 0)),
                evaluation("heidelberg", (1, 0, 0)),
            ),
            (
                evaluation("cambridge", (1, 1, 1)),
                evaluation("heidelberg", (1, -1, 0)),
            ),
        ]
        for node_id, (cambridge, heidelberg) in zip(children, evaluations):
            store.set_evaluation(
                session_id="s1",
                tree_id=tree.tree_id,
                node_id=node_id,
                agent_id="cambridge",
                evaluation=cambridge,
            )
            store.set_evaluation(
                session_id="s1",
                tree_id=tree.tree_id,
                node_id=node_id,
                agent_id="heidelberg",
                evaluation=heidelberg,
            )
        return store, tree.tree_id, children


if __name__ == "__main__":
    unittest.main()

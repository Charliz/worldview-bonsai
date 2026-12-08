import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import AgentEvaluation, EvaluationDecision, GeneratedChildNode
from app.schemas.bonsai_analysis import BonsaiSearchPolicy
from app.worldview.bonsai_search import suggest_next_node
from app.worldview.bonsai_state import BonsaiStateStore
from principle_fixtures import empty_annotation, principle_fields


def evaluation(
    agent_id: str, stance: str, *, resonance: float = 0.5, ratings=None
) -> AgentEvaluation:
    ids = list(empty_annotation(agent_id)["readings"])
    if ratings is None:
        ratings = (
            {ids[0]: 1, ids[1]: -1}
            if stance == "undecided"
            else {identifier: 1 if stance == "support" else -1 for identifier in ids}
        )
    return AgentEvaluation(
        **principle_fields(agent_id, ratings=ratings),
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


def generated_child(
    *, display_text: str, bm25_keywords: list[str]
) -> GeneratedChildNode:
    return GeneratedChildNode(
        debate_position="supports",
        new_contribution=f"New reasoning for: {display_text}",
        display_text=display_text,
        bm25_keywords=bm25_keywords,
    )


class TestBonsaiSearch(unittest.TestCase):
    def test_weighted_scores_distinguish_two_support_stances_without_changing_pruning(
        self,
    ):
        store, tree_id, children = self._evaluated_tree()
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        # Identical wording and resonance isolate the primary policy term.
        for node in tree.nodes[1:]:
            node.thesis = "Careful learning supports independent judgment."
        tree.nodes[1].evaluations.cambridge = evaluation(
            "cambridge", "support", ratings={"P01": 1}, resonance=0
        )
        tree.nodes[1].evaluations.heidelberg = evaluation(
            "heidelberg", "support", ratings={"P09": -1}, resonance=0
        )
        tree.nodes[2].evaluations.cambridge = evaluation(
            "cambridge", "support", resonance=0
        )
        tree.nodes[2].evaluations.heidelberg = evaluation(
            "heidelberg", "support", resonance=0
        )
        # Strong alignment cannot make an opposed branch eligible.
        all_supported = {key: 1 for key in empty_annotation("heidelberg")["readings"]}
        tree.nodes[3].evaluations.heidelberg = evaluation(
            "heidelberg", "oppose", ratings=all_supported
        )
        for policy in (
            BonsaiSearchPolicy.tension_first,
            BonsaiSearchPolicy.greedy_tension,
        ):
            result = suggest_next_node(
                tree, policy, lineage_parent_id=tree.root_node_id
            )
            self.assertEqual(result.node_id, children[0])
            gap = abs(
                tree.nodes[1].evaluations.cambridge.worldview_alignment
                - tree.nodes[1].evaluations.heidelberg.worldview_alignment
            )
            self.assertAlmostEqual(result.components.alignment_gap, gap, places=6)
            self.assertAlmostEqual(result.priority_score, round(0.6 * round(gap, 6), 6))
            self.assertEqual(result.frontier_size, 2)
        self.assertEqual(
            suggest_next_node(tree, BonsaiSearchPolicy.consensus_first).node_id,
            children[1],
        )
        self.assertEqual(
            suggest_next_node(tree, BonsaiSearchPolicy.breadth_first).node_id,
            children[0],
        )

    def test_missing_alignment_remains_eligible_but_never_gets_an_invented_score(self):
        store, tree_id, children = self._evaluated_tree()
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        tree.nodes[1].evaluations.heidelberg = evaluation(
            "heidelberg", "support", ratings={}
        )
        for policy in (
            BonsaiSearchPolicy.tension_first,
            BonsaiSearchPolicy.consensus_first,
            BonsaiSearchPolicy.greedy_tension,
        ):
            result = suggest_next_node(
                tree, policy, lineage_parent_id=tree.root_node_id
            )
            self.assertEqual(result.node_id, children[1])
            missing = result.ranked_candidates[-1]
            self.assertEqual(missing.node_id, children[0])
            self.assertIsNone(missing.priority_score)
            self.assertIsNone(missing.components)
            self.assertEqual(result.frontier_size, 2)
        self.assertEqual(
            suggest_next_node(tree, BonsaiSearchPolicy.breadth_first).node_id,
            children[0],
        )
        tree.nodes[2].evaluations.cambridge = evaluation(
            "cambridge", "support", ratings={}
        )
        for policy in BonsaiSearchPolicy:
            result = suggest_next_node(
                tree, policy, lineage_parent_id=tree.root_node_id
            )
            self.assertEqual(result.node_id, children[0])
            self.assertIsNone(result.priority_score)
            self.assertTrue(
                all(c.priority_score is None for c in result.ranked_candidates)
            )
            if policy != BonsaiSearchPolicy.breadth_first:
                self.assertIn("unavailable", result.reason)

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

    def test_zero_priority_ranks_before_missing_priority(self) -> None:
        store, tree_id, children = self._evaluated_tree()
        tree = store.get_tree(session_id="s1", tree_id=tree_id)
        for node in tree.nodes[1:]:
            node.thesis = "The same thesis."
        tree.nodes[1].evaluations.heidelberg = evaluation(
            "heidelberg", "support", ratings={}
        )
        for agent_id in ("cambridge", "heidelberg"):
            ratings = {key: -1 for key in empty_annotation(agent_id)["readings"]}
            setattr(
                tree.nodes[2].evaluations,
                agent_id,
                evaluation(agent_id, "support", ratings=ratings, resonance=0),
            )
        for policy in (
            BonsaiSearchPolicy.tension_first,
            BonsaiSearchPolicy.consensus_first,
            BonsaiSearchPolicy.greedy_tension,
        ):
            result = suggest_next_node(
                tree, policy, lineage_parent_id=tree.root_node_id
            )
            self.assertEqual(result.node_id, children[1])
            self.assertEqual(result.priority_score, 0)
            self.assertIsNone(result.ranked_candidates[-1].priority_score)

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
        self.assertAlmostEqual(
            tension.priority_score,
            round(
                0.6 * tension.components.alignment_gap + 0.25 * 0.942809 + 0.15 * 0.5, 6
            ),
        )
        self.assertEqual(consensus.priority_score, 0.925)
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
        self.assertGreater(tension.components.alignment_gap, 0)
        self.assertLess(tension.components.alignment_gap, 1)
        self.assertGreater(tension.components.shared_alignment, 0)
        self.assertEqual(tension.components.novelty, 0.942809)
        self.assertEqual(tension.components.corpus_resonance, 0.5)
        assert consensus.components is not None
        self.assertEqual(consensus.components.shared_alignment, 1.0)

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
                evaluation("cambridge", "undecided"),
                evaluation("heidelberg", "undecided"),
            ),
            (
                evaluation("cambridge", "support"),
                evaluation("heidelberg", "undecided"),
            ),
            (
                evaluation("cambridge", "support"),
                evaluation("heidelberg", "oppose"),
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
            evaluation=evaluation("cambridge", "oppose"),
        )
        store.set_evaluation(
            session_id="s1",
            tree_id=tree_id,
            node_id=descendants[0],
            agent_id="heidelberg",
            evaluation=evaluation("heidelberg", "support"),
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
                    evaluation=evaluation(agent_id, "support", resonance=0.0),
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
                evaluation("cambridge", "support"),
                evaluation("heidelberg", "undecided"),
            ),
            (
                evaluation("cambridge", "support"),
                evaluation("heidelberg", "support"),
            ),
            (
                evaluation("cambridge", "support"),
                evaluation("heidelberg", "oppose"),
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

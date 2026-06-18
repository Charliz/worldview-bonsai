import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import EvaluationDecision, AgentEvaluation
from app.worldview.bonsai_state import BonsaiStateStore


class TestBonsaiStateStore(unittest.TestCase):
    def test_agent_evaluation_serializes_public_fields(self) -> None:
        evaluation = AgentEvaluation(
            agent_id="cambridge",
            decision=EvaluationDecision.keep,
            rule="Logical_Sequencing",
            evidence_snippet="discipline encouraged obedience and hierarchy",
            reason="Evidence supports the branch.",
        )

        self.assertEqual(
            evaluation.model_dump(),
            {
                "agent_id": "cambridge",
                "decision": "keep",
                "rule": "Logical_Sequencing",
                "evidence_snippet": "discipline encouraged obedience and hierarchy",
                "reason": "Evidence supports the branch.",
            },
        )

    def test_create_tree_from_seed_thesis(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Universities shape civic judgment.")

        self.assertEqual(tree.session_id, "s1")
        self.assertEqual(len(tree.nodes), 1)
        self.assertEqual(tree.nodes[0].node_id, tree.root_node_id)
        self.assertEqual(tree.nodes[0].thesis, "Universities shape civic judgment.")

    def test_grow_adds_children_and_edges_without_cycles(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        updated, created_ids = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            theses=["Child A", "Child B", "Child C"],
        )

        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(len(created_ids), 3)
        self.assertEqual(len(updated.nodes), 4)
        self.assertEqual(len(updated.edges), 3)
        self.assertEqual(set(updated.nodes[0].children_ids), set(created_ids))
        for edge in updated.edges:
            self.assertEqual(edge.source, tree.root_node_id)
            self.assertIn(edge.target, created_ids)

    def test_set_evaluation_on_node(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        updated, created_ids = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            theses=["Child A", "Child B"],
        )
        assert updated is not None

        evaluation = AgentEvaluation(
            agent_id="cambridge",
            decision=EvaluationDecision.keep,
            rule="Logical_Sequencing",
            evidence_snippet=None,
            reason="The branch follows cautiously.",
        )
        self.assertTrue(
            store.set_evaluation(
                session_id="s1",
                tree_id=tree.tree_id,
                node_id=created_ids[0],
                agent_id="cambridge",
                evaluation=evaluation,
            )
        )
        stored = store.get_node(session_id="s1", tree_id=tree.tree_id, node_id=created_ids[0])
        self.assertEqual(stored.evaluations.cambridge, evaluation)


if __name__ == "__main__":
    unittest.main()

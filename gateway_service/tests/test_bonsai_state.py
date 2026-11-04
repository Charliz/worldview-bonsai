import sys
import unittest
from principle_fixtures import principle_fields
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pydantic import ValidationError

from app.schemas.bonsai import (
    AgentEvaluation,
    BonsaiNode,
    EvaluationDecision,
    GENERATOR_CONTRIBUTION_MAX_CHARS,
    GENERATOR_THESIS_MAX_CHARS,
    GeneratedChildNode,
    GeneratorResultSchema,
)
from app.worldview.bonsai_state import BonsaiStateStore


class TestBonsaiStateStore(unittest.TestCase):
    def test_generator_result_validates_success_shape(self) -> None:
        result = GeneratorResultSchema.model_validate(
            {
                "status": "success",
                "error_message": None,
                "child_nodes": [
                    {
                        "debate_position": "supports",
                        "new_contribution": "Daily instruction makes discipline habitual.",
                        "display_text": "College discipline trains obedience through daily instruction.",
                        "bm25_keywords": ["discipline", "college", "instruction"],
                    },
                    {
                        "debate_position": "challenges",
                        "new_contribution": "Academic rank preserves inherited social station.",
                        "display_text": "University rank preserves station through classical education.",
                        "bm25_keywords": ["rank", "station", "classical education"],
                    },
                    {
                        "debate_position": "qualifies",
                        "new_contribution": "Industrial utility may displace broader education.",
                        "display_text": "Mechanical instruction may narrow education to industrial utility.",
                        "bm25_keywords": [
                            "mechanical instruction",
                            "industry",
                            "utility",
                        ],
                    },
                ],
            }
        ).root

        self.assertEqual(result.status, "success")
        self.assertEqual(len(result.child_nodes), 3)

    def test_generator_result_rejects_invalid_child_count(self) -> None:
        with self.assertRaises(ValidationError):
            GeneratorResultSchema.model_validate(
                {
                    "status": "success",
                    "error_message": None,
                    "child_nodes": [
                        {
                            "debate_position": "supports",
                            "new_contribution": "First contribution.",
                            "display_text": "First child.",
                            "bm25_keywords": ["discipline", "college", "instruction"],
                        },
                        {
                            "debate_position": "challenges",
                            "new_contribution": "Second contribution.",
                            "display_text": "Second child.",
                            "bm25_keywords": ["rank", "station", "education"],
                        },
                    ],
                }
            )

    def test_generator_result_rejects_invalid_keyword_count(self) -> None:
        with self.assertRaises(ValidationError):
            GeneratedChildNode(
                debate_position="supports",
                new_contribution="Daily discipline shapes conduct.",
                display_text="College discipline trains obedience.",
                bm25_keywords=["discipline", "college"],
            )

    def test_generator_result_rejects_oversized_child_text(self) -> None:
        valid_fields = {
            "debate_position": "supports",
            "new_contribution": "Daily discipline shapes conduct.",
            "display_text": "College discipline trains obedience.",
            "bm25_keywords": ["discipline", "college", "instruction"],
        }

        for field_name, max_length in (
            ("new_contribution", GENERATOR_CONTRIBUTION_MAX_CHARS),
            ("display_text", GENERATOR_THESIS_MAX_CHARS),
        ):
            with self.subTest(field_name=field_name):
                with self.assertRaises(ValidationError):
                    GeneratedChildNode(
                        **{**valid_fields, field_name: "x" * (max_length + 1)}
                    )

    def test_generator_result_rejects_duplicate_debate_positions(self) -> None:
        children = [
            {
                "debate_position": position,
                "new_contribution": f"Contribution {index}.",
                "display_text": f"Child thesis {index}.",
                "bm25_keywords": ["discipline", "college", "instruction"],
            }
            for index, (role, position) in enumerate(
                zip(
                    ("mechanism", "consequence", "countercondition"),
                    ("supports", "supports", "qualifies"),
                ),
                start=1,
            )
        ]

        with self.assertRaisesRegex(
            ValidationError, "each debate position exactly once"
        ):
            GeneratorResultSchema.model_validate(
                {
                    "status": "success",
                    "error_message": None,
                    "child_nodes": children,
                }
            )

    def test_generator_result_rejects_duplicate_contributions(self) -> None:
        children = [
            {
                "debate_position": ("supports", "challenges", "qualifies")[index - 1],
                "new_contribution": "The same new contribution.",
                "display_text": f"Child thesis {index}.",
                "bm25_keywords": ["discipline", "college", "instruction"],
            }
            for index, role in enumerate(
                ["mechanism", "consequence", "countercondition"], start=1
            )
        ]

        with self.assertRaisesRegex(ValidationError, "distinct new contributions"):
            GeneratorResultSchema.model_validate(
                {
                    "status": "success",
                    "error_message": None,
                    "child_nodes": children,
                }
            )

    def test_generator_result_validates_anachronism_shape(self) -> None:
        result = GeneratorResultSchema.model_validate(
            {
                "status": "anachronism_error",
                "error_message": "Reframe this around communication, speed of information, or public gossip.",
                "child_nodes": [],
            }
        ).root

        self.assertEqual(result.status, "anachronism_error")
        self.assertEqual(result.child_nodes, [])

    def test_stance_contract_rejects_inconsistent_decision(self):
        for decision, score in (("prune", 1), ("keep", -1)):
            with self.assertRaises(ValidationError):
                AgentEvaluation(
                    **principle_fields("cambridge"),
                    agent_id="cambridge",
                    decision=decision,
                    stance="support",
                    candidate_basis="Claim",
                    alignment_score=score,
                    corpus_resonance=0,
                    reason="Reason",
                )

    def test_skipped_cannot_have_a_stance(self):
        with self.assertRaises(ValidationError):
            AgentEvaluation(
                **principle_fields("cambridge", skipped=True),
                agent_id="cambridge",
                decision="skipped",
                stance="undecided",
                reason="Skipped",
            )

    def test_create_tree_from_seed_thesis(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="Universities shape civic judgment."
        )

        self.assertEqual(tree.session_id, "s1")
        self.assertEqual(len(tree.nodes), 1)
        self.assertEqual(tree.nodes[0].node_id, tree.root_node_id)
        self.assertEqual(tree.nodes[0].thesis, "Universities shape civic judgment.")
        self.assertIsNone(tree.nodes[0].debate_position)
        self.assertIsNone(tree.nodes[0].new_contribution)
        self.assertEqual(tree.nodes[0].bm25_keywords, [])

    def test_node_requires_generation_metadata_only_for_children(self) -> None:
        with self.assertRaisesRegex(
            ValidationError, "root nodes cannot contain generation metadata"
        ):
            BonsaiNode(
                node_id="root",
                parent_id=None,
                thesis="Root thesis",
                debate_position="supports",
                new_contribution="Unexpected root metadata",
                depth=0,
            )

        with self.assertRaisesRegex(
            ValidationError,
            "child nodes require debate position and new contribution",
        ):
            BonsaiNode(
                node_id="child",
                parent_id="root",
                thesis="Child thesis",
                new_contribution="Missing debate position",
                depth=1,
            )

    def test_grow_adds_children_and_edges_without_cycles(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        updated, created_ids = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                GeneratedChildNode(
                    debate_position="supports",
                    new_contribution="Contribution A",
                    display_text="Child A",
                    bm25_keywords=["discipline", "college", "instruction"],
                ),
                GeneratedChildNode(
                    debate_position="challenges",
                    new_contribution="Contribution B",
                    display_text="Child B",
                    bm25_keywords=["rank", "station", "education"],
                ),
                GeneratedChildNode(
                    debate_position="qualifies",
                    new_contribution="Contribution C",
                    display_text="Child C",
                    bm25_keywords=["system", "unity", "student"],
                ),
            ],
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
        self.assertEqual(updated.nodes[1].thesis, "Child A")
        self.assertEqual(updated.nodes[1].debate_position, "supports")
        self.assertEqual(updated.nodes[1].new_contribution, "Contribution A")
        self.assertEqual(
            updated.nodes[1].bm25_keywords, ["discipline", "college", "instruction"]
        )

    def test_node_cannot_be_expanded_twice(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        children = [
            GeneratedChildNode(
                debate_position="supports",
                new_contribution="Contribution A",
                display_text="Child A",
                bm25_keywords=["discipline", "college", "instruction"],
            )
        ]
        store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=children,
        )

        with self.assertRaisesRegex(ValueError, "already been expanded"):
            store.add_children(
                session_id="s1",
                tree_id=tree.tree_id,
                parent_id=tree.root_node_id,
                child_nodes=children,
            )

        stored = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert stored is not None
        self.assertEqual(len(stored.nodes), 2)
        self.assertEqual(len(stored.edges), 1)

    def test_set_evaluation_on_node(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        updated, created_ids = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[
                GeneratedChildNode(
                    debate_position="supports",
                    new_contribution="Contribution A",
                    display_text="Child A",
                    bm25_keywords=["discipline", "college", "instruction"],
                ),
                GeneratedChildNode(
                    debate_position="challenges",
                    new_contribution="Contribution B",
                    display_text="Child B",
                    bm25_keywords=["rank", "station", "education"],
                ),
            ],
        )
        assert updated is not None

        evaluation = AgentEvaluation(
            **principle_fields("cambridge"),
            agent_id="cambridge",
            decision=EvaluationDecision.keep,
            stance="support",
            candidate_basis="Child A",
            alignment_score=1,
            corpus_resonance=0.0,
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
        stored = store.get_node(
            session_id="s1", tree_id=tree.tree_id, node_id=created_ids[0]
        )
        self.assertEqual(stored.evaluations.cambridge, evaluation)


if __name__ == "__main__":
    unittest.main()

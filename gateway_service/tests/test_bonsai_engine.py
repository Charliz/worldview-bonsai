import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import BonsaiEvaluationStatus, EvaluationAction, EvaluationReceipt
from app.worldview.bonsai_engine import BonsaiEngine
from app.worldview.bonsai_state import BonsaiStateStore
from app.worldview.types import RetrievedChunk


class FakeRetrievalStore:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int]] = []

    def retrieve(self, pack_id: str, query: str, k: int):
        self.calls.append((pack_id, query, k))
        return []


class TestBonsaiEngine(unittest.IsolatedAsyncioTestCase):
    async def test_grow_calls_generator_and_adds_children(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")

        async def fake_generator(*args, **kwargs):
            return '{"children":["Child A","Child B"]}'

        engine = BonsaiEngine(state_store=store, retrieval_store=FakeRetrievalStore(), generator=fake_generator)
        created, theses = await engine.grow(
            session_id="s1",
            tree_id=tree.tree_id,
            node_id=tree.root_node_id,
            schedule_evaluation=False,
        )

        self.assertEqual(theses, ["Child A", "Child B"])
        self.assertEqual(len(created), 2)
        updated = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated is not None
        self.assertEqual(len(updated.nodes), 3)

    async def test_parent_prune_skips_same_agent_child_evaluation(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        store.set_evaluation(
            session_id="s1",
            tree_id=tree.tree_id,
            node_id=tree.root_node_id,
            agent_id="cambridge",
            receipt=EvaluationReceipt(
                agent_id="cambridge",
                action=EvaluationAction.prune,
                rule_applied="Logical_Sequencing",
                evidence_quote=None,
                log="Too large a leap.",
            ),
        )
        _, created = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            theses=["Child A"],
        )

        calls: list[str] = []

        async def fake_generator(system_prompt, user_prompt, **kwargs):
            calls.append(system_prompt)
            return '{"action":"keep","rule_applied":"Systemic_Unity","evidence_quote":null,"log":"Connects to a broader principle."}'

        engine = BonsaiEngine(state_store=store, retrieval_store=FakeRetrievalStore(), generator=fake_generator)
        await engine.evaluate_nodes(session_id="s1", tree_id=tree.tree_id, node_ids=created)

        child = store.get_node(session_id="s1", tree_id=tree.tree_id, node_id=created[0])
        assert child is not None
        self.assertEqual(child.evaluations.cambridge.action, EvaluationAction.skipped)
        self.assertEqual(child.evaluations.heidelberg.action, EvaluationAction.keep)
        self.assertEqual(len(calls), 1)

    async def test_retrieval_uses_agent_pack_ids(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        _, created = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            theses=["Child A"],
        )
        retrieval = FakeRetrievalStore()

        async def fake_generator(*args, **kwargs):
            return '{"action":"keep","rule_applied":"Logical_Sequencing","evidence_quote":null,"log":"The branch follows."}'

        engine = BonsaiEngine(state_store=store, retrieval_store=retrieval, generator=fake_generator)
        await engine.evaluate_nodes(session_id="s1", tree_id=tree.tree_id, node_ids=created)

        pack_ids = {call[0] for call in retrieval.calls}
        self.assertEqual(pack_ids, {"cambridge_1820_1914", "heidelberg_1840_1914"})

    async def test_invalid_evaluator_json_marks_tree_failed(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        _, created = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            theses=["Child A"],
        )

        async def fake_generator(*args, **kwargs):
            return "not json"

        engine = BonsaiEngine(state_store=store, retrieval_store=FakeRetrievalStore(), generator=fake_generator)
        await engine.evaluate_nodes(session_id="s1", tree_id=tree.tree_id, node_ids=created)

        updated = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated is not None
        self.assertEqual(updated.evaluation_status, BonsaiEvaluationStatus.failed)
        self.assertTrue(updated.evaluation_errors)

    def test_evaluator_rejects_skipped_from_llm(self) -> None:
        with self.assertRaises(ValueError):
            BonsaiEngine._parse_evaluation(
                agent_id="cambridge",
                raw='{"action":"skipped","rule_applied":"Logical_Sequencing","evidence_quote":null,"log":"skip"}',
            )

    def test_evaluator_nulls_quote_copied_from_candidate_thesis(self) -> None:
        receipt = BonsaiEngine._parse_evaluation(
            agent_id="cambridge",
            candidate_thesis="Curriculum choice reveals national values and historical priorities, shaping collective identity.",
            parent_thesis="A society reveals itself through how it educates citizens.",
            retrieved_chunks=[
                RetrievedChunk(
                    chunk_id="c1",
                    pack_id="cambridge_1820_1914",
                    source_id="s1",
                    text="The curriculum and public instruction may reveal an older national priority.",
                    score=1.0,
                )
            ],
            raw='{"action":"keep","rule_applied":"Empirical_Verification","evidence_quote":"Curriculum choice reveals national values and historical priorities","log":"Quote copied from thesis."}',
        )

        self.assertIsNone(receipt.evidence_quote)

    def test_evaluator_nulls_random_chunk_quote_with_weak_overlap(self) -> None:
        receipt = BonsaiEngine._parse_evaluation(
            agent_id="cambridge",
            candidate_thesis="Education systems prioritize obedience over critical thinking to maintain social hierarchy.",
            parent_thesis="A society reveals itself through how it educates citizens.",
            retrieved_chunks=[
                RetrievedChunk(
                    chunk_id="c1",
                    pack_id="cambridge_1820_1914",
                    source_id="s1",
                    text="the fag ging system is allowed on all hands to be very much humanized",
                    score=1.0,
                )
            ],
            raw='{"action":"keep","rule_applied":"Empirical_Verification","evidence_quote":"the fag ging system is allowed on all hands to be very much humanized","log":"Weakly related quote."}',
        )

        self.assertIsNone(receipt.evidence_quote)

    def test_evaluator_keeps_grounded_quote_with_meaningful_overlap(self) -> None:
        receipt = BonsaiEngine._parse_evaluation(
            agent_id="cambridge",
            candidate_thesis="Education systems prioritize obedience over critical thinking to maintain social hierarchy.",
            parent_thesis="A society reveals itself through how it educates citizens.",
            retrieved_chunks=[
                RetrievedChunk(
                    chunk_id="c1",
                    pack_id="cambridge_1820_1914",
                    source_id="s1",
                    text="college discipline encouraged obedience and preserved social hierarchy among students",
                    score=1.0,
                )
            ],
            raw='{"action":"keep","rule_applied":"Empirical_Verification","evidence_quote":"discipline encouraged obedience and preserved social hierarchy among students","log":"Evidence supports obedience and hierarchy."}',
        )

        self.assertEqual(
            receipt.evidence_quote,
            "discipline encouraged obedience and preserved social hierarchy among students",
        )


if __name__ == "__main__":
    unittest.main()

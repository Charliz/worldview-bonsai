import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import BonsaiEvaluationStatus, EvaluationDecision, AgentEvaluation, GeneratedChildNode
from app.worldview.bonsai_engine import BonsaiEngine
from app.worldview.bonsai_retrieval import RetrievedSnippet
from app.worldview.bonsai_state import BonsaiStateStore


def snippet(text: str) -> RetrievedSnippet:
    return RetrievedSnippet(
        snippet_id="c1#s1",
        chunk_id="c1",
        pack_id="cambridge_1820_1914",
        source_id="s1",
        text=text,
        chunk_score=1.0,
        snippet_score=1.0,
        overlap_terms=(),
    )


class FakeRetrievalStore:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int]] = []

    def retrieve(self, pack_id: str, query: str, k: int):
        self.calls.append((pack_id, query, k))
        return []


def generated_child(display_text: str = "Child A") -> GeneratedChildNode:
    return GeneratedChildNode(
        display_text=display_text,
        bm25_keywords=["discipline", "college", "instruction"],
    )


class TestBonsaiEngine(unittest.IsolatedAsyncioTestCase):
    async def test_grow_calls_generator_and_adds_children(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")

        async def fake_generator(*args, **kwargs):
            self.assertEqual(kwargs["response_format"]["type"], "json_schema")
            return (
                '{"status":"success","error_message":null,'
                '"child_nodes":['
                '{"display_text":"College discipline trains obedience through daily instruction.",'
                '"bm25_keywords":["discipline","college","instruction"]},'
                '{"display_text":"University rank preserves station through classical education.",'
                '"bm25_keywords":["rank","station","classical education"]},'
                '{"display_text":"Mechanical instruction may narrow education to industrial utility.",'
                '"bm25_keywords":["mechanical instruction","industry","utility"]}'
                ']}'
            )

        engine = BonsaiEngine(state_store=store, retrieval_store=FakeRetrievalStore(), generator=fake_generator)
        result = await engine.grow(
            session_id="s1",
            tree_id=tree.tree_id,
            node_id=tree.root_node_id,
            schedule_evaluation=False,
        )

        self.assertEqual(result.status, "success")
        self.assertEqual(len(result.created_node_ids), 3)
        updated = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated is not None
        self.assertEqual(len(updated.nodes), 4)
        self.assertEqual(updated.nodes[0].thesis, "Root thesis")
        self.assertEqual(updated.nodes[1].thesis, "College discipline trains obedience through daily instruction.")
        self.assertEqual(updated.nodes[1].bm25_keywords, ["discipline", "college", "instruction"])

    async def test_grow_anachronism_error_does_not_add_children(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="TikTok algorithms shape attention.")

        async def fake_generator(*args, **kwargs):
            return (
                '{"status":"anachronism_error",'
                '"error_message":"Please reframe this around communication, speed of information, or public gossip.",'
                '"child_nodes":[]}'
            )

        engine = BonsaiEngine(state_store=store, retrieval_store=FakeRetrievalStore(), generator=fake_generator)
        result = await engine.grow(
            session_id="s1",
            tree_id=tree.tree_id,
            node_id=tree.root_node_id,
            schedule_evaluation=True,
        )

        self.assertEqual(result.status, "anachronism_error")
        self.assertEqual(result.created_node_ids, [])
        updated = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated is not None
        self.assertEqual(len(updated.nodes), 1)
        self.assertEqual(updated.nodes[0].thesis, "TikTok algorithms shape attention.")
        self.assertEqual(updated.evaluation_status.value, "idle")

    async def test_parent_prune_skips_same_agent_child_evaluation(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        store.set_evaluation(
            session_id="s1",
            tree_id=tree.tree_id,
            node_id=tree.root_node_id,
            agent_id="cambridge",
            evaluation=AgentEvaluation(
                agent_id="cambridge",
                decision=EvaluationDecision.prune,
                rule="Logical_Sequencing",
                evidence_snippet=None,
                reason="Too large a leap.",
            ),
        )
        _, created = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[generated_child()],
        )

        calls: list[str] = []

        async def fake_generator(system_prompt, user_prompt, **kwargs):
            calls.append(system_prompt)
            return '{"decision":"keep","rule":"Systemic_Unity","evidence_snippet":null,"reason":"Connects to a broader principle."}'

        retrieval = FakeRetrievalStore()
        engine = BonsaiEngine(state_store=store, retrieval_store=retrieval, generator=fake_generator)
        await engine.evaluate_nodes(session_id="s1", tree_id=tree.tree_id, node_ids=created)

        child = store.get_node(session_id="s1", tree_id=tree.tree_id, node_id=created[0])
        assert child is not None
        self.assertEqual(child.evaluations.cambridge.decision, EvaluationDecision.skipped)
        self.assertEqual(child.evaluations.heidelberg.decision, EvaluationDecision.keep)
        self.assertEqual(len(calls), 1)
        self.assertEqual([call[0] for call in retrieval.calls], ["heidelberg_1840_1914"])

    async def test_retrieval_uses_agent_pack_ids(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        _, created = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[generated_child()],
        )
        retrieval = FakeRetrievalStore()

        async def fake_generator(*args, **kwargs):
            return '{"decision":"keep","rule":"Logical_Sequencing","evidence_snippet":null,"reason":"The branch follows."}'

        engine = BonsaiEngine(state_store=store, retrieval_store=retrieval, generator=fake_generator)
        await engine.evaluate_nodes(session_id="s1", tree_id=tree.tree_id, node_ids=created)

        pack_ids = {call[0] for call in retrieval.calls}
        self.assertEqual(pack_ids, {"cambridge_1820_1914", "heidelberg_1840_1914"})
        for _, query, _ in retrieval.calls:
            self.assertIn("discipline", query)
            self.assertNotIn("Child", query)

    async def test_invalid_evaluator_json_marks_tree_failed(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        _, created = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[generated_child()],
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
                raw='{"decision":"skipped","rule":"Logical_Sequencing","evidence_snippet":null,"reason":"skip"}',
            )

    def test_evaluator_nulls_snippet_copied_from_candidate_thesis(self) -> None:
        evaluation = BonsaiEngine._parse_evaluation(
            agent_id="cambridge",
            candidate_thesis="Curriculum choice reveals national values and historical priorities, shaping collective identity.",
            parent_thesis="A society reveals itself through how it educates citizens.",
            retrieved_snippets=[
                snippet("The curriculum and public instruction may reveal an older national priority.")
            ],
            raw='{"decision":"keep","rule":"Empirical_Verification","evidence_snippet":"Curriculum choice reveals national values and historical priorities","reason":"Snippet copied from thesis."}',
        )

        self.assertIsNone(evaluation.evidence_snippet)

    def test_evaluator_nulls_random_chunk_snippet_with_weak_overlap(self) -> None:
        evaluation = BonsaiEngine._parse_evaluation(
            agent_id="cambridge",
            candidate_thesis="Education systems prioritize obedience over critical thinking to maintain social hierarchy.",
            parent_thesis="A society reveals itself through how it educates citizens.",
            retrieved_snippets=[
                snippet("the fag ging system is allowed on all hands to be very much humanized")
            ],
            raw='{"decision":"keep","rule":"Empirical_Verification","evidence_snippet":"the fag ging system is allowed on all hands to be very much humanized","reason":"Weakly related snippet."}',
        )

        self.assertIsNone(evaluation.evidence_snippet)

    def test_evaluator_keeps_grounded_snippet_with_meaningful_overlap(self) -> None:
        evaluation = BonsaiEngine._parse_evaluation(
            agent_id="cambridge",
            candidate_thesis="Education systems prioritize obedience over critical thinking to maintain social hierarchy.",
            parent_thesis="A society reveals itself through how it educates citizens.",
            retrieved_snippets=[
                snippet("college discipline encouraged obedience and preserved social hierarchy among students")
            ],
            raw='{"decision":"keep","rule":"Empirical_Verification","evidence_snippet":"discipline encouraged obedience and preserved social hierarchy among students","reason":"Evidence supports obedience and hierarchy."}',
        )

        self.assertEqual(
            evaluation.evidence_snippet,
            "discipline encouraged obedience and preserved social hierarchy among students",
        )


if __name__ == "__main__":
    unittest.main()

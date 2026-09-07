import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import (
    AgentEvaluation,
    AgentRuleScore,
    BonsaiEvaluationStatus,
    EvaluationDecision,
    GeneratedChildNode,
)
from app.worldview.bonsai_engine import BonsaiEngine, parse_agent_evaluation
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


def evaluator_json(agent_id: str, scores: tuple[int, int, int] = (1, 0, 1)) -> str:
    return json.dumps(
        {
            "rule_scores": [
                {
                    "rule": rule,
                    "score": score,
                    "reason": f"{rule} receives score {score}.",
                }
                for rule, score in zip(AGENT_RULES[agent_id], scores)
            ],
            "reason": "The branch is measured against all three worldview rules.",
        }
    )


class FakeRetrievalStore:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int]] = []

    def retrieve(self, pack_id: str, query: str, k: int):
        self.calls.append((pack_id, query, k))
        return []


def generated_child(display_text: str = "Child A") -> GeneratedChildNode:
    return GeneratedChildNode(
        branch_role="mechanism",
        new_contribution=f"{display_text} adds a distinct mechanism.",
        display_text=display_text,
        bm25_keywords=["discipline", "college", "instruction"],
    )


class TestBonsaiEngine(unittest.IsolatedAsyncioTestCase):
    async def test_grow_calls_generator_and_adds_children(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")

        async def fake_generator(*args, **kwargs):
            self.assertEqual(kwargs["response_format"]["type"], "json_schema")
            self.assertEqual(kwargs["max_tokens"], 1200)
            self.assertEqual(kwargs["operation_name"], "Generator")
            return (
                '{"status":"success","error_message":null,'
                '"child_nodes":['
                '{"branch_role":"mechanism",'
                '"new_contribution":"Daily instruction makes discipline habitual.",'
                '"display_text":"College discipline trains obedience through daily instruction.",'
                '"bm25_keywords":["discipline","college","instruction"]},'
                '{"branch_role":"consequence",'
                '"new_contribution":"Academic rank preserves inherited social station.",'
                '"display_text":"University rank preserves station through classical education.",'
                '"bm25_keywords":["rank","station","classical education"]},'
                '{"branch_role":"countercondition",'
                '"new_contribution":"Industrial utility may displace broader education.",'
                '"display_text":"Mechanical instruction may narrow education to industrial utility.",'
                '"bm25_keywords":["mechanical instruction","industry","utility"]}'
                "]}"
            )

        engine = BonsaiEngine(
            state_store=store,
            retrieval_store=FakeRetrievalStore(),
            generator=fake_generator,
        )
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
        self.assertEqual(
            updated.nodes[1].thesis,
            "College discipline trains obedience through daily instruction.",
        )
        self.assertEqual(
            updated.nodes[1].bm25_keywords, ["discipline", "college", "instruction"]
        )
        self.assertEqual(updated.nodes[1].branch_role, "mechanism")
        self.assertEqual(
            updated.nodes[1].new_contribution,
            "Daily instruction makes discipline habitual.",
        )

    async def test_grow_anachronism_error_does_not_add_children(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(
            session_id="s1", seed_thesis="TikTok algorithms shape attention."
        )

        async def fake_generator(*args, **kwargs):
            return (
                '{"status":"anachronism_error",'
                '"error_message":"Please reframe this around communication, speed of information, or public gossip.",'
                '"child_nodes":[]}'
            )

        engine = BonsaiEngine(
            state_store=store,
            retrieval_store=FakeRetrievalStore(),
            generator=fake_generator,
        )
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

    async def test_grow_rejects_expanded_node_before_generator_call(self) -> None:
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Root thesis")
        store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[generated_child()],
        )

        async def fake_generator(*args, **kwargs):
            self.fail("Generator must not be called for an expanded node")

        engine = BonsaiEngine(
            state_store=store,
            retrieval_store=FakeRetrievalStore(),
            generator=fake_generator,
        )

        with self.assertRaisesRegex(ValueError, "already been expanded"):
            await engine.grow(
                session_id="s1",
                tree_id=tree.tree_id,
                node_id=tree.root_node_id,
                schedule_evaluation=False,
            )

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
                alignment_score=0.333333,
                rule_scores=[
                    AgentRuleScore(
                        rule="Empirical_Verification",
                        score=1,
                        reason="Uses observable context.",
                    ),
                    AgentRuleScore(
                        rule="Logical_Sequencing",
                        score=-1,
                        reason="Makes a logical leap.",
                    ),
                    AgentRuleScore(
                        rule="Semantic_Precision", score=1, reason="Uses precise terms."
                    ),
                ],
                corpus_resonance=0.0,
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
            self.assertEqual(kwargs["response_format"]["type"], "json_schema")
            return evaluator_json("heidelberg")

        retrieval = FakeRetrievalStore()
        engine = BonsaiEngine(
            state_store=store, retrieval_store=retrieval, generator=fake_generator
        )
        await engine.evaluate_nodes(
            session_id="s1", tree_id=tree.tree_id, node_ids=created
        )

        child = store.get_node(
            session_id="s1", tree_id=tree.tree_id, node_id=created[0]
        )
        assert child is not None
        self.assertEqual(
            child.evaluations.cambridge.decision, EvaluationDecision.skipped
        )
        self.assertEqual(child.evaluations.heidelberg.decision, EvaluationDecision.keep)
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            [call[0] for call in retrieval.calls], ["heidelberg_1840_1914"]
        )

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

        async def fake_generator(system_prompt, *args, **kwargs):
            self.assertEqual(kwargs["response_format"]["type"], "json_schema")
            agent_id = (
                "cambridge"
                if "Empirical_Verification" in system_prompt
                else "heidelberg"
            )
            return evaluator_json(agent_id)

        engine = BonsaiEngine(
            state_store=store, retrieval_store=retrieval, generator=fake_generator
        )
        await engine.evaluate_nodes(
            session_id="s1", tree_id=tree.tree_id, node_ids=created
        )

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

        engine = BonsaiEngine(
            state_store=store,
            retrieval_store=FakeRetrievalStore(),
            generator=fake_generator,
        )
        await engine.evaluate_nodes(
            session_id="s1", tree_id=tree.tree_id, node_ids=created
        )

        updated = store.get_tree(session_id="s1", tree_id=tree.tree_id)
        assert updated is not None
        self.assertEqual(updated.evaluation_status, BonsaiEvaluationStatus.failed)
        self.assertTrue(updated.evaluation_errors)

    def test_evaluator_rejects_backend_owned_fields_from_llm(self) -> None:
        with self.assertRaises(ValueError):
            parse_agent_evaluation(
                agent_id="cambridge",
                raw=json.dumps(
                    {
                        **json.loads(evaluator_json("cambridge")),
                        "decision": "skipped",
                    }
                ),
            )

    def test_evaluator_derives_keep_and_alignment_from_rule_scores(self) -> None:
        evaluation = parse_agent_evaluation(
            agent_id="cambridge",
            raw=evaluator_json("cambridge", scores=(1, 0, 1)),
            corpus_resonance=0.75,
        )

        self.assertEqual(evaluation.decision, EvaluationDecision.keep)
        self.assertEqual(evaluation.alignment_score, 0.666667)
        self.assertEqual(evaluation.corpus_resonance, 0.75)
        self.assertEqual(
            [item.rule for item in evaluation.rule_scores], AGENT_RULES["cambridge"]
        )

    def test_evaluator_derives_prune_when_any_rule_score_is_negative(self) -> None:
        evaluation = parse_agent_evaluation(
            agent_id="heidelberg",
            raw=evaluator_json("heidelberg", scores=(1, -1, 1)),
        )

        self.assertEqual(evaluation.decision, EvaluationDecision.prune)
        self.assertEqual(evaluation.alignment_score, 0.333333)

    def test_neutral_scores_keep_and_each_rule_can_independently_prune(self) -> None:
        for agent_id in AGENT_RULES:
            for negative_index in (None, 0, 1, 2):
                with self.subTest(agent_id=agent_id, negative_index=negative_index):
                    scores = [0, 0, 0] if negative_index is None else [1, 1, 1]
                    if negative_index is not None:
                        scores[negative_index] = -1
                    evaluation = parse_agent_evaluation(
                        agent_id=agent_id,
                        raw=evaluator_json(agent_id, scores=tuple(scores)),
                    )
                    self.assertEqual(
                        evaluation.decision,
                        EvaluationDecision.keep
                        if negative_index is None
                        else EvaluationDecision.prune,
                    )
                    if negative_index is None:
                        self.assertEqual(evaluation.alignment_score, 0.0)

    def test_evaluator_rejects_wrong_agent_rule_set(self) -> None:
        with self.assertRaisesRegex(ValueError, "must score each cambridge rule"):
            parse_agent_evaluation(
                agent_id="cambridge",
                raw=evaluator_json("heidelberg"),
            )


if __name__ == "__main__":
    unittest.main()

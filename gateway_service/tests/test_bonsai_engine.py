import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.bonsai import (
    AgentEvaluation,
    BonsaiEvaluationStatus,
    EVALUATOR_MAX_TOKENS,
    EVALUATOR_REASON_MAX_CHARS,
    EvaluationDecision,
    GeneratedChildNode,
)
from app.worldview.bonsai_engine import BonsaiEngine, parse_agent_evaluation
from app.worldview.bonsai_state import BonsaiStateStore
from principle_fixtures import empty_annotation, principle_fields


def evaluator_json(
    agent_id: str,
    stance: str = "support",
    *,
    candidate_thesis: str = "The candidate makes a grounded claim.",
) -> str:
    return json.dumps(
        {
            "stance": stance,
            "candidate_basis": candidate_thesis,
            "reason": "The claim agrees with my commitments.",
            "principle_annotation": empty_annotation(agent_id),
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
        debate_position="supports",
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
                "{"
                '"debate_position":"supports",'
                '"new_contribution":"Daily instruction makes discipline habitual.",'
                '"display_text":"College discipline trains obedience through daily instruction.",'
                '"bm25_keywords":["discipline","college","instruction"]},'
                "{"
                '"debate_position":"challenges",'
                '"new_contribution":"Academic rank preserves inherited social station.",'
                '"display_text":"University rank preserves station through classical education.",'
                '"bm25_keywords":["rank","station","classical education"]},'
                "{"
                '"debate_position":"qualifies",'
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
        self.assertEqual(updated.nodes[1].debate_position, "supports")
        self.assertEqual(
            updated.nodes[1].new_contribution,
            "Daily instruction makes discipline habitual.",
        )

    async def test_deeper_growth_keeps_original_seed(self):
        store = BonsaiStateStore()
        tree = store.create_tree(session_id="s1", seed_thesis="Exams stress me out")
        _, children = store.add_children(
            session_id="s1",
            tree_id=tree.tree_id,
            parent_id=tree.root_node_id,
            child_nodes=[generated_child("Tests can reward recall")],
        )

        async def fake(system, user, **kwargs):
            self.assertIn("Original seed:\nExams stress me out", user)
            self.assertIn("Parent thesis:\nTests can reward recall", user)
            return json.dumps(
                {
                    "status": "success",
                    "error_message": None,
                    "child_nodes": [
                        {
                            "debate_position": position,
                            "new_contribution": f"Idea {i}",
                            "display_text": f"Argument {i}",
                            "bm25_keywords": ["study", "college", "exam"],
                        }
                        for i, position in enumerate(
                            ("supports", "challenges", "qualifies")
                        )
                    ],
                }
            )

        engine = BonsaiEngine(
            state_store=store, retrieval_store=FakeRetrievalStore(), generator=fake
        )
        result = await engine.grow(
            session_id="s1",
            tree_id=tree.tree_id,
            node_id=children[0],
            schedule_evaluation=False,
        )
        self.assertEqual(len(result.created_node_ids), 3)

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
                **principle_fields("cambridge"),
                agent_id="cambridge",
                decision=EvaluationDecision.prune,
                stance="oppose",
                candidate_basis="Root thesis",
                alignment_score=-1,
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

        calls: list[tuple[str, str]] = []

        async def fake_generator(system_prompt, user_prompt, **kwargs):
            calls.append((system_prompt, user_prompt))
            self.assertEqual(kwargs["response_format"]["type"], "json_schema")
            self.assertEqual(kwargs["max_tokens"], EVALUATOR_MAX_TOKENS)
            return evaluator_json("heidelberg", candidate_thesis="Child A")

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
        self.assertNotIn("Candidate debate position", calls[0][1])
        self.assertIn("Candidate child thesis:\nChild A", calls[0][1])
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
            agent_id = "cambridge" if "Cambridge NPC" in system_prompt else "heidelberg"
            return evaluator_json(agent_id, candidate_thesis="Child A")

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
                candidate_thesis="The candidate makes a grounded claim.",
            )

    def test_stance_controls_pruning_and_alignment(self):
        for stance, alignment, decision in (
            ("support", 1, "keep"),
            ("undecided", 0, "keep"),
            ("oppose", -1, "prune"),
        ):
            for agent in ("cambridge", "heidelberg"):
                result = parse_agent_evaluation(
                    agent_id=agent,
                    raw=evaluator_json(agent, stance),
                    candidate_thesis="The candidate makes a grounded claim.",
                )
                self.assertEqual(
                    (result.stance, result.alignment_score, result.decision),
                    (stance, alignment, decision),
                )

    def test_missing_or_invented_quote_cannot_prune(self):
        for quote in ("", "An invented claim", " ".join(["word"] * 41)):
            result = parse_agent_evaluation(
                agent_id="heidelberg",
                raw=json.dumps(
                    {"stance": "oppose", "candidate_basis": quote, "reason": "Conflict",
                     "principle_annotation": empty_annotation("heidelberg")}
                ),
                candidate_thesis="The candidate makes a grounded claim.",
            )
            self.assertEqual(result.stance, "undecided")
            self.assertEqual(result.decision, "keep")
            self.assertTrue(result.grounding_corrected)
            self.assertEqual(result.candidate_basis, "")

    def test_normalized_quote_is_accepted(self):
        result = parse_agent_evaluation(
            agent_id="cambridge",
            raw=evaluator_json("cambridge", candidate_thesis="A CLEAR claim."),
            candidate_thesis="A clear   claim.",
        )
        self.assertEqual(result.stance, "support")
        self.assertFalse(result.grounding_corrected)

    def test_blank_reason_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_agent_evaluation(
                agent_id="cambridge",
                raw=json.dumps(
                    {"stance": "undecided", "candidate_basis": "", "reason": " ",
                     "principle_annotation": empty_annotation("cambridge")}
                ),
                candidate_thesis="A claim.",
            )

    def test_complete_reason_is_preserved_beyond_prompt_word_target(self):
        reason = "This explanation is complete. " * 12
        result = parse_agent_evaluation(
            agent_id="cambridge",
            raw=json.dumps(
                {"stance": "undecided", "candidate_basis": "", "reason": reason,
                 "principle_annotation": empty_annotation("cambridge")}
            ),
            candidate_thesis="A claim.",
        )
        self.assertEqual(result.reason, reason.strip())

    def test_oversized_reason_is_rejected_not_silently_cut(self):
        with self.assertRaises(ValueError):
            parse_agent_evaluation(
                agent_id="cambridge",
                raw=json.dumps({"stance": "undecided", "candidate_basis": "",
                                "principle_annotation": empty_annotation("cambridge"),
                                "reason": "x" * (EVALUATOR_REASON_MAX_CHARS + 1)}),
                candidate_thesis="A claim.",
            )


if __name__ == "__main__":
    unittest.main()

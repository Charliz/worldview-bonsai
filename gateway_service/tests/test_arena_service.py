import unittest
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.worldview import ArenaAction, ModeratorPayload, NPCPayload, NPCTurnPayload, StyleDriftPayload, ThreadStatus
from app.worldview.arena_service import ArenaService
from app.worldview.artifact_service import ArtifactRecord
from app.worldview.npc_registry import NPCProfile
from app.worldview.state.counterfactual_state import counterfactual_state_store
from app.worldview.state.dialogue_state import dialogue_state_store
from app.worldview.state.thread_state import thread_state_store
from app.worldview.types import RetrievedChunk


def _turn(response, npc_id: str):
    return next(turn for turn in response.npc_turns if turn.npc_id == npc_id)


def _npc_turn_payload(npc_id: str, message: str) -> NPCTurnPayload:
    return NPCTurnPayload(
        npc_id=npc_id,
        display_name=f"{npc_id.title()} Student",
        pack_id=f"{npc_id}_pack",
        message_text=message,
        evidence=[],
        style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
    )


class TestArenaService(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        for session_id in ["s_test", "s_hist", "s_cf"]:
            counterfactual_state_store.reset_session(session_id)
            thread_state_store.reset_session(session_id)
        dialogue_state_store.turns.clear()

    def _artifact(self) -> ArtifactRecord:
        return ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

    async def test_generic_candidate_rerank_uses_same_context(self) -> None:
        service = ArenaService()
        calls = []

        async def fake_generate(**kwargs):
            calls.append(kwargs)
            score = [20, 5, 12][len(calls) - 1]
            return NPCPayload(
                message_text=f"candidate-{len(calls)}",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=score, london_judge_score=None),
            )

        with patch.object(service, "_generate_npc_payload", new=AsyncMock(side_effect=fake_generate)):
            best = await service._generate_best_of_k(
                npc=NPCProfile(
                    npc_id="npc_a",
                    display_name="NPC A",
                    pack_id="cambridge_1820_1914",
                    prompt_profile_key="cambridge",
                    candidate_count=3,
                    enabled=True,
                ),
                user_message="Debate this",
                evidence_context="ARTIFACT+CHUNKS-CONTEXT",
                evidence_refs=[],
                turn_role="reply",
                round_index=1,
                reply_target="Opponent:\nPoint",
            )

        self.assertEqual(best.message_text, "candidate-2")
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call["evidence_context"] == "ARTIFACT+CHUNKS-CONTEXT" for call in calls))
        self.assertTrue(all(call["reply_target"] == "Opponent:\nPoint" for call in calls))

    async def test_start_round_returns_two_turns_and_second_sees_first(self) -> None:
        service = ArenaService()
        history_inputs = []
        reply_targets = []

        async def fake_best_of_k(**kwargs):
            history_inputs.append(kwargs.get("dialogue_history") or "")
            reply_targets.append(kwargs.get("reply_target"))
            idx = len(history_inputs)
            return NPCPayload(
                message_text=f"turn-{idx}",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=2, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), None, None, None, None)),
            ),
        ):
            response = await service.respond(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=self._artifact(),
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )

        self.assertEqual(response.status, ThreadStatus.awaiting_user)
        self.assertEqual(len(response.npc_turns), 2)
        self.assertEqual(history_inputs[0], "")
        self.assertIsNone(reply_targets[0])
        self.assertEqual(reply_targets[1], "Cambridge Student (cambridge):\nturn-1")

    async def test_continue_round_first_speaker_answers_previous_second_speaker(self) -> None:
        service = ArenaService()
        artifact = self._artifact()
        reply_targets = []

        async def fake_best_of_k(**kwargs):
            reply_targets.append(kwargs.get("reply_target"))
            idx = len(reply_targets)
            return NPCPayload(
                message_text=f"turn-{idx}",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=idx, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), None, None, None, None)),
            ),
        ):
            await service.respond(
                session_id="s_hist",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )
            reply_targets.clear()
            response = await service.respond(
                session_id="s_hist",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.continue_round,
                user_message=None,
            )

        self.assertEqual(response.round_index, 2)
        self.assertEqual(reply_targets[0], "Heidelberg Student (heidelberg):\nturn-2")
        self.assertEqual(reply_targets[1], "Cambridge Student (cambridge):\nturn-1")

    async def test_start_round_includes_all_retrieved_citations(self) -> None:
        service = ArenaService()
        artifact = self._artifact()
        cam_chunks = [
            RetrievedChunk(chunk_id="chunk_cam_1", pack_id="cambridge_1820_1914", source_id="src1", text="Cambridge 1", score=1.2),
            RetrievedChunk(chunk_id="chunk_cam_2", pack_id="cambridge_1820_1914", source_id="src2", text="Cambridge 2", score=1.1),
        ]
        hei_chunks = [
            RetrievedChunk(chunk_id="chunk_hei_1", pack_id="heidelberg_1840_1914", source_id="src3", text="Heidelberg 1", score=1.0),
            RetrievedChunk(chunk_id="chunk_hei_2", pack_id="heidelberg_1840_1914", source_id="src4", text="Heidelberg 2", score=0.9),
        ]

        async def fake_best_of_k(**kwargs):
            return NPCPayload(
                message_text="Debate message",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", side_effect=[cam_chunks, hei_chunks]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), None, None, None, None)),
            ),
        ):
            response = await service.respond(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )

        cambridge = _turn(response, "cambridge")
        self.assertEqual([ref.kind for ref in cambridge.evidence], ["artifact", "native_chunk", "native_chunk"])
        self.assertEqual([ref.chunk_id for ref in cambridge.evidence[1:]], ["chunk_cam_1", "chunk_cam_2"])
        heidelberg = _turn(response, "heidelberg")
        self.assertEqual([ref.chunk_id for ref in heidelberg.evidence[1:]], ["chunk_hei_1", "chunk_hei_2"])

    async def test_counterfactual_clarification_returns_two_turns_and_keeps_round_index(self) -> None:
        service = ArenaService()
        artifact = self._artifact()

        async def fake_best_of_k(**kwargs):
            return NPCPayload(
                message_text="Debate turn",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), None, None, None, None)),
            ),
            patch.object(
                service,
                "_generate_clarification_npc_payload",
                new=AsyncMock(
                    side_effect=[
                        NPCPayload(
                            message_text="I do not know this term. What does it do?",
                            evidence=[],
                            style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
                        ),
                        NPCPayload(
                            message_text="What practical function has it?",
                            evidence=[],
                            style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
                        ),
                    ]
                ),
            ),
        ):
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )
            response = await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.counterfactual,
                user_message="What if students had smartphones?",
            )

        self.assertTrue(response.needs_clarification)
        self.assertEqual(response.status, ThreadStatus.awaiting_clarification)
        self.assertEqual(response.round_index, 1)
        self.assertEqual(len(response.npc_turns), 2)

    async def test_counterfactual_second_call_can_complete_round_with_translation(self) -> None:
        service = ArenaService()
        artifact = self._artifact()

        async def fake_best_of_k(**kwargs):
            return NPCPayload(
                message_text="Counterfactual turn",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=2, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), ["f1"], ["s1"], "bottleneck", 62)),
            ),
        ):
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.counterfactual,
                user_message="What if students had smartphones?",
            )
            response = await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.counterfactual,
                user_message="What if students had smartphones?",
            )

        self.assertFalse(response.needs_clarification)
        self.assertEqual(response.status, ThreadStatus.awaiting_user)
        self.assertEqual(response.first_order_effects, ["f1"])
        self.assertEqual(response.second_order_effects, ["s1"])
        self.assertEqual(response.failure_point, "bottleneck")
        self.assertEqual(response.plausibility_score, 62)
        self.assertIsNotNone(response.moderator_translation)

    async def test_counterfactual_round_uses_pivot_roles_and_targets(self) -> None:
        service = ArenaService()
        artifact = self._artifact()
        calls = []

        async def fake_best_of_k(**kwargs):
            calls.append(kwargs)
            return NPCPayload(
                message_text=f"turn-{len(calls)}",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=2, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), ["f1"], ["s1"], "bottleneck", 62)),
            ),
        ):
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )
            calls.clear()
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.counterfactual,
                user_message="What if women could attend universities on an equal basis with men?",
            )

        self.assertEqual(calls[0]["turn_role"], "counterfactual_first")
        self.assertIsNone(calls[0]["reply_target"])
        self.assertEqual(calls[1]["turn_role"], "counterfactual_reply")
        self.assertEqual(calls[1]["reply_target"], "Cambridge Student (cambridge):\nturn-1")

    async def test_continue_after_counterfactual_keeps_counterfactual_prompt(self) -> None:
        service = ArenaService()
        artifact = self._artifact()
        calls = []

        async def fake_best_of_k(**kwargs):
            calls.append(kwargs)
            return NPCPayload(
                message_text=f"turn-{len(calls)}",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=2, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), ["f1"], ["s1"], "bottleneck", 62)),
            ),
        ):
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.counterfactual,
                user_message="What if women could attend universities on an equal basis with men?",
            )
            calls.clear()
            await service.respond(
                session_id="s_cf",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.continue_round,
                user_message=None,
            )

        self.assertEqual(calls[0]["turn_role"], "continuing_first")
        self.assertEqual(calls[1]["turn_role"], "reply")
        self.assertTrue(all("women could attend universities" in call["user_message"] for call in calls))

    def test_counterfactual_retrieval_query_prioritizes_user_counterfactual(self) -> None:
        service = ArenaService()
        artifact = self._artifact()
        user_message = "What if women could attend universities on an equal basis with men?"
        npc = NPCProfile(
            npc_id="cambridge",
            display_name="Cambridge Student",
            pack_id="cambridge_1820_1914",
            prompt_profile_key="cambridge",
            candidate_count=1,
            enabled=True,
        )

        query = service._build_counterfactual_retrieval_intent(artifact, user_message, npc=npc).query

        self.assertTrue(query.startswith(user_message))
        self.assertIn("Title", query)
        self.assertIn("women", query)
        self.assertIn("universities", query)
        self.assertIn("cambridge", query)

    async def test_reset_clears_artifact_thread_and_requires_new_start(self) -> None:
        service = ArenaService()
        artifact = self._artifact()

        async def fake_best_of_k(**kwargs):
            return NPCPayload(
                message_text="Round turn",
                evidence=kwargs["evidence_refs"],
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_best_of_k", new=AsyncMock(side_effect=fake_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=(ModeratorPayload(agreement="A", disagreement_axis="method"), None, None, None, None)),
            ),
        ):
            await service.respond(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.start,
                user_message="Debate this artifact",
            )
            reset_response = await service.respond(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                action=ArenaAction.reset,
                user_message=None,
            )

        self.assertTrue(reset_response.reset_applied)
        self.assertEqual(reset_response.status, ThreadStatus.reset)
        self.assertEqual(reset_response.round_index, 0)
        self.assertEqual(dialogue_state_store.get_recent_turns("s_test", artifact.id, 10), [])

    async def test_continue_requires_awaiting_user_state(self) -> None:
        service = ArenaService()
        with self.assertRaisesRegex(ValueError, "continue is only valid"):
            await service.respond(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=self._artifact(),
                action=ArenaAction.continue_round,
                user_message=None,
            )

    def test_extract_message_text_raises_on_invalid_structured_output(self) -> None:
        service = ArenaService()
        with self.assertRaises(HTTPException) as ctx:
            service._extract_message_text("message_text: not json", log_label="npc:test")
        self.assertEqual(ctx.exception.status_code, 502)

    async def test_moderator_response_format_is_strict_only_for_counterfactual(self) -> None:
        service = ArenaService()
        turns = [
            _npc_turn_payload("cambridge", "Cambridge turn"),
            _npc_turn_payload("heidelberg", "Heidelberg turn"),
        ]
        debate_raw = (
            '{"agreement":"A","disagreement_axis":"values",'
            '"npc_assumptions":{"cambridge":"A","heidelberg":"B"},'
            '"next_question_to_user":"Q?","suggested_counterfactual_prompt":"What if?"}'
        )
        counterfactual_raw = (
            '{"agreement":"A","disagreement_axis":"values",'
            '"npc_assumptions":{"cambridge":"A","heidelberg":"B"},'
            '"next_question_to_user":"Q?","suggested_counterfactual_prompt":"What if?",'
            '"first_order_effects":["f1","f2"],"second_order_effects":["s1"],'
            '"failure_point":"bottleneck","plausibility_score":55}'
        )

        with patch("app.worldview.arena_service.generate_text", new=AsyncMock(side_effect=[debate_raw, counterfactual_raw])) as mock_generate:
            await service._generate_moderator(npc_turns=turns, user_message="Debate this", counterfactual=False)
            await service._generate_moderator(npc_turns=turns, user_message="What if?", counterfactual=True)

        debate_format = mock_generate.await_args_list[0].kwargs["response_format"]
        counterfactual_format = mock_generate.await_args_list[1].kwargs["response_format"]
        self.assertEqual(debate_format, {"type": "json_object"})
        self.assertEqual(counterfactual_format["type"], "json_schema")
        schema = counterfactual_format["json_schema"]["schema"]
        self.assertEqual(schema["properties"]["first_order_effects"]["minItems"], 2)
        self.assertEqual(schema["properties"]["second_order_effects"]["minItems"], 1)
        self.assertEqual(schema["properties"]["npc_assumptions"]["required"], ["cambridge", "heidelberg"])

    async def test_counterfactual_moderator_rejects_missing_analysis_fields(self) -> None:
        service = ArenaService()
        turns = [
            _npc_turn_payload("cambridge", "Cambridge turn"),
            _npc_turn_payload("heidelberg", "Heidelberg turn"),
        ]
        raw = (
            '{"agreement":"A","disagreement_axis":"values",'
            '"npc_assumptions":{"cambridge":"A","heidelberg":"B"},'
            '"next_question_to_user":"Q?","suggested_counterfactual_prompt":"What if?",'
            '"first_order_effects":[],"second_order_effects":[],'
            '"failure_point":null,"plausibility_score":null}'
        )

        with patch("app.worldview.arena_service.generate_text", new=AsyncMock(return_value=raw)):
            with self.assertRaises(HTTPException) as ctx:
                await service._generate_moderator(npc_turns=turns, user_message="What if?", counterfactual=True)

        self.assertEqual(ctx.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()

import unittest
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.worldview import ArenaMode, ModeratorPayload, NPCPayload, StyleDriftPayload
from app.worldview.arena_service import ArenaService
from app.worldview.artifact_service import ArtifactRecord
from app.worldview.npc_registry import NPCProfile
from app.worldview.state.counterfactual_state import counterfactual_state_store
from app.worldview.state.dialogue_state import dialogue_state_store
from app.worldview.types import RetrievedChunk


def _turn(response, npc_id: str):
    return next(turn for turn in response.npc_turns if turn.npc_id == npc_id)


class TestArenaService(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        counterfactual_state_store.reset_session("s_test")
        dialogue_state_store.turns.clear()

    async def test_npc_k_candidates_use_same_evidence_context_before_rerank(self) -> None:
        service = ArenaService()

        calls = []

        async def fake_generate_npc_payload(**kwargs):
            calls.append(kwargs)
            score = [20, 5, 12][len(calls) - 1]
            return NPCPayload(
                message_text=f"candidate-{len(calls)}",
                evidence=kwargs["evidence_refs"],
                assumption=None,
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(
                    modern_leak_flags=[],
                    heuristic_score=score,
                    london_judge_score=None,
                ),
            )

        with patch.object(service, "_generate_npc_payload", new=AsyncMock(side_effect=fake_generate_npc_payload)):
            best = await service._generate_npc_best_of_k(
                npc=NPCProfile(
                    npc_id="cambridge",
                    display_name="Cambridge Student",
                    pack_id="cambridge_1820_1914",
                    prompt_profile_key="cambridge",
                    candidate_count=3,
                    enabled=True,
                ),
                user_message="Debate this",
                evidence_context="ARTIFACT+CHUNKS-CONTEXT",
                evidence_refs=[],
            )

        self.assertEqual(best.message_text, "candidate-2")
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call["evidence_context"] == "ARTIFACT+CHUNKS-CONTEXT" for call in calls))

    async def test_generate_npc_payload_backfills_fields_from_labeled_plain_text(self) -> None:
        service = ArenaService()
        raw = (
            "A substantive debate response in prose.\n\n"
            "Assumption: Strict discipline favors top performers over average learners.\n\n"
            "Question to opponent: How do you protect average learners under rigid standards?\n\n"
            "Question to user: Should universities optimize for excellence or inclusion?"
        )

        with patch("app.worldview.arena_service.generate_text", new=AsyncMock(return_value=raw)):
            payload = await service._generate_npc_payload(
                role_name="a Cambridge student (1820-1914)",
                prompt_profile_key="cambridge",
                user_message="Debate this",
                evidence_context="context",
                evidence_refs=[],
            )

        self.assertEqual(payload.assumption, "Strict discipline favors top performers over average learners.")
        self.assertEqual(
            payload.question_to_opponent,
            "How do you protect average learners under rigid standards?",
        )
        self.assertEqual(
            payload.question_to_user,
            "Should universities optimize for excellence or inclusion?",
        )
        self.assertNotIn("Assumption:", payload.message_text)
        self.assertNotIn("Question to opponent:", payload.message_text)
        self.assertNotIn("Question to user:", payload.message_text)

    async def test_generate_counterfactual_npc_payload_backfills_fields_from_labeled_plain_text(self) -> None:
        service = ArenaService()
        raw = (
            "A counterfactual response in prose.\n\n"
            "Assumption: Institutions adapt slowly to communication shocks.\n\n"
            "Question to opponent: Why would elite rules not absorb the new medium?\n\n"
            "Question to user: Should we assume broad or restricted access?"
        )

        with patch("app.worldview.arena_service.generate_text", new=AsyncMock(return_value=raw)):
            payload = await service._generate_counterfactual_npc_payload(
                role_name="a Heidelberg student (1840-1914)",
                prompt_profile_key="heidelberg",
                user_message="Counterfactual prompt",
                evidence_context="context",
                evidence_refs=[],
            )

        self.assertEqual(payload.assumption, "Institutions adapt slowly to communication shocks.")
        self.assertEqual(
            payload.question_to_opponent,
            "Why would elite rules not absorb the new medium?",
        )
        self.assertEqual(
            payload.question_to_user,
            "Should we assume broad or restricted access?",
        )
        self.assertNotIn("Assumption:", payload.message_text)
        self.assertNotIn("Question to opponent:", payload.message_text)
        self.assertNotIn("Question to user:", payload.message_text)

    def test_base_evidence_refs_include_artifact_even_when_no_chunks(self) -> None:
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )
        evidence = ArenaService._base_evidence_refs(artifact, chunks=[])

        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0].kind, "artifact")
        self.assertEqual(evidence[0].artifact_id, "artifact_1")

    def test_retrieval_query_uses_title_user_message_and_tags(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Discipline and Class",
            teaser="A claim about elite formation",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["discipline", "institutions"],
        )

        with patch.object(service.retrieval_store, "retrieve", return_value=[]) as mock_retrieve:
            service._retrieve_supporting_chunks(
                artifact,
                "How does this shape student behavior?",
                target_pack_id="heidelberg_1840_1914",
            )

        self.assertEqual(mock_retrieve.call_count, 1)
        target_pack, query = mock_retrieve.call_args.args
        self.assertEqual(target_pack, "heidelberg_1840_1914")
        self.assertIn("Discipline and Class", query)
        self.assertIn("discipline institutions", query)
        self.assertIn("How does this shape student behavior?", query)

    async def test_run_debate_includes_artifact_and_chunk_citations(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )
        cambridge_chunk_1 = RetrievedChunk(
            chunk_id="chunk_cam_1",
            pack_id="cambridge_1820_1914",
            source_id="source_cam_1",
            text="Supporting Cambridge chunk text 1",
            score=1.2,
        )
        cambridge_chunk_2 = RetrievedChunk(
            chunk_id="chunk_cam_2",
            pack_id="cambridge_1820_1914",
            source_id="source_cam_2",
            text="Supporting Cambridge chunk text 2",
            score=1.1,
        )
        heidelberg_chunk_1 = RetrievedChunk(
            chunk_id="chunk_hei_1",
            pack_id="heidelberg_1840_1914",
            source_id="source_hei_1",
            text="Supporting Heidelberg chunk text 1",
            score=1.2,
        )
        heidelberg_chunk_2 = RetrievedChunk(
            chunk_id="chunk_hei_2",
            pack_id="heidelberg_1840_1914",
            source_id="source_hei_2",
            text="Supporting Heidelberg chunk text 2",
            score=1.1,
        )

        async def fake_generate_npc_payload(**kwargs):
            return NPCPayload(
                message_text="Debate message",
                evidence=kwargs["evidence_refs"],
                assumption="Assumption",
                question_to_opponent="Question?",
                question_to_user=None,
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=4, london_judge_score=None),
            )

        with (
            patch.object(
                service,
                "_retrieve_supporting_chunks",
                side_effect=[
                    [cambridge_chunk_1, cambridge_chunk_2],
                    [heidelberg_chunk_1, heidelberg_chunk_2],
                ],
            ),
            patch.object(service, "_generate_npc_payload", new=AsyncMock(side_effect=fake_generate_npc_payload)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=ModeratorPayload(agreement="A", disagreement_axis="method")),
            ),
        ):
            response = await service.run_debate(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="Debate this",
                mode=ArenaMode.debate,
                period_hint=None,
            )

        cambridge = _turn(response, "cambridge")
        heidelberg = _turn(response, "heidelberg")
        self.assertEqual(len(cambridge.evidence), 3)
        self.assertEqual(cambridge.evidence[0].kind, "artifact")
        self.assertEqual(cambridge.evidence[1].kind, "native_chunk")
        self.assertEqual(cambridge.evidence[2].kind, "native_chunk")
        self.assertEqual(
            [ref.chunk_id for ref in cambridge.evidence[1:]],
            ["chunk_cam_1", "chunk_cam_2"],
        )
        self.assertTrue(all(ref.pack_id == "cambridge_1820_1914" for ref in cambridge.evidence[1:]))
        self.assertEqual(heidelberg.evidence[0].kind, "artifact")
        self.assertEqual(heidelberg.evidence[1].kind, "native_chunk")
        self.assertEqual(heidelberg.evidence[2].kind, "native_chunk")
        self.assertEqual(
            [ref.chunk_id for ref in heidelberg.evidence[1:]],
            ["chunk_hei_1", "chunk_hei_2"],
        )
        self.assertTrue(all(ref.pack_id == "heidelberg_1840_1914" for ref in heidelberg.evidence[1:]))

    async def test_run_debate_second_npc_sees_first_npc_turn_in_history(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        call_history_inputs: list[str] = []

        async def fake_generate_best_of_k(**kwargs):
            call_history_inputs.append(kwargs.get("dialogue_history") or "")
            idx = len(call_history_inputs)
            return NPCPayload(
                message_text=f"turn-{idx}",
                evidence=kwargs["evidence_refs"],
                assumption=None,
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=2, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_npc_best_of_k", new=AsyncMock(side_effect=fake_generate_best_of_k)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=ModeratorPayload(agreement="A", disagreement_axis="method")),
            ),
        ):
            response = await service.run_debate(
                session_id="s_hist",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="Debate this",
                mode=ArenaMode.debate,
                period_hint=None,
            )

        self.assertEqual(len(response.npc_turns), 2)
        self.assertEqual(call_history_inputs[0], "")
        self.assertIn("turn-1", call_history_inputs[1])

    async def test_run_debate_requires_exactly_two_npcs(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        with self.assertRaisesRegex(ValueError, "Exactly 2 active NPCs are required"):
            await service.run_debate(
                session_id="s_one_npc",
                session_npc_ids=["cambridge"],
                artifact=artifact,
                user_message="Debate this",
                mode=ArenaMode.debate,
                period_hint=None,
            )

    async def test_run_debate_artifact_only_when_no_supporting_chunks(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        async def fake_generate_npc_payload(**kwargs):
            return NPCPayload(
                message_text="Debate message",
                evidence=kwargs["evidence_refs"],
                assumption=None,
                question_to_opponent="Question?",
                question_to_user=None,
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=4, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_npc_payload", new=AsyncMock(side_effect=fake_generate_npc_payload)),
            patch.object(
                service,
                "_generate_moderator",
                new=AsyncMock(return_value=ModeratorPayload(agreement="A", disagreement_axis="method")),
            ),
        ):
            response = await service.run_debate(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="Debate this",
                mode=ArenaMode.debate,
                period_hint=None,
            )

        cambridge = _turn(response, "cambridge")
        heidelberg = _turn(response, "heidelberg")
        self.assertEqual(len(cambridge.evidence), 1)
        self.assertEqual(cambridge.evidence[0].kind, "artifact")
        self.assertIsNone(cambridge.evidence[0].chunk_id)
        self.assertEqual(cambridge.evidence[0].pack_id, "cambridge_1820_1914")
        self.assertEqual(len(heidelberg.evidence), 1)
        self.assertEqual(heidelberg.evidence[0].kind, "artifact")
        self.assertIsNone(heidelberg.evidence[0].chunk_id)
        self.assertEqual(heidelberg.evidence[0].pack_id, "cambridge_1820_1914")

    async def test_counterfactual_first_call_requests_clarification(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        async def fake_clarification_npc(**kwargs):
            return NPCPayload(
                message_text=f"Unfamiliar term clarification from {kwargs['role_name']}.",
                evidence=kwargs["evidence_refs"],
                assumption=None,
                question_to_opponent=None,
                question_to_user="Please explain the function.",
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=7, london_judge_score=None),
                stance=None,
                disagreement_axis=None,
            )

        with patch.object(
            service,
            "_generate_clarification_npc_payload",
            new=AsyncMock(side_effect=fake_clarification_npc),
        ):
            response = await service.run_counterfactual(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="What if they had smartphones?",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )
        self.assertTrue(response.needs_clarification)
        self.assertIsNone(response.moderator_translation)
        self.assertIsNone(response.first_order_effects)
        self.assertIsNone(response.second_order_effects)
        self.assertIsNone(response.failure_point)
        self.assertIsNone(response.plausibility_score)
        cambridge = _turn(response, "cambridge")
        heidelberg = _turn(response, "heidelberg")
        self.assertIsNone(cambridge.question_to_opponent)
        self.assertIsNotNone(cambridge.question_to_user)
        self.assertIsNone(heidelberg.question_to_opponent)
        self.assertIsNotNone(heidelberg.question_to_user)

    async def test_counterfactual_clarification_fallback_is_used_on_generation_error(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        with patch.object(
            service,
            "_generate_clarification_npc_payload",
            new=AsyncMock(side_effect=RuntimeError("llm unavailable")),
        ):
            response = await service.run_counterfactual(
                session_id="s_test_fallback",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="What if they had smartphones?",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )

        self.assertTrue(response.needs_clarification)
        cambridge = _turn(response, "cambridge")
        heidelberg = _turn(response, "heidelberg")
        self.assertIn("unfamiliar", cambridge.message_text.lower())
        self.assertIn("unfamiliar", heidelberg.message_text.lower())

    async def test_counterfactual_clarification_backfills_empty_question_to_user(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        async def fake_clarification_npc(**kwargs):
            return NPCPayload(
                message_text=f"Clarification message from {kwargs['role_name']}",
                evidence=kwargs["evidence_refs"],
                assumption=None,
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=7, london_judge_score=None),
                stance=None,
                disagreement_axis=None,
            )

        with patch.object(
            service,
            "_generate_clarification_npc_payload",
            new=AsyncMock(side_effect=fake_clarification_npc),
        ):
            response = await service.run_counterfactual(
                session_id="s_test_backfill_q",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="What if they had smartphones?",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )

        self.assertTrue(response.needs_clarification)
        self.assertEqual(
            _turn(response, "cambridge").question_to_user,
            "Could you describe the object by function rather than name?",
        )
        self.assertEqual(
            _turn(response, "heidelberg").question_to_user,
            "Could you describe the object by function rather than name?",
        )

    async def test_counterfactual_second_call_uses_translation_then_analysis(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        # First call sets clarification_attempted=True
        await service.run_counterfactual(
            session_id="s_test",
            session_npc_ids=["cambridge", "heidelberg"],
            artifact=artifact,
            user_message="What if they had smartphones?",
            mode=ArenaMode.counterfactual,
            period_hint=None,
        )

        async def fake_npc(**kwargs):
            return NPCPayload(
                message_text="Counterfactual analysis message",
                evidence=kwargs["evidence_refs"],
                assumption="Assume functional adoption.",
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(
                    modern_leak_flags=[],
                    heuristic_score=5,
                    london_judge_score=None,
                ),
            )

        with (
            patch.object(service, "_generate_counterfactual_npc_payload", new=AsyncMock(side_effect=fake_npc)),
            patch.object(
                service,
                "_generate_counterfactual_moderator",
                new=AsyncMock(
                    return_value=(
                        ModeratorPayload(agreement="Both see major effects.", disagreement_axis="method"),
                        ["f1"],
                        ["s1"],
                        "institutional inertia",
                        63,
                    )
                ),
            ),
        ):
            response = await service.run_counterfactual(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="What if they had smartphones?",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )

        self.assertFalse(response.needs_clarification)
        self.assertIsNotNone(response.moderator_translation)
        self.assertEqual(response.first_order_effects, ["f1"])
        self.assertEqual(response.second_order_effects, ["s1"])
        self.assertEqual(response.failure_point, "institutional inertia")
        self.assertEqual(response.plausibility_score, 63)

    async def test_counterfactual_second_call_with_user_clarification_skips_translation(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        await service.run_counterfactual(
            session_id="s_test",
            session_npc_ids=["cambridge", "heidelberg"],
            artifact=artifact,
            user_message="What if they had smartphones?",
            mode=ArenaMode.counterfactual,
            period_hint=None,
        )

        async def fake_npc(**kwargs):
            return NPCPayload(
                message_text="Counterfactual analysis message",
                evidence=kwargs["evidence_refs"],
                assumption="Assume functional adoption.",
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(
                    modern_leak_flags=[],
                    heuristic_score=5,
                    london_judge_score=None,
                ),
            )

        with (
            patch.object(service, "_generate_counterfactual_npc_payload", new=AsyncMock(side_effect=fake_npc)),
            patch.object(
                service,
                "_generate_counterfactual_moderator",
                new=AsyncMock(
                    return_value=(
                        ModeratorPayload(agreement="Both see major effects.", disagreement_axis="method"),
                        ["f1"],
                        ["s1"],
                        "institutional inertia",
                        63,
                    )
                ),
            ),
        ):
            response = await service.run_counterfactual(
                session_id="s_test",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message=(
                    "Assume a fast long-distance written dispatch network available to many households."
                ),
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )

        self.assertFalse(response.needs_clarification)
        self.assertIsNone(response.moderator_translation)
        self.assertIsNone(response.translated_counterfactual)
        self.assertEqual(response.first_order_effects, ["f1"])
        self.assertEqual(response.second_order_effects, ["s1"])

    async def test_counterfactual_uses_native_retrieval_bundles_for_each_npc(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        cambridge_chunk = RetrievedChunk(
            chunk_id="chunk_cam",
            pack_id="cambridge_1820_1914",
            source_id="source_cam",
            text="Cambridge evidence text",
            score=2.0,
        )
        heidelberg_chunk = RetrievedChunk(
            chunk_id="chunk_hei",
            pack_id="heidelberg_1840_1914",
            source_id="source_hei",
            text="Heidelberg evidence text",
            score=1.9,
        )
        npc_calls = []

        async def fake_counterfactual_npc(**kwargs):
            npc_calls.append(kwargs)
            return NPCPayload(
                message_text="Counterfactual analysis message",
                evidence=kwargs["evidence_refs"],
                assumption="Assume functional adoption.",
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=5, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", side_effect=[[cambridge_chunk], [heidelberg_chunk]]),
            patch.object(service, "_generate_counterfactual_npc_payload", new=AsyncMock(side_effect=fake_counterfactual_npc)),
            patch.object(
                service,
                "_generate_counterfactual_moderator",
                new=AsyncMock(
                    return_value=(
                        ModeratorPayload(agreement="Both see major effects.", disagreement_axis="method"),
                        ["f1"],
                        ["s1"],
                        "institutional inertia",
                        63,
                    )
                ),
            ),
        ):
            response = await service.run_counterfactual(
                session_id="s_test_native",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="Assume a courier network in hours instead of days.",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )

        self.assertFalse(response.needs_clarification)
        self.assertEqual(len(npc_calls), 2)
        self.assertIn("Cambridge evidence text", npc_calls[0]["evidence_context"])
        self.assertNotIn("Heidelberg evidence text", npc_calls[0]["evidence_context"])
        self.assertIn("Heidelberg evidence text", npc_calls[1]["evidence_context"])
        self.assertNotIn("Cambridge evidence text", npc_calls[1]["evidence_context"])
        self.assertEqual(_turn(response, "cambridge").evidence[1].pack_id, "cambridge_1820_1914")
        self.assertEqual(_turn(response, "heidelberg").evidence[1].pack_id, "heidelberg_1840_1914")

    async def test_counterfactual_second_npc_sees_first_npc_turn_in_history(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        call_history_inputs: list[str] = []

        async def fake_counterfactual_npc(**kwargs):
            call_history_inputs.append(kwargs.get("dialogue_history") or "")
            idx = len(call_history_inputs)
            return NPCPayload(
                message_text=f"cf-turn-{idx}",
                evidence=kwargs["evidence_refs"],
                assumption="Assume functional adoption.",
                question_to_opponent=None,
                question_to_user=None,
                style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=5, london_judge_score=None),
            )

        with (
            patch.object(service, "_retrieve_supporting_chunks", return_value=[]),
            patch.object(service, "_generate_counterfactual_npc_payload", new=AsyncMock(side_effect=fake_counterfactual_npc)),
            patch.object(
                service,
                "_generate_counterfactual_moderator",
                new=AsyncMock(
                    return_value=(
                        ModeratorPayload(agreement="A", disagreement_axis="method"),
                        ["f1"],
                        ["s1"],
                        "bottleneck",
                        62,
                    )
                ),
            ),
        ):
            response = await service.run_counterfactual(
                session_id="s_cf_hist",
                session_npc_ids=["cambridge", "heidelberg"],
                artifact=artifact,
                user_message="Assume faster postal relays.",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )

        self.assertFalse(response.needs_clarification)
        self.assertEqual(len(response.npc_turns), 2)
        self.assertEqual(call_history_inputs[0], "")
        self.assertIn("cf-turn-1", call_history_inputs[1])

    async def test_run_counterfactual_requires_exactly_two_npcs(self) -> None:
        service = ArenaService()
        artifact = ArtifactRecord(
            id="artifact_1",
            pack_id="cambridge_1820_1914",
            title="Title",
            teaser="Teaser",
            snippet="Snippet",
            source_id="source_1",
            source_path="packs/cambridge_1820_1914/sources/file.txt",
            tags=["tag"],
        )

        with self.assertRaisesRegex(ValueError, "Exactly 2 active NPCs are required"):
            await service.run_counterfactual(
                session_id="s_one_npc_cf",
                session_npc_ids=["cambridge"],
                artifact=artifact,
                user_message="Assume faster postal relays.",
                mode=ArenaMode.counterfactual,
                period_hint=None,
            )


if __name__ == "__main__":
    unittest.main()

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
from app.worldview.state.counterfactual_state import counterfactual_state_store


class TestArenaService(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        counterfactual_state_store.reset_session("s_test")

    async def test_cambridge_k_candidates_use_same_evidence_context_before_rerank(self) -> None:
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
            best = await service._generate_cambridge_best_of_k(
                user_message="Debate this",
                evidence_context="ARTIFACT+CHUNKS-CONTEXT",
                evidence_refs=[],
            )

        self.assertEqual(best.message_text, "candidate-2")
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call["evidence_context"] == "ARTIFACT+CHUNKS-CONTEXT" for call in calls))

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

        response = await service.run_counterfactual(
            session_id="s_test",
            artifact=artifact,
            user_message="What if they had smartphones?",
            mode=ArenaMode.counterfactual,
            period_hint=None,
        )
        self.assertTrue(response.needs_clarification)
        self.assertIsNone(response.moderator_translation)
        self.assertIsNone(response.first_order_effects)
        self.assertIsNone(response.cambridge.question_to_opponent)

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


if __name__ == "__main__":
    unittest.main()

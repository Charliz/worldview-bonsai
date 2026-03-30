import unittest
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.worldview import NPCPayload, StyleDriftPayload
from app.worldview.arena_service import ArenaService
from app.worldview.artifact_service import ArtifactRecord


class TestArenaService(unittest.IsolatedAsyncioTestCase):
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


if __name__ == "__main__":
    unittest.main()

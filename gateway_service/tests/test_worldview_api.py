import unittest
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api.worldview import router
from app.core.security import verify_token
from app.schemas.worldview import (
    ArenaAction,
    ArenaRespondResponse,
    EvidenceRef,
    ModeratorPayload,
    NPCPayload,
    NPCTurnPayload,
    StyleDriftPayload,
    ThreadStatus,
)
from app.worldview.session_store import session_store
from app.worldview.artifact_service import session_artifact_store


def _test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)

    async def _allow_all() -> None:
        return None

    app.dependency_overrides[verify_token] = _allow_all
    return app


def _npc_payload(message: str) -> NPCPayload:
    return NPCPayload(
        message_text=message,
        evidence=[EvidenceRef(artifact_id="cambridge_built_for_the_few", source_id="src", kind="artifact")],
        style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
    )


class TestWorldviewApi(unittest.TestCase):
    def setUp(self) -> None:
        session_store._sessions.clear()
        session_artifact_store.artifacts.clear()
        self.client = TestClient(_test_app())

    def test_health_returns_200(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_packs_returns_expected_ids(self) -> None:
        response = self.client.get("/packs")
        self.assertEqual(response.status_code, 200)
        pack_ids = {item["id"] for item in response.json()["packs"]}
        self.assertEqual(pack_ids, {"cambridge_1820_1914", "heidelberg_1840_1914"})

    def test_create_session_returns_session_data(self) -> None:
        response = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"], "period_hint": "mid_19c"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["session_id"])
        self.assertEqual(payload["npc_ids"], ["cambridge", "heidelberg"])
        self.assertEqual(payload["period_hint"], "mid_19c")

    def test_create_session_defaults_to_cambridge_heidelberg(self) -> None:
        response = self.client.post("/sessions", json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["npc_ids"], ["cambridge", "heidelberg"])

    def test_get_artifacts_scoped_to_session_npcs(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]
        response = self.client.get(f"/sessions/{session_id}/artifacts")
        self.assertEqual(response.status_code, 200)
        pack_ids = {item["pack_id"] for item in response.json()["artifacts"]}
        self.assertIn("cambridge_1820_1914", pack_ids)
        self.assertIn("heidelberg_1840_1914", pack_ids)

    def test_arena_respond_invalid_session_returns_404(self) -> None:
        response = self.client.post(
            "/sessions/not_found/arena/respond",
            json={"artifact_id": "cambridge_built_for_the_few", "action": "start", "user_message": "Debate this"},
        )
        self.assertEqual(response.status_code, 404)

    def test_arena_respond_invalid_artifact_returns_404(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/arena/respond",
            json={"artifact_id": "unknown_artifact", "action": "start", "user_message": "Debate this"},
        )
        self.assertEqual(response.status_code, 404)

    def test_arena_respond_start_returns_full_schema(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]

        mocked_response = ArenaRespondResponse(
            session_id=session_id,
            artifact_id="cambridge_built_for_the_few",
            action=ArenaAction.start,
            status=ThreadStatus.awaiting_user,
            round_index=1,
            max_rounds=4,
            counterfactuals_used=0,
            max_counterfactuals=2,
            remaining_rounds=3,
            remaining_counterfactuals=2,
            needs_clarification=False,
            moderator_translation=None,
            translated_counterfactual=None,
            npc_turns=[
                NPCTurnPayload(npc_id="cambridge", display_name="Cambridge Student", pack_id="cambridge_1820_1914", **_npc_payload("Cambridge message").model_dump()),
                NPCTurnPayload(npc_id="heidelberg", display_name="Heidelberg Student", pack_id="heidelberg_1840_1914", **_npc_payload("Heidelberg message").model_dump()),
            ],
            moderator=ModeratorPayload(
                agreement="Some agreement",
                disagreement_axis="method",
                npc_assumptions={"cambridge": "A", "heidelberg": "B"},
                next_question_to_user="Next question?",
                suggested_counterfactual_prompt="What if...",
            ),
            first_order_effects=None,
            second_order_effects=None,
            failure_point=None,
            plausibility_score=None,
            reset_applied=False,
        )

        with patch("app.api.worldview.arena_service.respond", new=AsyncMock(return_value=mocked_response)) as mock_run:
            response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={"artifact_id": "cambridge_built_for_the_few", "action": "start", "user_message": "Debate this artifact"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["action"], "start")
        self.assertEqual(payload["status"], "awaiting_user")
        self.assertIn("remaining_rounds", payload)
        self.assertIn("remaining_counterfactuals", payload)
        self.assertIn("npc_turns", payload)
        self.assertEqual(mock_run.await_count, 1)
        self.assertEqual(mock_run.await_args.kwargs["action"], ArenaAction.start)

    def test_arena_respond_start_accepts_user_artifact(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]

        async def fake_respond(**kwargs):
            artifact = kwargs["artifact"]
            return ArenaRespondResponse(
                session_id=kwargs["session_id"],
                artifact_id=artifact.id,
                action=kwargs["action"],
                status=ThreadStatus.awaiting_user,
                round_index=1,
                max_rounds=4,
                counterfactuals_used=0,
                max_counterfactuals=2,
                remaining_rounds=3,
                remaining_counterfactuals=2,
                needs_clarification=False,
                moderator_translation=None,
                translated_counterfactual=None,
                npc_turns=[],
                moderator=ModeratorPayload(),
                first_order_effects=None,
                second_order_effects=None,
                failure_point=None,
                plausibility_score=None,
                reset_applied=False,
            )

        with patch("app.api.worldview.arena_service.respond", new=AsyncMock(side_effect=fake_respond)) as mock_run:
            response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={
                    "action": "start",
                    "user_message": "Debate this document",
                    "user_artifact": {"text": "A short source passage about education."},
                },
            )

        self.assertEqual(response.status_code, 200)
        artifact = mock_run.await_args.kwargs["artifact"]
        self.assertTrue(response.json()["artifact_id"].startswith("user_artifact_"))
        self.assertEqual(artifact.pack_id, "user")
        self.assertEqual(artifact.title, "A short source passage about education.")
        self.assertEqual(artifact.source_id, "user_artifact")
        self.assertEqual(artifact.tags, [])
        self.assertIn("education", artifact.snippet)

    def test_arena_respond_start_rejects_user_artifact_metadata(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]

        response = self.client.post(
            f"/sessions/{session_id}/arena/respond",
            json={
                "action": "start",
                "user_message": "Debate this document",
                "user_artifact": {
                    "text": "A short source passage.",
                    "title": "Metadata should not be accepted",
                },
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_arena_respond_start_without_artifact_creates_virtual_topic(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]
        user_message = "Debate whether universities should admit women equally."

        async def fake_respond(**kwargs):
            artifact = kwargs["artifact"]
            return ArenaRespondResponse(
                session_id=kwargs["session_id"],
                artifact_id=artifact.id,
                action=kwargs["action"],
                status=ThreadStatus.awaiting_user,
                round_index=1,
                max_rounds=4,
                counterfactuals_used=0,
                max_counterfactuals=2,
                remaining_rounds=3,
                remaining_counterfactuals=2,
                needs_clarification=False,
                moderator_translation=None,
                translated_counterfactual=None,
                npc_turns=[],
                moderator=ModeratorPayload(),
                first_order_effects=None,
                second_order_effects=None,
                failure_point=None,
                plausibility_score=None,
                reset_applied=False,
            )

        with patch("app.api.worldview.arena_service.respond", new=AsyncMock(side_effect=fake_respond)) as mock_run:
            response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={"action": "start", "user_message": user_message},
            )

        self.assertEqual(response.status_code, 200)
        artifact = mock_run.await_args.kwargs["artifact"]
        self.assertTrue(response.json()["artifact_id"].startswith("user_topic_"))
        self.assertEqual(artifact.pack_id, "user")
        self.assertEqual(artifact.snippet, user_message)

    def test_arena_respond_reuses_generated_artifact_id(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]

        async def fake_respond(**kwargs):
            artifact = kwargs["artifact"]
            return ArenaRespondResponse(
                session_id=kwargs["session_id"],
                artifact_id=artifact.id,
                action=kwargs["action"],
                status=ThreadStatus.awaiting_user,
                round_index=1,
                max_rounds=4,
                counterfactuals_used=0,
                max_counterfactuals=2,
                remaining_rounds=3,
                remaining_counterfactuals=2,
                needs_clarification=False,
                moderator_translation=None,
                translated_counterfactual=None,
                npc_turns=[],
                moderator=ModeratorPayload(),
                first_order_effects=None,
                second_order_effects=None,
                failure_point=None,
                plausibility_score=None,
                reset_applied=False,
            )

        with patch("app.api.worldview.arena_service.respond", new=AsyncMock(side_effect=fake_respond)) as mock_run:
            start_response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={
                    "action": "start",
                    "user_message": "Debate this document",
                    "user_artifact": {"text": "A source passage."},
                },
            )
            generated_artifact_id = start_response.json()["artifact_id"]
            continue_response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={"artifact_id": generated_artifact_id, "action": "continue"},
            )

        self.assertEqual(continue_response.status_code, 200)
        self.assertEqual(mock_run.await_count, 2)
        self.assertEqual(mock_run.await_args.kwargs["artifact"].id, generated_artifact_id)

    def test_arena_respond_rejects_user_artifact_for_continue(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/arena/respond",
            json={
                "artifact_id": "cambridge_built_for_the_few",
                "action": "continue",
                "user_artifact": {"text": "Not allowed here."},
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_arena_respond_validation_rejects_continue_with_user_message(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/arena/respond",
            json={"artifact_id": "cambridge_built_for_the_few", "action": "continue", "user_message": "Nope"},
        )
        self.assertEqual(response.status_code, 422)

    def test_arena_respond_returns_422_when_service_rejects_action(self) -> None:
        session_id = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}).json()["session_id"]
        with patch(
            "app.api.worldview.arena_service.respond",
            new=AsyncMock(side_effect=ValueError("continue is only valid when the debate is awaiting the user.")),
        ):
            response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={"artifact_id": "cambridge_built_for_the_few", "action": "continue"},
            )
        self.assertEqual(response.status_code, 422)
        self.assertIn("continue is only valid", response.json()["detail"])

    def test_create_session_invalid_npc_count_returns_422(self) -> None:
        response = self.client.post("/sessions", json={"npc_ids": ["cambridge"]})
        self.assertEqual(response.status_code, 422)
        self.assertIn("exactly 2 NPC IDs", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()

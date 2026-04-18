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
    ArenaMode,
    ArenaRespondResponse,
    EvidenceRef,
    ModeratorPayload,
    NPCPayload,
    NPCTurnPayload,
    StyleDriftPayload,
)
from app.worldview.session_store import session_store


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
        assumption="Assumption",
        question_to_opponent="Question to opponent?",
        question_to_user=None,
        style_drift=StyleDriftPayload(modern_leak_flags=[], heuristic_score=1, london_judge_score=None),
    )


class TestWorldviewApi(unittest.TestCase):
    def setUp(self) -> None:
        session_store._sessions.clear()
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
        response = self.client.post(
            "/sessions",
            json={"npc_ids": ["cambridge", "heidelberg"], "period_hint": "mid_19c"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["session_id"])
        self.assertEqual(payload["npc_ids"], ["cambridge", "heidelberg"])
        self.assertEqual(payload["period_hint"], "mid_19c")

    def test_create_session_defaults_to_cambridge_heidelberg(self) -> None:
        response = self.client.post("/sessions", json={})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["npc_ids"], ["cambridge", "heidelberg"])

    def test_get_artifacts_scoped_to_session_npcs(self) -> None:
        create = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]})
        session_id = create.json()["session_id"]

        response = self.client.get(f"/sessions/{session_id}/artifacts")
        self.assertEqual(response.status_code, 200)
        artifacts = response.json()["artifacts"]
        self.assertGreaterEqual(len(artifacts), 1)
        pack_ids = {item["pack_id"] for item in artifacts}
        self.assertIn("cambridge_1820_1914", pack_ids)
        self.assertIn("heidelberg_1840_1914", pack_ids)

    def test_get_artifacts_invalid_session_returns_404(self) -> None:
        response = self.client.get("/sessions/not_found/artifacts")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Session not found")

    def test_arena_respond_invalid_session_returns_404(self) -> None:
        response = self.client.post(
            "/sessions/not_found/arena/respond",
            json={"artifact_id": "cambridge_built_for_the_few", "user_message": "Debate this"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Session not found")

    def test_arena_respond_invalid_artifact_returns_404(self) -> None:
        create = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]})
        session_id = create.json()["session_id"]

        response = self.client.post(
            f"/sessions/{session_id}/arena/respond",
            json={"artifact_id": "unknown_artifact", "user_message": "Debate this"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Artifact not found for this session")

    def test_arena_respond_defaults_to_debate_and_returns_full_schema(self) -> None:
        create = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]})
        session_id = create.json()["session_id"]

        mocked_response = ArenaRespondResponse(
            session_id=session_id,
            artifact_id="cambridge_built_for_the_few",
            mode=ArenaMode.debate,
            period_hint=None,
            needs_clarification=False,
            moderator_translation=None,
            translated_counterfactual=None,
            npc_turns=[
                NPCTurnPayload(
                    npc_id="cambridge",
                    display_name="Cambridge Student",
                    pack_id="cambridge_1820_1914",
                    **_npc_payload("Cambridge message").model_dump(),
                ),
                NPCTurnPayload(
                    npc_id="heidelberg",
                    display_name="Heidelberg Student",
                    pack_id="heidelberg_1840_1914",
                    **_npc_payload("Heidelberg message").model_dump(),
                ),
            ],
            moderator=ModeratorPayload(
                agreement="Some agreement",
                disagreement_axis="method",
                npc_assumptions={
                    "cambridge": "Assumption C",
                    "heidelberg": "Assumption H",
                },
                next_question_to_user="Next question?",
                suggested_counterfactual_prompt="What if...",
            ),
            first_order_effects=None,
            second_order_effects=None,
            failure_point=None,
            plausibility_score=None,
        )

        with patch("app.api.worldview.arena_service.run_debate", new=AsyncMock(return_value=mocked_response)) as mock_run:
            response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={"artifact_id": "cambridge_built_for_the_few", "user_message": "Debate this artifact"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["mode"], "debate")
        self.assertIn("npc_turns", payload)
        self.assertIn("moderator", payload)
        self.assertIn("needs_clarification", payload)
        self.assertIn("moderator_translation", payload)
        self.assertIn("translated_counterfactual", payload)
        self.assertIn("first_order_effects", payload)
        self.assertIn("second_order_effects", payload)
        self.assertIn("failure_point", payload)
        self.assertIn("plausibility_score", payload)
        self.assertEqual(mock_run.await_count, 1)
        self.assertEqual(mock_run.await_args.kwargs["mode"], ArenaMode.debate)

    def test_arena_respond_returns_422_when_service_rejects_npc_count(self) -> None:
        create = self.client.post("/sessions", json={"npc_ids": ["cambridge", "heidelberg"]})
        session_id = create.json()["session_id"]

        with patch(
            "app.api.worldview.arena_service.run_debate",
            new=AsyncMock(side_effect=ValueError("Exactly 2 active NPCs are required for this mode; got 1.")),
        ):
            response = self.client.post(
                f"/sessions/{session_id}/arena/respond",
                json={"artifact_id": "cambridge_built_for_the_few", "user_message": "Debate this artifact"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("Exactly 2 active NPCs are required", response.json()["detail"])

    def test_create_session_invalid_npc_count_returns_422(self) -> None:
        response = self.client.post("/sessions", json={"npc_ids": ["cambridge"]})
        self.assertEqual(response.status_code, 422)
        self.assertIn("exactly 2 NPC IDs", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()

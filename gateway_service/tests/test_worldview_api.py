import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api.worldview import router
from app.core.security import verify_token
from app.schemas.runtime import LlmRuntimeMetadata
from app.worldview.artifact_service import session_artifact_store
from app.worldview.session_store import session_store


def _test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)

    async def _allow_all() -> None:
        return None

    app.dependency_overrides[verify_token] = _allow_all
    return app


class TestWorldviewApi(unittest.TestCase):
    def setUp(self) -> None:
        session_store._sessions.clear()
        session_artifact_store.artifacts.clear()
        self.client = TestClient(_test_app())

    def test_health_returns_200(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_llm_runtime_returns_verified_inference_configuration(self) -> None:
        metadata = LlmRuntimeMetadata(
            provider="nebius",
            model_name="test-model",
            sampling_source="provider_default",
        )
        with patch(
            "app.api.worldview.get_llm_runtime_metadata",
            new=AsyncMock(return_value=metadata),
        ):
            response = self.client.get("/runtime/llm")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider"], "nebius")
        self.assertEqual(response.json()["model_name"], "test-model")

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
        self.assertEqual(response.json()["npc_ids"], ["cambridge", "heidelberg"])

    def test_get_artifacts_scoped_to_session_npcs(self) -> None:
        session_id = self.client.post(
            "/sessions", json={"npc_ids": ["cambridge", "heidelberg"]}
        ).json()["session_id"]
        response = self.client.get(f"/sessions/{session_id}/artifacts")
        self.assertEqual(response.status_code, 200)
        pack_ids = {item["pack_id"] for item in response.json()["artifacts"]}
        self.assertIn("cambridge_1820_1914", pack_ids)
        self.assertIn("heidelberg_1840_1914", pack_ids)

    def test_get_artifacts_unknown_session_returns_404(self) -> None:
        response = self.client.get("/sessions/missing/artifacts")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()

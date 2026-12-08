import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api.flavor import router as flavor_router
from app.api.worldview import router as worldview_router
from app.core.security import verify_token
from app.schemas.flavor import FlavorResponse
from app.worldview.bonsai_state import bonsai_state_store
from app.worldview.session_store import session_store


def _test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(worldview_router)
    app.include_router(flavor_router)

    async def _allow_all() -> None:
        return None

    app.dependency_overrides[verify_token] = _allow_all
    return app


class TestFlavorApi(unittest.TestCase):
    def setUp(self) -> None:
        session_store._sessions.clear()
        bonsai_state_store.clear()
        self.client = TestClient(_test_app())

    def test_flavor_rejects_unknown_node(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/bonsai/trees/t1/nodes/n1/flavor"
        )
        self.assertEqual(response.status_code, 404)

    def test_flavor_returns_payload_for_node(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = bonsai_state_store.create_tree(
            session_id=session_id, seed_thesis="Root thesis"
        )
        mocked = FlavorResponse(
            cambridge="Cambridge reply",
            heidelberg="Heidelberg reply",
            moderator="Moderator note",
        )

        with patch(
            "app.api.flavor.npc_flavor_module.read_full_debate",
            new=AsyncMock(return_value=mocked),
        ) as mock_read:
            response = self.client.post(
                f"/sessions/{session_id}/bonsai/trees/{tree.tree_id}/nodes/{tree.root_node_id}/flavor"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["cambridge"], "Cambridge reply")
        self.assertEqual(mock_read.await_args.kwargs["thesis"], "Root thesis")


if __name__ == "__main__":
    unittest.main()

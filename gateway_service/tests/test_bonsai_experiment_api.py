import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api.bonsai_experiments import router
from app.api.worldview import router as worldview_router
from app.core.security import verify_token
from app.schemas.bonsai_experiment import BonsaiExperimentCreateRequest
from app.worldview.bonsai_experiment_state import bonsai_experiment_state_store
from app.worldview.bonsai_state import bonsai_state_store
from app.worldview.session_store import session_store


def _test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(worldview_router)
    app.include_router(router)

    async def _allow_all() -> None:
        return None

    app.dependency_overrides[verify_token] = _allow_all
    return app


class TestBonsaiExperimentApi(unittest.TestCase):
    def setUp(self) -> None:
        session_store._sessions.clear()
        bonsai_state_store.clear()
        bonsai_experiment_state_store.clear()
        self.client = TestClient(_test_app())

    def test_create_experiment_returns_accepted_record(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]

        def fake_start(
            *,
            session_id: str,
            request: BonsaiExperimentCreateRequest,
        ):
            tree = bonsai_state_store.create_tree(
                session_id=session_id,
                seed_thesis=request.seed_thesis,
            )
            return bonsai_experiment_state_store.create(
                session_id=session_id,
                tree_id=tree.tree_id,
                seed_thesis=request.seed_thesis,
                policy=request.policy,
                node_budget=request.node_budget,
            )

        with patch(
            "app.api.bonsai_experiments.bonsai_experiment_runner.start_experiment",
            side_effect=fake_start,
        ):
            response = self.client.post(
                f"/sessions/{session_id}/bonsai/experiments",
                json={
                    "seed_thesis": "Education shapes civic judgment.",
                    "policy": "greedy_tension",
                    "node_budget": 12,
                },
            )

        self.assertEqual(response.status_code, 202)
        payload = response.json()
        self.assertTrue(payload["experiment_id"])
        self.assertTrue(payload["tree_id"])
        self.assertEqual(payload["session_id"], session_id)
        self.assertEqual(payload["policy"], "greedy_tension")
        self.assertEqual(payload["node_budget"], 12)
        self.assertEqual(payload["status"], "pending")
        self.assertEqual(payload["trace"], [])
        self.assertIsNone(payload["next_choice"])

    def test_get_experiment_returns_session_scoped_record(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = bonsai_state_store.create_tree(
            session_id=session_id,
            seed_thesis="Education shapes civic judgment.",
        )
        experiment = bonsai_experiment_state_store.create(
            session_id=session_id,
            tree_id=tree.tree_id,
            seed_thesis=tree.nodes[0].thesis,
            policy="breadth_first",
            node_budget=3,
        )

        response = self.client.get(
            f"/sessions/{session_id}/bonsai/experiments/{experiment.experiment_id}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["experiment_id"], experiment.experiment_id)

    def test_create_experiment_rejects_non_multiple_budget(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/bonsai/experiments",
            json={
                "seed_thesis": "Education shapes civic judgment.",
                "policy": "breadth_first",
                "node_budget": 5,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_create_experiment_rejects_unknown_policy(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/bonsai/experiments",
            json={
                "seed_thesis": "Education shapes civic judgment.",
                "policy": "random",
                "node_budget": 3,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_unknown_session_returns_404(self) -> None:
        response = self.client.post(
            "/sessions/missing/bonsai/experiments",
            json={
                "seed_thesis": "Education shapes civic judgment.",
                "policy": "breadth_first",
                "node_budget": 3,
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_unknown_experiment_returns_404(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.get(f"/sessions/{session_id}/bonsai/experiments/missing")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()

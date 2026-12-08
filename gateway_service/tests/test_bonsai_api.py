import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api.bonsai import router
from app.api.worldview import router as worldview_router
from app.core.security import verify_token
from app.schemas.bonsai import BonsaiGrowthOperation, GeneratedChildNode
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


class TestBonsaiApi(unittest.TestCase):
    def setUp(self) -> None:
        session_store._sessions.clear()
        bonsai_state_store.clear()
        self.client = TestClient(_test_app())

    def test_create_tree_and_get_tree(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        )

        self.assertEqual(response.status_code, 200)
        tree = response.json()
        self.assertEqual(
            tree["nodes"][0]["thesis"], "Education trains public judgment."
        )

        get_response = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}"
        )
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json()["tree_id"], tree["tree_id"])

    def test_grow_unknown_tree_returns_404(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.post(
            f"/sessions/{session_id}/bonsai/trees/missing/nodes/node/grow"
        )
        self.assertEqual(response.status_code, 404)

    def test_get_tree_analysis_returns_deterministic_root_metrics(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        ).json()

        response = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/analysis"
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["tree_id"], tree["tree_id"])
        self.assertEqual(payload["node_metrics"][0]["node_id"], tree["root_node_id"])
        self.assertEqual(payload["node_metrics"][0]["parent_divergence"], 1.0)
        self.assertEqual(payload["node_metrics"][0]["sibling_divergence"], 1.0)
        self.assertEqual(payload["node_metrics"][0]["novelty"], 1.0)
        self.assertEqual(payload["tree_metrics"]["generated_node_count"], 0)
        self.assertEqual(payload["tree_metrics"]["total_llm_calls"], 0)
        self.assertIsNone(payload["tree_metrics"]["average_parent_child_divergence"])

    def test_get_tree_analysis_unknown_tree_returns_404(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        response = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/missing/analysis"
        )
        self.assertEqual(response.status_code, 404)

    def test_get_search_suggestion_selects_unexpanded_root(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        ).json()

        response = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/analysis/suggestion",
            params={"policy": "tension_first"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["policy"], "tension_first")
        self.assertEqual(payload["node_id"], tree["root_node_id"])
        self.assertEqual(payload["frontier_size"], 1)
        self.assertIsNone(payload["priority_score"])

    def test_get_search_suggestion_rejects_unknown_policy(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        ).json()
        response = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/analysis/suggestion",
            params={"policy": "random"},
        )
        self.assertEqual(response.status_code, 422)

    def test_get_search_suggestion_rejects_experiment_only_greedy_policy(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        ).json()

        response = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/analysis/suggestion",
            params={"policy": "greedy_tension"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("automated experiments", response.json()["detail"])

    def test_grow_accepts_operation_without_waiting_for_children(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        ).json()
        root_id = tree["root_node_id"]

        def fake_start(**kwargs):
            bonsai_state_store.set_growth_operation(
                session_id=session_id,
                tree_id=tree["tree_id"],
                operation=BonsaiGrowthOperation(
                    operation_id="op",
                    parent_id=root_id,
                    node_ids=["a", "b", "c"],
                    total=2,
                ),
            )
            return bonsai_state_store.get_tree(
                session_id=session_id, tree_id=tree["tree_id"]
            )

        with patch(
            "app.api.bonsai.bonsai_engine.start_cultivator_growth",
            side_effect=fake_start,
        ):
            response = self.client.post(
                f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/nodes/{root_id}/grow"
            )

        self.assertEqual(response.status_code, 202)
        payload = response.json()
        self.assertEqual(payload["growth_operation"]["node_ids"], ["a", "b", "c"])
        self.assertEqual(payload["growth_operation"]["status"], "generating")
        self.assertEqual(len(payload["nodes"]), 1)
        fetched = self.client.get(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}"
        ).json()
        self.assertEqual(fetched["growth_operation"], payload["growth_operation"])

    def test_grow_busy_tree_returns_conflict(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "TikTok algorithms shape attention."},
        ).json()
        root_id = tree["root_node_id"]

        with patch(
            "app.api.bonsai.bonsai_engine.start_cultivator_growth",
            side_effect=ValueError("Growth already in progress"),
        ):
            response = self.client.post(
                f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/nodes/{root_id}/grow"
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn("in progress", response.json()["detail"])

    def test_grow_expanded_node_returns_conflict(self) -> None:
        session_id = self.client.post("/sessions", json={}).json()["session_id"]
        tree = self.client.post(
            f"/sessions/{session_id}/bonsai/trees",
            json={"seed_thesis": "Education trains public judgment."},
        ).json()
        bonsai_state_store.add_children(
            session_id=session_id,
            tree_id=tree["tree_id"],
            parent_id=tree["root_node_id"],
            child_nodes=[
                GeneratedChildNode(
                    debate_position="supports",
                    new_contribution="Contribution A",
                    display_text="Child A",
                    bm25_keywords=["discipline", "college", "instruction"],
                )
            ],
        )

        response = self.client.post(
            f"/sessions/{session_id}/bonsai/trees/{tree['tree_id']}/nodes/{tree['root_node_id']}/grow"
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Node has already been expanded")

    def test_unknown_session_returns_404(self) -> None:
        response = self.client.post(
            "/sessions/missing/bonsai/trees",
            json={"seed_thesis": "A thesis"},
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()

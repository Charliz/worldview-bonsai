import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.worldview import ThreadStatus
from app.worldview.state.thread_state import ThreadStateStore


class TestThreadStateStore(unittest.TestCase):
    def test_get_or_create_initializes_defaults(self) -> None:
        store = ThreadStateStore(default_max_rounds=4, default_max_counterfactuals=2)
        state = store.get_or_create(session_id="s1", artifact_id="a1", speaker_order=["cambridge", "heidelberg"])
        self.assertEqual(state.speaker_order, ["cambridge", "heidelberg"])
        self.assertEqual(state.round_index, 0)
        self.assertEqual(state.counterfactuals_used, 0)
        self.assertEqual(state.status, ThreadStatus.ready)

    def test_reset_thread_returns_reset_state(self) -> None:
        store = ThreadStateStore()
        state = store.reset_thread(session_id="s1", artifact_id="a1", speaker_order=["cambridge", "heidelberg"])
        self.assertEqual(state.status, ThreadStatus.reset)
        self.assertEqual(state.round_index, 0)
        self.assertEqual(state.counterfactuals_used, 0)


if __name__ == "__main__":
    unittest.main()

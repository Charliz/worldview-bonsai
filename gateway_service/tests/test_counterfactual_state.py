import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.state.counterfactual_state import CounterfactualStateStore


class TestCounterfactualStateStore(unittest.TestCase):
    def test_counterfactual_clarification_state_machine(self) -> None:
        store = CounterfactualStateStore()

        # First modern-term encounter requires clarification.
        self.assertTrue(
            store.should_request_clarification("s1", "a1", modern_terms_detected=True)
        )

        # Second attempt for same session+artifact should not request clarification again.
        self.assertFalse(
            store.should_request_clarification("s1", "a1", modern_terms_detected=True)
        )

        # If no modern terms are present, no clarification request.
        self.assertFalse(
            store.should_request_clarification("s1", "a1", modern_terms_detected=False)
        )

        # Moving to a new artifact starts a new clarification cycle.
        self.assertTrue(
            store.should_request_clarification("s1", "a2", modern_terms_detected=True)
        )


if __name__ == "__main__":
    unittest.main()

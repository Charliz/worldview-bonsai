import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.style_drift import detect_modern_leaks, heuristic_style_drift_score


class TestStyleDrift(unittest.TestCase):
    def test_taboo_detection_finds_known_modern_terms(self) -> None:
        leaks = detect_modern_leaks("A smartphone and internet cafe")
        self.assertIn("smartphone", leaks)
        self.assertIn("internet", leaks)

    def test_heuristic_style_drift_score_is_deterministic(self) -> None:
        self.assertEqual(heuristic_style_drift_score("Thou shall keep thy honour."), 1)
        self.assertEqual(
            heuristic_style_drift_score("This is awesome smartphone!!"), 39
        )


if __name__ == "__main__":
    unittest.main()

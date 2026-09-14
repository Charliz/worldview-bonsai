import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "calibration", ROOT / "scripts/run_evaluator_calibration.py"
)
calibration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibration)


class TestEvaluatorCalibration(unittest.IsolatedAsyncioTestCase):
    def test_fixture_has_boundaries_for_both_agents(self):
        data = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)
        self.assertEqual(data["calibration_version"], "12")
        for agent in calibration.AGENTS:
            self.assertEqual(
                {c["expected_stance"] for c in data["cases"] if c["agent_id"] == agent},
                calibration.STANCES,
            )
        self.assertTrue(any(case.get("snippets") for case in data["cases"]))
        self.assertTrue(any(not case.get("snippets") for case in data["cases"]))
        self.assertTrue(all("debate_position" not in case for case in data["cases"]))

    async def test_runner_records_judgments_and_failure(self):
        cases = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ][:2]

        async def fake(case):
            return {"stance": "support", "decision": "keep", "reason": "Test reason"}

        results = []
        self.assertFalse(
            await calibration.run_calibration(
                cases, evaluator=fake, output=lambda _: None, results=results
            )
        )
        self.assertEqual(len(results), 2)
        self.assertTrue(results[0]["passed"])
        self.assertFalse(results[1]["passed"])

    async def test_runner_retains_errors(self):
        async def fail(case):
            raise ValueError("Unavailable")

        lines = []
        case = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ][0]
        self.assertFalse(
            await calibration.run_calibration(
                [case], evaluator=fail, output=lines.append
            )
        )
        self.assertTrue(any("Unavailable" in line for line in lines))

    def test_invalid_fixture_rejected(self):
        data = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)
        data["cases"][0]["expected_stance"] = "maybe"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(calibration.CalibrationError):
                calibration.load_calibration(path)

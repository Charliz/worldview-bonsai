import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from principle_fixtures import principle_fields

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

    async def test_runner_records_judgment_differences_without_failing(self):
        cases = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ][:2]

        async def fake(case):
            return judgment(case, "support")

        results = []
        self.assertTrue(
            await calibration.run_calibration(
                cases, evaluator=fake, output=lambda _: None, results=results
            )
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["status"], "PASS")
        self.assertEqual(results[1]["status"], "REVIEW")
        self.assertEqual(results[1]["errors"], [])
        self.assertTrue(results[1]["mismatches"])
        self.assertEqual(results[1]["case"]["expected_stance"], "oppose")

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
        self.assertTrue(any("[ERROR]" in line for line in lines))

    async def test_correction_needs_review_even_when_expected_stance_matches(self):
        case = {
            "case_id": "neutral",
            "agent_id": "heidelberg",
            "expected_stance": "undecided",
        }

        async def fake(case):
            return {**judgment(case, "undecided"), "grounding_corrected": True}

        results = []
        self.assertTrue(
            await calibration.run_calibration(
                [case], evaluator=fake, output=lambda _: None, results=results
            )
        )
        self.assertEqual(results[0]["status"], "REVIEW")
        self.assertEqual(results[0]["mismatches"], [])
        self.assertTrue(results[0]["grounding_corrected"])

    async def test_invalid_contracts_are_errors_not_judgment_differences(self):
        case = {
            "case_id": "support",
            "agent_id": "cambridge",
            "expected_stance": "support",
        }
        for invalid in (
            {**judgment(case, "support"), "decision": "prune"},
            {**judgment(case, "support"), "alignment_score": 0},
            {**judgment(case, "support"), "agent_id": "heidelberg"},
            {"agent_id": "cambridge", "decision": "skipped", "reason": "Upstream"},
            {"stance": "unknown"},
            None,
        ):
            with self.subTest(response=invalid):

                async def fake(case):
                    return invalid

                results = []
                self.assertFalse(
                    await calibration.run_calibration(
                        [case], evaluator=fake, output=lambda _: None, results=results
                    )
                )
                self.assertEqual(results[0]["status"], "ERROR")
                self.assertTrue(results[0]["errors"])

    async def test_runner_continues_after_error(self):
        cases = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ][:2]

        async def fake(case):
            if case == cases[0]:
                raise ValueError("Unavailable")
            return judgment(case, case["expected_stance"])

        results = []
        self.assertFalse(
            await calibration.run_calibration(
                cases, evaluator=fake, output=lambda _: None, results=results
            )
        )
        self.assertEqual([item["status"] for item in results], ["ERROR", "PASS"])

    def test_invalid_fixture_rejected(self):
        data = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)
        data["cases"][0]["expected_stance"] = "maybe"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(calibration.CalibrationError):
                calibration.load_calibration(path)


def judgment(case, stance):
    return {
        **principle_fields(case["agent_id"]),
        "agent_id": case["agent_id"],
        "stance": stance,
        "decision": "prune" if stance == "oppose" else "keep",
        "alignment_score": {"support": 1, "undecided": 0, "oppose": -1}[stance],
        "candidate_basis": "Test quote" if stance != "undecided" else "",
        "corpus_resonance": 0,
        "reason": "Test reason",
        "grounding_corrected": False,
    }


class TestCalibrationExitCode(unittest.TestCase):
    def test_exit_code_tracks_technical_completion(self):
        args = SimpleNamespace(
            timeout_seconds=180,
            inference_service_url="http://localhost:8002",
            file=calibration.DEFAULT_CALIBRATION_PATH,
            output=None,
        )
        for completed, expected_code in ((True, 0), (False, 1)):
            with self.subTest(completed=completed), patch.object(
                calibration, "parse_args", return_value=args
            ), patch.object(
                calibration, "run_calibration", new=AsyncMock(return_value=completed)
            ), patch.dict(
                calibration.os.environ
            ):
                self.assertEqual(calibration.main(), expected_code)

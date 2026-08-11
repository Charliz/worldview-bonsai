import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import run_evaluator_calibration as calibration


def expected_evaluation(case: dict) -> dict:
    scores = {
        rule: case["expected_scores"].get(rule, 0)
        for rule in calibration.AGENT_RULES[case["agent_id"]]
    }
    return {
        "decision": case["expected_decision"],
        "rule_scores": [
            {"rule": rule, "score": score, "reason": "Fixed test score."}
            for rule, score in scores.items()
        ],
    }


class TestEvaluatorCalibration(unittest.IsolatedAsyncioTestCase):
    def test_fixed_cases_cover_positive_negative_and_neutral_boundaries(self) -> None:
        payload = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)

        self.assertEqual(payload["calibration_version"], "3")
        self.assertEqual(len(payload["cases"]), 14)
        neutral_cases = [
            case
            for case in payload["cases"]
            if case.get("score_policy") == "non_pruning"
        ]
        self.assertEqual(
            {case["agent_id"] for case in neutral_cases},
            {"cambridge", "heidelberg"},
        )
        for agent_id, rules in calibration.AGENT_RULES.items():
            for rule in rules:
                scores = {
                    case["expected_scores"][rule]
                    for case in payload["cases"]
                    if case["agent_id"] == agent_id and rule in case["expected_scores"]
                }
                self.assertEqual(scores, {-1, 0, 1})

    def test_comparison_reports_score_and_decision_mismatches(self) -> None:
        case = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ][0]
        evaluation = expected_evaluation(case)
        expected_rule = next(iter(case["expected_scores"]))
        matching_score = next(
            score
            for score in evaluation["rule_scores"]
            if score["rule"] == expected_rule
        )
        matching_score["score"] = -1
        evaluation["decision"] = "prune"

        mismatches = calibration.compare_evaluation(case, evaluation)

        self.assertTrue(any("expected 1" in mismatch for mismatch in mismatches))
        self.assertTrue(
            any("decision: expected keep" in mismatch for mismatch in mismatches)
        )

    async def test_runner_accepts_an_injected_evaluator_without_live_calls(
        self,
    ) -> None:
        cases = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ]
        lines: list[str] = []

        async def fake_evaluator(case: dict) -> dict:
            return expected_evaluation(case)

        passed = await calibration.run_calibration(
            cases,
            evaluator=fake_evaluator,
            output=lines.append,
        )

        self.assertTrue(passed)
        self.assertEqual(sum(line.startswith("[PASS]") for line in lines), 14)
        self.assertIn("- cambridge: 7/7 cases passed", lines)
        self.assertIn("- heidelberg: 7/7 cases passed", lines)
        self.assertTrue(
            any(
                line.startswith(
                    "[PASS] cambridge_neutral: non-pruning boundary satisfied"
                )
                for line in lines
            )
        )

    async def test_non_pruning_policy_accepts_positive_and_rejects_negative_scores(
        self,
    ) -> None:
        cases = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ]
        lines: list[str] = []

        async def fake_evaluator(case: dict) -> dict:
            evaluation = expected_evaluation(case)
            if case["case_id"] == "cambridge_neutral":
                scores = {score["rule"]: score for score in evaluation["rule_scores"]}
                scores["Logical_Sequencing"]["score"] = 1
                scores["Semantic_Precision"]["score"] = -1
                evaluation["decision"] = "prune"
            return evaluation

        passed = await calibration.run_calibration(
            cases,
            evaluator=fake_evaluator,
            output=lines.append,
        )

        self.assertFalse(passed)
        self.assertIn("- cambridge: 6/7 cases passed", lines)
        self.assertIn("- cambridge.Empirical_Verification: 3/3 checks passed", lines)
        self.assertIn("- cambridge.Logical_Sequencing: 3/3 checks passed", lines)
        self.assertIn("- cambridge.Semantic_Precision: 2/3 checks passed", lines)


if __name__ == "__main__":
    unittest.main()

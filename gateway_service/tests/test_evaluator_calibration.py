import sys
import json
import tempfile
import unittest
from copy import deepcopy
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
        "decision": "prune" if -1 in scores.values() else "keep",
        "rule_scores": [
            {"rule": rule, "score": score, "reason": "Fixed test score."}
            for rule, score in scores.items()
        ],
    }


class TestEvaluatorCalibration(unittest.IsolatedAsyncioTestCase):
    def test_fixed_cases_cover_positive_negative_and_neutral_boundaries(self) -> None:
        payload = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)

        self.assertEqual(payload["calibration_version"], "4")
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

    def test_coverage_allows_extra_cases_but_requires_support_conflict_and_neutral(
        self,
    ) -> None:
        payload = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)
        extra = deepcopy(payload["cases"][-1])
        extra["case_id"] = "additional_ethical_case"
        payload["cases"].append(extra)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(
                len(calibration.load_calibration(path)["cases"]), len(payload["cases"])
            )
            for missing_case, message in (
                ("cambridge_empirical_support", "requires \\+1 and -1 cases"),
                ("cambridge_empirical_contradiction", "requires \\+1 and -1 cases"),
                ("heidelberg_neutral", "requires at least one all-neutral case"),
            ):
                with self.subTest(missing_case=missing_case):
                    incomplete = deepcopy(payload)
                    incomplete["cases"] = [
                        case
                        for case in incomplete["cases"]
                        if case["case_id"] != missing_case
                    ]
                    path.write_text(json.dumps(incomplete), encoding="utf-8")
                    with self.assertRaisesRegex(calibration.CalibrationError, message):
                        calibration.load_calibration(path)

    def test_boundary_checks_only_target_rule_and_rejects_unearned_support(
        self,
    ) -> None:
        cases = calibration.load_calibration(calibration.DEFAULT_CALIBRATION_PATH)[
            "cases"
        ]
        for case_id in (
            "cambridge_semantic_general_claim",
            "heidelberg_practical_goal_without_historical_direction",
        ):
            with self.subTest(case_id=case_id):
                case = next(case for case in cases if case["case_id"] == case_id)
                evaluation = expected_evaluation(case)
                target_rule = next(iter(case["expected_scores"]))
                for score in evaluation["rule_scores"]:
                    if score["rule"] != target_rule:
                        score["score"] = -1
                evaluation["decision"] = "prune"
                self.assertEqual(calibration.compare_evaluation(case, evaluation), [])
                target = next(
                    score
                    for score in evaluation["rule_scores"]
                    if score["rule"] == target_rule
                )
                target["score"] = 1
                self.assertEqual(
                    calibration.compare_evaluation(case, evaluation),
                    [f"{target_rule}: expected 0, got 1"],
                )

    def test_paired_arguments_are_identical_for_both_agents(self) -> None:
        cases = {
            case["case_id"]: case
            for case in calibration.load_calibration(
                calibration.DEFAULT_CALIBRATION_PATH
            )["cases"]
        }
        for argument in ("material_explanation", "ethical_explanation"):
            cambridge = cases[f"cambridge_{argument}"]
            heidelberg = cases[f"heidelberg_{argument}"]
            self.assertEqual(cambridge["parent_thesis"], heidelberg["parent_thesis"])
            self.assertEqual(
                cambridge["candidate_thesis"], heidelberg["candidate_thesis"]
            )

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
        self.assertEqual(sum(line.startswith("[PASS]") for line in lines), len(cases))
        self.assertIn("- cambridge: 10/10 cases passed", lines)
        self.assertIn("- heidelberg: 10/10 cases passed", lines)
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
        self.assertIn("- cambridge: 9/10 cases passed", lines)
        self.assertIn("- cambridge.Empirical_Verification: 3/3 checks passed", lines)
        self.assertIn("- cambridge.Logical_Sequencing: 5/5 checks passed", lines)
        self.assertIn("- cambridge.Semantic_Precision: 3/4 checks passed", lines)


if __name__ == "__main__":
    unittest.main()

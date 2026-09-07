#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import os
import pathlib
import sys
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
GATEWAY_ROOT = REPO_ROOT / "gateway_service"
DEFAULT_CALIBRATION_PATH = REPO_ROOT / "benchmarks" / "evaluator_calibration.json"
DEFAULT_INFERENCE_SERVICE_URL = "http://localhost:8002"

AGENT_RULES = {
    "cambridge": {
        "Empirical_Verification",
        "Logical_Sequencing",
        "Semantic_Precision",
    },
    "heidelberg": {
        "Systemic_Unity",
        "Teleological_Purpose",
        "Anti_Reductionism",
    },
}
SCORE_POLICIES = {"exact", "non_pruning"}


class CalibrationError(RuntimeError):
    pass


def load_calibration(path: pathlib.Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CalibrationError(f"Calibration file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CalibrationError(
            f"Calibration file contains invalid JSON: {path}"
        ) from exc

    if not isinstance(payload, dict):
        raise CalibrationError("Calibration file must contain a JSON object")
    if not isinstance(payload.get("calibration_version"), str):
        raise CalibrationError("Calibration file requires a string calibration_version")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise CalibrationError("Evaluator calibration requires a non-empty cases array")

    case_ids: set[str] = set()
    coverage: dict[tuple[str, str], set[int]] = defaultdict(set)
    neutral_counts = {agent_id: 0 for agent_id in AGENT_RULES}
    for index, case in enumerate(cases, start=1):
        _validate_case(case, index=index)
        case_id = case["case_id"]
        if case_id in case_ids:
            raise CalibrationError(f"Duplicate calibration case_id: {case_id}")
        case_ids.add(case_id)

        agent_id = case["agent_id"]
        expected_scores = case["expected_scores"]
        for rule, score in expected_scores.items():
            coverage[(agent_id, rule)].add(score)
        if expected_scores == {rule: 0 for rule in AGENT_RULES[agent_id]}:
            neutral_counts[agent_id] += 1

    for agent_id, rules in AGENT_RULES.items():
        if neutral_counts[agent_id] < 1:
            raise CalibrationError(f"{agent_id} requires at least one all-neutral case")
        for rule in rules:
            if not {-1, 1}.issubset(coverage[(agent_id, rule)]):
                raise CalibrationError(
                    f"{agent_id} rule {rule} requires +1 and -1 cases"
                )
    return payload


def _validate_case(case: Any, *, index: int) -> None:
    if not isinstance(case, dict):
        raise CalibrationError(f"Calibration case {index} must be an object")
    for field in ("case_id", "agent_id", "parent_thesis", "candidate_thesis"):
        if not isinstance(case.get(field), str) or not case[field].strip():
            raise CalibrationError(
                f"Calibration case {index} requires a non-empty {field}"
            )

    agent_id = case["agent_id"]
    if agent_id not in AGENT_RULES:
        raise CalibrationError(f"Unsupported calibration agent: {agent_id}")
    expected_scores = case.get("expected_scores")
    if not isinstance(expected_scores, dict) or not expected_scores:
        raise CalibrationError(f"Calibration case {index} requires expected_scores")
    if not set(expected_scores).issubset(AGENT_RULES[agent_id]):
        raise CalibrationError(f"Calibration case {index} contains an invalid rule")
    if any(
        type(score) is not int or score not in {-1, 0, 1}
        for score in expected_scores.values()
    ):
        raise CalibrationError(f"Calibration case {index} contains an invalid score")

    expected_decision = case.get("expected_decision")
    if "expected_decision" in case and expected_decision not in {"keep", "prune"}:
        raise CalibrationError(
            f"Calibration case {index} expected_decision must be keep or prune"
        )
    score_policy = case.get("score_policy", "exact")
    if score_policy not in SCORE_POLICIES:
        raise CalibrationError(f"Calibration case {index} has invalid score_policy")
    if score_policy == "non_pruning" and (
        expected_decision != "keep"
        or expected_scores != {rule: 0 for rule in AGENT_RULES[agent_id]}
    ):
        raise CalibrationError(
            f"Calibration case {index} non_pruning policy requires all rules at 0 and keep"
        )
    derived_decision = "prune" if -1 in expected_scores.values() else "keep"
    if expected_decision is not None and expected_decision != derived_decision:
        raise CalibrationError(
            f"Calibration case {index} decision conflicts with its expected scores"
        )


def compare_evaluation(case: dict[str, Any], evaluation: dict[str, Any]) -> list[str]:
    actual_scores = _scores_by_rule(evaluation)
    mismatches = []
    for rule, expected in case["expected_scores"].items():
        actual = actual_scores.get(rule)
        if _score_matches(case, rule=rule, actual=actual):
            continue
        expected_label = (
            "0 or 1" if case.get("score_policy") == "non_pruning" else expected
        )
        mismatches.append(f"{rule}: expected {expected_label}, got {actual!r}")
    if (
        "expected_decision" in case
        and evaluation.get("decision") != case["expected_decision"]
    ):
        mismatches.append(
            "decision: expected "
            f"{case['expected_decision']}, got {evaluation.get('decision')!r}"
        )
    return mismatches


def _score_matches(case: dict[str, Any], *, rule: str, actual: Any) -> bool:
    if case.get("score_policy", "exact") == "non_pruning":
        return actual == 0 or actual == 1
    return actual == case["expected_scores"][rule]


def _scores_by_rule(evaluation: dict[str, Any]) -> dict[str, Any]:
    return {
        item.get("rule"): item.get("score")
        for item in evaluation.get("rule_scores", [])
        if isinstance(item, dict)
    }


async def evaluate_live(case: dict[str, Any]) -> dict[str, Any]:
    if str(GATEWAY_ROOT) not in sys.path:
        sys.path.insert(0, str(GATEWAY_ROOT))

    from app.schemas.bonsai import EvaluatorResult
    from app.worldview.bonsai_engine import parse_agent_evaluation
    from app.worldview.bonsai_prompts import (
        build_evaluator_system_prompt,
        build_evaluator_user_prompt,
    )
    from app.worldview.llm_client import generate_text, json_schema_response_format

    raw = await generate_text(
        build_evaluator_system_prompt(agent_id=case["agent_id"]),
        build_evaluator_user_prompt(
            parent_thesis=case["parent_thesis"],
            candidate_thesis=case["candidate_thesis"],
            retrieved_snippets=[],
        ),
        response_format=json_schema_response_format(
            EvaluatorResult,
            name="EvaluatorResult",
        ),
        max_tokens=500,
    )
    evaluation = parse_agent_evaluation(
        agent_id=case["agent_id"],
        raw=raw,
        corpus_resonance=0.0,
    )
    return evaluation.model_dump(mode="json")


async def run_calibration(
    cases: list[dict[str, Any]],
    *,
    evaluator: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]] = evaluate_live,
    output: Callable[[str], None] = print,
) -> bool:
    outcomes: list[tuple[dict[str, Any], dict[str, Any] | None, bool]] = []
    for case in cases:
        evaluation = None
        try:
            evaluation = await evaluator(case)
            mismatches = compare_evaluation(case, evaluation)
        except Exception as exc:  # Keep all calibration failures visible in one run.
            mismatches = [f"evaluation failed: {exc}"]

        passed = not mismatches
        outcomes.append((case, evaluation, passed))
        if passed:
            if case.get("score_policy") == "non_pruning" and evaluation is not None:
                actual_scores = _scores_by_rule(evaluation)
                observed = ", ".join(
                    f"{rule}={actual_scores.get(rule)!r}"
                    for rule in case["expected_scores"]
                )
                output(
                    f"[PASS] {case['case_id']}: non-pruning boundary satisfied; "
                    f"observed scores: {observed}"
                )
            else:
                output(f"[PASS] {case['case_id']}")
        else:
            output(f"[FAIL] {case['case_id']}: {'; '.join(mismatches)}")

    output("")
    output("Calibration summary")
    for agent_id in AGENT_RULES:
        agent_outcomes = [
            passed for case, _, passed in outcomes if case["agent_id"] == agent_id
        ]
        output(
            f"- {agent_id}: {sum(agent_outcomes)}/{len(agent_outcomes)} cases passed"
        )
    for agent_id, rules in AGENT_RULES.items():
        for rule in sorted(rules):
            rule_outcomes = [
                evaluation is not None
                and _score_matches(
                    case,
                    rule=rule,
                    actual=_scores_by_rule(evaluation).get(rule),
                )
                for case, evaluation, _ in outcomes
                if case["agent_id"] == agent_id and rule in case["expected_scores"]
            ]
            output(
                f"- {agent_id}.{rule}: {sum(rule_outcomes)}/{len(rule_outcomes)} checks passed"
            )
    return all(passed for _, _, passed in outcomes)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run fixed evaluator cases against the live inference service."
    )
    parser.add_argument(
        "--file",
        type=pathlib.Path,
        default=DEFAULT_CALIBRATION_PATH,
        help="Path to the evaluator calibration JSON file.",
    )
    parser.add_argument(
        "--inference-service-url",
        default=DEFAULT_INFERENCE_SERVICE_URL,
        help="Inference service URL (default: http://localhost:8002).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    os.environ["INFERENCE_SERVICE_URL"] = args.inference_service_url
    try:
        payload = load_calibration(args.file)
    except CalibrationError as exc:
        print(f"Calibration configuration error: {exc}", file=sys.stderr)
        return 1

    passed = asyncio.run(run_calibration(payload["cases"]))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

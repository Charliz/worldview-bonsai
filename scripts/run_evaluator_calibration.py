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
DEFAULT_TIMEOUT_SECONDS = 180.0

AGENTS = ("cambridge", "heidelberg")
STANCES = {"support", "undecided", "oppose"}


class CalibrationError(RuntimeError):
    pass


def load_calibration(path: pathlib.Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CalibrationError(f"Cannot read calibration file: {path}") from exc
    if not isinstance(payload, dict) or not isinstance(
        payload.get("calibration_version"), str
    ):
        raise CalibrationError("Calibration requires a string calibration_version")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise CalibrationError("Calibration requires non-empty cases")
    ids = set()
    coverage = defaultdict(set)
    for case in cases:
        if not isinstance(case, dict):
            raise CalibrationError("Each case must be an object")
        for field in ("case_id", "parent_thesis", "candidate_thesis"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                raise CalibrationError(f"Case requires {field}")
        if case["case_id"] in ids:
            raise CalibrationError("Duplicate case_id")
        ids.add(case["case_id"])
        if (
            case.get("agent_id") not in AGENTS
            or case.get("expected_stance") not in STANCES
        ):
            raise CalibrationError("Invalid agent or expected stance")
        snippets = case.get("snippets", [])
        if not isinstance(snippets, list) or any(
            not isinstance(item, str) for item in snippets
        ):
            raise CalibrationError("Snippets must be a list of strings")
        coverage[case["agent_id"]].add(case["expected_stance"])
    for agent in AGENTS:
        if coverage[agent] != STANCES:
            raise CalibrationError(
                f"{agent} requires support, undecided, and oppose cases"
            )
    return payload


def compare_evaluation(case: dict[str, Any], evaluation: dict[str, Any]) -> list[str]:
    expected = case["expected_stance"]
    mismatches = []
    if evaluation.get("stance") != expected:
        mismatches.append(
            f"stance: expected {expected}, got {evaluation.get('stance')!r}"
        )
    decision = "prune" if expected == "oppose" else "keep"
    if evaluation.get("decision") != decision:
        mismatches.append(
            f"decision: expected {decision}, got {evaluation.get('decision')!r}"
        )
    return mismatches


async def evaluate_live(
    case: dict[str, Any], *, profile: str | None = None, max_retries: int | None = None
) -> dict[str, Any]:
    if str(GATEWAY_ROOT) not in sys.path:
        sys.path.insert(0, str(GATEWAY_ROOT))

    from app.schemas.bonsai import EVALUATOR_MAX_TOKENS, EvaluatorResult
    from app.worldview.bonsai_engine import parse_agent_evaluation
    from app.worldview.bonsai_prompts import (
        build_evaluator_system_prompt,
        build_evaluator_user_prompt,
    )
    from app.worldview.bonsai_retrieval import RetrievedSnippet
    from app.worldview.llm_client import generate_text, json_schema_response_format

    snippets = [
        RetrievedSnippet(
            snippet_id=f"case-{index}",
            chunk_id=f"case-{index}",
            pack_id=case["agent_id"],
            source_id="calibration-context",
            text=text,
            chunk_score=1.0,
            snippet_score=1.0,
            overlap_terms=(),
        )
        for index, text in enumerate(case.get("snippets", []))
    ]
    raw = await generate_text(
        build_evaluator_system_prompt(agent_id=case["agent_id"], profile=profile),
        build_evaluator_user_prompt(
            parent_thesis=case["parent_thesis"],
            candidate_thesis=case["candidate_thesis"],
            retrieved_snippets=snippets,
        ),
        response_format=json_schema_response_format(
            EvaluatorResult,
            name="EvaluatorResult",
        ),
        max_tokens=EVALUATOR_MAX_TOKENS,
        **({"max_retries": max_retries} if max_retries is not None else {}),
    )
    evaluation = parse_agent_evaluation(
        agent_id=case["agent_id"],
        raw=raw,
        candidate_thesis=case["candidate_thesis"],
        corpus_resonance=0.0,
    )
    return evaluation.model_dump(mode="json")


async def run_calibration(
    cases: list[dict[str, Any]],
    *,
    evaluator: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]] = evaluate_live,
    output: Callable[[str], None] = print,
    results: list[dict[str, Any]] | None = None,
) -> bool:
    """Return technical completion; subjective mismatches remain review diagnostics."""
    if str(GATEWAY_ROOT) not in sys.path:
        sys.path.insert(0, str(GATEWAY_ROOT))
    from app.schemas.bonsai import AgentEvaluation

    outcomes: list[dict[str, Any]] = []
    for case in cases:
        evaluation = None
        errors = []
        mismatches = []
        try:
            evaluation = await evaluator(case)
            validated = AgentEvaluation.model_validate(evaluation)
            if (
                validated.agent_id != case["agent_id"]
                or validated.decision == "skipped"
            ):
                raise ValueError("Expected a completed evaluation for the case's NPC")
            mismatches = compare_evaluation(case, evaluation)
        except (
            Exception
        ) as exc:  # Record technical failures and continue the bounded run.
            errors = [f"evaluation failed: {exc}"]

        corrected = isinstance(evaluation, dict) and bool(
            evaluation.get("grounding_corrected")
        )
        status = "ERROR" if errors else "REVIEW" if mismatches or corrected else "PASS"
        outcome = {
            "case": case,
            "evaluation": evaluation,
            "status": status,
            "errors": errors,
            "mismatches": mismatches,
            "grounding_corrected": corrected,
        }
        outcomes.append(outcome)
        if results is not None:
            results.append(outcome)
        details = errors or mismatches
        output(
            f"[{status}] {case['case_id']}"
            + (f": {'; '.join(details)}" if details else "")
        )
        if isinstance(evaluation, dict):
            output(f"  {evaluation.get('stance')}: {evaluation.get('reason')}")
            if evaluation.get("grounding_corrected"):
                output("  Grounding correction: judgment left undecided")

    output("")
    output("Calibration summary")
    for agent in AGENTS:
        agent_outcomes = [
            item for item in outcomes if item["case"]["agent_id"] == agent
        ]
        counts = {
            status: sum(item["status"] == status for item in agent_outcomes)
            for status in ("PASS", "REVIEW", "ERROR")
        }
        corrections = sum(item["grounding_corrected"] for item in agent_outcomes)
        output(
            f"- {agent}: {counts['PASS']} matched, {counts['REVIEW']} review, "
            f"{counts['ERROR']} errors; {corrections} quote corrections"
        )
    output(
        "Exit status checks technical completion, not agreement with every expected judgment."
    )
    return all(item["status"] != "ERROR" for item in outcomes)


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
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Per-request timeout in seconds (default: 180).",
    )
    parser.add_argument(
        "--output", type=pathlib.Path, help="Save judgments for review."
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.timeout_seconds <= 0:
        print("Calibration timeout must be greater than zero", file=sys.stderr)
        return 1
    os.environ["INFERENCE_SERVICE_URL"] = args.inference_service_url
    os.environ["WORLDVIEW_HTTP_TIMEOUT_SECONDS"] = str(args.timeout_seconds)
    try:
        payload = load_calibration(args.file)
    except CalibrationError as exc:
        print(f"Calibration configuration error: {exc}", file=sys.stderr)
        return 1

    results: list[dict[str, Any]] = []
    completed = asyncio.run(run_calibration(payload["cases"], results=results))
    if args.output:
        args.output.write_text(
            json.dumps(
                {
                    "calibration_version": payload["calibration_version"],
                    "results": results,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return 0 if completed else 1


if __name__ == "__main__":
    raise SystemExit(main())

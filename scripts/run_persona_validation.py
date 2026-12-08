#!/usr/bin/env python3
"""Retest approved single-NPC or shared cases against current Cultivator profiles."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from run_evaluator_calibration import (
    AGENTS,
    GATEWAY_ROOT,
    REPO_ROOT,
    STANCES,
    CalibrationError,
    evaluate_live,
    run_calibration,
)

DEFAULT_DATASET = REPO_ROOT / "benchmarks/npc_tradeoff_comparison.json"


def load_dataset(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CalibrationError(f"Cannot read dataset: {path}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("dataset_version"), str):
        raise CalibrationError("Dataset requires dataset_version")
    if not isinstance(data.get("cases"), list) or not data["cases"]:
        raise CalibrationError("Dataset requires nonempty cases")
    if data.get("approved_on") is not None and (
        not isinstance(data["approved_on"], str) or not data["approved_on"].strip()
    ):
        raise CalibrationError("Approval must be a date or null")
    expanded_cases(data)
    return data


def expanded_cases(data: dict) -> list[dict]:
    cases = []
    seen = set()
    for row in data["cases"]:
        if not isinstance(row, dict):
            raise CalibrationError("Each case must be an object")
        for field in ("case_id", "candidate_thesis"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise CalibrationError(f"Case requires {field}")
        if row["case_id"] in seen:
            raise CalibrationError("Duplicate case ID")
        seen.add(row["case_id"])
        if row.get("parent_thesis") is not None or row.get("snippets"):
            raise CalibrationError("Persona cases must be standalone, without snippets")
        if "expected_stances" in row:
            labels = row["expected_stances"]
            if not isinstance(labels, dict) or set(labels) != set(AGENTS):
                raise CalibrationError("Shared cases require both NPC labels")
            if "agent_id" in row or "expected_stance" in row:
                raise CalibrationError("Use either shared or single-NPC labels")
        else:
            labels = {row.get("agent_id"): row.get("expected_stance")}
        for agent, stance in labels.items():
            if agent not in AGENTS or stance not in STANCES:
                raise CalibrationError("Invalid NPC or expected stance")
            cases.append(
                {
                    "case_id": f"{row['case_id']}:{agent}",
                    "agent_id": agent,
                    "expected_stance": stance,
                    "parent_thesis": None,
                    "candidate_thesis": row["candidate_thesis"],
                    "snippets": [],
                }
            )
    return cases


def model_case(case: dict) -> dict:
    # Human labels and review notes must never reach the model.
    return {
        key: case[key]
        for key in (
            "agent_id",
            "parent_thesis",
            "candidate_thesis",
            "snippets",
        )
    }


def summarize(cases: list[dict], results: list[dict]) -> dict:
    def group(selected):
        ids = {case["case_id"] for case in selected}
        outcomes = [r for r in results if r["case"]["case_id"] in ids]
        correct = sum(not r["errors"] and not r["mismatches"] for r in outcomes)
        return {
            "total": len(selected),
            "attempted": len(outcomes),
            "correct": correct,
            "accuracy": correct / len(selected),
            "errors": sum(bool(r["errors"]) for r in outcomes),
            "quote_corrections": sum(r["grounding_corrected"] for r in outcomes),
            "false_prunes": [
                r["case"]["case_id"]
                for r in outcomes
                if not r["errors"]
                and r["case"]["expected_stance"] != "oppose"
                and r["evaluation"].get("decision") == "prune"
            ],
        }

    return {
        "overall": group(cases),
        "by_agent": {
            agent: group([c for c in cases if c["agent_id"] == agent])
            for agent in AGENTS
            if any(c["agent_id"] == agent for c in cases)
        },
    }


async def run_validation(data: dict, output: Path) -> bool:
    if not data.get("approved_on"):
        raise CalibrationError("Approve the labels before a live run")
    cases = expanded_cases(data)
    # Reserve the output before any network request; never overwrite a saved run.
    with output.open("x", encoding="utf-8") as handle:
        report = {
            "run_kind": "regression",
            "dataset": data,
            "dataset_sha256": hashlib.sha256(
                json.dumps(data, sort_keys=True).encode()
            ).hexdigest(),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "completed": False,
            "results": [],
        }

        def save():
            handle.seek(0)
            handle.write(json.dumps(report, indent=2) + "\n")
            handle.truncate()
            handle.flush()

        save()
        try:
            if str(GATEWAY_ROOT) not in sys.path:
                sys.path.insert(0, str(GATEWAY_ROOT))
            from app.worldview.bonsai_prompts import build_evaluator_system_prompt
            from app.worldview.cultivator_pool import PROFILES
            from app.worldview.llm_client import get_llm_runtime_metadata

            report["profiles"] = PROFILES
            report["system_prompts"] = {
                a: build_evaluator_system_prompt(agent_id=a, profile=PROFILES[a])
                for a in AGENTS
                if any(c["agent_id"] == a for c in cases)
            }
            report["runtime"] = (await get_llm_runtime_metadata()).model_dump(
                mode="json"
            )
            report["request"] = {
                "mode": "individual",
                "max_retries": 0,
                "timeout_seconds": float(
                    os.environ.get("WORLDVIEW_HTTP_TIMEOUT_SECONDS", "180")
                ),
            }
            save()

            async def evaluate(case):
                return await evaluate_live(
                    model_case(case), profile=PROFILES[case["agent_id"]], max_retries=0
                )

            def progress(message):
                save()
                print(message)

            report["completed"] = await run_calibration(
                cases,
                evaluator=evaluate,
                results=report["results"],
                output=progress,
            )
        except BaseException as exc:
            report["error"] = str(exc) or type(exc).__name__
            raise
        finally:
            report["finished_at"] = datetime.now(timezone.utc).isoformat()
            report["summary"] = summarize(cases, report["results"])
            save()
    print(json.dumps(report["summary"], indent=2))
    print(f"Saved {output}")
    return report["completed"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--run",
        action="store_true",
        help="Make one evaluator call per NPC/case; default is offline",
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--inference-service-url", default="http://localhost:8002")
    parser.add_argument("--timeout-seconds", type=float, default=180)
    args = parser.parse_args()
    try:
        data = load_dataset(args.file)
        if not math.isfinite(args.timeout_seconds) or args.timeout_seconds <= 0:
            raise CalibrationError("Timeout must be finite and positive")
        if not args.run:
            print(
                f"Validated {len(expanded_cases(data))} NPC/case judgments; labels: "
                f"{'approved' if data.get('approved_on') else 'awaiting approval'}. No model calls made."
            )
            return 0
        if args.output is None:
            raise CalibrationError("Live runs require --output")
        os.environ["INFERENCE_SERVICE_URL"] = args.inference_service_url
        os.environ["WORLDVIEW_HTTP_TIMEOUT_SECONDS"] = str(args.timeout_seconds)
        return 0 if asyncio.run(run_validation(data, args.output)) else 1
    except (CalibrationError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted; any partial report has been preserved.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

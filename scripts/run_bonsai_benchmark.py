#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_SEED_PATH = REPO_ROOT / "benchmarks" / "bonsai_seeds.json"
DEFAULT_RESULTS_DIR = REPO_ROOT / "benchmarks" / "results"
DEFAULT_POLICIES = ("breadth_first", "tension_first", "consensus_first")
TERMINAL_STATUSES = {"complete", "failed"}
BENCHMARK_SCHEMA_VERSION = "6"
POLICY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")

FINGERPRINT_PATHS = {
    "principle_catalogue_sha256": REPO_ROOT
    / "gateway_service/app/worldview/npc_principles.json",
    "pool_profiles_sha256": REPO_ROOT
    / "gateway_service/app/worldview/cultivator_profiles.json",
    "candidate_pool_sha256": REPO_ROOT
    / "gateway_service/app/worldview/candidate_pool.py",
    "pool_growth_sha256": REPO_ROOT
    / "gateway_service/app/worldview/cultivator_pool.py",
    "batch_evaluation_sha256": REPO_ROOT
    / "gateway_service/app/worldview/batch_evaluation.py",
    "principle_prompt_sha256": REPO_ROOT
    / "gateway_service/app/worldview/principle_prompt.py",
    "principle_scoring_sha256": REPO_ROOT
    / "gateway_service/app/worldview/principle_scoring.py",
    "prompt_sha256": REPO_ROOT
    / "gateway_service"
    / "app"
    / "worldview"
    / "bonsai_prompts.py",
    "search_policy_sha256": REPO_ROOT
    / "gateway_service"
    / "app"
    / "worldview"
    / "bonsai_search.py",
    "engine_sha256": REPO_ROOT
    / "gateway_service"
    / "app"
    / "worldview"
    / "bonsai_engine.py",
    "metrics_sha256": REPO_ROOT
    / "gateway_service"
    / "app"
    / "worldview"
    / "bonsai_metrics.py",
    "retrieval_implementation_sha256": REPO_ROOT
    / "gateway_service"
    / "app"
    / "worldview"
    / "bonsai_retrieval.py",
    "retrieval_config_sha256": REPO_ROOT
    / "packs"
    / "_shared"
    / "retrieval_config.yaml",
    "cambridge_index_sha256": REPO_ROOT
    / "packs"
    / "cambridge_1820_1914"
    / "index"
    / "chunks.json",
    "heidelberg_index_sha256": REPO_ROOT
    / "packs"
    / "heidelberg_1840_1914"
    / "index"
    / "chunks.json",
}


class BenchmarkError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class BenchmarkApiClient:
    def __init__(
        self,
        *,
        base_url: str,
        admin_key: str,
        request_timeout_seconds: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.admin_key = admin_key
        self.request_timeout_seconds = request_timeout_seconds

    def create_session(self) -> dict[str, Any]:
        return self._request_json("POST", "/sessions", {})

    def get_runtime_metadata(self) -> dict[str, Any]:
        return self._request_json("GET", "/runtime/llm")

    def create_experiment(
        self,
        *,
        session_id: str,
        seed_thesis: str,
        policy: str,
        node_budget: int,
    ) -> dict[str, Any]:
        return self._request_json(
            "POST",
            f"/sessions/{session_id}/bonsai/experiments",
            {
                "seed_thesis": seed_thesis,
                "policy": policy,
                "node_budget": node_budget,
            },
        )

    def get_experiment(
        self,
        *,
        session_id: str,
        experiment_id: str,
    ) -> dict[str, Any]:
        return self._request_json(
            "GET",
            f"/sessions/{session_id}/bonsai/experiments/{experiment_id}",
        )

    def get_tree(self, *, session_id: str, tree_id: str) -> dict[str, Any]:
        return self._request_json(
            "GET",
            f"/sessions/{session_id}/bonsai/trees/{tree_id}",
        )

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={
                "Authorization": self.admin_key,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(
                request,
                timeout=self.request_timeout_seconds,
            ) as response:
                parsed = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                payload_detail = json.loads(detail)
                detail = (
                    str(payload_detail.get("detail", payload_detail))
                    if isinstance(payload_detail, dict)
                    else str(payload_detail)
                )
            except json.JSONDecodeError:
                pass
            raise BenchmarkError(
                f"{method} {path} returned {exc.code}: {detail}",
                status_code=exc.code,
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise BenchmarkError(f"{method} {path} failed: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise BenchmarkError(f"{method} {path} returned invalid JSON") from exc

        if not isinstance(parsed, dict):
            raise BenchmarkError(f"{method} {path} returned a non-object JSON response")
        return parsed


def load_seed_set(path: pathlib.Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BenchmarkError(f"Seed file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise BenchmarkError(f"Seed file contains invalid JSON: {path}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("seeds"), list):
        raise BenchmarkError("Seed file must contain a top-level seeds array")
    if not isinstance(payload.get("benchmark_version"), str):
        raise BenchmarkError("Seed file must contain a string benchmark_version")

    seeds = payload["seeds"]
    if len(seeds) != 10:
        raise BenchmarkError("The fixed benchmark must contain exactly ten seeds")

    ids: set[str] = set()
    theses: set[str] = set()
    for index, seed in enumerate(seeds, start=1):
        if not isinstance(seed, dict):
            raise BenchmarkError(f"Seed {index} must be an object")
        for field in ("seed_id", "category", "seed_thesis"):
            value = seed.get(field)
            if not isinstance(value, str) or not value.strip():
                raise BenchmarkError(f"Seed {index} requires a non-empty {field}")
            seed[field] = value.strip()
        if seed["seed_id"] in ids:
            raise BenchmarkError(f"Duplicate seed_id: {seed['seed_id']}")
        if seed["seed_thesis"] in theses:
            raise BenchmarkError(f"Duplicate seed thesis: {seed['seed_thesis']}")
        ids.add(seed["seed_id"])
        theses.add(seed["seed_thesis"])
    return payload


def validate_node_budget(node_budget: int) -> int:
    if node_budget < 3 or node_budget % 3 != 0:
        raise BenchmarkError("node budget must be a positive multiple of three")
    return node_budget


def validate_policies(policies: Sequence[str]) -> list[str]:
    if not policies:
        raise BenchmarkError("at least one policy is required")
    normalized: list[str] = []
    for policy in policies:
        cleaned = policy.strip()
        if not POLICY_PATTERN.fullmatch(cleaned):
            raise BenchmarkError(f"invalid policy name: {policy}")
        if cleaned in normalized:
            raise BenchmarkError(f"duplicate policy: {cleaned}")
        normalized.append(cleaned)
    return normalized


def select_seeds(
    seed_set: dict[str, Any],
    selected_ids: Sequence[str] | None,
) -> list[dict[str, str]]:
    seeds = seed_set["seeds"]
    if not selected_ids:
        return list(seeds)
    if len(set(selected_ids)) != len(selected_ids):
        raise BenchmarkError("seed IDs cannot be selected more than once")

    by_id = {seed["seed_id"]: seed for seed in seeds}
    missing = [seed_id for seed_id in selected_ids if seed_id not in by_id]
    if missing:
        raise BenchmarkError(f"unknown seed IDs: {', '.join(missing)}")
    return [by_id[seed_id] for seed_id in selected_ids]


def build_run_plan(
    *,
    seeds: Sequence[dict[str, str]],
    policies: Sequence[str],
    repeats: int,
    node_budget: int,
) -> list[dict[str, Any]]:
    validate_node_budget(node_budget)
    validated_policies = validate_policies(policies)
    if repeats < 1:
        raise BenchmarkError("repeats must be at least one")

    plan: list[dict[str, Any]] = []
    run_index = 1
    for repeat_index in range(1, repeats + 1):
        for seed in seeds:
            for policy in validated_policies:
                plan.append(
                    {
                        "run_id": (
                            f"repeat-{repeat_index}__{seed['seed_id']}__{policy}"
                        ),
                        "run_index": run_index,
                        "repeat_index": repeat_index,
                        "seed_id": seed["seed_id"],
                        "category": seed["category"],
                        "seed_thesis": seed["seed_thesis"],
                        "policy": policy,
                        "node_budget": node_budget,
                    }
                )
                run_index += 1
    return plan


def estimate_maximum_calls(plan: Sequence[dict[str, Any]]) -> dict[str, int]:
    generator_calls = sum(case["node_budget"] // 3 for case in plan)
    evaluator_calls = generator_calls * 2
    return {
        "experiment_count": len(plan),
        "maximum_generator_calls": generator_calls,
        "maximum_evaluator_calls": evaluator_calls,
        "maximum_total_llm_calls": generator_calls + evaluator_calls,
    }


def execute_benchmark(
    *,
    api: Any,
    plan: Sequence[dict[str, Any]],
    poll_seconds: float,
    experiment_timeout_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
    progress: Callable[[str], None] = print,
    existing_session_id: str | None = None,
    existing_runs: Sequence[dict[str, Any]] = (),
    retry_failed: bool = False,
    checkpoint: Callable[[str, list[dict[str, Any]]], None] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    existing_by_id = {
        run["run_id"]: run
        for run in existing_runs
        if isinstance(run.get("run_id"), str)
    }
    session_id = existing_session_id
    if session_id is None:
        session_id = _create_session(api)
    runs: list[dict[str, Any]] = []
    total = len(plan)
    for case in plan:
        previous = existing_by_id.get(case["run_id"])
        if previous is not None and (
            previous.get("status") == "complete"
            or (previous.get("status") == "failed" and not retry_failed)
        ):
            runs.append(previous)
            progress(
                f"[{case['run_index']}/{total}] skipped saved "
                f"seed={case['seed_id']} policy={case['policy']} "
                f"status={previous.get('status')}"
            )
            continue

        progress(
            f"[{case['run_index']}/{total}] repeat={case['repeat_index']} "
            f"seed={case['seed_id']} policy={case['policy']}"
        )
        retrying_failed = (
            previous is not None and previous.get("status") == "failed" and retry_failed
        )
        run = _initial_run(case, previous)
        if retrying_failed:
            attempt_history = list(previous.get("attempt_history") or [])
            attempt_history.append(_attempt_record(previous))
            run["attempt_history"] = attempt_history
            run["attempt_index"] = len(attempt_history) + 1
            run["experiment_id"] = None
            run["tree_id"] = None
            run["duration_seconds"] = 0.0
        runs.append(run)
        started = monotonic()
        try:
            experiment = None
            experiment_id = run.get("experiment_id")
            tree_id = run.get("tree_id")
            if isinstance(experiment_id, str) and isinstance(tree_id, str):
                try:
                    experiment = api.get_experiment(
                        session_id=session_id,
                        experiment_id=experiment_id,
                    )
                except BenchmarkError as exc:
                    if exc.status_code != 404:
                        raise
                    experiment_id = None
                    tree_id = None

            if experiment is None:
                try:
                    experiment = api.create_experiment(
                        session_id=session_id,
                        seed_thesis=case["seed_thesis"],
                        policy=case["policy"],
                        node_budget=case["node_budget"],
                    )
                except BenchmarkError as exc:
                    if exc.status_code != 404 or existing_session_id is None:
                        raise
                    session_id = _create_session(api)
                    existing_session_id = None
                    experiment = api.create_experiment(
                        session_id=session_id,
                        seed_thesis=case["seed_thesis"],
                        policy=case["policy"],
                        node_budget=case["node_budget"],
                    )

            experiment_id = experiment.get("experiment_id")
            tree_id = experiment.get("tree_id")
            if not isinstance(experiment_id, str) or not experiment_id:
                raise BenchmarkError(
                    "Experiment response did not contain experiment_id"
                )
            if not isinstance(tree_id, str) or not tree_id:
                raise BenchmarkError("Experiment response did not contain tree_id")
            run["experiment_id"] = experiment_id
            run["tree_id"] = tree_id
            run["status"] = str(experiment.get("status", "pending"))
            _save_checkpoint(checkpoint, session_id, runs)

            deadline = monotonic() + experiment_timeout_seconds
            while experiment.get("status") not in TERMINAL_STATUSES:
                if monotonic() >= deadline:
                    raise BenchmarkError(
                        f"Experiment {experiment_id} exceeded {experiment_timeout_seconds:g}s"
                    )
                sleep(poll_seconds)
                experiment = api.get_experiment(
                    session_id=session_id,
                    experiment_id=experiment_id,
                )

            run["status"] = str(experiment["status"])
            run["stop_reason"] = experiment.get("stop_reason")
            run["error"] = experiment.get("error")
            run["experiment"] = experiment
            try:
                run["tree"] = api.get_tree(session_id=session_id, tree_id=tree_id)
            except BenchmarkError as exc:
                run["tree_fetch_error"] = str(exc)
        except BenchmarkError as exc:
            run["error"] = str(exc)
            if run.get("experiment_id") is not None:
                run["status"] = "runner_failed"
            progress(f"  failed: {exc}")
        prior_duration = float(run.get("duration_seconds") or 0.0)
        run["duration_seconds"] = _rounded(
            prior_duration + max(0.0, monotonic() - started)
        )
        run["measurements"] = derive_run_measurements(run)
        _save_checkpoint(checkpoint, session_id, runs)

    return session_id, runs


def _create_session(api: Any) -> str:
    session = api.create_session()
    session_id = session.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        raise BenchmarkError("Session response did not contain session_id")
    return session_id


def _initial_run(
    case: dict[str, Any],
    previous: dict[str, Any] | None,
) -> dict[str, Any]:
    run = dict(case)
    if previous is not None:
        run.update(previous)
        run.update(case)
    run.update(
        {
            "status": "request_failed",
            "stop_reason": None,
            "error": None,
            "experiment": None,
            "tree": None,
            "measurements": None,
        }
    )
    run.setdefault("experiment_id", None)
    run.setdefault("tree_id", None)
    run.setdefault("duration_seconds", 0.0)
    run.setdefault("attempt_history", [])
    run.setdefault("attempt_index", len(run["attempt_history"]) + 1)
    return run


def _attempt_record(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "attempt_index": run.get("attempt_index", 1),
        "experiment_id": run.get("experiment_id"),
        "tree_id": run.get("tree_id"),
        "status": run.get("status"),
        "stop_reason": run.get("stop_reason"),
        "error": run.get("error"),
        "duration_seconds": run.get("duration_seconds", 0.0),
        "measurements": run.get("measurements"),
    }


def _save_checkpoint(
    checkpoint: Callable[[str, list[dict[str, Any]]], None] | None,
    session_id: str,
    runs: list[dict[str, Any]],
) -> None:
    if checkpoint is not None:
        checkpoint(session_id, runs)


def derive_run_measurements(run: dict[str, Any]) -> dict[str, Any]:
    experiment = run.get("experiment")
    tree = run.get("tree")
    trace = experiment.get("trace", []) if isinstance(experiment, dict) else []
    nodes = tree.get("nodes", []) if isinstance(tree, dict) else []
    depths = {
        node.get("node_id"): node.get("depth")
        for node in nodes
        if isinstance(node, dict)
    }

    selected_tensions: list[float] = []
    selected_priorities: list[float] = []
    expansions_by_depth: Counter[str] = Counter()
    for step in trace if isinstance(trace, list) else []:
        if not isinstance(step, dict) or not isinstance(step.get("selection"), dict):
            continue
        selection = step["selection"]
        node_id = selection.get("node_id")
        depth = depths.get(node_id)
        if isinstance(depth, int):
            expansions_by_depth[str(depth)] += 1
        components = selection.get("components")
        if isinstance(components, dict):
            tension = components.get("alignment_gap")
            if isinstance(tension, (int, float)) and not isinstance(tension, bool):
                selected_tensions.append(float(tension))
        priority = selection.get("priority_score")
        if isinstance(priority, (int, float)) and not isinstance(priority, bool):
            selected_priorities.append(float(priority))

    final_analysis = (
        experiment.get("final_analysis") if isinstance(experiment, dict) else None
    )
    tree_metrics = (
        final_analysis.get("tree_metrics", {})
        if isinstance(final_analysis, dict)
        else {}
    )
    node_metrics = (
        final_analysis.get("node_metrics", [])
        if isinstance(final_analysis, dict)
        else []
    )
    metrics_by_node_id = {
        metrics.get("node_id"): metrics
        for metrics in node_metrics
        if isinstance(metrics, dict) and isinstance(metrics.get("node_id"), str)
    }
    next_choice_measurement = None
    next_choice = (
        experiment.get("next_choice") if isinstance(experiment, dict) else None
    )
    if isinstance(next_choice, dict):
        next_choice_node_id = next_choice.get("node_id")
        if isinstance(next_choice_node_id, str):
            components = next_choice.get("components")
            next_choice_node_metrics = metrics_by_node_id.get(next_choice_node_id, {})
            next_choice_measurement = {
                "node_id": next_choice_node_id,
                "depth": depths.get(next_choice_node_id),
                "priority": _optional_number(next_choice.get("priority_score")),
                "alignment_gap": _optional_number(
                    components.get("alignment_gap")
                    if isinstance(components, dict)
                    else None
                ),
                "cambridge_alignment": _optional_number(
                    next_choice_node_metrics.get("cambridge_alignment")
                ),
                "heidelberg_alignment": _optional_number(
                    next_choice_node_metrics.get("heidelberg_alignment")
                ),
            }
    generated = tree_metrics.get("generated_node_count")
    budget = run.get("node_budget")
    budget_utilization = (
        float(generated) / float(budget)
        if isinstance(generated, (int, float))
        and isinstance(budget, (int, float))
        and budget > 0
        else None
    )
    zero_tension_count = sum(abs(value) <= 1e-12 for value in selected_tensions)
    attempt_history = run.get("attempt_history")
    prior_attempts = attempt_history if isinstance(attempt_history, list) else []
    prior_durations = [
        float(attempt.get("duration_seconds") or 0.0)
        for attempt in prior_attempts
        if isinstance(attempt, dict)
    ]
    current_llm_calls = tree_metrics.get("total_llm_calls")
    prior_llm_calls = [
        attempt.get("measurements", {}).get("actual_calls", {}).get("total_llm_calls")
        for attempt in prior_attempts
        if isinstance(attempt, dict)
        and isinstance(attempt.get("measurements"), dict)
        and isinstance(attempt["measurements"].get("actual_calls"), dict)
    ]
    known_llm_calls = [
        float(value)
        for value in [*prior_llm_calls, current_llm_calls]
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    ]

    return {
        "duration_seconds": _rounded(float(run.get("duration_seconds") or 0.0)),
        "attempt_count": len(prior_attempts) + 1,
        "total_attempt_duration_seconds": _rounded(
            sum(prior_durations) + float(run.get("duration_seconds") or 0.0)
        ),
        "total_attempt_llm_calls": (
            _rounded(sum(known_llm_calls)) if known_llm_calls else None
        ),
        "budget_utilization": (
            _rounded(budget_utilization) if budget_utilization is not None else None
        ),
        "selected_node_count": len(trace) if isinstance(trace, list) else 0,
        "scored_selection_count": len(selected_tensions),
        "average_selected_tension": (
            _rounded(statistics.fmean(selected_tensions)) if selected_tensions else None
        ),
        "zero_tension_selection_rate": (
            _rounded(zero_tension_count / len(selected_tensions))
            if selected_tensions
            else None
        ),
        "average_selected_priority": (
            _rounded(statistics.fmean(selected_priorities))
            if selected_priorities
            else None
        ),
        "next_choice": next_choice_measurement,
        "expansions_by_depth": dict(sorted(expansions_by_depth.items())),
        "actual_calls": {
            name: tree_metrics.get(name)
            for name in (
                "generator_calls_made",
                "evaluator_calls_made",
                "evaluator_calls_skipped",
                "total_llm_calls",
            )
        },
    }


def aggregate_results(runs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    by_policy: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        by_policy[run["policy"]].append(run)

    summaries: dict[str, Any] = {}
    for policy, policy_runs in sorted(by_policy.items()):
        completed = [
            run
            for run in policy_runs
            if run.get("status") == "complete"
            and isinstance(run.get("experiment"), dict)
            and isinstance(run["experiment"].get("final_analysis"), dict)
        ]
        status_counts = Counter(
            str(run.get("status", "unknown")) for run in policy_runs
        )
        failed_count = sum(
            run.get("status") in {"failed", "request_failed", "runner_failed"}
            for run in policy_runs
        )
        stop_reason_counts = Counter(
            str(run["stop_reason"])
            for run in policy_runs
            if run.get("stop_reason") is not None
        )
        metric_values: dict[str, list[float]] = defaultdict(list)
        run_metric_values: dict[str, list[float]] = defaultdict(list)
        next_choice_metric_values: dict[str, list[float]] = defaultdict(list)
        depth_values: dict[str, list[float]] = defaultdict(list)
        measured_depths = sorted(
            {
                key
                for completed_run in completed
                if isinstance(completed_run.get("measurements"), dict)
                and isinstance(
                    completed_run["measurements"].get("expansions_by_depth"),
                    dict,
                )
                for key in completed_run["measurements"]["expansions_by_depth"]
            }
        )
        for run in completed:
            metrics = run["experiment"]["final_analysis"].get("tree_metrics", {})
            for name, value in metrics.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    metric_values[name].append(float(value))
            measurements = run.get("measurements")
            if isinstance(measurements, dict):
                for name, value in measurements.items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        run_metric_values[name].append(float(value))
                expansions = measurements.get("expansions_by_depth")
                if isinstance(expansions, dict):
                    for depth in measured_depths:
                        value = expansions.get(depth, 0)
                        if isinstance(value, (int, float)):
                            depth_values[depth].append(float(value))
                next_choice = measurements.get("next_choice")
                if isinstance(next_choice, dict):
                    for name, value in next_choice.items():
                        if isinstance(value, (int, float)) and not isinstance(
                            value, bool
                        ):
                            next_choice_metric_values[name].append(float(value))

        metrics_summary = {
            name: {
                "sample_count": len(values),
                "mean": _rounded(statistics.fmean(values)),
                "sample_standard_deviation": (
                    _rounded(statistics.stdev(values)) if len(values) >= 2 else None
                ),
            }
            for name, values in sorted(metric_values.items())
        }
        run_metrics_summary = _summarize_numeric_values(run_metric_values)
        expansions_summary = _summarize_numeric_values(depth_values)
        summaries[policy] = {
            "total_run_count": len(policy_runs),
            "completed_run_count": len(completed),
            "failed_run_count": failed_count,
            "incomplete_run_count": len(policy_runs) - len(completed) - failed_count,
            "status_counts": dict(sorted(status_counts.items())),
            "stop_reason_counts": dict(sorted(stop_reason_counts.items())),
            "metrics": metrics_summary,
            "run_metrics": run_metrics_summary,
            "next_choice_metrics": _summarize_numeric_values(next_choice_metric_values),
            "mean_expansions_by_depth": expansions_summary,
            "stance_distributions": summarize_stances(completed),
        }
    return summaries


def summarize_stances(runs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Count actual judgments; skipped branches never count as neutrality."""
    counts = {agent: Counter() for agent in ("cambridge", "heidelberg")}
    corrections = Counter()
    for run in runs:
        for node in (run.get("tree") or {}).get("nodes", []):
            if node.get("parent_id") is None:
                continue
            for agent in counts:
                evaluation = node.get("evaluations", {}).get(agent)
                if (
                    not isinstance(evaluation, dict)
                    or evaluation.get("decision") == "skipped"
                ):
                    continue
                stance = evaluation.get("stance")
                if stance in {"support", "undecided", "oppose"}:
                    counts[agent][stance] += 1
                    corrections[agent] += bool(evaluation.get("grounding_corrected"))
    return {
        agent: {
            "sample_count": sum(values.values()),
            "counts": {
                stance: values[stance] for stance in ("support", "undecided", "oppose")
            },
            "grounding_corrections": corrections[agent],
        }
        for agent, values in counts.items()
    }


def aggregate_results_by_seed_and_policy(
    runs: Sequence[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    by_seed: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        by_seed[str(run["seed_id"])].append(run)
    return {
        seed_id: aggregate_results(seed_runs)
        for seed_id, seed_runs in sorted(by_seed.items())
    }


def _summarize_numeric_values(
    values_by_name: dict[str, list[float]],
) -> dict[str, Any]:
    return {
        name: {
            "sample_count": len(values),
            "mean": _rounded(statistics.fmean(values)),
            "sample_standard_deviation": (
                _rounded(statistics.stdev(values)) if len(values) >= 2 else None
            ),
        }
        for name, values in sorted(values_by_name.items())
        if values
    }


def _optional_number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def sha256_file(path: pathlib.Path) -> str:
    try:
        content = path.read_bytes()
    except FileNotFoundError as exc:
        raise BenchmarkError(f"Fingerprint input not found: {path}") from exc
    return hashlib.sha256(content).hexdigest()


def git_state(repo_root: pathlib.Path) -> dict[str, Any]:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=repo_root,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise BenchmarkError(f"Could not read Git state: {exc}") from exc
    return {"commit": commit, "dirty_worktree": dirty}


def build_metadata(
    *,
    seed_path: pathlib.Path,
    seed_set: dict[str, Any],
    selected_seed_ids: Sequence[str],
    llm_runtime: dict[str, Any],
    policies: Sequence[str],
    node_budget: int,
    repeats: int,
    timestamp: str,
    repo_root: pathlib.Path = REPO_ROOT,
    fingerprint_paths: dict[str, pathlib.Path] = FINGERPRINT_PATHS,
    git_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fingerprints = {name: sha256_file(path) for name, path in fingerprint_paths.items()}
    fingerprints["seed_set_sha256"] = sha256_file(seed_path)
    return {
        "benchmark_schema_version": BENCHMARK_SCHEMA_VERSION,
        "seed_benchmark_version": seed_set["benchmark_version"],
        "timestamp_utc": timestamp,
        "model_name": llm_runtime["model_name"],
        "llm_runtime": dict(llm_runtime),
        "seed_ids": list(selected_seed_ids),
        "policies": list(policies),
        "node_budget": node_budget,
        "repeats": repeats,
        "git": git_metadata if git_metadata is not None else git_state(repo_root),
        "fingerprints": fingerprints,
    }


def write_results(
    *,
    output_root: pathlib.Path,
    timestamp: str,
    run_label: str | None,
    raw_payload: dict[str, Any],
    summary_payload: dict[str, Any],
) -> pathlib.Path:
    output_dir = create_output_directory(
        output_root=output_root,
        timestamp=timestamp,
        run_label=run_label,
    )
    write_checkpoint(
        output_dir=output_dir,
        raw_payload=raw_payload,
        summary_payload=summary_payload,
    )
    return output_dir


def create_output_directory(
    *,
    output_root: pathlib.Path,
    timestamp: str,
    run_label: str | None,
) -> pathlib.Path:
    directory_name = timestamp.replace("+00:00", "Z").replace("-", "").replace(":", "")
    if run_label:
        cleaned_label = re.sub(r"[^a-zA-Z0-9_-]+", "-", run_label).strip("-")
        if not cleaned_label:
            raise BenchmarkError("run label must contain a letter or number")
        directory_name = f"{directory_name}_{cleaned_label}"
    output_dir = output_root / directory_name
    try:
        output_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise BenchmarkError(f"Benchmark output already exists: {output_dir}") from exc

    return output_dir


def write_checkpoint(
    *,
    output_dir: pathlib.Path,
    raw_payload: dict[str, Any],
    summary_payload: dict[str, Any],
) -> None:
    _write_json_atomic(output_dir / "raw.json", raw_payload)
    _write_json_atomic(output_dir / "summary.json", summary_payload)


def build_result_payloads(
    *,
    metadata: dict[str, Any],
    session_id: str | None,
    runs: Sequence[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_payload = {
        "schema_version": BENCHMARK_SCHEMA_VERSION,
        "metadata": metadata,
        "session_id": session_id,
        "runs": list(runs),
    }
    summary_payload = {
        "schema_version": BENCHMARK_SCHEMA_VERSION,
        "metadata": metadata,
        "summary_by_policy": aggregate_results(runs),
        "summary_by_seed_and_policy": aggregate_results_by_seed_and_policy(runs),
    }
    return raw_payload, summary_payload


def load_resume_state(output_dir: pathlib.Path) -> dict[str, Any]:
    raw_path = output_dir / "raw.json"
    try:
        payload = json.loads(raw_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BenchmarkError(f"Resume checkpoint not found: {raw_path}") from exc
    except json.JSONDecodeError as exc:
        raise BenchmarkError(
            f"Resume checkpoint contains invalid JSON: {raw_path}"
        ) from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("runs"), list):
        raise BenchmarkError("Resume checkpoint must contain a runs array")
    if payload.get("schema_version") != BENCHMARK_SCHEMA_VERSION:
        raise BenchmarkError(
            "Resume checkpoint schema does not match this benchmark runner"
        )
    if not isinstance(payload.get("metadata"), dict):
        raise BenchmarkError("Resume checkpoint is missing metadata")
    return payload


def validate_resume_metadata(
    saved: dict[str, Any],
    current: dict[str, Any],
) -> None:
    fields = (
        "benchmark_schema_version",
        "seed_benchmark_version",
        "seed_ids",
        "model_name",
        "llm_runtime",
        "policies",
        "node_budget",
        "repeats",
        "fingerprints",
    )
    mismatches = [field for field in fields if saved.get(field) != current.get(field)]
    if mismatches:
        raise BenchmarkError("Resume conditions changed: " + ", ".join(mismatches))


def validate_resume_runs(
    plan: Sequence[dict[str, Any]],
    saved_runs: Sequence[dict[str, Any]],
) -> None:
    plan_by_id = {case["run_id"]: case for case in plan}
    seen: set[str] = set()
    for run in saved_runs:
        run_id = run.get("run_id")
        if not isinstance(run_id, str) or run_id not in plan_by_id:
            raise BenchmarkError(f"Resume checkpoint contains unknown run_id: {run_id}")
        if run_id in seen:
            raise BenchmarkError(
                f"Resume checkpoint contains duplicate run_id: {run_id}"
            )
        seen.add(run_id)
        planned = plan_by_id[run_id]
        for field in (
            "seed_id",
            "seed_thesis",
            "policy",
            "node_budget",
            "repeat_index",
        ):
            if run.get(field) != planned.get(field):
                raise BenchmarkError(
                    f"Resume checkpoint run {run_id} changed field {field}"
                )


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_local_env(path: pathlib.Path, name: str) -> str | None:
    if not path.exists():
        return None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() == name:
            return value.strip().strip('"').strip("'") or None
    return None


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run reproducible Worldview Bonsai policy benchmarks through the gateway API."
    )
    parser.add_argument("--base-url", default="http://localhost:8001")
    parser.add_argument("--seed-file", type=pathlib.Path, default=DEFAULT_SEED_PATH)
    parser.add_argument("--seed-id", action="append", dest="seed_ids")
    parser.add_argument("--policies", nargs="+", default=list(DEFAULT_POLICIES))
    parser.add_argument("--node-budget", type=int, default=12)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--model", dest="model_name")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    parser.add_argument("--experiment-timeout-seconds", type=float, default=900.0)
    parser.add_argument("--request-timeout-seconds", type=float, default=30.0)
    parser.add_argument("--output-dir", type=pathlib.Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--run-label")
    parser.add_argument(
        "--resume",
        type=pathlib.Path,
        help="Resume an existing schema-v2 benchmark result directory.",
    )
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Retry saved experiments whose terminal status is failed.",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--yes", action="store_true")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.poll_seconds < 0:
            raise BenchmarkError("poll seconds cannot be negative")
        if args.experiment_timeout_seconds <= 0 or args.request_timeout_seconds <= 0:
            raise BenchmarkError("timeout values must be positive")
        if args.resume is not None and args.run_label:
            raise BenchmarkError("--run-label cannot be used with --resume")
        if args.resume is not None and args.dry_run:
            raise BenchmarkError("--dry-run cannot be used with --resume")

        seed_path = args.seed_file.resolve()
        seed_set = load_seed_set(seed_path)
        policies = validate_policies(args.policies)
        seeds = select_seeds(seed_set, args.seed_ids)
        plan = build_run_plan(
            seeds=seeds,
            policies=policies,
            repeats=args.repeats,
            node_budget=args.node_budget,
        )
        estimate = estimate_maximum_calls(plan)
        _print_plan(estimate=estimate, policies=policies, seeds=seeds, args=args)
        if args.dry_run:
            return 0
        if not args.yes and not _confirm_execution():
            print("Benchmark cancelled.")
            return 0

        admin_key = os.getenv("ADMIN_KEY") or read_local_env(
            REPO_ROOT / ".env", "ADMIN_KEY"
        )
        if not admin_key:
            raise BenchmarkError(
                "ADMIN_KEY must be set in the environment or repo-root .env"
            )
        api = BenchmarkApiClient(
            base_url=args.base_url,
            admin_key=admin_key,
            request_timeout_seconds=args.request_timeout_seconds,
        )
        llm_runtime = api.get_runtime_metadata()
        _validate_runtime_metadata(llm_runtime)
        if args.model_name and args.model_name != llm_runtime["model_name"]:
            raise BenchmarkError(
                f"Running model is {llm_runtime['model_name']!r}, not "
                f"the expected {args.model_name!r}"
            )

        timestamp = utc_timestamp()
        current_metadata = build_metadata(
            seed_path=seed_path,
            seed_set=seed_set,
            selected_seed_ids=[seed["seed_id"] for seed in seeds],
            llm_runtime=llm_runtime,
            policies=policies,
            node_budget=args.node_budget,
            repeats=args.repeats,
            timestamp=timestamp,
        )

        existing_session_id = None
        existing_runs: Sequence[dict[str, Any]] = ()
        if args.resume is not None:
            output_dir = args.resume.resolve()
            saved = load_resume_state(output_dir)
            validate_resume_metadata(saved["metadata"], current_metadata)
            validate_resume_runs(plan, saved["runs"])
            metadata = saved["metadata"]
            existing_session_id = saved.get("session_id")
            existing_runs = saved["runs"]
        else:
            metadata = current_metadata
            output_dir = create_output_directory(
                output_root=args.output_dir.resolve(),
                timestamp=timestamp,
                run_label=args.run_label,
            )

        def checkpoint(session_id: str, current_runs: list[dict[str, Any]]) -> None:
            raw_payload, summary_payload = build_result_payloads(
                metadata=metadata,
                session_id=session_id,
                runs=current_runs,
            )
            write_checkpoint(
                output_dir=output_dir,
                raw_payload=raw_payload,
                summary_payload=summary_payload,
            )

        if not existing_runs:
            raw_payload, summary_payload = build_result_payloads(
                metadata=metadata,
                session_id=existing_session_id,
                runs=[],
            )
            write_checkpoint(
                output_dir=output_dir,
                raw_payload=raw_payload,
                summary_payload=summary_payload,
            )

        session_id, runs = execute_benchmark(
            api=api,
            plan=plan,
            poll_seconds=args.poll_seconds,
            experiment_timeout_seconds=args.experiment_timeout_seconds,
            existing_session_id=(
                existing_session_id
                if isinstance(existing_session_id, str) and existing_session_id
                else None
            ),
            existing_runs=existing_runs,
            retry_failed=args.retry_failed,
            checkpoint=checkpoint,
        )
        checkpoint(session_id, runs)
        print(f"Benchmark results written to {output_dir}")
        return 0
    except BenchmarkError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def _print_plan(
    *,
    estimate: dict[str, int],
    policies: Sequence[str],
    seeds: Sequence[dict[str, str]],
    args: argparse.Namespace,
) -> None:
    print("Bonsai benchmark plan")
    print(f"  seeds: {len(seeds)}")
    print(f"  policies: {', '.join(policies)}")
    print(f"  repeats: {args.repeats}")
    print(f"  node budget: {args.node_budget}")
    print(f"  experiments: {estimate['experiment_count']}")
    print(f"  maximum generator calls: {estimate['maximum_generator_calls']}")
    print(f"  maximum evaluator calls: {estimate['maximum_evaluator_calls']}")
    print(f"  maximum total LLM calls: {estimate['maximum_total_llm_calls']}")


def _confirm_execution() -> bool:
    if not sys.stdin.isatty():
        raise BenchmarkError("non-interactive execution requires --yes")
    answer = input("Run this benchmark? [y/N] ").strip().lower()
    return answer in {"y", "yes"}


def _write_json_atomic(path: pathlib.Path, payload: dict[str, Any]) -> None:
    temporary_path = path.with_name(f".{path.name}.tmp")
    temporary_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _validate_runtime_metadata(metadata: dict[str, Any]) -> None:
    for field in ("provider", "model_name", "sampling_source"):
        if not isinstance(metadata.get(field), str) or not metadata[field]:
            raise BenchmarkError(f"Runtime metadata is missing {field}")


def _rounded(value: float) -> float:
    if not math.isfinite(value):
        raise BenchmarkError("Aggregate metric was not finite")
    return round(value, 6)


if __name__ == "__main__":
    raise SystemExit(main())

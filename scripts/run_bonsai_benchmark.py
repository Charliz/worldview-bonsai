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
BENCHMARK_SCHEMA_VERSION = "1"
POLICY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")

FINGERPRINT_PATHS = {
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
    "retrieval_config_sha256": REPO_ROOT
    / "packs"
    / "_shared"
    / "retrieval_config.yaml",
}


class BenchmarkError(RuntimeError):
    pass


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
                f"{method} {path} returned {exc.code}: {detail}"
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
    evaluator_calls = generator_calls * 6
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
) -> tuple[str, list[dict[str, Any]]]:
    session = api.create_session()
    session_id = session.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        raise BenchmarkError("Session response did not contain session_id")

    runs: list[dict[str, Any]] = []
    total = len(plan)
    for case in plan:
        progress(
            f"[{case['run_index']}/{total}] repeat={case['repeat_index']} "
            f"seed={case['seed_id']} policy={case['policy']}"
        )
        run = dict(case)
        run.update(
            {
                "status": "request_failed",
                "experiment_id": None,
                "tree_id": None,
                "stop_reason": None,
                "error": None,
                "experiment": None,
                "tree": None,
            }
        )
        try:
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
            progress(f"  failed: {exc}")
        runs.append(run)

    return session_id, runs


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
        stop_reason_counts = Counter(
            str(run["stop_reason"])
            for run in policy_runs
            if run.get("stop_reason") is not None
        )
        metric_values: dict[str, list[float]] = defaultdict(list)
        for run in completed:
            metrics = run["experiment"]["final_analysis"].get("tree_metrics", {})
            for name, value in metrics.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    metric_values[name].append(float(value))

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
        summaries[policy] = {
            "total_run_count": len(policy_runs),
            "completed_run_count": len(completed),
            "failed_run_count": len(policy_runs) - len(completed),
            "status_counts": dict(sorted(status_counts.items())),
            "stop_reason_counts": dict(sorted(stop_reason_counts.items())),
            "metrics": metrics_summary,
        }
    return summaries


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
    model_name: str,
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
        "model_name": model_name,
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

    _write_json(output_dir / "raw.json", raw_payload)
    _write_json(output_dir / "summary.json", summary_payload)
    return output_dir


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
        description="Run reproducible Project Bonsai policy benchmarks through the gateway API."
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
        model_name = (
            args.model_name
            or os.getenv("MODEL_NAME")
            or read_local_env(REPO_ROOT / ".env", "MODEL_NAME")
        )
        if not model_name:
            raise BenchmarkError("MODEL_NAME must be set or passed with --model")

        timestamp = utc_timestamp()
        metadata = build_metadata(
            seed_path=seed_path,
            seed_set=seed_set,
            model_name=model_name,
            policies=policies,
            node_budget=args.node_budget,
            repeats=args.repeats,
            timestamp=timestamp,
        )
        api = BenchmarkApiClient(
            base_url=args.base_url,
            admin_key=admin_key,
            request_timeout_seconds=args.request_timeout_seconds,
        )
        session_id, runs = execute_benchmark(
            api=api,
            plan=plan,
            poll_seconds=args.poll_seconds,
            experiment_timeout_seconds=args.experiment_timeout_seconds,
        )
        raw_payload = {
            "schema_version": BENCHMARK_SCHEMA_VERSION,
            "metadata": metadata,
            "session_id": session_id,
            "runs": runs,
        }
        summary_payload = {
            "schema_version": BENCHMARK_SCHEMA_VERSION,
            "metadata": metadata,
            "summary_by_policy": aggregate_results(runs),
        }
        output_dir = write_results(
            output_root=args.output_dir.resolve(),
            timestamp=timestamp,
            run_label=args.run_label,
            raw_payload=raw_payload,
            summary_payload=summary_payload,
        )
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


def _write_json(path: pathlib.Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _rounded(value: float) -> float:
    if not math.isfinite(value):
        raise BenchmarkError("Aggregate metric was not finite")
    return round(value, 6)


if __name__ == "__main__":
    raise SystemExit(main())

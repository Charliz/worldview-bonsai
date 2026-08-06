import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import run_bonsai_benchmark as benchmark


class FakeBenchmarkApi:
    def __init__(self) -> None:
        self.created: list[dict] = []

    def create_session(self) -> dict:
        return {"session_id": "session_benchmark"}

    def create_experiment(self, **kwargs) -> dict:
        self.created.append(kwargs)
        number = len(self.created)
        return {
            "experiment_id": f"experiment_{number}",
            "tree_id": f"tree_{number}",
            "status": "pending",
        }

    def get_experiment(self, *, session_id: str, experiment_id: str) -> dict:
        assert session_id == "session_benchmark"
        number = int(experiment_id.rsplit("_", 1)[1])
        if number == 2:
            return {
                "experiment_id": experiment_id,
                "tree_id": f"tree_{number}",
                "status": "failed",
                "stop_reason": None,
                "error": "Evaluator unavailable",
                "final_analysis": None,
            }
        return completed_experiment(
            policy=self.created[number - 1]["policy"],
            tension=0.25,
            experiment_id=experiment_id,
            tree_id=f"tree_{number}",
        )

    def get_tree(self, *, session_id: str, tree_id: str) -> dict:
        assert session_id == "session_benchmark"
        return {"tree_id": tree_id, "nodes": [], "edges": []}


def completed_experiment(
    *,
    policy: str,
    tension: float,
    experiment_id: str = "experiment",
    tree_id: str = "tree",
    stop_reason: str = "budget_exhausted",
) -> dict:
    return {
        "experiment_id": experiment_id,
        "tree_id": tree_id,
        "policy": policy,
        "status": "complete",
        "stop_reason": stop_reason,
        "error": None,
        "final_analysis": {
            "tree_id": tree_id,
            "tree_metrics": {
                "master_survivor_count": 2,
                "maximum_master_depth": 2,
                "average_worldview_tension": tension,
                "maximum_worldview_tension": tension,
                "total_llm_calls": 7,
            },
        },
    }


def completed_run(*, policy: str, tension: float, stop_reason: str) -> dict:
    experiment = completed_experiment(
        policy=policy,
        tension=tension,
        stop_reason=stop_reason,
    )
    return {
        "policy": policy,
        "status": "complete",
        "stop_reason": stop_reason,
        "experiment": experiment,
    }


class TestBonsaiBenchmark(unittest.TestCase):
    def test_fixed_seed_set_is_valid_and_unique(self) -> None:
        seed_set = benchmark.load_seed_set(benchmark.DEFAULT_SEED_PATH)
        seeds = seed_set["seeds"]

        self.assertEqual(seed_set["benchmark_version"], "1")
        self.assertEqual(len(seeds), 10)
        self.assertEqual(len({seed["seed_id"] for seed in seeds}), 10)
        self.assertEqual(len({seed["seed_thesis"] for seed in seeds}), 10)
        self.assertGreaterEqual(len({seed["category"] for seed in seeds}), 5)

    def test_plan_supports_custom_policy_and_repeated_runs(self) -> None:
        seed_set = benchmark.load_seed_set(benchmark.DEFAULT_SEED_PATH)
        seeds = benchmark.select_seeds(
            seed_set,
            ["education_judgment", "science_and_agency"],
        )

        plan = benchmark.build_run_plan(
            seeds=seeds,
            policies=["tension_first", "greedy_tension"],
            repeats=2,
            node_budget=6,
        )

        self.assertEqual(len(plan), 8)
        self.assertEqual(plan[0]["policy"], "tension_first")
        self.assertEqual(plan[1]["policy"], "greedy_tension")
        self.assertEqual(plan[-1]["repeat_index"], 2)

    def test_budget_and_policy_validation_reject_invalid_values(self) -> None:
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.validate_node_budget(5)
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.validate_policies([])
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.validate_policies(["tension-first"])
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.validate_policies(["tension_first", "tension_first"])
        seed_set = benchmark.load_seed_set(benchmark.DEFAULT_SEED_PATH)
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.select_seeds(
                seed_set,
                ["education_judgment", "education_judgment"],
            )

    def test_call_estimate_uses_three_children_and_two_evaluators(self) -> None:
        plan = [
            {"node_budget": 6},
            {"node_budget": 12},
        ]

        estimate = benchmark.estimate_maximum_calls(plan)

        self.assertEqual(estimate["experiment_count"], 2)
        self.assertEqual(estimate["maximum_generator_calls"], 6)
        self.assertEqual(estimate["maximum_evaluator_calls"], 36)
        self.assertEqual(estimate["maximum_total_llm_calls"], 42)

    def test_execution_records_complete_and_failed_runs(self) -> None:
        api = FakeBenchmarkApi()
        seed = {
            "seed_id": "education_judgment",
            "category": "education",
            "seed_thesis": "Education shapes judgment.",
        }
        plan = benchmark.build_run_plan(
            seeds=[seed],
            policies=["breadth_first", "tension_first"],
            repeats=1,
            node_budget=3,
        )

        session_id, runs = benchmark.execute_benchmark(
            api=api,
            plan=plan,
            poll_seconds=0,
            experiment_timeout_seconds=5,
            sleep=lambda _: None,
            progress=lambda _: None,
        )

        self.assertEqual(session_id, "session_benchmark")
        self.assertEqual([run["status"] for run in runs], ["complete", "failed"])
        self.assertEqual(runs[0]["tree"]["tree_id"], "tree_1")
        self.assertEqual(runs[1]["error"], "Evaluator unavailable")
        self.assertEqual(len(api.created), 2)

    def test_aggregation_uses_completed_runs_and_sample_deviation(self) -> None:
        runs = [
            completed_run(
                policy="tension_first",
                tension=0.2,
                stop_reason="budget_exhausted",
            ),
            completed_run(
                policy="tension_first",
                tension=0.6,
                stop_reason="frontier_exhausted",
            ),
            {
                "policy": "tension_first",
                "status": "failed",
                "stop_reason": None,
                "experiment": {"final_analysis": None},
            },
        ]

        summary = benchmark.aggregate_results(runs)["tension_first"]
        tension = summary["metrics"]["average_worldview_tension"]

        self.assertEqual(summary["total_run_count"], 3)
        self.assertEqual(summary["completed_run_count"], 2)
        self.assertEqual(summary["failed_run_count"], 1)
        self.assertEqual(summary["status_counts"], {"complete": 2, "failed": 1})
        self.assertEqual(
            summary["stop_reason_counts"],
            {"budget_exhausted": 1, "frontier_exhausted": 1},
        )
        self.assertEqual(tension["mean"], 0.4)
        self.assertEqual(tension["sample_standard_deviation"], 0.282843)
        self.assertEqual(tension["sample_count"], 2)

    def test_metadata_records_content_fingerprints(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            seed_path = root / "seeds.json"
            prompt_path = root / "prompts.py"
            search_path = root / "search.py"
            retrieval_path = root / "retrieval.yaml"
            seed_path.write_text(
                '{"benchmark_version":"1","seeds":[]}', encoding="utf-8"
            )
            prompt_path.write_text("prompt", encoding="utf-8")
            search_path.write_text("search", encoding="utf-8")
            retrieval_path.write_text("top_k: 3", encoding="utf-8")

            metadata = benchmark.build_metadata(
                seed_path=seed_path,
                seed_set={"benchmark_version": "1"},
                model_name="test-model",
                policies=["breadth_first"],
                node_budget=3,
                repeats=1,
                timestamp="2026-08-06T12:00:00+00:00",
                fingerprint_paths={
                    "prompt_sha256": prompt_path,
                    "search_policy_sha256": search_path,
                    "retrieval_config_sha256": retrieval_path,
                },
                git_metadata={"commit": "abc123", "dirty_worktree": True},
            )

        self.assertEqual(metadata["git"]["commit"], "abc123")
        self.assertTrue(metadata["git"]["dirty_worktree"])
        self.assertEqual(
            metadata["fingerprints"]["prompt_sha256"],
            hashlib.sha256(b"prompt").hexdigest(),
        )
        self.assertEqual(
            metadata["fingerprints"]["seed_set_sha256"],
            hashlib.sha256(b'{"benchmark_version":"1","seeds":[]}').hexdigest(),
        )

    def test_result_writer_creates_raw_and_summary_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_dir = benchmark.write_results(
                output_root=Path(temporary_directory),
                timestamp="2026-08-06T12:00:00+00:00",
                run_label="baseline",
                raw_payload={"runs": [1]},
                summary_payload={"summary_by_policy": {}},
            )

            self.assertEqual(output_dir.name, "20260806T120000Z_baseline")
            self.assertEqual(
                json.loads((output_dir / "raw.json").read_text()), {"runs": [1]}
            )
            self.assertEqual(
                json.loads((output_dir / "summary.json").read_text()),
                {"summary_by_policy": {}},
            )

    def test_dry_run_does_not_require_secrets(self) -> None:
        with redirect_stdout(io.StringIO()):
            exit_code = benchmark.main(
                [
                    "--dry-run",
                    "--seed-id",
                    "education_judgment",
                    "--policies",
                    "breadth_first",
                    "greedy_tension",
                    "--node-budget",
                    "3",
                ]
            )

        self.assertEqual(exit_code, 0)


if __name__ == "__main__":
    unittest.main()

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
        self.assertEqual(estimate["maximum_evaluator_calls"], 12)
        self.assertEqual(estimate["maximum_total_llm_calls"], 18)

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
        self.assertEqual(summary["incomplete_run_count"], 0)
        self.assertEqual(summary["status_counts"], {"complete": 2, "failed": 1})
        self.assertEqual(
            summary["stop_reason_counts"],
            {"budget_exhausted": 1, "frontier_exhausted": 1},
        )
        self.assertEqual(tension["mean"], 0.4)
        self.assertEqual(tension["sample_standard_deviation"], 0.282843)
        self.assertEqual(tension["sample_count"], 2)

    def test_aggregation_reports_selection_metrics_by_seed_and_policy(self) -> None:
        run = completed_run(
            policy="tension_first",
            tension=0.4,
            stop_reason="budget_exhausted",
        )
        run.update(
            {
                "seed_id": "education_judgment",
                "measurements": {
                    "duration_seconds": 12.0,
                    "budget_utilization": 1.0,
                    "average_selected_tension": 0.25,
                    "zero_tension_selection_rate": 0.5,
                    "next_choice": {
                        "node_id": "leaf",
                        "depth": 3,
                        "priority": 0.7,
                        "alignment_gap": 0.5,
                        "cambridge_alignment": 1.0,
                        "heidelberg_alignment": 0.5,
                    },
                    "expansions_by_depth": {"0": 1, "1": 2},
                },
            }
        )

        summary = benchmark.aggregate_results_by_seed_and_policy([run])
        policy = summary["education_judgment"]["tension_first"]

        self.assertEqual(
            policy["run_metrics"]["average_selected_tension"]["mean"],
            0.25,
        )
        self.assertEqual(policy["mean_expansions_by_depth"]["1"]["mean"], 2.0)
        self.assertEqual(policy["next_choice_metrics"]["priority"]["mean"], 0.7)

    def test_in_progress_checkpoint_is_not_counted_as_failed(self) -> None:
        summary = benchmark.aggregate_results(
            [
                {
                    "policy": "breadth_first",
                    "status": "evaluating",
                    "stop_reason": None,
                    "experiment": None,
                }
            ]
        )["breadth_first"]

        self.assertEqual(summary["failed_run_count"], 0)
        self.assertEqual(summary["incomplete_run_count"], 1)

    def test_stance_distributions_pool_completed_evaluations_and_include_leaves(
        self,
    ) -> None:
        def node(score: int, *, root: bool = False, skipped: bool = False) -> dict:
            return {
                "parent_id": None if root else "root",
                "children_ids": [],
                "evaluations": {
                    "cambridge": {
                        "decision": (
                            "skipped" if skipped else "prune" if score == -1 else "keep"
                        ),
                        "stance": {-1: "oppose", 0: "undecided", 1: "support"}[score],
                        "grounding_corrected": score == 0,
                    },
                    "heidelberg": None,
                },
            }

        runs = []
        for seed, nodes in (
            (
                "first",
                [
                    node(-1),
                    node(0),
                    node(1),
                    node(1, root=True),
                    node(-1, skipped=True),
                ],
            ),
            ("second", [node(1)]),
        ):
            run = completed_run(
                policy="tension_first", tension=0.0, stop_reason="budget_exhausted"
            )
            run.update(seed_id=seed, tree={"nodes": nodes})
            runs.append(run)
        for status in ("failed", "evaluating"):
            runs.append({**runs[0], "status": status, "tree": {"nodes": [node(-1)]}})

        result = benchmark.aggregate_results(runs)["tension_first"][
            "stance_distributions"
        ]
        self.assertEqual(
            result["cambridge"],
            {
                "sample_count": 4,
                "counts": {"oppose": 1, "undecided": 1, "support": 2},
                "grounding_corrections": 1,
            },
        )
        self.assertEqual(result["heidelberg"]["sample_count"], 0)
        by_seed = benchmark.aggregate_results_by_seed_and_policy(runs)
        self.assertEqual(
            by_seed["second"]["tension_first"]["stance_distributions"]["cambridge"][
                "counts"
            ],
            {"oppose": 0, "undecided": 0, "support": 1},
        )

    def test_stance_distributions_do_not_invent_scores_for_missing_trees(self) -> None:
        run = completed_run(
            policy="breadth_first", tension=0.0, stop_reason="budget_exhausted"
        )
        result = benchmark.aggregate_results([run])["breadth_first"][
            "stance_distributions"
        ]
        self.assertTrue(all(values["sample_count"] == 0 for values in result.values()))

    def test_metadata_records_content_fingerprints(self) -> None:
        for name in (
            "principle_catalogue_sha256",
            "principle_prompt_sha256",
            "principle_scoring_sha256",
        ):
            self.assertTrue(benchmark.FINGERPRINT_PATHS[name].is_file())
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
                selected_seed_ids=["education_judgment"],
                llm_runtime={
                    "provider": "nebius",
                    "model_name": "test-model",
                    "temperature": None,
                    "top_p": None,
                    "sampling_source": "provider_default",
                },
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
        self.assertEqual(metadata["llm_runtime"]["provider"], "nebius")
        self.assertEqual(metadata["seed_ids"], ["education_judgment"])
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
            self.assertFalse((output_dir / ".raw.json.tmp").exists())

    def test_interruption_leaves_resumable_in_flight_checkpoint(self) -> None:
        class InterruptingApi(FakeBenchmarkApi):
            def get_experiment(self, *, session_id: str, experiment_id: str) -> dict:
                raise KeyboardInterrupt

        plan = benchmark.build_run_plan(
            seeds=[
                {
                    "seed_id": "education_judgment",
                    "category": "education",
                    "seed_thesis": "Education shapes judgment.",
                }
            ],
            policies=["breadth_first"],
            repeats=1,
            node_budget=3,
        )
        checkpoints: list[list[dict]] = []

        with self.assertRaises(KeyboardInterrupt):
            benchmark.execute_benchmark(
                api=InterruptingApi(),
                plan=plan,
                poll_seconds=0,
                experiment_timeout_seconds=5,
                sleep=lambda _: None,
                checkpoint=lambda _session_id, runs: checkpoints.append(
                    json.loads(json.dumps(runs))
                ),
            )

        self.assertEqual(checkpoints[-1][0]["experiment_id"], "experiment_1")
        self.assertEqual(checkpoints[-1][0]["status"], "pending")

    def test_resume_skips_completed_case_and_runs_only_remaining_case(self) -> None:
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
        saved = {
            **plan[0],
            **completed_run(
                policy="breadth_first",
                tension=0.1,
                stop_reason="budget_exhausted",
            ),
        }

        session_id, runs = benchmark.execute_benchmark(
            api=api,
            plan=plan,
            poll_seconds=0,
            experiment_timeout_seconds=5,
            sleep=lambda _: None,
            progress=lambda _: None,
            existing_session_id="session_benchmark",
            existing_runs=[saved],
        )

        self.assertEqual(session_id, "session_benchmark")
        self.assertEqual(len(api.created), 1)
        self.assertEqual([run["status"] for run in runs], ["complete", "complete"])

    def test_retry_preserves_failed_attempt_cost(self) -> None:
        api = FakeBenchmarkApi()
        seed = {
            "seed_id": "education_judgment",
            "category": "education",
            "seed_thesis": "Education shapes judgment.",
        }
        plan = benchmark.build_run_plan(
            seeds=[seed],
            policies=["breadth_first"],
            repeats=1,
            node_budget=3,
        )
        failed = {
            **plan[0],
            "status": "failed",
            "experiment_id": "failed_experiment",
            "tree_id": "failed_tree",
            "duration_seconds": 2.0,
            "measurements": {
                "actual_calls": {"total_llm_calls": 3},
            },
        }

        _, runs = benchmark.execute_benchmark(
            api=api,
            plan=plan,
            poll_seconds=0,
            experiment_timeout_seconds=5,
            sleep=lambda _: None,
            progress=lambda _: None,
            existing_session_id="session_benchmark",
            existing_runs=[failed],
            retry_failed=True,
        )

        self.assertEqual(runs[0]["status"], "complete")
        self.assertEqual(runs[0]["attempt_index"], 2)
        self.assertEqual(runs[0]["attempt_history"][0]["status"], "failed")
        self.assertEqual(runs[0]["measurements"]["attempt_count"], 2)
        self.assertEqual(runs[0]["measurements"]["total_attempt_llm_calls"], 10.0)

    def test_resume_rejects_changed_conditions(self) -> None:
        saved = {
            "benchmark_schema_version": "4",
            "model_name": "model-a",
            "policies": ["breadth_first"],
        }
        current = {**saved, "model_name": "model-b"}

        with self.assertRaisesRegex(benchmark.BenchmarkError, "model_name"):
            benchmark.validate_resume_metadata(saved, current)

    def test_resume_rejects_a_run_that_does_not_match_the_plan(self) -> None:
        plan = [
            {
                "run_id": "repeat-1__seed__breadth_first",
                "seed_id": "seed",
                "seed_thesis": "Original thesis.",
                "policy": "breadth_first",
                "node_budget": 3,
                "repeat_index": 1,
            }
        ]
        changed = [{**plan[0], "node_budget": 6}]

        with self.assertRaisesRegex(benchmark.BenchmarkError, "node_budget"):
            benchmark.validate_resume_runs(plan, changed)

    def test_run_measurements_capture_selection_behavior_and_actual_calls(self) -> None:
        experiment = completed_experiment(policy="tension_first", tension=0.4)
        experiment["trace"] = [
            {
                "selection": {
                    "node_id": "root",
                    "priority_score": None,
                    "components": None,
                }
            },
            {
                "selection": {
                    "node_id": "child",
                    "priority_score": 0.25,
                    "components": {"alignment_gap": 0.0},
                }
            },
        ]
        experiment["final_analysis"]["tree_metrics"].update(
            {
                "generated_node_count": 6,
                "generator_calls_made": 2,
                "evaluator_calls_made": 10,
                "evaluator_calls_skipped": 2,
            }
        )
        experiment["final_analysis"]["node_metrics"] = [
            {
                "node_id": "next-choice",
                "cambridge_alignment": 1.0,
                "heidelberg_alignment": 0.5,
            }
        ]
        experiment["next_choice"] = {
            "node_id": "next-choice",
            "priority_score": 0.8,
            "components": {"alignment_gap": 0.5},
        }
        run = {
            "node_budget": 6,
            "duration_seconds": 4.5,
            "experiment": experiment,
            "tree": {
                "nodes": [
                    {"node_id": "root", "depth": 0},
                    {"node_id": "child", "depth": 1},
                    {"node_id": "next-choice", "depth": 2},
                ]
            },
        }

        measurements = benchmark.derive_run_measurements(run)

        self.assertEqual(measurements["budget_utilization"], 1.0)
        self.assertEqual(measurements["average_selected_tension"], 0.0)
        self.assertEqual(measurements["selected_node_count"], 2)
        self.assertEqual(measurements["zero_tension_selection_rate"], 1.0)
        self.assertEqual(measurements["expansions_by_depth"], {"0": 1, "1": 1})
        self.assertEqual(measurements["actual_calls"]["evaluator_calls_skipped"], 2)
        self.assertEqual(
            measurements["next_choice"],
            {
                "node_id": "next-choice",
                "depth": 2,
                "priority": 0.8,
                "alignment_gap": 0.5,
                "cambridge_alignment": 1.0,
                "heidelberg_alignment": 0.5,
            },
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

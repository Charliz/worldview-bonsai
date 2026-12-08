import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import run_principle_trial as trial
from app.schemas.runtime import LlmRuntimeMetadata


class TestPrincipleTrial(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = trial.study.load_catalogue()
        self.profiles = json.loads(trial.PROFILES_PATH.read_text())
        self.jobs = trial.build_jobs(self.data, self.profiles)
        self.runtime = LlmRuntimeMetadata(
            provider="test",
            model_name="offline-fake",
            temperature=0,
            top_p=1,
            reasoning_effort=None,
            sampling_source="explicit",
        )

    def response(self, job):
        reference = job["reference"]
        readings = reference["readings"][job["npc"]]
        ratings = {}
        for identifier in job["weights"]:
            value = readings.get(identifier, {"position": "not_addressed"})
            ratings[identifier] = {"supports": 1, "opposes": -1, "not_addressed": 0}[
                value["position"]
            ]
        groups = []
        for group in reference.get("redundancies", {}).get(job["npc"], []):
            ids = [
                identifier
                for identifier in group["principles"]
                if identifier in job["weights"]
            ]
            if len(ids) > 1:
                groups.append({"principles": ids, "reason": group["reason"]})
        return {"readings": ratings, "redundancies": groups}

    def test_offline_default_and_missing_output_never_call_services(self):
        with patch.object(trial, "run_trial", AsyncMock()) as live, patch(
            "builtins.print"
        ):
            self.assertEqual(trial.main([]), 0)
            self.assertEqual(trial.main(["--run"]), 1)
            for timeout in ("0", "-1", "nan", "inf"):
                self.assertEqual(trial.main([f"--timeout-seconds={timeout}"]), 1)
            live.assert_not_called()

    def test_fixed_budget_and_no_reference_leak(self):
        self.assertEqual(len(self.jobs), 24)
        for job in self.jobs:
            payload = job["payload"]
            self.assertEqual(set(payload), {"npc", "profile", "thesis", "principles"})
            self.assertEqual(len(payload["principles"]), 8)
            self.assertEqual(payload["profile"], self.profiles[job["npc"]])
            for principle in payload["principles"]:
                self.assertEqual(set(principle), {"id", "name", "preference", "limit"})
        self.data["recommended_size"] = 10
        with self.assertRaises(ValueError):
            trial.build_jobs(self.data, self.profiles)

    def test_complete_reference_responses_roundtrip_without_errors(self):
        for job in self.jobs:
            raw = json.dumps(self.response(job))
            _, readings, groups, score = trial.parse_annotation(raw, job)
            comparison = trial.compare(job, readings, groups, score, self.data)
            self.assertEqual(comparison["mismatches"], [])
            self.assertEqual(comparison["missed_redundant_pairs"], [])
            self.assertEqual(comparison["extra_redundant_pairs"], [])
            self.assertTrue(comparison["score_presence_matches"])

    def test_malformed_annotations_are_errors_not_silent_neutral(self):
        job = self.jobs[0]
        for mutation in (
            "extra",
            "missing",
            "extra_id",
            "unknown",
            "claims",
            "old_list",
            "object",
            "invalid_position",
        ):
            response = self.response(job)
            if mutation == "extra":
                response["decision"] = "keep"
            elif mutation == "missing":
                response["readings"].pop("P01")
            elif mutation == "extra_id":
                response["readings"]["P99"] = 0
            elif mutation == "unknown":
                response["readings"]["P99"] = response["readings"].pop("P01")
            elif mutation == "claims":
                response["claims"] = []
            elif mutation == "old_list":
                response["readings"] = [
                    {"principle_id": identifier, "position": "not_addressed"}
                    for identifier in response["readings"]
                ]
            elif mutation == "object":
                response["readings"]["P01"] = {"position": "supports"}
            else:
                response["readings"]["P01"] = "supports"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                trial.parse_annotation(json.dumps(response), job)

    def test_comparison_measures_missed_and_extra_redundancies(self):
        job = next(
            j for j in self.jobs if j["case_id"] == "SB06" and j["npc"] == "cambridge"
        )
        response = self.response(job)
        response["redundancies"] = []
        _, readings, groups, score = trial.parse_annotation(json.dumps(response), job)
        comparison = trial.compare(job, readings, groups, score, self.data)
        self.assertEqual(comparison["missed_redundant_pairs"], [("P03", "P05")])
        self.assertGreater(comparison["alignment_absolute_difference"], 0)
        job = next(
            j for j in self.jobs if j["case_id"] == "SB05" and j["npc"] == "heidelberg"
        )
        response = self.response(job)
        response["redundancies"] = [
            {"principles": ["P12", "P10"], "reason": "Incorrectly grouped in test."}
        ]
        _, readings, groups, score = trial.parse_annotation(json.dumps(response), job)
        self.assertEqual(
            trial.compare(job, readings, groups, score, self.data)[
                "extra_redundant_pairs"
            ],
            [("P10", "P12")],
        )

    def test_metrics_show_non_neutral_errors_not_just_majority_accuracy(self):
        job = self.jobs[0]
        response = self.response(job)
        response["readings"]["P01"] = -1
        _, readings, groups, score = trial.parse_annotation(json.dumps(response), job)
        comparison = trial.compare(job, readings, groups, score, self.data)
        summary = trial.summarize(
            [{"status": "valid", "latency_seconds": 2, "comparison": comparison}], 24
        )
        self.assertEqual(summary["reference_agreement"], 7 / 8)
        self.assertEqual(summary["addressed_reference_agreement"], 1 / 2)
        self.assertEqual(summary["opposite_position_flips"], 1)
        self.assertEqual(summary["unaddressed_promoted_to_position"], 0)
        self.assertEqual(summary["addressed_missed"], 0)
        self.assertEqual(summary["latency_seconds"]["valid_call_median"], 2)
        self.assertIsNone(trial.summarize([], 24)["reference_agreement"])

    def scored_row(self, case_id, npc):
        job = next(j for j in self.jobs if j["case_id"] == case_id and j["npc"] == npc)
        _, readings, groups, score = trial.parse_annotation(
            json.dumps(self.response(job)), job
        )
        return {
            "case_id": case_id,
            "npc": npc,
            "status": "valid",
            "latency_seconds": 1,
            "score": score,
            "comparison": trial.compare(job, readings, groups, score, self.data),
        }

    def test_score_metrics_measure_size_of_changes_and_keep_missing_scores_separate(
        self,
    ):
        rows = [
            self.scored_row("C15", "cambridge"),
            self.scored_row("C18", "cambridge"),
            self.scored_row("HE03", "cambridge"),
        ]
        rows[0]["comparison"].update(
            alignment_absolute_difference=0.1, coverage_difference=0.2
        )
        rows[1]["comparison"].update(
            alignment_absolute_difference=0.3, coverage_difference=-0.1
        )
        # A newly assigned score has no numeric reference to subtract from.
        rows[2]["comparison"].update(
            score_presence_matches=False, coverage_difference=0.5
        )
        summary = trial.summarize(rows, 24)
        self.assertEqual(
            summary["score_difference"],
            {"comparable_cases": 2, "mean_absolute": 0.2, "maximum_absolute": 0.3},
        )
        self.assertAlmostEqual(summary["mean_coverage_difference"], 0.2)
        self.assertEqual(summary["score_presence_mismatches"], 1)
        empty = trial.summarize([], 24)
        self.assertEqual(empty["score_difference"]["comparable_cases"], 0)
        self.assertIsNone(empty["score_difference"]["mean_absolute"])
        self.assertIsNone(empty["mean_coverage_difference"])

    def test_npc_gaps_compare_scores_and_skip_incomplete_pairs(self):
        rows = [self.scored_row("C03", npc) for npc in trial.study.NPCS]
        rows[0]["score"]["alignment_score"] = 0.8
        rows[1]["score"]["alignment_score"] = 0.3
        gap = trial.compare_npc_gaps(rows)[0]
        self.assertEqual(gap["actual_gap"], 0.5)
        self.assertAlmostEqual(gap["reference_gap"], 0.2529427027676571)
        self.assertAlmostEqual(
            gap["gap_absolute_difference"], 0.5 - gap["reference_gap"]
        )
        self.assertTrue(gap["gap_presence_matches"])
        self.assertEqual(trial.compare_npc_gaps(rows[:1]), [])
        rows[1]["status"] = "error"
        self.assertEqual(trial.compare_npc_gaps(rows), [])

    def test_npc_gap_never_substitutes_zero_or_neutral_for_missing_scores(self):
        rows = [self.scored_row("C05", npc) for npc in trial.study.NPCS]
        gap = trial.compare_npc_gaps(rows)[0]
        self.assertIsNone(gap["reference_gap"])
        self.assertIsNone(gap["actual_gap"])
        rows[1]["score"]["alignment_score"] = 0.8
        gap = trial.compare_npc_gaps(rows)[0]
        self.assertFalse(gap["gap_presence_matches"])
        self.assertIsNotNone(gap["actual_gap"])
        self.assertIsNone(gap["gap_absolute_difference"])
        rows = [self.scored_row("C03", npc) for npc in trial.study.NPCS]
        rows[1]["score"]["alignment_score"] = None
        gap = trial.compare_npc_gaps(rows)[0]
        self.assertFalse(gap["gap_presence_matches"])
        self.assertIsNone(gap["actual_gap"])
        self.assertIsNone(gap["gap_absolute_difference"])

    async def test_live_adapter_uses_structured_output_and_zero_retries(self):
        with patch(
            "app.worldview.llm_client.generate_text", AsyncMock(return_value="{}")
        ) as model:
            await trial.evaluate_live(self.jobs[0]["payload"])
            kwargs = model.call_args.kwargs
            self.assertEqual(model.call_args.args[0], trial.SYSTEM_PROMPT)
            self.assertEqual(kwargs["max_retries"], 0)
            self.assertEqual(kwargs["max_tokens"], trial.MAX_TOKENS)
            self.assertTrue(kwargs["response_format"]["json_schema"]["strict"])

    async def test_successful_mock_run_records_24_calls_and_preserves_existing_report(
        self,
    ):
        async def evaluate(payload):
            job = next(j for j in self.jobs if j["payload"] == payload)
            return json.dumps(self.response(job))

        with tempfile.TemporaryDirectory() as directory, patch(
            "app.worldview.llm_client.get_llm_runtime_metadata",
            AsyncMock(return_value=self.runtime),
        ) as metadata, patch.object(
            trial, "evaluate_live", AsyncMock(side_effect=evaluate)
        ) as model, patch(
            "builtins.print"
        ):
            output = Path(directory) / "report.json"
            self.assertTrue(await trial.run_trial(self.data, self.profiles, output))
            report = json.loads(output.read_text())
            self.assertEqual(model.await_count, 24)
            self.assertEqual(report["summary"]["overall"]["matched_principles"], 192)
            self.assertEqual(report["summary"]["by_npc"]["heidelberg"]["valid"], 12)
            self.assertEqual(report["trial_version"], "npc-principle-trial-5")
            self.assertEqual(len(report["npc_score_gaps"]), 12)
            self.assertTrue(
                all(gap["gap_presence_matches"] for gap in report["npc_score_gaps"])
            )
            self.assertEqual(report["runtime"]["model_name"], "offline-fake")
            self.assertIn("raw_response", report["results"][0])
            self.assertEqual(report["study_sha256"], trial.fingerprint(self.data))
            original = output.read_bytes()
            metadata.reset_mock()
            model.reset_mock()
            with self.assertRaises(FileExistsError):
                await trial.run_trial(self.data, self.profiles, output)
            model.assert_not_called()
            metadata.assert_not_called()
            self.assertEqual(output.read_bytes(), original)

    async def test_failure_and_interrupt_stop_and_save_partial_report(self):
        for failure in (
            ValueError("offline error"),
            asyncio.CancelledError(),
            "invalid json",
        ):

            async def evaluate(payload):
                if isinstance(failure, BaseException):
                    raise failure
                return failure

            with tempfile.TemporaryDirectory() as directory, patch(
                "app.worldview.llm_client.get_llm_runtime_metadata",
                AsyncMock(return_value=self.runtime),
            ), patch.object(
                trial, "evaluate_live", AsyncMock(side_effect=evaluate)
            ) as model, patch(
                "builtins.print"
            ):
                output = Path(directory) / "partial.json"
                if isinstance(failure, asyncio.CancelledError):
                    with self.assertRaises(asyncio.CancelledError):
                        await trial.run_trial(self.data, self.profiles, output)
                else:
                    self.assertFalse(
                        await trial.run_trial(self.data, self.profiles, output)
                    )
                report = json.loads(output.read_text())
                self.assertFalse(report["completed"])
                self.assertEqual(model.await_count, 1)
                self.assertEqual(len(report["results"]), 1)
                if failure == "invalid json":
                    self.assertEqual(report["results"][0]["raw_response"], failure)

    async def test_timeout_is_bounded_and_metadata_failure_makes_no_model_calls(self):
        async def slow(payload):
            await asyncio.sleep(10)

        with tempfile.TemporaryDirectory() as directory, patch(
            "app.worldview.llm_client.get_llm_runtime_metadata",
            AsyncMock(return_value=self.runtime),
        ), patch.object(
            trial, "evaluate_live", AsyncMock(side_effect=slow)
        ) as model, patch(
            "builtins.print"
        ):
            output = Path(directory) / "timeout.json"
            self.assertFalse(
                await trial.run_trial(self.data, self.profiles, output, timeout=0.01)
            )
            self.assertEqual(model.await_count, 1)
            self.assertEqual(
                json.loads(output.read_text())["results"][0]["status"], "error"
            )
        with tempfile.TemporaryDirectory() as directory, patch(
            "app.worldview.llm_client.get_llm_runtime_metadata",
            AsyncMock(side_effect=ValueError("offline metadata error")),
        ), patch.object(trial, "evaluate_live", AsyncMock()) as model:
            output = Path(directory) / "metadata.json"
            with self.assertRaises(ValueError):
                await trial.run_trial(self.data, self.profiles, output)
            self.assertEqual(
                json.loads(output.read_text())["summary"]["overall"]["attempted"], 0
            )
            model.assert_not_called()


if __name__ == "__main__":
    unittest.main()

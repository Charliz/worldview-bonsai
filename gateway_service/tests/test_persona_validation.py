import asyncio
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from principle_fixtures import principle_fields

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import run_persona_validation as validation
from app.schemas.runtime import LlmRuntimeMetadata
from app.worldview.cultivator_pool import PROFILES


class TestPersonaValidation(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = validation.load_dataset(validation.DEFAULT_DATASET)
        self.runtime = LlmRuntimeMetadata(
            provider="openai",
            model_name="test-model",
            temperature=0,
            top_p=1,
            reasoning_effort=None,
            sampling_source="explicit",
        )

    def test_all_approved_datasets_load_without_historical_prompt_locks(self):
        names = (
            "cambridge_development",
            "cambridge_evaluation",
            "heidelberg_development",
            "heidelberg_evaluation",
            "heidelberg_evaluation_2",
            "heidelberg_choice_regression",
            "heidelberg_tradeoffs_2",
            "npc_tradeoff_comparison",
        )
        for name in names:
            data = validation.load_dataset(ROOT / "benchmarks" / f"{name}.json")
            self.assertTrue(data["approved_on"])
            self.assertTrue(validation.expanded_cases(data))

    def test_shared_labels_become_distinct_cases(self):
        cases = validation.expanded_cases(self.data)
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({c["case_id"] for c in cases}), 24)
        self.assertEqual(cases[0]["candidate_thesis"], cases[1]["candidate_thesis"])
        for case in cases:
            self.assertEqual(
                set(validation.model_case(case)),
                {"agent_id", "parent_thesis", "candidate_thesis", "snippets"},
            )

    def test_invalid_labels_and_duplicates_rejected(self):
        for kind in ("duplicate", "label", "missing", "blank"):
            data = copy.deepcopy(self.data)
            if kind == "duplicate":
                data["cases"].append(data["cases"][0])
            elif kind == "blank":
                data["cases"][0]["candidate_thesis"] = " "
            elif kind == "label":
                data["cases"][0]["expected_stances"]["cambridge"] = "keep"
            else:
                del data["cases"][0]["expected_stances"]["heidelberg"]
            with self.subTest(kind=kind), self.assertRaises(
                validation.CalibrationError
            ):
                validation.expanded_cases(data)

    def test_default_is_offline(self):
        with patch.object(sys, "argv", ["validation"]), patch.object(
            validation, "run_validation", AsyncMock()
        ) as live, patch("builtins.print"):
            self.assertEqual(validation.main(), 0)
            live.assert_not_called()

    async def test_current_profiles_no_label_leak_and_report(self):
        async def evaluate(case, *, profile, max_retries):
            self.assertEqual(profile, PROFILES[case["agent_id"]])
            self.assertEqual(max_retries, 0)
            self.assertEqual(
                set(case), {"agent_id", "parent_thesis", "candidate_thesis", "snippets"}
            )
            return {
                **principle_fields(case["agent_id"]),
                "agent_id": case["agent_id"],
                "stance": "undecided",
                "decision": "keep",
                "alignment_score": 0,
                "candidate_basis": "",
                "reason": "Offline fixture",
                "corpus_resonance": 0,
                "grounding_corrected": False,
            }

        with tempfile.TemporaryDirectory() as directory, patch(
            "app.worldview.llm_client.get_llm_runtime_metadata",
            AsyncMock(return_value=self.runtime),
        ), patch.object(
            validation, "evaluate_live", AsyncMock(side_effect=evaluate)
        ) as model, patch(
            "builtins.print"
        ):
            output = Path(directory) / "report.json"
            self.assertTrue(await validation.run_validation(self.data, output))
            report = json.loads(output.read_text())
            self.assertEqual(model.await_count, 24)
            self.assertEqual(report["run_kind"], "regression")
            self.assertEqual(report["profiles"], PROFILES)
            self.assertEqual(report["summary"]["overall"]["attempted"], 24)
            self.assertEqual(report["summary"]["by_agent"]["cambridge"]["total"], 12)
            original = output.read_bytes()
            model.reset_mock()
            with self.assertRaises(FileExistsError):
                await validation.run_validation(self.data, output)
            model.assert_not_called()
            self.assertEqual(output.read_bytes(), original)

    async def test_unapproved_dataset_cannot_call_model(self):
        self.data["approved_on"] = None
        with patch.object(validation, "evaluate_live", AsyncMock()) as model:
            with self.assertRaises(validation.CalibrationError):
                await validation.run_validation(self.data, Path("unused.json"))
            model.assert_not_called()

    async def test_failure_and_interrupt_preserve_partial_reports(self):
        for failure in (ValueError("offline failure"), asyncio.CancelledError()):
            with tempfile.TemporaryDirectory() as directory, patch(
                "app.worldview.llm_client.get_llm_runtime_metadata",
                AsyncMock(return_value=self.runtime),
            ), patch.object(
                validation, "evaluate_live", AsyncMock(side_effect=failure)
            ), patch(
                "builtins.print"
            ):
                output = Path(directory) / "report.json"
                if isinstance(failure, asyncio.CancelledError):
                    with self.assertRaises(asyncio.CancelledError):
                        await validation.run_validation(self.data, output)
                else:
                    self.assertFalse(await validation.run_validation(self.data, output))
                report = json.loads(output.read_text())
                self.assertFalse(report["completed"])
                self.assertIn("summary", report)
                self.assertEqual(report["summary"]["overall"]["accuracy"], 0)

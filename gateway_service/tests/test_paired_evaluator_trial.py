import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from principle_fixtures import empty_annotation

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "paired_trial", ROOT / "scripts/run_paired_evaluator_trial.py"
)
trial = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = trial
spec.loader.exec_module(trial)


class TestPairedEvaluatorTrial(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.contract = trial.Contract.model_validate_json(
            trial.DEFAULT_CONTRACT.read_text()
        )

    def test_contract_keeps_original_cases_and_balanced_controls(self):
        originals = [c for c in self.contract.cases if c.category == "original"]
        self.assertEqual(len(originals), 5)
        self.assertTrue(
            all(c.provenance["node_id"].startswith("node_") for c in originals)
        )
        elite = next(c for c in originals if c.case_id == "elite_manipulation")
        self.assertEqual(
            elite.candidate_thesis,
            "The idea that hard work leads to success can still enforce discipline even in unequal systems, if elites shape what counts as effort or merit to maintain their position.",
        )
        self.assertEqual(
            [c.case_id for c in self.contract.cases if not c.gate], ["apprenticeship"]
        )
        self.assertEqual(len(self.contract.cases), 12)
        shared = [c.expected for c in self.contract.cases if c.category == "shared"]
        self.assertTrue(any(e.cambridge == e.heidelberg == ["support"] for e in shared))
        self.assertTrue(any(e.cambridge == e.heidelberg == ["oppose"] for e in shared))

    def test_invalid_contract_rejected(self):
        data = self.contract.model_dump(mode="json")
        data["cases"].append(data["cases"][0])
        with self.assertRaises(ValueError):
            trial.Contract.model_validate(data)
        data = self.contract.model_dump(mode="json")
        data["cases"][0]["expected"]["cambridge"] = ["maybe"]
        with self.assertRaises(ValueError):
            trial.Contract.model_validate(data)

    def test_context_and_personas_identical_across_variants(self):
        calls = []

        def retrieve(**kwargs):
            calls.append(kwargs)
            return [
                SimpleNamespace(
                    snippet_id="s",
                    source_id="source",
                    pack_id=kwargs["pack_id"],
                    text=kwargs["agent_id"] + " context",
                )
            ]

        requests = trial.prepare(self.contract, retrieve)
        self.assertEqual(len(calls), 24)
        self.assertEqual(len(requests), 36)
        for case in self.contract.cases:
            rows = [r for r in requests if r["case_id"] == case.case_id]
            pair = next(r for r in rows if r["variant"] == "paired")
            pair_context = json.loads(pair["user_prompt"])["retrieved_context"]
            for r in rows:
                self.assertEqual(
                    r["max_tokens"], trial.EVALUATOR_MAX_TOKENS * len(r["agents"])
                )
                self.assertNotIn("debate_position", r["user_prompt"])
                for agent in r["agents"]:
                    self.assertIn(
                        getattr(self.contract.personas, agent), r["system_prompt"]
                    )
                    self.assertEqual(
                        json.loads(r["user_prompt"])["retrieved_context"][agent],
                        pair_context[agent],
                    )

    def test_empty_context_and_no_forced_winner(self):
        requests = trial.prepare(self.contract, lambda **kwargs: [])
        for r in requests:
            self.assertTrue(
                all(
                    not v
                    for v in json.loads(r["user_prompt"])["retrieved_context"].values()
                )
            )
            self.assertIn("do not pick a winner", r["system_prompt"])

    def test_pair_requires_both_agents_and_no_extra_fields(self):
        value = dict(
            stance="undecided",
            candidate_basis="",
            reason="Unclear",
            principle_annotation=empty_annotation("cambridge"),
        )
        with self.assertRaises(ValueError):
            trial.PairResult.model_validate({"cambridge": value})
        with self.assertRaises(ValueError):
            trial.PairResult.model_validate({"cambridge": value, "heidelberg": None})
        with self.assertRaises(ValueError):
            trial.PairResult.model_validate(
                {"cambridge": value, "heidelberg": value, "winner": "cambridge"}
            )

    def test_grounding_correction_is_not_a_passing_neutral(self):
        case = next(c for c in self.contract.cases if c.case_id == "neutral_preference")
        raw = json.dumps(
            dict(
                stance="support",
                candidate_basis="Not in thesis",
                reason="Test",
                principle_annotation=empty_annotation("cambridge"),
            )
        )
        result = trial.judge_response(
            dict(variant="isolated", agents=["cambridge"]), raw, case
        )
        self.assertEqual(result["evaluations"]["cambridge"]["stance"], "undecided")
        self.assertFalse(result["checks"]["cambridge"])

    async def test_run_saves_results_and_stops_on_error(self):
        requests = trial.prepare(self.contract, lambda **kwargs: [])[:3]
        report = dict(
            contract=self.contract.model_dump(mode="json"),
            requests=requests,
            results=[],
        )
        calls = []

        async def fake(*args, **kwargs):
            calls.append(kwargs)
            if len(calls) == 2:
                return "truncated {"
            return json.dumps(
                dict(
                    stance="undecided",
                    candidate_basis="",
                    reason="Unresolved",
                    principle_annotation=empty_annotation("cambridge"),
                )
            )

        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "report.json"
            await trial.execute(report, output, fake)
            saved = json.loads(output.read_text())
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(saved["results"]), 2)
        self.assertIn("raw", saved["results"][1])
        self.assertIn("error", saved["results"][1])
        self.assertEqual(saved["summary"]["decision"], "no_go")

    def test_gate_requires_complete_run_and_paired_checks(self):
        row = dict(
            variant="paired",
            gate=True,
            checks={"cambridge": True, "heidelberg": True},
            seconds=1,
        )
        self.assertFalse(trial.summarize([row], 2)["eligible_for_manual_review"])
        self.assertTrue(trial.summarize([row], 1)["eligible_for_manual_review"])
        row["checks"]["heidelberg"] = False
        self.assertFalse(trial.summarize([row], 1)["eligible_for_manual_review"])

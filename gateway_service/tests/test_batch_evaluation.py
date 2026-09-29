import json
import unittest

from app.worldview.batch_evaluation import batch_user_prompt, parse_batch_evaluations
from app.worldview.bonsai_prompts import build_evaluator_system_prompt


class TestBatchEvaluation(unittest.TestCase):
    def setUp(self):
        self.inputs = [{"id": str(i), "thesis": f"Unique thesis {i}.", "prompt": f"Context for {i}",
                        "corpus_resonance": i / 10} for i in range(6)]
        self.results = [{"candidate_id": str(i), "stance": "support", "candidate_basis": f"Unique thesis {i}.",
                         "reason": "I support this claim."} for i in range(6)]

    def parse(self, results):
        return parse_batch_evaluations(raw=json.dumps({"evaluations": results}), agent_id="cambridge", inputs=self.inputs)

    def test_reordered_ids_keep_their_own_quotes_and_resonance(self):
        parsed = self.parse(list(reversed(self.results)))
        self.assertEqual(list(parsed), [str(i) for i in range(6)])
        for i in range(6):
            self.assertEqual(parsed[str(i)].candidate_basis, f"Unique thesis {i}.")
            self.assertEqual(parsed[str(i)].corpus_resonance, i / 10)

    def test_missing_extra_duplicate_and_unknown_ids_reject_whole_batch(self):
        for results in (self.results[:-1], self.results + [self.results[0]],
                        self.results[:-1] + [self.results[0]],
                        self.results[:-1] + [{**self.results[-1], "candidate_id": "unknown"}]):
            with self.subTest(results=results), self.assertRaises(ValueError):
                self.parse(results)

    def test_cross_candidate_quote_is_neutralized_only_for_that_candidate(self):
        self.results[0]["candidate_basis"] = self.results[1]["candidate_basis"]
        parsed = self.parse(self.results)
        self.assertTrue(parsed["0"].grounding_corrected)
        self.assertEqual(parsed["0"].stance, "undecided")
        self.assertTrue(all(parsed[str(i)].stance == "support" for i in range(1, 6)))

    def test_invalid_json_or_stance_never_returns_partial_batch(self):
        with self.assertRaises(ValueError):
            parse_batch_evaluations(raw='{"evaluations": [', agent_id="heidelberg", inputs=self.inputs)
        self.results[2]["stance"] = "maybe"
        with self.assertRaises(ValueError):
            self.parse(self.results)

    def test_prompts_keep_context_per_candidate_and_one_profile(self):
        user = json.loads(batch_user_prompt(self.inputs))
        self.assertEqual(user["candidates"][2], {"candidate_id": "2", "context": "Context for 2"})
        system = build_evaluator_system_prompt(agent_id="cambridge", profile="Reviewed Cambridge priorities.", batch=True)
        self.assertIn("Judge each candidate independently", system)
        self.assertIn("all six may receive the same stance", system)
        self.assertNotIn("Heidelberg", system)
        self.assertNotIn("exactly stance, candidate_basis, and reason.", system)

import json
import unittest

from app.worldview.batch_evaluation import batch_user_prompt, parse_batch_evaluations
from app.worldview.bonsai_prompts import build_evaluator_system_prompt
from principle_fixtures import empty_annotation


class TestBatchEvaluation(unittest.TestCase):
    def setUp(self):
        self.inputs = [
            {
                "id": str(i),
                "thesis": f"Unique thesis {i}.",
                "retrieved_snippets": [],
                "corpus_resonance": i / 10,
            }
            for i in range(6)
        ]
        self.results = [
            {
                "candidate_id": str(i),
                "stance": "support",
                "candidate_basis": f"Unique thesis {i}.",
                "reason": "I support this claim.",
                "principle_annotation": empty_annotation("cambridge"),
            }
            for i in range(6)
        ]

    def parse(self, results):
        return parse_batch_evaluations(
            raw=json.dumps({"evaluations": results}),
            agent_id="cambridge",
            inputs=self.inputs,
        )

    def test_reordered_ids_keep_their_own_quotes_and_resonance(self):
        for i, result in enumerate(self.results):
            annotation = result["principle_annotation"]
            annotation["readings"]["P01"] = 1 if i % 2 else -1
        parsed = self.parse(list(reversed(self.results)))
        self.assertEqual(list(parsed), [str(i) for i in range(6)])
        for i in range(6):
            self.assertEqual(parsed[str(i)].candidate_basis, f"Unique thesis {i}.")
            self.assertEqual(parsed[str(i)].corpus_resonance, i / 10)
            self.assertEqual(parsed[str(i)].worldview_alignment > 0.5, bool(i % 2))

    def test_supported_principle_without_quote_does_not_fail_undecided_candidate(self):
        self.results[0].update(stance="undecided", candidate_basis="")
        self.results[0]["principle_annotation"]["readings"]["P07"] = 1
        parsed = self.parse(self.results)
        self.assertEqual(len(parsed), 6)
        self.assertEqual(parsed["0"].stance, "undecided")
        self.assertGreater(parsed["0"].worldview_alignment, 0.5)
        self.assertEqual(parsed["0"].decision, "keep")

    def test_unknown_principle_still_rejects_batch(self):
        ratings = self.results[0]["principle_annotation"]["readings"]
        ratings["P99"] = ratings.pop("P01")
        with self.assertRaises(ValueError):
            self.parse(self.results)

    def test_missing_extra_duplicate_and_unknown_ids_reject_whole_batch(self):
        for results in (
            self.results[:-1],
            self.results + [self.results[0]],
            self.results[:-1] + [self.results[0]],
            self.results[:-1] + [{**self.results[-1], "candidate_id": "unknown"}],
        ):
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
            parse_batch_evaluations(
                raw='{"evaluations": [', agent_id="heidelberg", inputs=self.inputs
            )
        self.results[2]["stance"] = "maybe"
        with self.assertRaises(ValueError):
            self.parse(self.results)

    def test_prompts_keep_context_per_candidate_and_one_profile(self):
        user = json.loads(batch_user_prompt(self.inputs, parent_thesis="Shared parent"))
        self.assertEqual(user["parent_thesis"], "Shared parent")
        self.assertEqual(user["snippets"], {})
        self.assertEqual(
            user["candidates"][2],
            {"candidate_id": "2", "thesis": "Unique thesis 2.", "snippets": []},
        )
        system = build_evaluator_system_prompt(
            agent_id="cambridge", profile="Reviewed Cambridge priorities.", batch=True
        )
        self.assertIn("Judge each candidate independently", system)
        self.assertIn("all six may receive the same stance", system)
        self.assertIn("Use only those referenced snippets for that candidate", system)
        self.assertIn("an empty list means no retrieved context", system)
        principles = json.loads(system.split("Principles:\n")[1])
        self.assertEqual([p["id"] for p in principles], [f"P0{i}" for i in range(1, 9)])
        self.assertNotIn("exactly stance, candidate_basis, and reason.", system)

    def test_shared_sources_preserve_candidate_links_and_query_scores(self):
        snippet = dict(
            pack_id="cambridge",
            source_id="book",
            chunk_id="chapter",
            snippet_id="passage",
            text="Source text with a condition: only if consent is given.",
            snippet_score=0.6,
        )
        self.inputs[0]["retrieved_snippets"] = [snippet]
        self.inputs[1]["retrieved_snippets"] = [{**snippet, "snippet_score": 0.2}]
        self.inputs[2]["retrieved_snippets"] = [
            {**snippet, "snippet_id": "other", "text": "Other passage."}
        ]
        raw = batch_user_prompt(self.inputs, parent_thesis="Shared parent")
        user = json.loads(raw)
        self.assertEqual(len(user["snippets"]), 2)
        self.assertEqual(raw.count(snippet["text"]), 1)
        self.assertEqual(raw.count("Shared parent"), 1)
        self.assertEqual(
            user["snippets"]["S1"],
            {
                key: snippet[key]
                for key in ("snippet_id", "source_id", "chunk_id", "text")
            },
        )
        self.assertEqual(
            user["candidates"][0]["snippets"], [{"id": "S1", "score": 0.6}]
        )
        self.assertEqual(
            user["candidates"][1]["snippets"], [{"id": "S1", "score": 0.2}]
        )
        self.assertEqual(
            user["candidates"][2]["snippets"], [{"id": "S2", "score": 0.6}]
        )
        self.assertEqual(user["candidates"][3]["snippets"], [])
        self.assertEqual(
            raw, json.dumps(user, ensure_ascii=False, separators=(",", ":"))
        )

    def test_same_id_with_different_text_or_source_is_not_silently_merged(self):
        snippet = dict(
            pack_id="cambridge",
            source_id="book",
            chunk_id="chapter",
            snippet_id="passage",
            text="Original wording.",
            snippet_score=0.6,
        )
        variants = [
            snippet,
            {**snippet, "text": "Different wording."},
            {**snippet, "source_id": "other-book"},
            {**snippet, "pack_id": "other-pack"},
        ]
        for item, source in zip(self.inputs, variants):
            item["retrieved_snippets"] = [source]
        user = json.loads(batch_user_prompt(self.inputs, parent_thesis="Parent"))
        self.assertEqual(len(user["snippets"]), 4)
        self.assertEqual(
            [item["snippets"][0]["id"] for item in user["candidates"][:4]],
            ["S1", "S2", "S3", "S4"],
        )

    def test_short_quote_target_does_not_reject_longer_necessary_evidence(self):
        thesis = "Only if everyone freely agrees should the institution compare their work against a common standard for this specific task."
        self.inputs[0]["thesis"] = thesis
        self.results[0]["candidate_basis"] = thesis
        result = self.parse(self.results)["0"]
        self.assertEqual(result.stance, "support")
        self.assertFalse(result.grounding_corrected)

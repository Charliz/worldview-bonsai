import copy
import json
import unittest

from app.schemas.bonsai import AgentEvaluation, EvaluatorResult
from app.worldview.bonsai_engine import parse_agent_evaluation
from app.worldview.principle_scoring import (
    rank_weights,
    score_annotation,
    selected_principles,
)
from principle_fixtures import empty_annotation, principle_fields


class TestWeightedEvaluation(unittest.TestCase):
    def setUp(self):
        self.thesis = "Careful work matters more than producing many faulty things."
        self.annotation = empty_annotation("cambridge")
        self.rate("P04", "supports")
        self.raw = {
            "stance": "support",
            "candidate_basis": self.thesis,
            "reason": "Care matters more than volume.",
            "principle_annotation": self.annotation,
        }

    def rate(self, principle_id, position):
        self.annotation["readings"][principle_id] = {
            "supports": 1,
            "opposes": -1,
            "not_addressed": 0,
        }[position]

    def parse(self):
        return parse_agent_evaluation(
            agent_id="cambridge", raw=json.dumps(self.raw), candidate_thesis=self.thesis
        )

    def test_narrow_support_has_tempered_alignment_and_survives_serialization(self):
        result = self.parse()
        weight = rank_weights([p["id"] for p in selected_principles("cambridge")])[
            "P04"
        ]
        self.assertAlmostEqual(result.worldview_alignment, 0.5 + weight / 2)
        self.assertAlmostEqual(result.worldview_alignment, 0.554468, places=6)
        self.assertAlmostEqual(result.principle_coverage, weight)
        self.assertEqual(result.principle_annotation.model_dump(), self.annotation)
        self.assertEqual(
            AgentEvaluation.model_validate_json(result.model_dump_json()), result
        )

    def test_stance_alone_controls_pruning_regardless_of_alignment(self):
        for stance, decision in (
            ("support", "keep"),
            ("undecided", "keep"),
            ("oppose", "prune"),
        ):
            for position in ("supports", "opposes"):
                with self.subTest(stance=stance, position=position):
                    self.raw["stance"] = stance
                    self.rate("P04", position)
                    result = self.parse()
                    self.assertEqual(result.decision, decision)
                    self.assertEqual(
                        result.alignment_score,
                        {"support": 1, "undecided": 0, "oppose": -1}[stance],
                    )
                    self.assertEqual(
                        result.worldview_alignment > 0.5, position == "supports"
                    )

    def test_unaddressed_has_no_alignment(self):
        self.raw["principle_annotation"] = empty_annotation("cambridge")
        result = self.parse()
        self.assertIsNone(result.worldview_alignment)
        self.assertEqual(result.principle_coverage, 0)
        self.assertEqual(result.decision, "keep")

    def test_distinct_values_count_but_explicit_redundancy_does_not(self):
        self.rate("P01", "supports")
        distinct = self.parse()
        self.annotation["redundancies"] = [
            {"principles": ["P01", "P04"], "reason": "One repeated judgment."}
        ]
        grouped = self.parse()
        top_weight = rank_weights([p["id"] for p in selected_principles("cambridge")])[
            "P01"
        ]
        self.assertAlmostEqual(grouped.principle_coverage, top_weight)
        self.assertAlmostEqual(grouped.worldview_alignment, 0.5 + top_weight / 2)
        self.assertGreater(distinct.principle_coverage, grouped.principle_coverage)

    def test_bad_stance_quote_does_not_erase_valid_principle_annotations(self):
        self.raw.update(stance="oppose", candidate_basis="Not in the thesis.")
        result = self.parse()
        self.assertTrue(result.grounding_corrected)
        self.assertEqual(result.stance, "undecided")
        self.assertEqual(result.decision, "keep")
        self.assertGreater(result.worldview_alignment, 0.5)

    def test_invalid_annotations_fail_instead_of_producing_a_score(self):
        original = copy.deepcopy(self.annotation)
        variants = []
        for value in (
            True,
            False,
            "1",
            "supports",
            0.5,
            1.0,
            2,
            -2,
            None,
            {"position": "supports"},
        ):
            bad = copy.deepcopy(original)
            bad["readings"]["P04"] = value
            variants.append(bad)
        bad = copy.deepcopy(original)
        bad["readings"]["P99"] = bad["readings"].pop("P01")
        variants.append(bad)
        bad = copy.deepcopy(original)
        bad["readings"].pop("P01")
        variants.append(bad)
        bad = copy.deepcopy(original)
        bad["claims"] = []
        variants.append(bad)
        bad = copy.deepcopy(original)
        bad["readings"]["P01"] = -1
        bad["redundancies"] = [
            {"principles": ["P01", "P04"], "reason": "Conflicting values."}
        ]
        variants.append(bad)
        for annotation in variants:
            with self.subTest(annotation=annotation), self.assertRaises(ValueError):
                self.raw["principle_annotation"] = annotation
                self.parse()

    def test_order_does_not_change_scores_and_wrong_npc_map_fails(self):
        expected = self.parse()
        self.annotation["readings"] = dict(
            reversed(list(self.annotation["readings"].items()))
        )
        self.assertEqual(self.parse(), expected)
        self.raw["principle_annotation"] = empty_annotation("heidelberg")
        with self.assertRaisesRegex(ValueError, "Every selected principle"):
            self.parse()

    def test_scorer_rejects_noninteger_ratings_without_schema_coercion(self):
        for value in (True, False, 1.0, "1", 2, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.annotation["readings"]["P04"] = value
                score_annotation("cambridge", self.annotation)

    def test_all_unaddressed_remains_unscored(self):
        self.raw["principle_annotation"] = empty_annotation("cambridge")
        self.raw.update(stance="undecided", candidate_basis="")
        result = self.parse()
        self.assertEqual(result.stance, "undecided")
        self.assertEqual(result.decision, "keep")
        self.assertIsNone(result.worldview_alignment)
        self.assertEqual(result.principle_coverage, 0)

    def test_old_response_and_inconsistent_stored_scores_are_rejected(self):
        old = {
            key: value
            for key, value in self.raw.items()
            if key != "principle_annotation"
        }
        with self.assertRaises(ValueError):
            EvaluatorResult.model_validate(old)
        stored = self.parse().model_dump()
        for field, value in (
            ("worldview_alignment", 1.0),
            ("principle_coverage", 1.0),
            ("worldview_alignment", None),
            ("principle_annotation", None),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                AgentEvaluation.model_validate({**stored, field: value})

    def test_skipped_has_no_fabricated_score(self):
        skipped = dict(
            agent_id="cambridge",
            decision="skipped",
            stance=None,
            candidate_basis="",
            grounding_corrected=False,
            alignment_score=None,
            corpus_resonance=None,
            reason="Parent pruned.",
            **principle_fields("cambridge", skipped=True),
        )
        self.assertIsNone(AgentEvaluation.model_validate(skipped).worldview_alignment)
        with self.assertRaises(ValueError):
            AgentEvaluation.model_validate({**skipped, "worldview_alignment": 0.5})

    def test_provider_schema_requires_compact_annotations_without_rating_explanations(
        self,
    ):
        schema = EvaluatorResult.model_json_schema()
        self.assertIn("principle_annotation", schema["required"])
        for npc in ("cambridge", "heidelberg"):
            readings = schema["$defs"][f"{npc.capitalize()}Readings"]
            ids = {p["id"] for p in selected_principles(npc)}
            self.assertEqual(set(readings["properties"]), ids)
            self.assertEqual(set(readings["required"]), ids)
            self.assertFalse(readings["additionalProperties"])
            for rating in readings["properties"].values():
                self.assertEqual(
                    (rating["type"], rating["minimum"], rating["maximum"]),
                    ("integer", -1, 1),
                )
        self.assertEqual(
            set(schema["$defs"]["PrincipleAnnotation"]["properties"]),
            {"readings", "redundancies"},
        )

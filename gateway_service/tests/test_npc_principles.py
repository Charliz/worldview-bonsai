import copy
import math
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import study_npc_principles as study


class TestNpcPrinciples(unittest.TestCase):
    def setUp(self):
        self.data = study.load_catalogue()

    def test_catalogue_and_rankings_complete(self):
        self.assertEqual(len(self.data["principles"]), 30)
        self.assertEqual(self.data["recommended_size"], 8)
        self.assertEqual(
            set(self.data["rankings"]["cambridge"][:8])
            & set(self.data["rankings"]["heidelberg"][:8]),
            {"P05"},
        )

    def test_weights_for_each_shortlist(self):
        for npc in study.NPCS:
            for size in (6, 8, 10, 30):
                with self.subTest(npc=npc, size=size):
                    ids = self.data["rankings"][npc][:size]
                    weights = study.rank_weights(ids)
                    values = list(weights.values())
                    self.assertEqual(list(weights), ids)
                    self.assertAlmostEqual(math.fsum(values), 1)
                    self.assertTrue(all(a > b > 0 for a, b in zip(values, values[1:])))
                    self.assertAlmostEqual(values[0] / values[-1], math.log2(size + 1))

    def test_rerank_nonconsecutive_selection(self):
        weights = study.rank_weights(["P01", "P09", "P30"])
        self.assertEqual(
            list(weights.values()), list(study.rank_weights(["a", "b", "c"]).values())
        )
        self.assertAlmostEqual(weights["P01"] / weights["P30"], 2)
        self.assertEqual(study.rank_weights(["P30"]), {"P30": 1})

    def test_invalid_weight_inputs(self):
        for ids in ([], ["P01", "P01"], [""], [None], [1]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                study.rank_weights(ids)

    def test_reject_invalid_rankings_and_evidence(self):
        for mutation in (
            "duplicate",
            "missing",
            "unknown",
            "evidence",
            "name",
            "empty",
        ):
            data = copy.deepcopy(self.data)
            if mutation == "duplicate":
                data["rankings"]["cambridge"][1] = "P01"
            elif mutation == "missing":
                data["rankings"]["heidelberg"].pop()
            elif mutation == "unknown":
                data["rankings"]["heidelberg"][0] = "P99"
            elif mutation == "evidence":
                data["principles"][0]["evidence"]["cambridge"] = ["E1"]
            elif mutation == "name":
                data["principles"][1]["name"] = data["principles"][0]["name"]
            else:
                data["principles"][0]["limit"] = " "
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                study.validate_catalogue(data)

    def test_reject_invalid_worksheet(self):
        for mutation in ("reference", "principle", "reading", "duplicate", "path"):
            data = copy.deepcopy(self.data)
            item = data["worksheet"][0]
            if mutation == "reference":
                item["case_id"] = "absent"
            elif mutation == "principle":
                item["readings"]["cambridge"]["P99"] = "supports"
            elif mutation == "reading":
                item["readings"]["cambridge"]["P01"] = "keep"
            elif mutation == "duplicate":
                data["worksheet"][1].update(
                    dataset=item["dataset"], case_id=item["case_id"]
                )
            else:
                item["dataset"] = "../README.md"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                study.validate_catalogue(data)

    def test_original_labels_not_extended_to_other_npc(self):
        _, labels = study.resolve_case(self.data["worksheet"][0])
        self.assertEqual(labels, {"cambridge": "support"})
        _, shared = study.resolve_case(self.data["worksheet"][2])
        self.assertEqual(shared, {"cambridge": "support", "heidelberg": "oppose"})

    def test_documented_rankings_and_shortlist_weights_match_data(self):
        document = (ROOT / "docs" / "npc_principles_study.md").read_text()
        principles = {item["id"]: item for item in self.data["principles"]}
        for identifier, principle in principles.items():
            ranks = [
                self.data["rankings"][npc].index(identifier) + 1 for npc in study.NPCS
            ]
            self.assertIn(
                f"| {identifier} | {principle['name']} | {ranks[0]} | {ranks[1]} |",
                document,
            )
        weights = study.rank_weights(self.data["rankings"]["cambridge"][:8])
        cumulative = 0
        for rank, weight in enumerate(weights.values(), 1):
            cumulative += weight
            names = []
            for npc in study.NPCS:
                identifier = self.data["rankings"][npc][rank - 1]
                names.append(f"{identifier} {principles[identifier]['name']}")
            self.assertIn(
                f"| {rank} | {' | '.join(names)} | {weight:.2%} | {cumulative:.2%} |",
                document,
            )

    def test_full_catalogue_report_does_not_invent_tail_readings(self):
        report = study.render_report(self.data, size=30)
        self.assertIn("does not classify every tail principle", report)
        self.assertNotIn("Not addressed:", report)

    def test_report_shows_abstention_and_exact_reference_text(self):
        report = study.render_report(self.data)
        for item in self.data["worksheet"]:
            thesis, _ = study.resolve_case(item)
            self.assertIn(thesis, report)
        self.assertIn("Heidelberg reference label: not labeled", report)
        self.assertIn("Not addressed: 8/8", report)
        self.assertIn("No overall stance is inferred", report)
        self.assertEqual(report, study.render_report(self.data))

    def test_cli_variants_are_offline(self):
        for size in (6, 8, 10, 30):
            with patch("builtins.print") as output:
                self.assertEqual(
                    study.main(["--size", str(size), "--npc", "cambridge"]), 0
                )
                self.assertIn(f"Cambridge: {size} Principles", output.call_args.args[0])

    def test_invalid_report_selection(self):
        for size in (0, -1, 7, 31, True):
            with self.assertRaises(ValueError):
                study.render_report(self.data, size)
        with self.assertRaises(ValueError):
            study.render_report(self.data, npcs=("unknown",))

    def test_worksheet_overlap_and_narrow_support_results(self):
        licensing = self.data["worksheet"][0]
        weights = study.rank_weights(self.data["rankings"]["cambridge"][:10])
        score = study.score_case(self.data, licensing, "cambridge", 10)
        self.assertEqual(score["excluded_overlaps"], ["P13"])
        self.assertAlmostEqual(score["coverage"], weights["P01"] + weights["P07"])
        report = study.render_report(self.data, size=10)
        self.assertIn("Overlaps excluded: P13", report)
        report = study.render_report(self.data)
        self.assertIn("coverage-adjusted alignment: 0.554", report)
        self.assertIn("coverage-adjusted alignment: unset", report)

    def test_six_prepared_cases_are_not_reference_labels(self):
        cases = self.data["boundary_cases"]
        self.assertEqual(len(cases), 6)
        report = study.render_report(self.data)
        for case in cases:
            thesis, labels = study.resolve_case(case)
            self.assertEqual(labels, {})
            self.assertIn(thesis, report)
            self.assertNotIn("dataset", case)
            for npc in study.NPCS:
                for size in (6, 8, 10):
                    result = study.score_case(self.data, case, npc, size)
                    self.assertAlmostEqual(
                        result["supported_weight"] + result["opposed_weight"],
                        result["coverage"],
                    )
                    self.assertGreaterEqual(result["coverage"], 0)
                    self.assertLessEqual(result["coverage"], 1)

    def test_prepared_boundaries_expose_mixed_and_shared_readings(self):
        cases = {item["case_id"]: item for item in self.data["boundary_cases"]}
        for identifier, npc in (
            ("SB01", "cambridge"),
            ("SB02", "heidelberg"),
            ("SB04", "cambridge"),
        ):
            result = study.score_case(self.data, cases[identifier], npc, 8)
            self.assertGreater(result["supported_weight"], 0)
            self.assertGreater(result["opposed_weight"], 0)
            self.assertGreater(result["alignment_score"], 0.5)
            self.assertNotIn("decision", result)
        shared = [
            study.score_case(self.data, cases["SB03"], npc, 8) for npc in study.NPCS
        ]
        self.assertTrue(all(result["conditional_alignment"] == 1 for result in shared))
        self.assertNotEqual(shared[0]["coverage"], shared[1]["coverage"])
        self.assertNotEqual(shared[0]["alignment_score"], shared[1]["alignment_score"])
        distinct = study.score_case(self.data, cases["SB05"], "heidelberg", 8)
        self.assertEqual(distinct["counted_principles"], ["P10", "P12"])
        redundant = study.score_case(self.data, cases["SB06"], "cambridge", 8)
        self.assertEqual(redundant["counted_principles"], ["P03"])
        self.assertEqual(redundant["excluded_overlaps"], ["P05"])
        # Dropping the higher-weight group member does not drop the remaining evidence.
        heidelberg = study.score_case(self.data, cases["SB06"], "heidelberg", 8)
        self.assertEqual(heidelberg["counted_principles"], ["P05"])

    def test_report_explains_contributions_and_does_not_claim_disagreement(self):
        report = study.render_report(self.data)
        self.assertIn("Supporting weight:", report)
        self.assertIn("opposing weight:", report)
        self.assertIn(
            "Mixed readings: the aggregate does not resolve important objections.",
            report,
        )
        self.assertIn(
            "Any score gap reflects weights/coverage, not opposition.", report
        )
        self.assertIn(
            "Synthetic scoring fixture; overall stance labels unavailable.", report
        )
        self.assertIn("Excluded P05:", report)

    def test_malformed_prepared_cases_and_redundancies_rejected(self):
        for mutation in (
            "missing",
            "duplicate",
            "blank",
            "dataset",
            "unknown_npc",
            "invalid_group",
        ):
            data = copy.deepcopy(self.data)
            case = data["boundary_cases"][0]
            if mutation == "missing":
                data["boundary_cases"].pop()
            elif mutation == "duplicate":
                data["boundary_cases"][1]["case_id"] = case["case_id"]
            elif mutation == "blank":
                case["candidate_thesis"] = " "
            elif mutation == "dataset":
                case["dataset"] = "cambridge_development.json"
            elif mutation == "unknown_npc":
                case["redundancies"] = {"unknown": []}
            else:
                case["redundancies"] = {
                    "cambridge": [{"principles": ["P02", "P99"], "reason": "invalid"}]
                }
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                study.validate_catalogue(data)


class TestPrincipleScoring(unittest.TestCase):
    def setUp(self):
        self.weights = {"P01": 0.3, "P02": 0.1, "P03": 0.6}
        self.thesis = "Careful work matters. People should choose. Keep promises."
        self.claims = {
            "care": "Careful work matters",
            "choice": "People should choose",
            "duty": "Keep promises",
        }

    def score(self, readings, weights=None, claims=None, redundancies=()):
        return study.score_principles(
            self.weights if weights is None else weights,
            readings,
            self.claims if claims is None else claims,
            self.thesis,
            redundancies,
        )

    def test_mixed_alignment_and_coverage(self):
        result = self.score(
            {
                "P01": {"position": "supports", "claim": "care"},
                "P02": {"position": "opposes", "claim": "choice"},
            }
        )
        self.assertAlmostEqual(result["conditional_alignment"], 0.75)
        self.assertAlmostEqual(result["coverage"], 0.4)
        self.assertAlmostEqual(result["alignment_score"], 0.6)
        self.assertEqual(result["not_addressed"], ["P03"])
        self.assertNotIn("decision", result)

    def test_single_support_is_tempered_not_opposed(self):
        result = self.score({"P01": {"position": "supports", "claim": "care"}})
        self.assertEqual(result["conditional_alignment"], 1)
        self.assertAlmostEqual(result["coverage"], 0.3)
        self.assertAlmostEqual(result["alignment_score"], 0.65)
        self.assertEqual(result["opposed_weight"], 0)

    def test_single_opposition_is_tempered_symmetrically(self):
        result = self.score({"P01": {"position": "opposes", "claim": "care"}})
        self.assertEqual(result["conditional_alignment"], 0)
        self.assertAlmostEqual(result["alignment_score"], 0.35)
        self.assertEqual(result["supported_weight"], 0)

    def test_unaddressed_is_not_zero_alignment(self):
        for readings in ({}, {"P01": {"position": "not_addressed"}}):
            result = self.score(readings)
            self.assertIsNone(result["conditional_alignment"])
            self.assertIsNone(result["alignment_score"])
            self.assertEqual(result["coverage"], 0)
            self.assertEqual(result["opposed_weight"], 0)
            self.assertEqual(len(result["not_addressed"]), 3)

    def test_explicit_abstention_matches_missing_reading(self):
        readings = {"P01": {"position": "supports", "claim": "care"}}
        self.assertEqual(
            self.score(readings),
            self.score({**readings, "P02": {"position": "not_addressed"}}),
        )

    def test_explicitly_redundant_readings_count_once(self):
        readings = {
            "P01": {"position": "supports", "claim": "care"},
            "P02": {"position": "supports", "claim": "care"},
        }
        groups = [
            {
                "principles": ["P01", "P02"],
                "reason": "Two readings of the same quality preference.",
            }
        ]
        result = self.score(readings, redundancies=groups)
        self.assertEqual(result["counted_principles"], ["P01"])
        self.assertEqual(result["excluded_overlaps"], ["P02"])
        self.assertEqual(result["not_addressed"], ["P03"])
        self.assertAlmostEqual(result["coverage"], 0.3)
        self.assertAlmostEqual(result["alignment_score"], 0.65)
        self.assertEqual(
            result,
            self.score(dict(reversed(list(readings.items()))), redundancies=groups),
        )

    def test_equal_weight_overlap_has_stable_winner(self):
        result = self.score(
            {
                "P02": {"position": "supports", "claim": "care"},
                "P01": {"position": "supports", "claim": "care"},
            },
            weights={"P02": 0.4, "P01": 0.4, "P03": 0.2},
            redundancies=[{"principles": ["P02", "P01"], "reason": "Same preference."}],
        )
        self.assertEqual(result["counted_principles"], ["P01"])

    def test_distinct_claims_can_count_separately(self):
        result = self.score(
            {
                "P01": {"position": "supports", "claim": "care"},
                "P02": {"position": "supports", "claim": "choice"},
            }
        )
        self.assertEqual(result["excluded_overlaps"], [])
        self.assertAlmostEqual(result["coverage"], 0.4)
        self.assertAlmostEqual(result["alignment_score"], 0.7)

    def test_full_coverage_all_support_or_all_opposition(self):
        for position, expected in (("supports", 1), ("opposes", 0)):
            result = self.score(
                {
                    identifier: {"position": position, "claim": claim}
                    for identifier, claim in zip(self.weights, self.claims)
                }
            )
            self.assertAlmostEqual(result["coverage"], 1)
            self.assertAlmostEqual(result["alignment_score"], expected)

    def test_balanced_positions_differ_from_no_position(self):
        result = self.score(
            {
                "P01": {"position": "supports", "claim": "care"},
                "P02": {"position": "opposes", "claim": "choice"},
            },
            weights={"P01": 0.5, "P02": 0.5},
        )
        self.assertEqual(result["alignment_score"], 0.5)
        self.assertEqual(result["coverage"], 1)
        self.assertIsNone(self.score({})["alignment_score"])

    def test_reject_conflicting_redundancy_group_instead_of_hiding_opposition(self):
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.score(
                {
                    "P01": {"position": "supports", "claim": "care"},
                    "P02": {"position": "opposes", "claim": "care"},
                },
                redundancies=[
                    {"principles": ["P01", "P02"], "reason": "Invalid duplicate."}
                ],
            )

    def test_shared_quote_can_support_distinct_principles_or_mixed_positions(self):
        for second_position in ("supports", "opposes"):
            result = self.score(
                {
                    "P01": {"position": "supports", "claim": "care"},
                    "P02": {"position": second_position, "claim": "care"},
                }
            )
            self.assertEqual(result["counted_principles"], ["P01", "P02"])
            self.assertEqual(result["excluded_overlaps"], [])
            self.assertAlmostEqual(result["coverage"], 0.4)
            self.assertAlmostEqual(
                result["alignment_score"], 0.7 if second_position == "supports" else 0.6
            )

    def test_redundancy_can_span_separate_quotes(self):
        result = self.score(
            {
                "P01": {"position": "supports", "claim": "care"},
                "P02": {"position": "supports", "claim": "choice"},
            },
            redundancies=[
                {"principles": ["P01", "P02"], "reason": "Explicit test annotation."}
            ],
        )
        self.assertEqual(result["excluded_overlaps"], ["P02"])

    def test_reject_ambiguous_or_invalid_redundancy_annotations(self):
        readings = {
            "P01": {"position": "supports", "claim": "care"},
            "P02": {"position": "supports", "claim": "choice"},
            "P03": {"position": "not_addressed"},
        }
        invalid_groups = [
            [{"principles": ["P01", "P02"], "reason": " "}],
            [{"principles": ["P01", "P02"]}],
            [{"principles": ["P01"], "reason": "Missing second item"}],
            [{"principles": ["P01", "P01"], "reason": "Repeated ID"}],
            [{"principles": ["P01", "P99"], "reason": "Unknown ID"}],
            [{"principles": ["P01", "P03"], "reason": "Not addressed"}],
            [
                {"principles": ["P01", "P02"], "reason": "A"},
                {"principles": ["P02", "P01"], "reason": "B"},
            ],
        ]
        for groups in invalid_groups:
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                self.score(readings, redundancies=groups)

    def test_reject_missing_unknown_or_malformed_readings(self):
        for readings in (
            {"P99": {"position": "supports", "claim": "care"}},
            {"P01": "supports"},
            {"P01": {"position": "supports"}},
            {"P01": {"position": "supports", "claim": "absent"}},
            {"P01": {"position": "neutral"}},
            {"P01": {"position": "not_addressed", "claim": "care"}},
        ):
            with self.subTest(readings=readings), self.assertRaises(ValueError):
                self.score(readings)

    def test_reject_invented_duplicate_or_overlapping_quotes(self):
        for claims in (
            {"care": "Invented statement"},
            {"care": " "},
            {"a": "Careful work matters", "b": "Careful work matters"},
            {"a": "Careful work matters", "b": "work matters"},
        ):
            with self.subTest(claims=claims), self.assertRaises(ValueError):
                self.score({}, claims=claims)
        with self.assertRaises(ValueError):
            study.score_principles(self.weights, {}, {"a": "Yes"}, "Yes. Yes.")

    def test_reject_invalid_weights(self):
        for weights in (
            {},
            {"P01": 0},
            {"P01": -1},
            {"P01": 0.3},
            {"P01": float("nan")},
            {"P01": float("inf")},
            {"P01": True},
        ):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                self.score({}, weights=weights)


if __name__ == "__main__":
    unittest.main()

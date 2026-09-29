import copy
import unittest

from app.worldview.candidate_pool import AGENTS, Pool, ROLES, select_candidates


class TestCandidatePool(unittest.TestCase):
    def setUp(self):
        self.pool = {"candidates": [
            {"role": ROLES[i // 2], "thesis": thesis, "new_contribution": f"Idea {i}"}
            for i, thesis in enumerate([
                "Shared standards help people learn a useful skill.",
                "Private projects leave room for personal discovery.",
                "Voluntary contests can encourage serious effort.",
                "Friendship matters more than public recognition.",
                "A common duty can require reliable performance.",
                "Leisure allows different interests to develop.",
            ])]}

    def rows(self, pairs):
        return [{"id": str(i), **c, "errors": {}, "evaluations": {
            a: {"stance": s, "grounding_corrected": False} for a, s in zip(AGENTS, pair)}}
            for i, (c, pair) in enumerate(zip(self.pool["candidates"], pairs))]

    def test_invalid_pool_is_rejected(self):
        for kind in ("short", "duplicate", "blank", "extra", "long", "missing_role", "invalid_role", "role_count"):
            pool = copy.deepcopy(self.pool)
            first = pool["candidates"][0]
            if kind == "short":
                pool["candidates"].pop()
            elif kind == "duplicate":
                pool["candidates"][1]["thesis"] = first["thesis"].upper()
            elif kind == "blank":
                first["thesis"] = "   "
            elif kind == "extra":
                first["expected_stance"] = "oppose"
            elif kind == "long":
                first["thesis"] = "a" * 601
            elif kind == "missing_role":
                first.pop("role")
            else:
                first["role"] = "npc_opposition" if kind == "invalid_role" else "challenge"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                Pool.model_validate(pool)

    def test_selector_coverage_and_no_forced_disagreement(self):
        for stance in ("support", "oppose", "undecided"):
            rows = self.rows([(stance, stance)] * 6)
            result = select_candidates(rows)
            self.assertEqual(result["selected_cell_count"], 1)
            self.assertEqual(len(result["selected_ids"]), 3)
            self.assertEqual(result, select_candidates(rows))
            self.assertEqual(set(result["selected_roles"]), set(ROLES))
        rows = self.rows([("support", "support")] * 3 + [("support", "oppose"),
                         ("oppose", "support"), ("support", "support")])
        result = select_candidates(rows)
        self.assertEqual(result["selected_cell_count"], 3)
        self.assertTrue({"3", "4"}.issubset(result["selected_ids"]))

    def test_unreliable_candidates_and_missing_roles(self):
        rows = self.rows([("support", "support")] * 6)
        rows[1]["evaluations"]["cambridge"]["grounding_corrected"] = True
        rows[5]["evaluations"].pop("heidelberg")
        rows[3]["errors"] = {"heidelberg": "failure"}
        self.assertEqual(set(select_candidates(rows)["selected_ids"]), {"0", "2", "4"})
        rows[2]["errors"] = {"cambridge": "failure"}
        self.assertEqual(select_candidates(rows)["selected_ids"], [])
        self.assertEqual(select_candidates(rows)["missing_roles"], ["challenge"])

    def test_role_coverage_takes_priority_over_extra_stance_pairs(self):
        rows = self.rows([("support", "oppose"), ("oppose", "support")] + [("support", "support")] * 4)
        result = select_candidates(rows)
        self.assertEqual(result["selected_cell_count"], 2)
        self.assertEqual(set(result["selected_roles"]), set(ROLES))
        for row in rows[2:4]:
            row["evaluations"]["cambridge"]["grounding_corrected"] = True
        self.assertEqual(select_candidates(rows)["selected_ids"], [])

    def test_roles_can_arrive_in_any_order(self):
        self.pool["candidates"].reverse()
        Pool.model_validate(self.pool)
        result = select_candidates(self.rows([("support", "support")] * 6))
        self.assertEqual(list(result["selected_roles"]), list(ROLES))

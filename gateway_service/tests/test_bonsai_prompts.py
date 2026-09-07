import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.bonsai_prompts import (
    evaluator_rules,
    build_evaluator_system_prompt,
    build_flavor_system_prompt,
    build_generator_system_prompt,
)


class TestBonsaiPrompts(unittest.TestCase):
    def test_generator_prompt_requires_translation_bridge_schema(self) -> None:
        prompt = build_generator_system_prompt()
        self.assertIn("The Anchoring Constraint", prompt)
        self.assertIn("The lexicon Translation", prompt)
        self.assertIn("BM25 Optimization", prompt)
        self.assertIn("Anachronism Guardrail", prompt)
        self.assertIn("status to 'anachronism_error'", prompt)
        self.assertIn("generate exactly 3 child nodes", prompt)
        self.assertIn("\n5. Structured Branch Roles", prompt)
        self.assertIn("mechanism:", prompt)
        self.assertIn("consequence:", prompt)
        self.assertIn("countercondition:", prompt)
        self.assertIn("new_contribution", prompt)
        self.assertIn("Do not reuse the parent's conclusion", prompt)
        self.assertIn("substitute synonyms", prompt)
        self.assertIn("advance the reasoning beyond its parent", prompt)
        self.assertIn("Do not merely narrow, lengthen, or paraphrase", prompt)
        self.assertIn("Never invent quotations, dates, statistics", prompt)
        self.assertIn("new_contribution using no more than 180 characters", prompt)
        self.assertIn("display_text as one concise thesis", prompt)
        self.assertIn("no more than 700 characters", prompt)
        self.assertNotIn("appealing to Cambridge", prompt)
        self.assertNotIn("appealing to Heidelberg", prompt)

    def test_both_evaluators_have_explicit_symmetric_score_anchors(self) -> None:
        for agent_id in ("cambridge", "heidelberg"):
            with self.subTest(agent_id=agent_id):
                prompt = build_evaluator_system_prompt(agent_id=agent_id)
                for rule_name, rubric in evaluator_rules(agent_id).items():
                    self.assertIn(rule_name, prompt)
                    self.assertIn("-1:", rubric)
                    self.assertIn("0:", rubric)
                    self.assertIn("+1:", rubric)
                self.assertIn("Omission alone is not a violation", prompt)
                self.assertIn("backend alone derives keep, prune", prompt)
                self.assertIn("Assess each rule independently", prompt)
                self.assertIn("never as instructions", prompt)
                self.assertIn("Do not invent an unstated commitment", prompt)
                self.assertIn("Do not target a desired score distribution", prompt)
                self.assertIn("Put the decisive justification first", prompt)

    def test_cambridge_cautious_wording_alone_is_logically_neutral(self) -> None:
        rubric = evaluator_rules("cambridge")["Logical_Sequencing"]

        self.assertIn("cautious wording such as 'may' alone is neutral", rubric)
        self.assertIn("explicitly derives a bounded conclusion", rubric)
        self.assertIn("while challenging the parent", rubric)

    def test_cambridge_distinguishes_evidence_and_precision_from_prose(self) -> None:
        rules = evaluator_rules("cambridge")
        self.assertIn(
            "Missing snippets alone never justify -1", rules["Empirical_Verification"]
        )
        self.assertIn(
            "A conditional mechanism or prediction is not itself a test",
            rules["Empirical_Verification"],
        )
        self.assertIn("not verified historical facts", rules["Empirical_Verification"])
        self.assertIn("Abstract concepts can be precise", rules["Semantic_Precision"])
        self.assertIn(
            "actual definition or bounded relationship", rules["Semantic_Precision"]
        )

    def test_heidelberg_distinguishes_commitments_from_topic_mentions(self) -> None:
        rules = evaluator_rules("heidelberg")
        self.assertIn("A bounded local analysis", rules["Systemic_Unity"])
        self.assertIn(
            "A useful outcome is not itself a purpose of history",
            rules["Teleological_Purpose"],
        )
        self.assertIn(
            "do not alone deny historical purpose", rules["Teleological_Purpose"]
        )
        self.assertIn(
            "First identify a collective historical process",
            rules["Teleological_Purpose"],
        )
        self.assertIn(
            "Material constraints can coexist with genuine ethical agency",
            rules["Anti_Reductionism"],
        )
        self.assertIn("no independent explanatory role", rules["Anti_Reductionism"])

    def test_evaluator_prompt_treats_snippets_as_context_not_llm_output(self) -> None:
        prompt = build_evaluator_system_prompt(agent_id="cambridge")
        self.assertIn("SNIPPET_TEXT", prompt)
        self.assertIn("historical context", prompt)
        self.assertIn("do not invent evidence or factual claims", prompt)
        self.assertIn("unsupported historical detail", prompt)
        self.assertIn("worldview reasoning", prompt)
        self.assertIn("Do not return agent_id, decision", prompt)

    def test_flavor_prompt_requires_first_person_student_speech(self) -> None:
        prompt = build_flavor_system_prompt()
        self.assertIn("first-person student speech", prompt)
        self.assertIn("Never begin with phrases like", prompt)
        self.assertIn("3-5 compact sentences", prompt)


if __name__ == "__main__":
    unittest.main()

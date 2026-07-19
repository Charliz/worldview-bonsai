import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.worldview.bonsai_prompts import (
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
        self.assertIn("\n5. Forced Divergence", prompt)
        self.assertNotIn("appealing to Cambridge", prompt)
        self.assertNotIn("appealing to Heidelberg", prompt)

    def test_cambridge_prompt_contains_empiricist_rules(self) -> None:
        prompt = build_evaluator_system_prompt(agent_id="cambridge")
        self.assertIn("Empirical_Verification", prompt)
        self.assertIn("Logical_Sequencing", prompt)
        self.assertIn("Semantic_Precision", prompt)
        self.assertIn("score must be -1", prompt)
        self.assertIn("backend alone derives keep, prune", prompt)

    def test_heidelberg_prompt_contains_idealist_rules(self) -> None:
        prompt = build_evaluator_system_prompt(agent_id="heidelberg")
        self.assertIn("Systemic_Unity", prompt)
        self.assertIn("Teleological_Purpose", prompt)
        self.assertIn("Anti_Reductionism", prompt)
        self.assertIn("rule_scores", prompt)

    def test_evaluator_prompt_treats_snippets_as_context_not_llm_output(self) -> None:
        prompt = build_evaluator_system_prompt(agent_id="cambridge")
        self.assertIn("SNIPPET_TEXT", prompt)
        self.assertIn("historical context", prompt)
        self.assertIn("do not invent evidence or factual claims", prompt)
        self.assertIn("Do not return agent_id, decision", prompt)

    def test_flavor_prompt_requires_first_person_student_speech(self) -> None:
        prompt = build_flavor_system_prompt()
        self.assertIn("first-person student speech", prompt)
        self.assertIn("Never begin with phrases like", prompt)
        self.assertIn("3-5 compact sentences", prompt)


if __name__ == "__main__":
    unittest.main()

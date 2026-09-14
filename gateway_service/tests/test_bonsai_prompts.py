import unittest
from app.worldview.bonsai_prompts import (
    WORLDVIEW_PROFILES,
    build_generator_system_prompt,
    build_generator_user_prompt,
    build_evaluator_system_prompt,
    build_evaluator_user_prompt,
)


class TestBonsaiPrompts(unittest.TestCase):
    def test_generation_and_evaluation_share_profiles(self):
        generator = build_generator_system_prompt()
        for agent, profile in WORLDVIEW_PROFILES.items():
            self.assertIn(profile, generator)
            self.assertIn(profile, build_evaluator_system_prompt(agent_id=agent))

    def test_seed_and_parent_are_separate(self):
        prompt = build_generator_user_prompt(
            seed_thesis="Exams are stressful",
            parent_thesis="Recall can be tested",
            depth=2,
        )
        self.assertIn("Original seed:\nExams are stressful", prompt)
        self.assertIn("Parent thesis:\nRecall can be tested", prompt)

    def test_empty_retrieval_is_explicit(self):
        prompt = build_evaluator_user_prompt(
            parent_thesis="Parent",
            candidate_thesis="Child",
            retrieved_snippets=[],
        )
        self.assertIn("No directly relevant source snippet found", prompt)
        self.assertNotIn("debate position", prompt.lower())
        self.assertIn("Parent thesis:\nParent", prompt)
        self.assertIn("Candidate child thesis:\nChild", prompt)

    def test_generator_keeps_branch_roles(self):
        self.assertIn("supports, challenges, and qualifies", build_generator_user_prompt(
            seed_thesis="Seed", parent_thesis="Parent", depth=0
        ))

    def test_evaluation_separates_claim_from_situation(self):
        for agent in WORLDVIEW_PROFILES:
            prompt = build_evaluator_system_prompt(agent_id=agent)
            self.assertIn("not whether you like the situation", prompt)
            self.assertIn("Explaining how a harmful practice works does not recommend it", prompt)
            self.assertIn("Influence or constraint does not mean total denial", prompt)
            self.assertIn("Respect negation and conditions", prompt)
            self.assertIn("An analytical claim can still conflict", prompt)
            self.assertNotIn("candidate_position", prompt)

    def test_prompts_preserve_evidence_boundaries(self):
        for agent in WORLDVIEW_PROFILES:
            prompt = build_evaluator_system_prompt(agent_id=agent)
            self.assertIn("Empty or irrelevant retrieval is acceptable", prompt)
            self.assertIn("unresolved factual claim, return undecided", prompt)
            self.assertIn("reported view", prompt)
            self.assertIn("challenging the parent is not a defect", prompt)

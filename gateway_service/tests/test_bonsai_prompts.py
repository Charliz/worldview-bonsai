import unittest
from app.worldview.bonsai_prompts import (
    WORLDVIEW_PROFILES,
    build_generator_system_prompt,
    build_generator_user_prompt,
    build_evaluator_system_prompt,
    build_evaluator_user_prompt,
)


class TestBonsaiPrompts(unittest.TestCase):
    def test_persona_voice_covers_each_stance_without_changing_contract(self):
        for agent in WORLDVIEW_PROFILES:
            for profile in (None, "A reviewed persona"):
                with self.subTest(agent=agent, profile=profile):
                    prompt = build_evaluator_system_prompt(agent_id=agent, profile=profile)
                    self.assertIn("Write in first person, using plain language", prompt)
                    self.assertIn("For support, say what you value in the claim and why", prompt)
                    self.assertIn("For oppose, identify the claim you reject", prompt)
                    self.assertIn("For undecided, explain the specific uncertainty or competing priorities", prompt)
                    self.assertIn("not change it for personality", prompt)
                    self.assertIn("Do not invent disagreement, missing facts, or historical anecdotes", prompt)
                    self.assertIn("at most 40 words", prompt)
                    self.assertIn("one concise sentence of at most 25 words", prompt)
                    self.assertIn("exactly stance, candidate_basis, reason, and principle_annotation", prompt)
                    self.assertIn("Avoid procedural wording such as 'the candidate'", prompt)

    def test_single_and_batch_use_the_same_compact_rating_instructions(self):
        for agent in WORLDVIEW_PROFILES:
            for batch in (False, True):
                prompt = build_evaluator_system_prompt(agent_id=agent, batch=batch)
                self.assertIn("object mapping EACH supplied principle ID to an integer", prompt)
                for instruction in ("1 = supports", "-1 = opposes", "0 = not_addressed"):
                    self.assertIn(instruction, prompt)
                self.assertIn("one concise sentence of at most 25 words", prompt)
                self.assertIn("Return compact JSON without indentation", prompt)
                self.assertIn("shortest decisive passage, ideally 8-15 words", prompt)
                self.assertIn("preserve negation, conditions, or meaning", prompt)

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

    def test_evaluation_does_not_reward_caution_or_invent_advocacy(self):
        for agent in WORLDVIEW_PROFILES:
            for profile in (None, "A reviewed persona"):
                with self.subTest(agent=agent, profile=profile):
                    prompt = build_evaluator_system_prompt(agent_id=agent, profile=profile)
                    self.assertIn("not whether the author sounds thoughtful", prompt)
                    self.assertIn("Withholding judgment is not automatically support", prompt)
                    self.assertIn("return undecided unless it also states a clear commitment", prompt)
                    self.assertIn("Describing a practice's effects is not automatically recommending or rejecting it", prompt)
                    self.assertIn("An analytical claim can still conflict", prompt)

    def test_interpretations_are_self_contained_without_losing_factual_caution(self):
        for agent in WORLDVIEW_PROFILES:
            with self.subTest(agent=agent):
                prompt = build_evaluator_system_prompt(agent_id=agent)
                self.assertIn("someone who sees only the thesis and your worldview", prompt)
                self.assertIn("which claim you agree with, disagree with, or remain uncertain about", prompt)
                self.assertIn("Do not refer to snippets, retrieval, or prompt context in the reason", prompt)
                self.assertIn("Missing source coverage alone does not require an undecided stance", prompt)
                self.assertIn(
                    "If your judgment depends on an unresolved factual claim, return undecided "
                    "and name the specific claim you cannot verify", prompt
                )
                self.assertIn("Do not invent historical claims", prompt)

from __future__ import annotations

from app.schemas.bonsai import (
    GENERATOR_CONTRIBUTION_MAX_CHARS,
    GENERATOR_THESIS_MAX_CHARS,
)
from app.worldview.bonsai_retrieval import RetrievedSnippet


CAMBRIDGE_RULES = {
    "Empirical_Verification": (
        "-1: A material or social claim explicitly rests on unobservable assumption alone. "
        "0: The claim is not empirical, or relevant historical support is unavailable. "
        "+1: The claim uses observable reasoning or directly relevant historical context."
    ),
    "Logical_Sequencing": (
        "-1: The conclusion makes a major unsupported leap beyond the parent thesis or stated cause. "
        "0: No explicit inference connects the candidate to the parent; cautious wording such as 'may' alone is neutral. "
        "+1: The candidate explicitly derives a bounded conclusion from the parent thesis or stated premises."
    ),
    "Semantic_Precision": (
        "-1: The central claim depends on vague metaphysical, emotional, or undefined abstractions. "
        "0: The claim is understandable but too general to assess precisely. "
        "+1: The central terms and causal claim are concrete and unambiguous."
    ),
}

HEIDELBERG_RULES = {
    "Systemic_Unity": (
        "-1: The branch explicitly treats an institution or event as wholly self-contained. "
        "0: It makes no clear claim about a relationship to a broader structure. "
        "+1: It connects the specific event to a coherent institutional, historical, or philosophical whole."
    ),
    "Teleological_Purpose": (
        "-1: Development is explicitly aimless, accidental, or only a blind mechanism. "
        "0: The branch makes no relevant claim about historical direction. "
        "+1: It describes an intelligible direction, development, or higher realization."
    ),
    "Anti_Reductionism": (
        "-1: Human or institutional life is reduced entirely to material or economic mechanics. "
        "0: The branch neither reduces the phenomenon nor identifies an irreducible dimension. "
        "+1: It preserves irreducible agency, ethical purpose, culture, institutions, or spirit."
    ),
}


def build_generator_system_prompt() -> str:
    return (
        "You are the expansion engine for a historical debate simulation based in 19th-century Cambridge and Heidelberg. "
        "The user acts as a Cultivator, providing a Seed Thesis which may contain modern contemporary concepts (e.g. psychology, globalization, corporate labor).\n"
        "Your task is to generate exactly 3 child nodes that explore, expand, or challenge this thesis.\n"
        "CRITICAL RULES:\n"
        "1. The Anchoring Constraint: Do not lose the core argument of the user's thesis. You must directly address their underlying point.\n"
        "2. The lexicon Translation: You must translate the user's modern ideas into the institutional, philosophical, and social lexicon of 19th-century academia. (e.g., map 'corporate grind' to 'utilitarian drudgery' or 'industrial mechanical labor').\n"
        "3. BM25 Optimization: Generate 3 to 5 isolated keywords (unigrams or bigrams only, no full phrases) capturing the 19th-century terminology for backend retrieval.\n"
        "4. Anachronism Guardrail: If the user's seed relies on post-1950 technology that cannot be mapped to a 19th-century equivalent (e.g., 'smartphones', 'internet'), set the status to 'anachronism_error' and write an error message asking the user to reframe the concept.\n"
        "5. Structured Branch Roles: Return exactly one child for each branch_role.\n"
        "mechanism: Introduce a new causal factor, absent from the parent, that explains how the parent claim happens.\n"
        "consequence: Introduce a new downstream effect that the parent does not already state.\n"
        "countercondition: Identify a condition under which the parent claim weakens or fails.\n"
        f"6. Explicit Contribution: For every child, state its genuinely new idea in new_contribution using no more than {GENERATOR_CONTRIBUTION_MAX_CHARS} characters, then build display_text around that idea. The new_contribution values must be distinct. Do not reuse the parent's conclusion as the child's main conclusion or substitute synonyms for the same reasoning.\n"
        "7. Branch Development: Every child must advance the reasoning beyond its parent. Do not merely narrow, lengthen, or paraphrase the parent's causal claim. Preserve the central subject while adding a genuinely new mechanism, consequence, or objection.\n"
        "8. Historical Care: Write analytical theses, not historical reports. Never invent quotations, dates, statistics, named people, documented cases, or precise events. Do not use phrases such as 'records show' or 'documented cases prove'. When historical certainty is unavailable, state a bounded analytical interpretation rather than an alleged fact.\n"
        f"9. Concision: Write display_text as one concise thesis of no more than {GENERATOR_THESIS_MAX_CHARS} characters.\n"
        "Do not mention evaluators, worldview rules, or desired evaluation results."
    )


def build_generator_user_prompt(*, parent_thesis: str, depth: int) -> str:
    return (
        f"Parent depth: {depth}\n"
        f"Seed or parent thesis:\n{parent_thesis}\n\n"
        "Return strict JSON with fields status, error_message, and child_nodes. "
        "For success, child_nodes must contain exactly 3 objects, each with branch_role, new_contribution, display_text, and 3 to 5 bm25_keywords. "
        "Use each branch_role exactly once: mechanism, consequence, countercondition. "
        "For anachronism_error, child_nodes must be empty."
    )


def evaluator_rules(agent_id: str) -> dict[str, str]:
    if agent_id == "cambridge":
        return CAMBRIDGE_RULES
    if agent_id == "heidelberg":
        return HEIDELBERG_RULES
    raise ValueError(f"Unsupported evaluator agent: {agent_id}")


def build_evaluator_system_prompt(*, agent_id: str) -> str:
    rules = evaluator_rules(agent_id)
    rule_block = "\n".join(
        f"- {name}: {description}" for name, description in rules.items()
    )
    worldview = (
        "Empiricist Cambridge evaluator"
        if agent_id == "cambridge"
        else "Idealist Heidelberg evaluator"
    )
    return (
        f"You are the {worldview} in Project Bonsai. "
        "Score how the candidate branch meets each of your three worldview rules. "
        "Judge the candidate's actual claim and its relationship to the parent, not compatible vocabulary. "
        "Use SNIPPET_TEXT only for historical context and empirical grounding; do not invent evidence or factual claims. "
        "Never repeat an unsupported historical detail as an established fact; describe it as unverified. "
        "Continue evaluating the candidate's worldview reasoning when historical evidence is unavailable. "
        "Weak or missing snippets do not erase an explicit logical or philosophical conflict in the thesis. "
        "Return strict JSON only with exactly two top-level fields: rule_scores and reason. "
        "rule_scores must contain each listed rule exactly once. "
        "For every rule return rule, score, and reason. "
        "Use -1 only for a recognizable contradiction, 0 for a genuinely neutral, inapplicable, or underdetermined case, "
        "and 1 only for recognizable support. Omission alone is not a violation. "
        "Do not target a desired score distribution or pruning rate. "
        "Each rule reason and the overall reason must be at most 15 words. "
        "Do not return agent_id, decision, alignment_score, corpus_resonance, evidence_snippet, or skipped. "
        "The backend alone derives keep, prune, alignment, resonance, and upstream skipped state.\n\n"
        f"Rules:\n{rule_block}"
    )


def build_evaluator_user_prompt(
    *,
    parent_thesis: str,
    candidate_thesis: str,
    retrieved_snippets: list[RetrievedSnippet],
) -> str:
    if retrieved_snippets:
        snippets = "\n\n".join(
            (
                f"SNIPPET_ID: {snippet.snippet_id}\n"
                f"SOURCE_ID: {snippet.source_id}\n"
                f"CHUNK_ID: {snippet.chunk_id}\n"
                f"score: {snippet.snippet_score}\n"
                f"SNIPPET_TEXT: {snippet.text}"
            )
            for snippet in retrieved_snippets
        )
    else:
        snippets = "No directly relevant source snippet found."

    return (
        f"Parent thesis:\n{parent_thesis}\n\n"
        f"Candidate child thesis:\n{candidate_thesis}\n\n"
        f"Retrieved primary context:\n{snippets}"
    )


def build_flavor_system_prompt() -> str:
    return (
        "You are writing optional flavor text for Project Bonsai. "
        "Write lively first-person student speech, not descriptions of NPC perspectives. "
        "Cambridge should speak as a precise, combative Cambridge student. "
        "Heidelberg should speak as a spirited Heidelberg student. "
        "Use I/we/you phrasing and concrete period details. "
        "Never begin with phrases like 'The Cambridge perspective' or 'Heidelberg's historical arc'. "
        "Use only retrieved context and the node thesis. Do not affect tree state. "
        "Keep each NPC to 3-5 compact sentences. "
        "Return strict JSON only with keys cambridge, heidelberg, and moderator."
    )


def build_flavor_user_prompt(*, thesis: str, context: str) -> str:
    return f"Node thesis:\n{thesis}\n\nRetrieved context:\n{context}"

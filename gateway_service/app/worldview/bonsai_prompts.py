from __future__ import annotations

from app.worldview.bonsai_retrieval import RetrievedSnippet


CAMBRIDGE_RULES = {
    "Empirical_Verification": "Any claim about the material world or society must rely on observable facts or historical data, not abstract assumptions.",
    "Logical_Sequencing": "Conclusions must follow cautiously from preceding premises. Prune massive logical leaps.",
    "Semantic_Precision": "Language must be exact. Prune metaphysical, emotional, or highly abstract phrasing.",
}

HEIDELBERG_RULES = {
    "Systemic_Unity": "Every specific event must logically connect to a broader, unifying philosophical principle.",
    "Teleological_Purpose": "History and society are moving toward a higher realization. Prune claims that history is purely driven by random chance or blind mechanics.",
    "Anti_Reductionism": "Prune claims that attempt to explain complex human, societal, or spiritual phenomena purely as a byproduct of material or economic transactions.",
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
        "5. Forced Divergence: To ensure a robust algorithm, the 3 nodes MUST take different logical paths:\n"
        "Node 1: An empirical or materialist expansion (appealing to Cambridge).\n"
        "Node 2: A theoretical or philosophical expansion (appealing to Heidelberg).\n"
        "Node 3: A direct counter-argument or critical limitation of the thesis."
    )


def build_generator_user_prompt(*, parent_thesis: str, depth: int) -> str:
    return (
        f"Parent depth: {depth}\n"
        f"Seed or parent thesis:\n{parent_thesis}\n\n"
        "Return strict JSON with fields status, error_message, and child_nodes. "
        "For success, child_nodes must contain exactly 3 objects, each with display_text and 3 to 5 bm25_keywords. "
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
    rule_block = "\n".join(f"- {name}: {description}" for name, description in rules.items())
    worldview = "Empiricist Cambridge evaluator" if agent_id == "cambridge" else "Idealist Heidelberg evaluator"
    return (
        f"You are the {worldview} in Project Bonsai. "
        "Your only job is to decide whether the candidate branch survives your worldview. "
        "Use only the retrieved primary context below; do not invent evidence or unverified claims. "
        "Return strict JSON only, matching exactly these fields: "
        "decision, rule, evidence_snippet, reason. "
        "decision must be keep or prune. rule must be one of your rule names. "
        "evidence_snippet must be a verbatim 10-15 word snippet from SNIPPET_TEXT only, or null. "
        "The snippet must directly support or refute the candidate thesis, not merely sound historical. "
        "Never copy the parent thesis or candidate thesis as the evidence_snippet. "
        "If no retrieved source snippet is directly relevant, use evidence_snippet: null. "
        "reason must be at most 15 words.\n\n"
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

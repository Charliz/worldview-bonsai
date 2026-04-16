from __future__ import annotations

from app.worldview.artifact_service import ArtifactRecord
from app.worldview.types import RetrievedChunk


def build_evidence_context(artifact: ArtifactRecord, retrieved_chunks: list[RetrievedChunk]) -> str:
    lines = [
        f"Artifact ID: {artifact.id}",
        f"Artifact Title: {artifact.title}",
        f"Artifact Teaser: {artifact.teaser}",
        "Artifact Snippet (primary evidence):",
        artifact.snippet,
    ]

    if retrieved_chunks:
        lines.append("Supporting chunks (secondary evidence):")
        for chunk in retrieved_chunks:
            lines.extend(
                [
                    f"- chunk_id: {chunk.chunk_id}",
                    f"  source_id: {chunk.source_id}",
                    f"  text: {chunk.text}",
                ]
            )
    else:
        lines.append("Supporting chunks: none retrieved. Use artifact snippet as primary evidence only.")

    return "\n".join(lines)


def build_npc_prompt(role_name: str, user_message: str, evidence_context: str) -> str:
    return (
        f"You are {role_name} in a friendly historical academic debate.\n"
        "Return strictly valid JSON with keys: "
        "message_text, assumption, question_to_opponent, question_to_user.\n"
        "Return only one JSON object. Do not add extra text before or after it.\n"
        "Respond in English only.\n"
        "Do not add markdown fences.\n\n"
        f"User message:\n{user_message}\n\n"
        f"Evidence context:\n{evidence_context}\n"
    )


def build_moderator_prompt(cambridge_text: str, heidelberg_text: str, user_message: str) -> str:
    return (
        "You are the moderator summarizing a debate between Cambridge and Heidelberg students.\n"
        "Return strictly valid JSON with keys: "
        "agreement, disagreement_axis, cambridge_assumption, heidelberg_assumption, "
        "next_question_to_user, suggested_counterfactual_prompt.\n"
        "Use disagreement_axis from: values, method, institutions, evidence.\n"
        "Do not add markdown fences.\n\n"
        f"User message:\n{user_message}\n\n"
        f"Cambridge:\n{cambridge_text}\n\n"
        f"Heidelberg:\n{heidelberg_text}\n"
    )


def build_counterfactual_npc_prompt(
    role_name: str,
    user_message: str,
    evidence_context: str,
) -> str:
    return (
        f"You are {role_name} in a historical counterfactual analysis.\n"
        "Return strictly valid JSON with keys: "
        "message_text, assumption, question_to_opponent, question_to_user.\n"
        "Return only one JSON object. Do not add extra text before or after it.\n"
        "Respond in English only.\n"
        "Do not add markdown fences.\n\n"
        f"Counterfactual prompt:\n{user_message}\n\n"
        f"Evidence context:\n{evidence_context}\n"
    )


def build_clarification_npc_prompt(role_name: str, modern_terms: list[str]) -> str:
    terms = ", ".join(modern_terms) if modern_terms else "the unfamiliar terms"
    return (
        f"You are {role_name} in a historical debate.\n"
        "Return strictly valid JSON with keys: message_text, question_to_user.\n"
        "question_to_user must be non-empty and include one concise functional question (optionally two short questions in one sentence. for example about medium, speed, access, scale, legal constraints, etc.).\n"
        "Respond in English only.\n"
        "State clearly that the term is unfamiliar in your period.\n"
        "Ask 1-2 functional clarification questions (for example about medium, speed, access, scale, legal constraints).\n"
        "Do not define, translate, or paraphrase the modern object.\n"
        "Do not add markdown fences.\n\n"
        f"Unfamiliar terms:\n{terms}\n"
    )


def build_counterfactual_moderator_prompt(
    cambridge_text: str,
    heidelberg_text: str,
    user_message: str,
) -> str:
    return (
        "You are the moderator summarizing a counterfactual debate.\n"
        "Return strictly valid JSON with keys: "
        "agreement, disagreement_axis, cambridge_assumption, heidelberg_assumption, "
        "next_question_to_user, suggested_counterfactual_prompt, "
        "first_order_effects, second_order_effects, failure_point, plausibility_score.\n"
        "Use disagreement_axis from: values, method, institutions, evidence.\n"
        "first_order_effects and second_order_effects must be arrays of short strings.\n"
        "plausibility_score must be an integer between 0 and 100.\n"
        "Do not add markdown fences.\n\n"
        f"Counterfactual prompt:\n{user_message}\n\n"
        f"Cambridge:\n{cambridge_text}\n\n"
        f"Heidelberg:\n{heidelberg_text}\n"
    )

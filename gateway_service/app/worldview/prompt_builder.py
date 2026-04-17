from __future__ import annotations

from app.worldview.artifact_service import ArtifactRecord
from app.worldview.config_loader import load_prompt_profiles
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


def _npc_profile_key(role_name: str) -> str:
    lower = role_name.lower()
    if "cambridge" in lower:
        return "cambridge"
    if "heidelberg" in lower:
        return "heidelberg"
    return "cambridge"


def _npc_prompt_head(role_name: str) -> str:
    profiles = load_prompt_profiles()
    key = _npc_profile_key(role_name)
    profile = profiles.get(key, {})
    shared_rules = str(profiles.get("shared_response_rules", "")).strip()
    global_voice = str(profiles.get("voice_protocol", "")).strip()
    role_voice = str(profile.get("voice_protocol", "")).strip()
    layer_1 = str(profile.get("layer_1_priors", "")).strip()
    layer_2 = str(profile.get("layer_2_context", "")).strip()
    return "\n\n".join(
        part
        for part in [layer_1, layer_2, global_voice, role_voice, shared_rules]
        if part
    )


def _counterfactual_rules_block() -> str:
    profiles = load_prompt_profiles()
    return str(profiles.get("counterfactual_response_rules", "")).strip()


def _moderator_prompt_head() -> str:
    profile = load_prompt_profiles().get("moderator", {})
    parts = [
        profile.get("layer_1_role", ""),
        profile.get("layer_2_attention", ""),
        profile.get("layer_3_protocol", ""),
        profile.get("required_fields", ""),
        profile.get("field_guidance", ""),
        profile.get("additional_rules", ""),
    ]
    return "\n\n".join(str(part).strip() for part in parts if str(part).strip())


def build_npc_prompt(role_name: str, user_message: str, evidence_context: str) -> str:
    return (
        f"You are {role_name} in a friendly historical academic debate.\n\n"
        f"{_npc_prompt_head(role_name)}\n\n"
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
        "You are the moderator summarizing a debate between Cambridge and Heidelberg students.\n\n"
        f"{_moderator_prompt_head()}\n\n"
        "Return strictly valid JSON with keys: "
        "agreement, disagreement_axis, cambridge_assumption, heidelberg_assumption, "
        "next_question_to_user, suggested_counterfactual_prompt.\n"
        "Use disagreement_axis from: values, method, institutions, evidence, emphasis.\n"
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
    counterfactual_rules = _counterfactual_rules_block()
    return (
        f"You are {role_name} in a historical counterfactual analysis.\n\n"
        f"{_npc_prompt_head(role_name)}\n\n"
        f"{counterfactual_rules}\n\n"
        "Return strictly valid JSON with keys: "
        "message_text, assumption, question_to_opponent, question_to_user.\n"
        "message_text must contain explicit counterfactual effects and a challenge to opponent.\n"
        "Return only one JSON object. Do not add extra text before or after it.\n"
        "Respond in English only.\n"
        "If modern terms are unfamiliar in your period, do not pretend to understand them.\n"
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
        "You are the moderator summarizing a counterfactual debate.\n\n"
        f"{_moderator_prompt_head()}\n\n"
        "Return strictly valid JSON with keys: "
        "agreement, disagreement_axis, cambridge_assumption, heidelberg_assumption, "
        "next_question_to_user, suggested_counterfactual_prompt, "
        "first_order_effects, second_order_effects, failure_point, plausibility_score.\n"
        "Use disagreement_axis from: values, method, institutions, evidence, emphasis.\n"
        "first_order_effects and second_order_effects must be arrays of short strings.\n"
        "plausibility_score must be an integer between 0 and 100.\n"
        "Do not add markdown fences.\n\n"
        f"Counterfactual prompt:\n{user_message}\n\n"
        f"Cambridge:\n{cambridge_text}\n\n"
        f"Heidelberg:\n{heidelberg_text}\n"
    )

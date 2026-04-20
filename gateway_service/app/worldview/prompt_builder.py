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


def _npc_prompt_head(prompt_profile_key: str) -> str:
    profiles = load_prompt_profiles()
    profile = profiles.get(prompt_profile_key, {})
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


def build_npc_prompt(
    role_name: str,
    prompt_profile_key: str,
    user_message: str,
    evidence_context: str,
    dialogue_history: str | None = None,
) -> str:
    history_block = ""
    if dialogue_history and dialogue_history.strip():
        history_block = f"Recent dialogue history:\n{dialogue_history.strip()}\n\n"
    reply_target_block = ""
    if dialogue_history and dialogue_history.strip():
        last_turn = dialogue_history.strip().split("\n\n")[-1]
        reply_target_block = (
            "Previous turn to answer or challenge first:\n"
            f"{last_turn}\n\n"
        )
    return (
        f"You are {role_name} in a friendly historical academic debate.\n\n"
        f"{_npc_prompt_head(prompt_profile_key)}\n\n"
        "Return strictly valid JSON with key: message_text.\n"
        f"{history_block}"
        f"{reply_target_block}"
        f"User message:\n{user_message}\n\n"
        f"Evidence context:\n{evidence_context}\n"
    )


def build_moderator_prompt(npc_turns: list[tuple[str, str]], user_message: str) -> str:
    turns_block = "\n\n".join(f"{name}:\n{text}" for name, text in npc_turns)
    return (
        "You are the moderator summarizing a debate between historical student participants.\n\n"
        f"{_moderator_prompt_head()}\n\n"
        "Return strictly valid JSON with keys: "
        "agreement, disagreement_axis, npc_assumptions, next_question_to_user, suggested_counterfactual_prompt.\n"
        "Use disagreement_axis from: values, method, institutions, evidence, emphasis.\n"
        f"User message:\n{user_message}\n\n"
        f"Participants:\n{turns_block}\n"
    )


def build_counterfactual_npc_prompt(
    role_name: str,
    prompt_profile_key: str,
    user_message: str,
    evidence_context: str,
    dialogue_history: str | None = None,
) -> str:
    counterfactual_rules = _counterfactual_rules_block()
    history_block = ""
    if dialogue_history and dialogue_history.strip():
        history_block = f"Recent dialogue history:\n{dialogue_history.strip()}\n\n"
    reply_target_block = ""
    if dialogue_history and dialogue_history.strip():
        last_turn = dialogue_history.strip().split("\n\n")[-1]
        reply_target_block = (
            "Previous turn to answer or challenge first:\n"
            f"{last_turn}\n\n"
        )
    return (
        f"You are {role_name} in a historical counterfactual analysis.\n\n"
        f"{_npc_prompt_head(prompt_profile_key)}\n\n"
        f"{counterfactual_rules}\n\n"
        "Return strictly valid JSON with key: message_text.\n"
        "message_text must contain explicit counterfactual effects and a direct reply to the opponent when prior turns exist.\n"
        "If modern terms are unfamiliar in your period, do not pretend to understand them.\n"
        f"{history_block}"
        f"{reply_target_block}"
        f"Counterfactual prompt:\n{user_message}\n\n"
        f"Evidence context:\n{evidence_context}\n"
    )


def build_clarification_npc_prompt(role_name: str, prompt_profile_key: str, modern_terms: list[str]) -> str:
    terms = ", ".join(modern_terms) if modern_terms else "the unfamiliar terms"
    return (
        f"You are {role_name} in a historical debate.\n"
        f"{_npc_prompt_head(prompt_profile_key)}\n"
        "Return strictly valid JSON with key: message_text.\n"
        "State clearly that the term is unfamiliar to you.\n"
        "Ask 1-2 functional clarification questions in message_text (for example about medium, speed, access, scale, legal constraints).\n"
        "Do not define, translate, or paraphrase the modern object.\n"
        f"Unfamiliar terms:\n{terms}\n"
    )


def build_counterfactual_moderator_prompt(
    npc_turns: list[tuple[str, str]],
    user_message: str,
) -> str:
    turns_block = "\n\n".join(f"{name}:\n{text}" for name, text in npc_turns)
    return (
        "You are the moderator summarizing a counterfactual debate.\n\n"
        f"{_moderator_prompt_head()}\n\n"
        "Return strictly valid JSON with keys: "
        "agreement, disagreement_axis, npc_assumptions, next_question_to_user, suggested_counterfactual_prompt, "
        "first_order_effects, second_order_effects, failure_point, plausibility_score.\n"
        "Use disagreement_axis from: values, method, institutions, evidence, emphasis.\n"
        "first_order_effects and second_order_effects must be arrays of short strings.\n"
        "plausibility_score must be an integer between 0 and 100.\n"
        f"Counterfactual prompt:\n{user_message}\n\n"
        f"Participants:\n{turns_block}\n"
    )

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


def _turn_role_block(turn_role: str) -> str:
    if turn_role == "opening_first":
        return (
            "TURN ROLE: opening_first\n"
            "- You are opening a fresh debate round from the user's opening prompt.\n"
            "- Address the user's opening prompt directly in the first sentence by stating your own position plainly.\n"
            "- Do not assign the user a name, title, biography, institution, or prior acquaintance unless explicitly provided.\n"
            "- Do not refer to any prior opponent claim, prior question, or prior exchange.\n"
            "- Do not use second-person corrective openings such as 'you overlook', 'you mistake', 'you forget', or similar constructions.\n"
        )
    if turn_role == "continuing_first":
        return (
            "TURN ROLE: continuing_first\n"
            "- You are continuing the debate.\n"
            "- In the first sentence, respond directly to one specific claim from the opponent's most recent turn.\n"
            "- Vary your opening wording; do not keep starting turns the same way.\n"
            "- Do not merely restate your earlier position in different words.\n"
            "- After answering that claim, add one new argument, refinement, or concession.\n"
            "- Treat the user's latest prompt as the topic pressure, but answer the opponent first.\n"
        )
    if turn_role == "reply":
        return (
            "TURN ROLE: reply\n"
            "- You are the replying speaker in this round.\n"
            "- In the first sentence, answer or challenge one specific claim from the immediately preceding turn.\n"
            "- Vary your opening wording; do not copy the same opening phrase used earlier in the debate.\n"
            "- Do not give a detached parallel speech; stay in direct engagement with that claim.\n"
            "- After answering that claim, add at most one new argument or distinction.\n"
        )
    if turn_role == "counterfactual_first":
        return (
            "TURN ROLE: counterfactual_first\n"
            "- You are opening a counterfactual round from the user's hypothetical.\n"
            "- Open by giving your judgment on the hypothetical from your own institutional worldview.\n"
            "- Vary your opening wording. Do not mirror the previous speaker’s opening structure or mechanically restate the user’s prompt.\n"
            "- Do not answer the previous opponent turn before answering the counterfactual.\n"
            "- Keep the turn to: direct judgment, one immediate consequence, one deeper institutional implication.\n"
            "- Use prior debate history only after your direct answer, to sharpen contrast when useful.\n"
        )
    if turn_role == "counterfactual_reply":
        return (
            "TURN ROLE: counterfactual_reply\n"
            "- You are replying in a counterfactual round.\n"
            "- Open by answering the user's counterfactual directly from your own institutional worldview.\n"
            "- Vary your opening wording. Do not mirror the previous speaker’s opening structure or mechanically restate the user’s prompt.\n"
            "- Then engage one concrete claim from the immediately preceding speaker's interpretation of the counterfactual.\n"
            "- Keep the turn to: direct judgment, one response to the previous speaker, one consequence.\n"
            "- Do not let the older debate topic displace the user's hypothetical.\n"
        )
    if turn_role == "clarification":
        return (
            "TURN ROLE: clarification\n"
            "- State clearly that the term is unfamiliar to you.\n"
            "- Ask functional clarification questions only.\n"
            "- Do not define, translate, or paraphrase the modern object.\n"
        )
    return ""


def build_npc_prompt(
    role_name: str,
    prompt_profile_key: str,
    user_message: str,
    evidence_context: str,
    *,
    turn_role: str,
    round_index: int,
    dialogue_history: str | None = None,
    reply_target: str | None = None,
    counterfactual: bool = False,
) -> str:
    history_block = ""
    if dialogue_history and dialogue_history.strip():
        history_block = (
            "Recent dialogue history for continuity and variation:\n"
            f"{dialogue_history.strip()}\n"
            "Use this history to stay responsive, but do not repeat your own recent wording or symbolic cluster unless adding a new angle.\n\n"
        )

    reply_target_block = ""
    if reply_target and reply_target.strip():
        reply_target_block = f"Immediate turn to answer or challenge:\n{reply_target.strip()}\n\n"

    counterfactual_block = ""
    if counterfactual:
        counterfactual_block = f"{_counterfactual_rules_block()}\n\n"

    round_block = f"Round index: {round_index}\n"
    round_guidance = ""
    if round_index > 1:
        round_guidance = (
            "This is a later round in an ongoing debate. "
            "Advance the exchange with one new distinction rather than reopening the debate from the beginning.\n"
        )

    return (
        f"You are {role_name} in a friendly historical academic debate.\n\n"
        f"{_npc_prompt_head(prompt_profile_key)}\n\n"
        f"{_turn_role_block(turn_role)}\n\n"
        f"{counterfactual_block}"
        "Return valid JSON matching the requested schema.\n"
        "Respond in English only.\n"
        f"{round_block}"
        f"{round_guidance}"
        f"{history_block}"
        f"{reply_target_block}"
        "The shared artifact is the object under debate; your native evidence defines your own institutional perspective on the artifact.\n"
        "If the artifact comes from another institution, discuss it as external evidence rather than as your own lived environment.\n"
        f"User prompt:\n{user_message}\n\n"
        f"Evidence context:\n{evidence_context}\n"
    )


def build_moderator_prompt(npc_turns: list[tuple[str, str, str]], user_message: str, *, counterfactual: bool = False) -> str:
    turns_block = "\n\n".join(f"{npc_id} ({display_name}):\n{text}" for npc_id, display_name, text in npc_turns)
    if counterfactual:
        required = (
            "Return valid JSON matching the requested schema.\n"
            "Use disagreement_axis from: values, method, institutions, evidence, emphasis.\n"
            "npc_assumptions must use npc_id keys exactly as shown in Participants.\n"
            "agreement must be one short sentence, or exactly \"No substantive agreement.\".\n"
            "first_order_effects must be exactly 2 short strings.\n"
            "second_order_effects must be exactly 1 short string.\n"
            "failure_point must be one short string.\n"
            "plausibility_score must be an integer between 0 and 100.\n"
            "For completed counterfactual rounds, do not return null or empty arrays for agreement, first_order_effects, second_order_effects, failure_point, or plausibility_score.\n"
        )
        heading = "You are the moderator summarizing a counterfactual debate."
    else:
        required = (
            "Return valid JSON matching the requested schema.\n"
            "Use disagreement_axis from: values, method, institutions, evidence, emphasis.\n"
            "npc_assumptions must use npc_id keys exactly as shown in Participants.\n"
        )
        heading = "You are the moderator summarizing a debate between historical student participants."
    return (
        f"{heading}\n\n"
        f"{_moderator_prompt_head()}\n\n"
        f"{required}"
        f"User message:\n{user_message}\n\n"
        f"Participants:\n{turns_block}\n"
    )


def build_clarification_npc_prompt(role_name: str, prompt_profile_key: str, modern_terms: list[str]) -> str:
    terms = ", ".join(modern_terms) if modern_terms else "the unfamiliar terms"
    return (
        f"You are {role_name} in a historical debate.\n\n"
        f"{_npc_prompt_head(prompt_profile_key)}\n\n"
        f"{_turn_role_block('clarification')}\n\n"
        "Return valid JSON matching the requested schema.\n"
        "Include at least one direct functional clarification question in your turn.\n"
        f"Unfamiliar terms:\n{terms}\n"
    )

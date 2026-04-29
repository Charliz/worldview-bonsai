from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from app.schemas.worldview import (
    ArenaAction,
    ArenaRespondResponse,
    EvidenceRef,
    ModeratorPayload,
    NPCTurnPayload,
    NPCPayload,
    StyleDriftPayload,
    ThreadStatus,
)
from app.worldview.artifact_service import ArtifactRecord
from app.worldview.config_loader import load_prompt_profiles, load_retrieval_config
from app.worldview.llm_client import extract_json_object, generate_text
from app.worldview.npc_registry import NPCProfile, get_npc_registry
from app.worldview.prompt_builder import (
    build_clarification_npc_prompt,
    build_evidence_context,
    build_moderator_prompt,
    build_npc_prompt,
)
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore
from app.worldview.state.counterfactual_state import counterfactual_state_store
from app.worldview.state.dialogue_state import DialogueTurn, dialogue_state_store
from app.worldview.state.thread_state import DebateThreadState, thread_state_store
from app.worldview.style_drift import compute_style_drift, detect_modern_leaks
from app.worldview.types import RetrievedChunk
from fastapi import HTTPException

logger = logging.getLogger(__name__)

_RETRIEVAL_STOPWORDS = {
    "about",
    "after",
    "basis",
    "before",
    "could",
    "from",
    "have",
    "into",
    "that",
    "their",
    "there",
    "this",
    "what",
    "when",
    "where",
    "with",
    "would",
}


@dataclass(frozen=True)
class RetrievalIntent:
    query: str


def _json_schema_response_format(*, name: str, schema: dict) -> dict:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": name,
            "strict": True,
            "schema": schema,
        },
    }


def _npc_turn_response_format() -> dict:
    return _json_schema_response_format(
        name="npc_turn",
        schema={
            "type": "object",
            "properties": {
                "message_text": {"type": "string", "minLength": 1},
            },
            "required": ["message_text"],
            "additionalProperties": False,
        },
    )


def _moderator_response_format() -> dict:
    return {"type": "json_object"}


def _moderator_counterfactual_response_format(npc_ids: list[str]) -> dict:
    return _json_schema_response_format(
        name="counterfactual_moderator",
        schema={
            "type": "object",
            "properties": {
                "agreement": {"type": "string", "minLength": 1},
                "disagreement_axis": {
                    "type": "string",
                    "enum": ["values", "method", "institutions", "evidence", "emphasis"],
                },
                "npc_assumptions": {
                    "type": "object",
                    "properties": {
                        npc_id: {"type": "string", "minLength": 1}
                        for npc_id in npc_ids
                    },
                    "required": npc_ids,
                    "additionalProperties": False,
                },
                "next_question_to_user": {"type": "string", "minLength": 1},
                "suggested_counterfactual_prompt": {"type": "string", "minLength": 1},
                "first_order_effects": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "minItems": 2,
                    "maxItems": 2,
                },
                "second_order_effects": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "minItems": 1,
                    "maxItems": 1,
                },
                "failure_point": {"type": "string", "minLength": 1},
                "plausibility_score": {"type": "integer", "minimum": 0, "maximum": 100},
            },
            "required": [
                "agreement",
                "disagreement_axis",
                "npc_assumptions",
                "next_question_to_user",
                "suggested_counterfactual_prompt",
                "first_order_effects",
                "second_order_effects",
                "failure_point",
                "plausibility_score",
            ],
            "additionalProperties": False,
        },
    )


class ArenaService:
    def __init__(self) -> None:
        self.retrieval_store = KeywordRetrievalStore()
        self.dialogue_window_turns = 6

    @staticmethod
    def _select_npc_profiles(*, session_npc_ids: list[str]) -> list[NPCProfile]:
        registry = get_npc_registry()
        return [registry.get(npc_id) for npc_id in session_npc_ids]

    def _select_exactly_two_npc_profiles(self, *, session_npc_ids: list[str]) -> list[NPCProfile]:
        selected = self._select_npc_profiles(session_npc_ids=session_npc_ids)
        if len(selected) != 2:
            raise ValueError("Exactly 2 active NPCs are required.")
        return selected

    @staticmethod
    def _to_turn_payload(npc: NPCProfile, payload: NPCPayload) -> NPCTurnPayload:
        return NPCTurnPayload(
            npc_id=npc.npc_id,
            display_name=npc.display_name,
            pack_id=npc.pack_id,
            message_text=payload.message_text,
            evidence=payload.evidence,
            style_drift=payload.style_drift,
        )

    @staticmethod
    def _format_turn(turn: DialogueTurn) -> str:
        return f"{turn.display_name} ({turn.npc_id}):\n{turn.message_text}"

    def _format_dialogue_history(self, turns: list[DialogueTurn]) -> str:
        if not turns:
            return ""
        return "\n\n".join(self._format_turn(turn) for turn in turns if turn.message_text.strip())

    @staticmethod
    def _build_retrieval_query(artifact: ArtifactRecord, user_message: str) -> str:
        return " ".join([artifact.title, artifact.teaser, " ".join(artifact.tags), user_message]).strip()

    @staticmethod
    def _meaningful_terms(text: str, *, limit: int = 16) -> list[str]:
        seen: set[str] = set()
        terms: list[str] = []
        for raw in re.findall(r"[A-Za-z][A-Za-z']{3,}", text.lower()):
            word = raw.strip("'")
            if word in _RETRIEVAL_STOPWORDS or word in seen:
                continue
            seen.add(word)
            terms.append(word)
            if len(terms) >= limit:
                break
        return terms

    @staticmethod
    def _npc_profile_retrieval_text(npc: NPCProfile) -> str:
        profile = load_prompt_profiles().get(npc.prompt_profile_key, {})
        if not isinstance(profile, dict):
            return ""
        return " ".join(
            str(profile.get(key, ""))
            for key in ["layer_1_priors", "layer_2_context"]
            if str(profile.get(key, "")).strip()
        )

    def _build_counterfactual_retrieval_intent(
        self,
        artifact: ArtifactRecord,
        user_message: str,
        *,
        npc: NPCProfile,
    ) -> RetrievalIntent:
        profile_terms = self._meaningful_terms(self._npc_profile_retrieval_text(npc), limit=12)
        prompt_terms = self._meaningful_terms(user_message, limit=12)
        query = " ".join(
            [
                user_message,
                artifact.title,
                artifact.teaser,
                " ".join(artifact.tags),
                " ".join(prompt_terms),
                " ".join(profile_terms),
            ]
        ).strip()
        return RetrievalIntent(query=query)

    def _build_retrieval_intent(
        self,
        artifact: ArtifactRecord,
        user_message: str,
        *,
        npc: NPCProfile | None = None,
        counterfactual: bool = False,
    ) -> RetrievalIntent:
        if counterfactual and npc is not None:
            return self._build_counterfactual_retrieval_intent(
                artifact,
                user_message,
                npc=npc,
            )
        return RetrievalIntent(query=self._build_retrieval_query(artifact, user_message))

    def _retrieve_supporting_chunks(
        self,
        artifact: ArtifactRecord,
        user_message: str,
        *,
        target_pack_id: str | None = None,
        target_npc: NPCProfile | None = None,
        counterfactual: bool = False,
    ) -> list[RetrievedChunk]:
        config = load_retrieval_config()
        query = self._build_retrieval_intent(
            artifact,
            user_message,
            npc=target_npc,
            counterfactual=counterfactual,
        ).query
        pack_id = target_pack_id or artifact.pack_id
        try:
            return self.retrieval_store.retrieve(pack_id, query, k=max(2, min(4, config.top_k)))
        except FileNotFoundError:
            return []

    @staticmethod
    def _base_evidence_refs(artifact: ArtifactRecord, chunks: list[RetrievedChunk]) -> list[EvidenceRef]:
        evidence: list[EvidenceRef] = [
            EvidenceRef(
                artifact_id=artifact.id,
                chunk_id=None,
                source_id=artifact.source_id,
                pack_id=artifact.pack_id,
                kind="artifact",
            )
        ]
        for chunk in chunks:
            evidence.append(
                EvidenceRef(
                    artifact_id=None,
                    chunk_id=chunk.chunk_id,
                    source_id=chunk.source_id,
                    pack_id=chunk.pack_id,
                    kind="native_chunk",
                )
            )
        return evidence

    @staticmethod
    def _style_payload(text: str) -> StyleDriftPayload:
        drift = compute_style_drift(text)
        return StyleDriftPayload(
            modern_leak_flags=drift.modern_leak_flags,
            heuristic_score=drift.heuristic_score,
            london_judge_score=drift.london_judge_score,
        )

    async def _generate_npc_payload(
        self,
        *,
        role_name: str,
        prompt_profile_key: str,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
        turn_role: str,
        round_index: int,
        dialogue_history: str | None = None,
        reply_target: str | None = None,
        counterfactual: bool = False,
    ) -> NPCPayload:
        system_prompt = (
            "You are a friendly historical debate participant. "
            "Write concise but vivid academic prose in natural English."
        )
        prompt = build_npc_prompt(
            role_name=role_name,
            prompt_profile_key=prompt_profile_key,
            user_message=user_message,
            evidence_context=evidence_context,
            turn_role=turn_role,
            round_index=round_index,
            dialogue_history=dialogue_history,
            reply_target=reply_target,
            counterfactual=counterfactual,
        )
        raw = await generate_text(
            system_prompt=system_prompt,
            user_prompt=prompt,
            response_format=_npc_turn_response_format(),
        )
        message_text = self._extract_message_text(raw, log_label=f"npc:{role_name}")
        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            style_drift=self._style_payload(message_text),
        )

    async def _generate_clarification_npc_payload(
        self,
        *,
        role_name: str,
        prompt_profile_key: str,
        modern_terms: list[str],
        evidence_refs: list[EvidenceRef],
    ) -> NPCPayload:
        system_prompt = "You are a historical participant handling clarification. Return strict JSON only."
        prompt = build_clarification_npc_prompt(
            role_name=role_name,
            prompt_profile_key=prompt_profile_key,
            modern_terms=modern_terms,
        )
        raw = await generate_text(
            system_prompt=system_prompt,
            user_prompt=prompt,
            response_format=_npc_turn_response_format(),
        )
        message_text = self._extract_message_text(raw, log_label=f"clarification:{role_name}")
        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            style_drift=self._style_payload(message_text),
        )

    async def _generate_best_of_k(
        self,
        *,
        npc: NPCProfile,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
        turn_role: str,
        round_index: int,
        dialogue_history: str | None = None,
        reply_target: str | None = None,
        counterfactual: bool = False,
    ) -> NPCPayload:
        candidates: list[NPCPayload] = []
        for _ in range(max(1, npc.candidate_count)):
            candidate = await self._generate_npc_payload(
                role_name=npc.display_name,
                prompt_profile_key=npc.prompt_profile_key,
                user_message=user_message,
                evidence_context=evidence_context,
                evidence_refs=evidence_refs,
                turn_role=turn_role,
                round_index=round_index,
                dialogue_history=dialogue_history,
                reply_target=reply_target,
                counterfactual=counterfactual,
            )
            candidates.append(candidate)
        candidates.sort(key=lambda item: (item.style_drift.heuristic_score, item.message_text))
        return candidates[0]

    async def _generate_moderator(
        self,
        *,
        npc_turns: list[NPCTurnPayload],
        user_message: str,
        counterfactual: bool,
    ) -> tuple[ModeratorPayload, list[str] | None, list[str] | None, str | None, int | None]:
        system_prompt = "You are a concise moderator returning strict JSON only."
        prompt_turns = [(turn.npc_id, turn.display_name or turn.npc_id, turn.message_text) for turn in npc_turns]
        prompt = build_moderator_prompt(
            npc_turns=prompt_turns,
            user_message=user_message,
            counterfactual=counterfactual,
        )
        raw = await generate_text(
            system_prompt=system_prompt,
            user_prompt=prompt,
            response_format=(
                _moderator_counterfactual_response_format([turn.npc_id for turn in npc_turns])
                if counterfactual
                else _moderator_response_format()
            ),
        )
        parsed = self._extract_structured_json(raw, log_label=f"moderator:{'counterfactual' if counterfactual else 'debate'}")
        if counterfactual:
            self._validate_counterfactual_moderator_payload(
                parsed,
                expected_npc_ids=[turn.npc_id for turn in npc_turns],
            )
        npc_assumptions = {
            key: value
            for key, value in (parsed.get("npc_assumptions") or {}).items()
            if isinstance(key, str) and key.strip() and isinstance(value, str) and value.strip()
        }
        valid_ids = {turn.npc_id for turn in npc_turns}
        npc_assumptions = {
            key: value
            for key, value in npc_assumptions.items()
            if key in valid_ids
        }
        moderator = ModeratorPayload(
            agreement=_clean_opt(parsed.get("agreement")),
            disagreement_axis=_clean_opt(parsed.get("disagreement_axis")),
            npc_assumptions=npc_assumptions,
            next_question_to_user=_clean_opt(parsed.get("next_question_to_user")),
            suggested_counterfactual_prompt=_clean_opt(parsed.get("suggested_counterfactual_prompt")),
        )
        if not counterfactual:
            return moderator, None, None, None, None
        first_order = parsed.get("first_order_effects")
        second_order = parsed.get("second_order_effects")
        if not isinstance(first_order, list):
            first_order = []
        if not isinstance(second_order, list):
            second_order = []
        return (
            moderator,
            [str(item).strip() for item in first_order if isinstance(item, str) and str(item).strip()],
            [str(item).strip() for item in second_order if isinstance(item, str) and str(item).strip()],
            _clean_opt(parsed.get("failure_point")),
            _to_int_range(parsed.get("plausibility_score"), min_value=0, max_value=100),
        )

    @staticmethod
    def _validate_counterfactual_moderator_payload(parsed: dict, *, expected_npc_ids: list[str]) -> None:
        first_order = parsed.get("first_order_effects")
        second_order = parsed.get("second_order_effects")
        assumptions = parsed.get("npc_assumptions")
        required_strings = [
            "agreement",
            "failure_point",
            "next_question_to_user",
            "suggested_counterfactual_prompt",
        ]
        missing_string = any(not isinstance(parsed.get(key), str) or not parsed[key].strip() for key in required_strings)
        valid_effects = (
            isinstance(first_order, list)
            and len([item for item in first_order if isinstance(item, str) and item.strip()]) == 2
            and isinstance(second_order, list)
            and len([item for item in second_order if isinstance(item, str) and item.strip()]) == 1
        )
        valid_score = isinstance(parsed.get("plausibility_score"), int) and 0 <= parsed["plausibility_score"] <= 100
        valid_assumptions = (
            isinstance(assumptions, dict)
            and all(isinstance(assumptions.get(npc_id), str) and assumptions[npc_id].strip() for npc_id in expected_npc_ids)
        )
        if missing_string or not valid_effects or not valid_score or not valid_assumptions:
            logger.warning("worldview_counterfactual_moderator invalid_structured_payload")
            raise HTTPException(status_code=502, detail="Inference service returned invalid structured output")

    def _remaining_rounds(self, state: DebateThreadState) -> int:
        return max(0, state.max_rounds - state.round_index)

    def _remaining_counterfactuals(self, state: DebateThreadState) -> int:
        return max(0, state.max_counterfactuals - state.counterfactuals_used)

    @staticmethod
    def _extract_message_text(raw: str, *, log_label: str) -> str:
        parsed = ArenaService._extract_structured_json(raw, log_label=log_label)
        parsed_message = str(parsed.get("message_text", "")).strip()
        if parsed_message:
            return parsed_message
        logger.warning(
            "worldview_extract_message_text missing_message_text label=%s raw_len=%s",
            log_label,
            len(raw),
        )
        raise HTTPException(status_code=502, detail="Inference service returned invalid structured output")

    @staticmethod
    def _extract_structured_json(raw: str, *, log_label: str) -> dict:
        parsed = extract_json_object(raw)
        if parsed is not None:
            logger.info("worldview_extract_structured_json parsed_json label=%s raw_len=%s", log_label, len(raw))
            return parsed
        if log_label.startswith("moderator:"):
            head_preview = raw[:400].replace("\n", "\\n")
            tail_preview = raw[-400:].replace("\n", "\\n") if len(raw) > 400 else head_preview
            # TODO: Remove these moderator parse-failure diagnostics after the raw output shape is understood.
            logger.warning(
                (
                    "worldview_extract_structured_json invalid_json_moderator "
                    "label=%s raw_len=%s starts_with_brace=%s ends_with_brace=%s "
                    "contains_code_fence=%s contains_message_text_label=%s head_preview=%r tail_preview=%r"
                ),
                log_label,
                len(raw),
                raw.lstrip().startswith("{"),
                raw.rstrip().endswith("}"),
                "```" in raw,
                "message_text:" in raw,
                head_preview,
                tail_preview,
            )
        logger.warning("worldview_extract_structured_json invalid_json label=%s raw_len=%s", log_label, len(raw))
        raise HTTPException(status_code=502, detail="Inference service returned invalid structured output")

    def _build_response(
        self,
        *,
        session_id: str,
        artifact: ArtifactRecord,
        action: ArenaAction,
        state: DebateThreadState,
        needs_clarification: bool,
        npc_turns: list[NPCTurnPayload],
        moderator: ModeratorPayload,
        moderator_translation: str | None = None,
        translated_counterfactual: str | None = None,
        first_order_effects: list[str] | None = None,
        second_order_effects: list[str] | None = None,
        failure_point: str | None = None,
        plausibility_score: int | None = None,
        reset_applied: bool = False,
    ) -> ArenaRespondResponse:
        return ArenaRespondResponse(
            session_id=session_id,
            artifact_id=artifact.id,
            action=action,
            status=state.status,
            round_index=state.round_index,
            max_rounds=state.max_rounds,
            counterfactuals_used=state.counterfactuals_used,
            max_counterfactuals=state.max_counterfactuals,
            remaining_rounds=self._remaining_rounds(state),
            remaining_counterfactuals=self._remaining_counterfactuals(state),
            needs_clarification=needs_clarification,
            moderator_translation=moderator_translation,
            translated_counterfactual=translated_counterfactual,
            npc_turns=npc_turns,
            moderator=moderator,
            first_order_effects=first_order_effects,
            second_order_effects=second_order_effects,
            failure_point=failure_point,
            plausibility_score=plausibility_score,
            reset_applied=reset_applied,
        )

    def _append_history_turn(self, *, session_id: str, artifact_id: str, npc: NPCProfile, payload: NPCPayload) -> DialogueTurn:
        turn = DialogueTurn(
            npc_id=npc.npc_id,
            display_name=npc.display_name,
            message_text=payload.message_text,
        )
        dialogue_state_store.append_turn(session_id=session_id, artifact_id=artifact_id, turn=turn)
        return turn

    def _validate_action(self, *, state: DebateThreadState, action: ArenaAction) -> None:
        if action == ArenaAction.start:
            if state.round_index > 0 and state.status != ThreadStatus.reset:
                raise ValueError("start is only valid for a fresh artifact thread or after reset.")
            return
        if action == ArenaAction.continue_round:
            if state.status != ThreadStatus.awaiting_user:
                raise ValueError("continue is only valid when the debate is awaiting the user.")
            if state.round_index >= state.max_rounds:
                raise ValueError("This debate has reached its round limit.")
            return
        if action == ArenaAction.counterfactual:
            if state.status not in {ThreadStatus.awaiting_user, ThreadStatus.awaiting_clarification}:
                raise ValueError("counterfactual is only valid after the debate has started.")
            if state.status != ThreadStatus.awaiting_clarification and state.counterfactuals_used >= state.max_counterfactuals:
                raise ValueError("No counterfactual interventions remain for this thread.")
            if state.round_index >= state.max_rounds:
                raise ValueError("This debate has reached its round limit.")
            return

    async def _run_clarification_round(
        self,
        *,
        session_id: str,
        artifact: ArtifactRecord,
        npcs: list[NPCProfile],
        state: DebateThreadState,
        action: ArenaAction,
        modern_terms: list[str],
    ) -> ArenaRespondResponse:
        base_evidence = self._base_evidence_refs(artifact, chunks=[])
        npc_turns: list[NPCTurnPayload] = []
        for npc in npcs:
            fallback_message = "This term is unfamiliar in my period. Please describe its practical function."
            try:
                payload = await self._generate_clarification_npc_payload(
                    role_name=npc.display_name,
                    prompt_profile_key=npc.prompt_profile_key,
                    modern_terms=modern_terms,
                    evidence_refs=base_evidence,
                )
            except Exception:
                payload = NPCPayload(
                    message_text=fallback_message,
                    evidence=base_evidence,
                    style_drift=self._style_payload(fallback_message),
                )
            npc_turns.append(self._to_turn_payload(npc, payload))
            self._append_history_turn(session_id=session_id, artifact_id=artifact.id, npc=npc, payload=payload)

        thread_state_store.set_status(state=state, status=ThreadStatus.awaiting_clarification)
        moderator = ModeratorPayload(
            agreement=None,
            disagreement_axis=None,
            npc_assumptions={},
            next_question_to_user="Clarification is required before counterfactual analysis.",
            suggested_counterfactual_prompt=None,
        )
        return self._build_response(
            session_id=session_id,
            artifact=artifact,
            action=action,
            state=state,
            needs_clarification=True,
            npc_turns=npc_turns,
            moderator=moderator,
        )

    async def _run_round(
        self,
        *,
        session_id: str,
        artifact: ArtifactRecord,
        npcs: list[NPCProfile],
        state: DebateThreadState,
        action: ArenaAction,
        prompt_message: str,
        counterfactual: bool,
    ) -> ArenaRespondResponse:
        memory_turns = dialogue_state_store.get_recent_turns(
            session_id=session_id,
            artifact_id=artifact.id,
            limit=self.dialogue_window_turns,
        )
        speaker_a, speaker_b = npcs
        npc_turns: list[NPCTurnPayload] = []

        a_turn_role = "counterfactual_first" if counterfactual else ("opening_first" if not memory_turns else "continuing_first")
        a_reply_target = (
            self._format_turn(memory_turns[-1])
            if memory_turns and a_turn_role == "continuing_first"
            else None
        )
        a_history = "" if a_turn_role == "opening_first" else self._format_dialogue_history(memory_turns)
        a_chunks = self._retrieve_supporting_chunks(
            artifact,
            prompt_message,
            target_pack_id=speaker_a.pack_id,
            target_npc=speaker_a,
            counterfactual=counterfactual,
        )
        a_context = build_evidence_context(artifact, a_chunks)
        a_refs = self._base_evidence_refs(artifact, a_chunks)
        a_payload = await self._generate_best_of_k(
            npc=speaker_a,
            user_message=prompt_message,
            evidence_context=a_context,
            evidence_refs=a_refs,
            turn_role=a_turn_role,
            round_index=state.round_index + 1,
            dialogue_history=a_history,
            reply_target=a_reply_target,
            counterfactual=counterfactual,
        )
        npc_turns.append(self._to_turn_payload(speaker_a, a_payload))
        a_turn = self._append_history_turn(session_id=session_id, artifact_id=artifact.id, npc=speaker_a, payload=a_payload)

        updated_history = dialogue_state_store.get_recent_turns(
            session_id=session_id,
            artifact_id=artifact.id,
            limit=self.dialogue_window_turns,
        )
        b_chunks = self._retrieve_supporting_chunks(
            artifact,
            prompt_message,
            target_pack_id=speaker_b.pack_id,
            target_npc=speaker_b,
            counterfactual=counterfactual,
        )
        b_context = build_evidence_context(artifact, b_chunks)
        b_refs = self._base_evidence_refs(artifact, b_chunks)
        b_payload = await self._generate_best_of_k(
            npc=speaker_b,
            user_message=prompt_message,
            evidence_context=b_context,
            evidence_refs=b_refs,
            turn_role="counterfactual_reply" if counterfactual else "reply",
            round_index=state.round_index + 1,
            dialogue_history=self._format_dialogue_history(updated_history[:-1]),
            reply_target=self._format_turn(a_turn),
            counterfactual=counterfactual,
        )
        npc_turns.append(self._to_turn_payload(speaker_b, b_payload))
        self._append_history_turn(session_id=session_id, artifact_id=artifact.id, npc=speaker_b, payload=b_payload)

        moderator, first_order, second_order, failure_point, plausibility_score = await self._generate_moderator(
            npc_turns=npc_turns,
            user_message=prompt_message,
            counterfactual=counterfactual,
        )

        thread_state_store.complete_round(state=state)
        return self._build_response(
            session_id=session_id,
            artifact=artifact,
            action=action,
            state=state,
            needs_clarification=False,
            npc_turns=npc_turns,
            moderator=moderator,
            first_order_effects=first_order,
            second_order_effects=second_order,
            failure_point=failure_point,
            plausibility_score=plausibility_score,
        )

    async def respond(
        self,
        *,
        session_id: str,
        session_npc_ids: list[str],
        artifact: ArtifactRecord,
        action: ArenaAction,
        user_message: str | None,
    ) -> ArenaRespondResponse:
        npcs = self._select_exactly_two_npc_profiles(session_npc_ids=session_npc_ids)
        state = thread_state_store.get_or_create(
            session_id=session_id,
            artifact_id=artifact.id,
            speaker_order=[npc.npc_id for npc in npcs],
        )

        if action == ArenaAction.reset:
            dialogue_state_store.reset_thread(session_id, artifact.id)
            counterfactual_state_store.reset_thread(session_id, artifact.id)
            state = thread_state_store.reset_thread(
                session_id=session_id,
                artifact_id=artifact.id,
                speaker_order=[npc.npc_id for npc in npcs],
            )
            return self._build_response(
                session_id=session_id,
                artifact=artifact,
                action=action,
                state=state,
                needs_clarification=False,
                npc_turns=[],
                moderator=ModeratorPayload(
                    agreement=None,
                    disagreement_axis=None,
                    npc_assumptions={},
                    next_question_to_user="The debate has been reset. Start a new round with a fresh opening question.",
                    suggested_counterfactual_prompt=None,
                ),
                reset_applied=True,
            )

        self._validate_action(state=state, action=action)

        if action == ArenaAction.start:
            cleaned = (user_message or "").strip()
            thread_state_store.set_status(state=state, status=ThreadStatus.ready)
            thread_state_store.mark_started(state=state, prompt_kind="opening", user_prompt=cleaned)
            return await self._run_round(
                session_id=session_id,
                artifact=artifact,
                npcs=npcs,
                state=state,
                action=action,
                prompt_message=cleaned,
                counterfactual=False,
            )

        if action == ArenaAction.continue_round:
            prompt_message = state.last_user_prompt or f"Continue debating the artifact '{artifact.title}'."
            return await self._run_round(
                session_id=session_id,
                artifact=artifact,
                npcs=npcs,
                state=state,
                action=action,
                prompt_message=prompt_message,
                counterfactual=False,
            )

        cleaned = (user_message or "").strip()
        if state.status != ThreadStatus.awaiting_clarification:
            thread_state_store.consume_counterfactual(state=state, user_prompt=cleaned)

        modern_terms = detect_modern_leaks(cleaned)
        needs_clarification = counterfactual_state_store.should_request_clarification(
            session_id=session_id,
            artifact_id=artifact.id,
            modern_terms_detected=bool(modern_terms),
        )
        if needs_clarification:
            return await self._run_clarification_round(
                session_id=session_id,
                artifact=artifact,
                npcs=npcs,
                state=state,
                action=action,
                modern_terms=modern_terms,
            )

        moderator_translation = None
        translated_counterfactual = None
        prompt_message = cleaned
        if modern_terms:
            translation = "; ".join(
                f"{term}=a functional technology or institution with analogous social effects"
                for term in modern_terms
            )
            moderator_translation = f"Interpretation: treat {translation}."
            translated_counterfactual = moderator_translation
            prompt_message = f"{cleaned}\n\n{moderator_translation}"

        response = await self._run_round(
            session_id=session_id,
            artifact=artifact,
            npcs=npcs,
            state=state,
            action=action,
            prompt_message=prompt_message,
            counterfactual=True,
        )
        response.moderator_translation = moderator_translation
        response.translated_counterfactual = translated_counterfactual
        return response


def _clean_opt(value) -> str | None:
    return str(value).strip() if isinstance(value, str) and value.strip() else None


def _to_int_range(value, *, min_value: int, max_value: int) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return max(min_value, min(max_value, parsed))


arena_service = ArenaService()

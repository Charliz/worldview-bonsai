from __future__ import annotations

import re

from app.schemas.worldview import (
    ArenaRespondResponse,
    ArenaMode,
    EvidenceRef,
    ModeratorPayload,
    NPCTurnPayload,
    NPCPayload,
    StyleDriftPayload,
)
from app.worldview.artifact_service import ArtifactRecord
from app.worldview.config_loader import load_retrieval_config
from app.worldview.llm_client import extract_json_object, generate_text
from app.worldview.npc_registry import NPCProfile, get_npc_registry
from app.worldview.prompt_builder import (
    build_clarification_npc_prompt,
    build_counterfactual_moderator_prompt,
    build_counterfactual_npc_prompt,
    build_evidence_context,
    build_moderator_prompt,
    build_npc_prompt,
)
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore
from app.worldview.state.counterfactual_state import counterfactual_state_store
from app.worldview.state.dialogue_state import DialogueTurn, dialogue_state_store
from app.worldview.style_drift import compute_style_drift, detect_modern_leaks
from app.worldview.types import RetrievedChunk


class ArenaService:
    def __init__(self) -> None:
        self.retrieval_store = KeywordRetrievalStore()
        self.dialogue_window_turns = 6

    @staticmethod
    def _select_npc_profiles(*, session_pack_id: str, artifact_pack_id: str) -> list[NPCProfile]:
        registry = get_npc_registry()
        ordered = [registry.get(npc_id) for npc_id in registry.default_order()]
        if session_pack_id == "both":
            return ordered
        selected = [npc for npc in ordered if npc.pack_id == artifact_pack_id]
        return selected or ordered

    def _select_exactly_two_npc_profiles(self, *, session_pack_id: str, artifact_pack_id: str) -> list[NPCProfile]:
        selected = self._select_npc_profiles(
            session_pack_id=session_pack_id,
            artifact_pack_id=artifact_pack_id,
        )
        if len(selected) != 2:
            raise ValueError(
                f"Exactly 2 active NPCs are required for this mode; got {len(selected)}."
            )
        return selected

    @staticmethod
    def _to_turn_payload(npc: NPCProfile, payload: NPCPayload) -> NPCTurnPayload:
        return NPCTurnPayload(
            npc_id=npc.npc_id,
            display_name=npc.display_name,
            pack_id=npc.pack_id,
            message_text=payload.message_text,
            evidence=payload.evidence,
            assumption=payload.assumption,
            question_to_opponent=payload.question_to_opponent,
            question_to_user=payload.question_to_user,
            style_drift=payload.style_drift,
            stance=payload.stance,
            disagreement_axis=payload.disagreement_axis,
        )

    @staticmethod
    def _format_dialogue_history(turns: list[DialogueTurn]) -> str:
        if not turns:
            return ""
        return "\n\n".join(
            f"{turn.display_name} ({turn.npc_id}):\n{turn.message_text}"
            for turn in turns
            if turn.message_text.strip()
        )

    @staticmethod
    def _build_retrieval_query(artifact: ArtifactRecord, user_message: str) -> str:
        return " ".join([artifact.title, artifact.teaser, " ".join(artifact.tags), user_message]).strip()

    def _retrieve_supporting_chunks(
        self,
        artifact: ArtifactRecord,
        user_message: str,
        *,
        target_pack_id: str | None = None,
    ) -> list[RetrievedChunk]:
        config = load_retrieval_config()
        query = self._build_retrieval_query(artifact, user_message)
        pack_id = target_pack_id or artifact.pack_id

        try:
            return self.retrieval_store.retrieve(pack_id, query, k=max(2, min(4, config.top_k)))
        except FileNotFoundError:
            # Graceful degradation: artifact-only evidence if index is missing.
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

    @staticmethod
    def _extract_labeled_field(text: str, label: str, next_labels: list[str]) -> str | None:
        if next_labels:
            next_part = "|".join(re.escape(item) for item in next_labels)
            pattern = (
                rf"(?ims)^\s*{re.escape(label)}\s*(.+?)\s*"
                rf"(?=^\s*(?:{next_part})\s*|\Z)"
            )
        else:
            pattern = rf"(?ims)^\s*{re.escape(label)}\s*(.+?)\s*\Z"
        match = re.search(pattern, text)
        if not match:
            return None
        value = match.group(1).strip()
        return value or None

    @classmethod
    def _parse_labeled_npc_fallback(cls, raw_text: str) -> tuple[str, str | None, str | None, str | None]:
        assumption = cls._extract_labeled_field(
            raw_text,
            "Assumption:",
            ["Question to opponent:", "Question to user:"],
        )
        question_to_opponent = cls._extract_labeled_field(
            raw_text,
            "Question to opponent:",
            ["Question to user:"],
        )
        question_to_user = cls._extract_labeled_field(
            raw_text,
            "Question to user:",
            [],
        )

        cut_indexes = []
        for label in ["Assumption:", "Question to opponent:", "Question to user:"]:
            match = re.search(rf"(?im)^\s*{re.escape(label)}", raw_text)
            if match:
                cut_indexes.append(match.start())
        if cut_indexes:
            message_text = raw_text[: min(cut_indexes)].strip()
        else:
            message_text = raw_text.strip()

        return message_text, assumption, question_to_opponent, question_to_user

    async def _generate_npc_payload(
        self,
        *,
        role_name: str,
        prompt_profile_key: str,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
        dialogue_history: str | None = None,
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
            dialogue_history=dialogue_history,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        fallback_message, fallback_assumption, fallback_q_opp, fallback_q_user = self._parse_labeled_npc_fallback(raw)
        message_text = str(parsed.get("message_text", "")).strip() or fallback_message or raw[:1200] or "No output generated."
        assumption = parsed.get("assumption")
        question_to_opponent = parsed.get("question_to_opponent")
        question_to_user = parsed.get("question_to_user")

        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            assumption=(
                str(assumption).strip()
                if isinstance(assumption, str) and assumption.strip()
                else fallback_assumption
            ),
            question_to_opponent=(
                str(question_to_opponent).strip()
                if isinstance(question_to_opponent, str) and question_to_opponent.strip()
                else fallback_q_opp
            ),
            question_to_user=(
                str(question_to_user).strip()
                if isinstance(question_to_user, str) and question_to_user.strip()
                else fallback_q_user
            ),
            style_drift=self._style_payload(message_text),
        )

    async def _generate_counterfactual_npc_payload(
        self,
        *,
        role_name: str,
        prompt_profile_key: str,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
        dialogue_history: str | None = None,
    ) -> NPCPayload:
        system_prompt = (
            "You are a friendly historical debate participant analyzing a counterfactual. "
            "Write concise but vivid academic prose in natural English."
        )
        prompt = build_counterfactual_npc_prompt(
            role_name=role_name,
            prompt_profile_key=prompt_profile_key,
            user_message=user_message,
            evidence_context=evidence_context,
            dialogue_history=dialogue_history,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        fallback_message, fallback_assumption, fallback_q_opp, fallback_q_user = self._parse_labeled_npc_fallback(raw)
        message_text = str(parsed.get("message_text", "")).strip() or fallback_message or raw[:1200] or "No output generated."
        assumption = parsed.get("assumption")
        question_to_opponent = parsed.get("question_to_opponent")
        question_to_user = parsed.get("question_to_user")

        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            assumption=(
                str(assumption).strip()
                if isinstance(assumption, str) and assumption.strip()
                else fallback_assumption
            ),
            question_to_opponent=(
                str(question_to_opponent).strip()
                if isinstance(question_to_opponent, str) and question_to_opponent.strip()
                else fallback_q_opp
            ),
            question_to_user=(
                str(question_to_user).strip()
                if isinstance(question_to_user, str) and question_to_user.strip()
                else fallback_q_user
            ),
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
        system_prompt = (
            "You are a historical participant handling clarification. "
            "Return strict JSON only."
        )
        prompt = build_clarification_npc_prompt(
            role_name=role_name,
            prompt_profile_key=prompt_profile_key,
            modern_terms=modern_terms,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        message_text = str(parsed.get("message_text", "")).strip() or raw[:1200] or "No output generated."
        question_to_user = parsed.get("question_to_user")

        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            assumption=None,
            question_to_opponent=None,
            question_to_user=(
                str(question_to_user).strip()
                if isinstance(question_to_user, str) and question_to_user.strip()
                else None
            ),
            style_drift=self._style_payload(message_text),
            stance=None,
            disagreement_axis=None,
        )

    async def _generate_npc_best_of_k(
        self,
        *,
        npc: NPCProfile,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
        dialogue_history: str | None = None,
    ) -> NPCPayload:
        # All candidates intentionally use the same artifact + retrieved evidence context.
        candidates = []
        for _ in range(max(1, npc.candidate_count)):
            candidate = await self._generate_npc_payload(
                role_name=npc.display_name,
                prompt_profile_key=npc.prompt_profile_key,
                user_message=user_message,
                evidence_context=evidence_context,
                evidence_refs=evidence_refs,
                dialogue_history=dialogue_history,
            )
            candidates.append(candidate)

        candidates.sort(key=lambda item: (item.style_drift.heuristic_score, item.message_text))
        payload = candidates[0]
        if any(token in npc.npc_id.lower() for token in ["heidelberg"]):
            text_lower = payload.message_text.lower()
            stance = "disagree" if "disagree" in text_lower else "agree"
            payload = payload.model_copy(update={"stance": stance, "disagreement_axis": "method"})
        return payload

    async def _generate_moderator(
        self,
        *,
        npc_turns: list[NPCTurnPayload],
        user_message: str,
    ) -> ModeratorPayload:
        system_prompt = "You are a concise moderator returning strict JSON only."
        prompt_turns = [(turn.display_name or turn.npc_id, turn.message_text) for turn in npc_turns]
        prompt = build_moderator_prompt(
            npc_turns=prompt_turns,
            user_message=user_message,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        npc_assumptions = {
            turn.npc_id: turn.assumption
            for turn in npc_turns
            if isinstance(turn.assumption, str) and turn.assumption.strip()
        }

        return ModeratorPayload(
            agreement=_clean_opt(parsed.get("agreement")),
            disagreement_axis=_clean_opt(parsed.get("disagreement_axis")),
            npc_assumptions=npc_assumptions,
            next_question_to_user=_clean_opt(parsed.get("next_question_to_user")),
            suggested_counterfactual_prompt=_clean_opt(parsed.get("suggested_counterfactual_prompt")),
        )

    async def _generate_counterfactual_moderator(
        self,
        *,
        npc_turns: list[NPCTurnPayload],
        user_message: str,
    ) -> tuple[ModeratorPayload, list[str], list[str], str | None, int | None]:
        system_prompt = "You are a concise moderator returning strict JSON only."
        prompt_turns = [(turn.display_name or turn.npc_id, turn.message_text) for turn in npc_turns]
        prompt = build_counterfactual_moderator_prompt(
            npc_turns=prompt_turns,
            user_message=user_message,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        first_order = parsed.get("first_order_effects")
        second_order = parsed.get("second_order_effects")
        failure_point = _clean_opt(parsed.get("failure_point"))
        plausibility_score = _to_int_range(parsed.get("plausibility_score"), min_value=0, max_value=100)

        if not isinstance(first_order, list):
            first_order = []
        if not isinstance(second_order, list):
            second_order = []

        first_order_clean = [str(item).strip() for item in first_order if isinstance(item, str) and str(item).strip()]
        second_order_clean = [str(item).strip() for item in second_order if isinstance(item, str) and str(item).strip()]

        npc_assumptions = {
            turn.npc_id: turn.assumption
            for turn in npc_turns
            if isinstance(turn.assumption, str) and turn.assumption.strip()
        }

        moderator = ModeratorPayload(
            agreement=_clean_opt(parsed.get("agreement")),
            disagreement_axis=_clean_opt(parsed.get("disagreement_axis")),
            npc_assumptions=npc_assumptions,
            next_question_to_user=_clean_opt(parsed.get("next_question_to_user")),
            suggested_counterfactual_prompt=_clean_opt(parsed.get("suggested_counterfactual_prompt")),
        )
        return moderator, first_order_clean, second_order_clean, failure_point, plausibility_score

    def _build_clarification_response(
        self,
        *,
        session_id: str,
        artifact: ArtifactRecord,
        mode: ArenaMode,
        period_hint,
        npc_turns: list[NPCTurnPayload],
    ) -> ArenaRespondResponse:
        moderator = ModeratorPayload(
            agreement=None,
            disagreement_axis=None,
            npc_assumptions={},
            next_question_to_user="Clarification is required before counterfactual analysis.",
            suggested_counterfactual_prompt=None,
        )

        return ArenaRespondResponse(
            session_id=session_id,
            artifact_id=artifact.id,
            mode=mode,
            period_hint=period_hint,
            needs_clarification=True,
            moderator_translation=None,
            translated_counterfactual=None,
            npc_turns=npc_turns,
            moderator=moderator,
            first_order_effects=None,
            second_order_effects=None,
            failure_point=None,
            plausibility_score=None,
        )

    @staticmethod
    def _ensure_clarification_question(payload: NPCPayload, fallback_question: str) -> NPCPayload:
        if payload.question_to_user and payload.question_to_user.strip():
            return payload
        return payload.model_copy(update={"question_to_user": fallback_question})

    async def run_debate(
        self,
        *,
        session_id: str,
        session_pack_id: str,
        artifact: ArtifactRecord,
        user_message: str,
        mode,
        period_hint,
    ) -> ArenaRespondResponse:
        npcs = self._select_exactly_two_npc_profiles(
            session_pack_id=session_pack_id,
            artifact_pack_id=artifact.pack_id,
        )
        memory_turns = dialogue_state_store.get_recent_turns(
            session_id=session_id,
            artifact_id=artifact.id,
            limit=self.dialogue_window_turns,
        )
        npc_turns: list[NPCTurnPayload] = []
        for npc in npcs:
            dialogue_history = self._format_dialogue_history(memory_turns)
            chunks = self._retrieve_supporting_chunks(
                artifact,
                user_message,
                target_pack_id=npc.pack_id,
            )
            evidence_context = build_evidence_context(artifact, chunks)
            evidence_refs = self._base_evidence_refs(artifact, chunks)
            payload = await self._generate_npc_best_of_k(
                npc=npc,
                user_message=user_message,
                evidence_context=evidence_context,
                evidence_refs=evidence_refs,
                dialogue_history=dialogue_history,
            )
            turn_payload = self._to_turn_payload(npc, payload)
            npc_turns.append(turn_payload)
            new_turn = DialogueTurn(
                npc_id=npc.npc_id,
                display_name=npc.display_name,
                message_text=payload.message_text,
            )
            memory_turns.append(new_turn)
            dialogue_state_store.append_turn(
                session_id=session_id,
                artifact_id=artifact.id,
                turn=new_turn,
            )
        moderator = await self._generate_moderator(
            npc_turns=npc_turns,
            user_message=user_message,
        )

        return ArenaRespondResponse(
            session_id=session_id,
            artifact_id=artifact.id,
            mode=mode,
            period_hint=period_hint,
            needs_clarification=False,
            moderator_translation=None,
            translated_counterfactual=None,
            npc_turns=npc_turns,
            moderator=moderator,
            first_order_effects=None,
            second_order_effects=None,
            failure_point=None,
            plausibility_score=None,
        )

    async def run_counterfactual(
        self,
        *,
        session_id: str,
        session_pack_id: str,
        artifact: ArtifactRecord,
        user_message: str,
        mode: ArenaMode,
        period_hint,
    ) -> ArenaRespondResponse:
        npcs = self._select_exactly_two_npc_profiles(
            session_pack_id=session_pack_id,
            artifact_pack_id=artifact.pack_id,
        )
        memory_turns = dialogue_state_store.get_recent_turns(
            session_id=session_id,
            artifact_id=artifact.id,
            limit=self.dialogue_window_turns,
        )
        modern_terms = detect_modern_leaks(user_message)
        needs_clarification = counterfactual_state_store.should_request_clarification(
            session_id=session_id,
            artifact_id=artifact.id,
            modern_terms_detected=bool(modern_terms),
        )
        if needs_clarification:
            base_evidence = self._base_evidence_refs(artifact, chunks=[])
            npc_turns: list[NPCTurnPayload] = []
            for npc in npcs:
                dialogue_history = self._format_dialogue_history(memory_turns)
                fallback_message = (
                    "This term is unfamiliar in my period. "
                    "Please describe its practical function."
                )
                fallback_question = "Could you describe the object by function rather than name?"
                try:
                    payload = await self._generate_clarification_npc_payload(
                        role_name=npc.display_name,
                        prompt_profile_key=npc.prompt_profile_key,
                        modern_terms=modern_terms,
                        evidence_refs=base_evidence,
                    )
                    payload = self._ensure_clarification_question(payload, fallback_question)
                except Exception:
                    payload = NPCPayload(
                        message_text=fallback_message,
                        evidence=base_evidence,
                        assumption=None,
                        question_to_opponent=None,
                        question_to_user=fallback_question,
                        style_drift=self._style_payload(fallback_message),
                        stance=None,
                        disagreement_axis=None,
                    )
                npc_turns.append(self._to_turn_payload(npc, payload))
                new_turn = DialogueTurn(
                    npc_id=npc.npc_id,
                    display_name=npc.display_name,
                    message_text=payload.message_text,
                )
                memory_turns.append(new_turn)
                dialogue_state_store.append_turn(
                    session_id=session_id,
                    artifact_id=artifact.id,
                    turn=new_turn,
                )
            return self._build_clarification_response(
                session_id=session_id,
                artifact=artifact,
                mode=mode,
                period_hint=period_hint,
                npc_turns=npc_turns,
            )

        translated_counterfactual = None
        prompt_message = user_message
        moderator_translation = None
        if modern_terms:
            translation = "; ".join(
                [f"{term}=a functional technology or institution with analogous social effects" for term in modern_terms]
            )
            moderator_translation = f"Interpretation: treat {translation}."
            translated_counterfactual = moderator_translation
            prompt_message = f"{user_message}\n\n{moderator_translation}"

        npc_turns: list[NPCTurnPayload] = []
        for npc in npcs:
            dialogue_history = self._format_dialogue_history(memory_turns)
            chunks = self._retrieve_supporting_chunks(
                artifact,
                prompt_message,
                target_pack_id=npc.pack_id,
            )
            evidence_context = build_evidence_context(artifact, chunks)
            evidence_refs = self._base_evidence_refs(artifact, chunks)
            payload = await self._generate_counterfactual_npc_payload(
                role_name=npc.display_name,
                prompt_profile_key=npc.prompt_profile_key,
                user_message=prompt_message,
                evidence_context=evidence_context,
                evidence_refs=evidence_refs,
                dialogue_history=dialogue_history,
            )
            if any(token in npc.npc_id.lower() for token in ["heidelberg"]):
                text_lower = payload.message_text.lower()
                payload = payload.model_copy(
                    update={
                        "stance": "disagree" if "disagree" in text_lower else "agree",
                        "disagreement_axis": "method",
                    }
                )
            npc_turns.append(self._to_turn_payload(npc, payload))
            new_turn = DialogueTurn(
                npc_id=npc.npc_id,
                display_name=npc.display_name,
                message_text=payload.message_text,
            )
            memory_turns.append(new_turn)
            dialogue_state_store.append_turn(
                session_id=session_id,
                artifact_id=artifact.id,
                turn=new_turn,
            )

        moderator, first_order, second_order, failure_point, plausibility_score = (
            await self._generate_counterfactual_moderator(
                npc_turns=npc_turns,
                user_message=prompt_message,
            )
        )

        return ArenaRespondResponse(
            session_id=session_id,
            artifact_id=artifact.id,
            mode=mode,
            period_hint=period_hint,
            needs_clarification=False,
            moderator_translation=moderator_translation,
            translated_counterfactual=translated_counterfactual,
            npc_turns=npc_turns,
            moderator=moderator,
            first_order_effects=first_order,
            second_order_effects=second_order,
            failure_point=failure_point,
            plausibility_score=plausibility_score,
        )


def _clean_opt(value) -> str | None:
    return str(value).strip() if isinstance(value, str) and value.strip() else None


def _to_int_range(value, *, min_value: int, max_value: int) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return max(min_value, min(max_value, parsed))


arena_service = ArenaService()

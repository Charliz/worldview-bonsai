from __future__ import annotations

from dataclasses import dataclass

from app.core.config import WORLDVIEW_CAMBRIDGE_CANDIDATES
from app.schemas.worldview import (
    ArenaRespondResponse,
    ArenaMode,
    EvidenceRef,
    ModeratorPayload,
    NPCPayload,
    StyleDriftPayload,
)
from app.worldview.artifact_service import ArtifactRecord
from app.worldview.config_loader import load_retrieval_config
from app.worldview.llm_client import extract_json_object, generate_text
from app.worldview.prompt_builder import (
    build_counterfactual_moderator_prompt,
    build_counterfactual_npc_prompt,
    build_evidence_context,
    build_moderator_prompt,
    build_npc_prompt,
)
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore
from app.worldview.state.counterfactual_state import counterfactual_state_store
from app.worldview.style_drift import compute_style_drift, detect_modern_leaks
from app.worldview.types import RetrievedChunk


@dataclass
class DebateArtifacts:
    artifact: ArtifactRecord
    supporting_chunks: list[RetrievedChunk]


class ArenaService:
    def __init__(self) -> None:
        self.retrieval_store = KeywordRetrievalStore()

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

    async def _generate_npc_payload(
        self,
        *,
        role_name: str,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
    ) -> NPCPayload:
        system_prompt = (
            "You are a friendly historical debate participant. "
            "Write concise but vivid academic prose in natural English."
        )
        prompt = build_npc_prompt(role_name=role_name, user_message=user_message, evidence_context=evidence_context)
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        message_text = str(parsed.get("message_text", "")).strip() or raw[:1200] or "No output generated."
        assumption = parsed.get("assumption")
        question_to_opponent = parsed.get("question_to_opponent")
        question_to_user = parsed.get("question_to_user")

        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            assumption=str(assumption).strip() if isinstance(assumption, str) and assumption.strip() else None,
            question_to_opponent=(
                str(question_to_opponent).strip()
                if isinstance(question_to_opponent, str) and question_to_opponent.strip()
                else None
            ),
            question_to_user=(
                str(question_to_user).strip()
                if isinstance(question_to_user, str) and question_to_user.strip()
                else None
            ),
            style_drift=self._style_payload(message_text),
        )

    async def _generate_counterfactual_npc_payload(
        self,
        *,
        role_name: str,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
    ) -> NPCPayload:
        system_prompt = (
            "You are a friendly historical debate participant analyzing a counterfactual. "
            "Write concise but vivid academic prose in natural English."
        )
        prompt = build_counterfactual_npc_prompt(
            role_name=role_name,
            user_message=user_message,
            evidence_context=evidence_context,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        message_text = str(parsed.get("message_text", "")).strip() or raw[:1200] or "No output generated."
        assumption = parsed.get("assumption")
        question_to_opponent = parsed.get("question_to_opponent")
        question_to_user = parsed.get("question_to_user")

        return NPCPayload(
            message_text=message_text,
            evidence=evidence_refs,
            assumption=str(assumption).strip() if isinstance(assumption, str) and assumption.strip() else None,
            question_to_opponent=(
                str(question_to_opponent).strip()
                if isinstance(question_to_opponent, str) and question_to_opponent.strip()
                else None
            ),
            question_to_user=(
                str(question_to_user).strip()
                if isinstance(question_to_user, str) and question_to_user.strip()
                else None
            ),
            style_drift=self._style_payload(message_text),
        )

    async def _generate_cambridge_best_of_k(
        self,
        *,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
    ) -> NPCPayload:
        # All candidates intentionally use the same artifact + retrieved evidence context.
        candidates = []
        for _ in range(max(1, WORLDVIEW_CAMBRIDGE_CANDIDATES)):
            candidate = await self._generate_npc_payload(
                role_name="a Cambridge student (1820-1914)",
                user_message=user_message,
                evidence_context=evidence_context,
                evidence_refs=evidence_refs,
            )
            candidates.append(candidate)

        candidates.sort(key=lambda item: (item.style_drift.heuristic_score, item.message_text))
        return candidates[0]

    async def _generate_heidelberg(
        self,
        *,
        user_message: str,
        evidence_context: str,
        evidence_refs: list[EvidenceRef],
    ) -> NPCPayload:
        payload = await self._generate_npc_payload(
            role_name="a Heidelberg student (1840-1914)",
            user_message=user_message,
            evidence_context=evidence_context,
            evidence_refs=evidence_refs,
        )

        text_lower = payload.message_text.lower()
        stance = "disagree" if "disagree" in text_lower else "agree"
        axis = "method"

        return payload.model_copy(update={"stance": stance, "disagreement_axis": axis})

    async def _generate_moderator(
        self,
        *,
        cambridge: NPCPayload,
        heidelberg: NPCPayload,
        user_message: str,
    ) -> ModeratorPayload:
        system_prompt = "You are a concise moderator returning strict JSON only."
        prompt = build_moderator_prompt(
            cambridge_text=cambridge.message_text,
            heidelberg_text=heidelberg.message_text,
            user_message=user_message,
        )
        raw = await generate_text(system_prompt=system_prompt, user_prompt=prompt)
        parsed = extract_json_object(raw) or {}

        return ModeratorPayload(
            agreement=_clean_opt(parsed.get("agreement")),
            disagreement_axis=_clean_opt(parsed.get("disagreement_axis")),
            cambridge_assumption=_clean_opt(parsed.get("cambridge_assumption")) or cambridge.assumption,
            heidelberg_assumption=_clean_opt(parsed.get("heidelberg_assumption")) or heidelberg.assumption,
            next_question_to_user=_clean_opt(parsed.get("next_question_to_user")),
            suggested_counterfactual_prompt=_clean_opt(parsed.get("suggested_counterfactual_prompt")),
        )

    async def _generate_counterfactual_moderator(
        self,
        *,
        cambridge: NPCPayload,
        heidelberg: NPCPayload,
        user_message: str,
    ) -> tuple[ModeratorPayload, list[str], list[str], str | None, int | None]:
        system_prompt = "You are a concise moderator returning strict JSON only."
        prompt = build_counterfactual_moderator_prompt(
            cambridge_text=cambridge.message_text,
            heidelberg_text=heidelberg.message_text,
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

        moderator = ModeratorPayload(
            agreement=_clean_opt(parsed.get("agreement")),
            disagreement_axis=_clean_opt(parsed.get("disagreement_axis")),
            cambridge_assumption=_clean_opt(parsed.get("cambridge_assumption")) or cambridge.assumption,
            heidelberg_assumption=_clean_opt(parsed.get("heidelberg_assumption")) or heidelberg.assumption,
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
        modern_terms: list[str],
    ) -> ArenaRespondResponse:
        term_list = ", ".join(modern_terms)
        cambridge_message = (
            f"I do not recognize the term(s) {term_list}. "
            "Do you mean a written instrument, a speaking instrument, or a method for rapid transmission?"
        )
        heidelberg_message = (
            f"The term(s) {term_list} are unfamiliar to me. "
            "Please tell me its function: who may use it, at what speed, and under what social restrictions?"
        )

        base_evidence = [
            EvidenceRef(
                artifact_id=artifact.id,
                chunk_id=None,
                source_id=artifact.source_id,
                pack_id=artifact.pack_id,
                kind="artifact",
            )
        ]

        cambridge = NPCPayload(
            message_text=cambridge_message,
            evidence=base_evidence,
            assumption=None,
            question_to_opponent=None,
            question_to_user="Could you describe the object by function rather than name?",
            style_drift=self._style_payload(cambridge_message),
        )
        heidelberg = NPCPayload(
            message_text=heidelberg_message,
            evidence=base_evidence,
            assumption=None,
            question_to_opponent=None,
            question_to_user="What practical effect does it produce in daily life?",
            style_drift=self._style_payload(heidelberg_message),
            stance=None,
            disagreement_axis=None,
        )
        moderator = ModeratorPayload(
            agreement=None,
            disagreement_axis=None,
            cambridge_assumption=None,
            heidelberg_assumption=None,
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
            cambridge=cambridge,
            heidelberg=heidelberg,
            moderator=moderator,
            first_order_effects=None,
            second_order_effects=None,
            failure_point=None,
            plausibility_score=None,
        )

    async def run_debate(
        self,
        *,
        session_id: str,
        artifact: ArtifactRecord,
        user_message: str,
        mode,
        period_hint,
    ) -> ArenaRespondResponse:
        cambridge_chunks = self._retrieve_supporting_chunks(
            artifact,
            user_message,
            target_pack_id="cambridge_1820_1914",
        )
        heidelberg_chunks = self._retrieve_supporting_chunks(
            artifact,
            user_message,
            target_pack_id="heidelberg_1840_1914",
        )
        cambridge_context = build_evidence_context(artifact, cambridge_chunks)
        heidelberg_context = build_evidence_context(artifact, heidelberg_chunks)
        cambridge_refs = self._base_evidence_refs(artifact, cambridge_chunks)
        heidelberg_refs = self._base_evidence_refs(artifact, heidelberg_chunks)

        cambridge = await self._generate_cambridge_best_of_k(
            user_message=user_message,
            evidence_context=cambridge_context,
            evidence_refs=cambridge_refs,
        )
        heidelberg = await self._generate_heidelberg(
            user_message=user_message,
            evidence_context=heidelberg_context,
            evidence_refs=heidelberg_refs,
        )
        moderator = await self._generate_moderator(
            cambridge=cambridge,
            heidelberg=heidelberg,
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
            cambridge=cambridge,
            heidelberg=heidelberg,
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
        artifact: ArtifactRecord,
        user_message: str,
        mode: ArenaMode,
        period_hint,
    ) -> ArenaRespondResponse:
        modern_terms = detect_modern_leaks(user_message)
        needs_clarification = counterfactual_state_store.should_request_clarification(
            session_id=session_id,
            artifact_id=artifact.id,
            modern_terms_detected=bool(modern_terms),
        )
        if needs_clarification:
            return self._build_clarification_response(
                session_id=session_id,
                artifact=artifact,
                mode=mode,
                period_hint=period_hint,
                modern_terms=modern_terms,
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

        cambridge_chunks = self._retrieve_supporting_chunks(
            artifact,
            prompt_message,
            target_pack_id="cambridge_1820_1914",
        )
        heidelberg_chunks = self._retrieve_supporting_chunks(
            artifact,
            prompt_message,
            target_pack_id="heidelberg_1840_1914",
        )
        cambridge_context = build_evidence_context(artifact, cambridge_chunks)
        heidelberg_context = build_evidence_context(artifact, heidelberg_chunks)
        cambridge_refs = self._base_evidence_refs(artifact, cambridge_chunks)
        heidelberg_refs = self._base_evidence_refs(artifact, heidelberg_chunks)

        cambridge = await self._generate_counterfactual_npc_payload(
            role_name="a Cambridge student (1820-1914)",
            user_message=prompt_message,
            evidence_context=cambridge_context,
            evidence_refs=cambridge_refs,
        )
        heidelberg = await self._generate_counterfactual_npc_payload(
            role_name="a Heidelberg student (1840-1914)",
            user_message=prompt_message,
            evidence_context=heidelberg_context,
            evidence_refs=heidelberg_refs,
        )
        text_lower = heidelberg.message_text.lower()
        heidelberg = heidelberg.model_copy(
            update={
                "stance": "disagree" if "disagree" in text_lower else "agree",
                "disagreement_axis": "method",
            }
        )

        moderator, first_order, second_order, failure_point, plausibility_score = (
            await self._generate_counterfactual_moderator(
                cambridge=cambridge,
                heidelberg=heidelberg,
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
            cambridge=cambridge,
            heidelberg=heidelberg,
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

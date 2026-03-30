from __future__ import annotations

from dataclasses import dataclass

from app.core.config import WORLDVIEW_CAMBRIDGE_CANDIDATES
from app.schemas.worldview import (
    ArenaRespondResponse,
    EvidenceRef,
    ModeratorPayload,
    NPCPayload,
    StyleDriftPayload,
)
from app.worldview.artifact_service import ArtifactRecord
from app.worldview.config_loader import load_retrieval_config
from app.worldview.llm_client import extract_json_object, generate_text
from app.worldview.prompt_builder import (
    build_evidence_context,
    build_moderator_prompt,
    build_npc_prompt,
)
from app.worldview.retrieval.keyword_store import KeywordRetrievalStore
from app.worldview.style_drift import compute_style_drift
from app.worldview.types import RetrievedChunk


@dataclass
class DebateArtifacts:
    artifact: ArtifactRecord
    supporting_chunks: list[RetrievedChunk]


class ArenaService:
    def __init__(self) -> None:
        self.retrieval_store = KeywordRetrievalStore()

    def _retrieve_supporting_chunks(self, artifact: ArtifactRecord, user_message: str) -> list[RetrievedChunk]:
        config = load_retrieval_config()
        query = " ".join([artifact.title, artifact.teaser, " ".join(artifact.tags), user_message]).strip()

        try:
            return self.retrieval_store.retrieve(artifact.pack_id, query, k=max(2, min(4, config.top_k)))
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
                kind="artifact",
            )
        ]
        for chunk in chunks[:1]:
            evidence.append(
                EvidenceRef(
                    artifact_id=None,
                    chunk_id=chunk.chunk_id,
                    source_id=chunk.source_id,
                    kind="chunk",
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

    async def run_debate(
        self,
        *,
        session_id: str,
        artifact: ArtifactRecord,
        user_message: str,
        mode,
        period_hint,
    ) -> ArenaRespondResponse:
        chunks = self._retrieve_supporting_chunks(artifact, user_message)
        evidence_context = build_evidence_context(artifact, chunks)
        evidence_refs = self._base_evidence_refs(artifact, chunks)

        cambridge = await self._generate_cambridge_best_of_k(
            user_message=user_message,
            evidence_context=evidence_context,
            evidence_refs=evidence_refs,
        )
        heidelberg = await self._generate_heidelberg(
            user_message=user_message,
            evidence_context=evidence_context,
            evidence_refs=evidence_refs,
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


def _clean_opt(value) -> str | None:
    return str(value).strip() if isinstance(value, str) and value.strip() else None


arena_service = ArenaService()

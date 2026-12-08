from __future__ import annotations

from app.core.security import verify_token
from app.schemas.runtime import LlmRuntimeMetadata
from app.schemas.worldview import (
    HealthResponse,
    PacksResponse,
    SessionArtifactsResponse,
    SessionCreateRequest,
    SessionCreateResponse,
)
from app.worldview.artifact_service import (
    ArtifactValidationError,
    list_supported_packs,
    load_artifacts_for_npcs,
    session_artifact_store,
)
from app.worldview.llm_client import get_llm_runtime_metadata
from app.worldview.session_store import session_store
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/runtime/llm",
    response_model=LlmRuntimeMetadata,
    dependencies=[Depends(verify_token)],
)
async def llm_runtime() -> LlmRuntimeMetadata:
    return await get_llm_runtime_metadata()


@router.get("/packs", response_model=PacksResponse)
async def packs() -> PacksResponse:
    try:
        return PacksResponse(packs=list_supported_packs())
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Failed to list packs: {exc}"
        ) from exc


@router.post(
    "/sessions",
    response_model=SessionCreateResponse,
    dependencies=[Depends(verify_token)],
)
async def create_session(payload: SessionCreateRequest) -> SessionCreateResponse:
    try:
        session = session_store.create(
            payload.npc_ids, payload.period_hint.value if payload.period_hint else None
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return SessionCreateResponse(
        session_id=session.id,
        npc_ids=session.npc_ids,
        period_hint=payload.period_hint,
    )


@router.get(
    "/sessions/{session_id}/artifacts",
    response_model=SessionArtifactsResponse,
    dependencies=[Depends(verify_token)],
)
async def session_artifacts(session_id: str) -> SessionArtifactsResponse:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    try:
        artifacts = load_artifacts_for_npcs(session.npc_ids)
    except ArtifactValidationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return SessionArtifactsResponse(
        session_id=session_id,
        artifacts=[
            {
                "id": artifact.id,
                "pack_id": artifact.pack_id,
                "title": artifact.title,
                "teaser": artifact.teaser,
                "tags": artifact.tags,
            }
            for artifact in [
                *artifacts,
                *session_artifact_store.list_for_session(session_id),
            ]
        ],
    )

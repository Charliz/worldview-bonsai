from __future__ import annotations

from app.core.security import verify_token
from app.schemas.worldview import (
    ArenaRespondRequest,
    ArenaRespondResponse,
    ArenaMode,
    HealthResponse,
    PacksResponse,
    SessionArtifactsResponse,
    SessionCreateRequest,
    SessionCreateResponse,
)
from app.worldview.arena_service import arena_service
from app.worldview.artifact_service import (
    ArtifactValidationError,
    get_artifact_for_session_pack,
    list_supported_packs,
    load_artifacts_for_session_pack,
)
from app.worldview.session_store import session_store
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/packs", response_model=PacksResponse)
async def packs() -> PacksResponse:
    try:
        return PacksResponse(packs=list_supported_packs())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to list packs: {exc}") from exc


@router.post("/sessions", response_model=SessionCreateResponse, dependencies=[Depends(verify_token)])
async def create_session(payload: SessionCreateRequest) -> SessionCreateResponse:
    try:
        session = session_store.create(payload.pack_id.value, payload.period_hint.value if payload.period_hint else None)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return SessionCreateResponse(
        session_id=session.id,
        pack_id=payload.pack_id,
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
        artifacts = load_artifacts_for_session_pack(session.pack_id)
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
            for artifact in artifacts
        ],
    )


@router.post(
    "/sessions/{session_id}/arena/respond",
    response_model=ArenaRespondResponse,
    dependencies=[Depends(verify_token)],
)
async def arena_respond(session_id: str, payload: ArenaRespondRequest) -> ArenaRespondResponse:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    try:
        artifact = get_artifact_for_session_pack(session.pack_id, payload.artifact_id)
    except ArtifactValidationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact not found for this session")

    if payload.mode == ArenaMode.counterfactual:
        try:
            return await arena_service.run_counterfactual(
                session_id=session_id,
                session_pack_id=session.pack_id,
                artifact=artifact,
                user_message=payload.user_message,
                mode=payload.mode,
                period_hint=session.period_hint,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        return await arena_service.run_debate(
            session_id=session_id,
            session_pack_id=session.pack_id,
            artifact=artifact,
            user_message=payload.user_message,
            mode=payload.mode,
            period_hint=session.period_hint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

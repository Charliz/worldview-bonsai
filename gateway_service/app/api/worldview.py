from __future__ import annotations

from app.core.security import verify_token
from app.schemas.worldview import (
    ArenaAction,
    ArenaRespondRequest,
    ArenaRespondResponse,
    HealthResponse,
    PacksResponse,
    SessionArtifactsResponse,
    SessionCreateRequest,
    SessionCreateResponse,
)
from app.worldview.arena_service import arena_service
from app.worldview.artifact_service import (
    ArtifactRecord,
    ArtifactValidationError,
    get_artifact_for_npcs,
    list_supported_packs,
    load_artifacts_for_npcs,
    session_artifact_store,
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
        session = session_store.create(payload.npc_ids, payload.period_hint.value if payload.period_hint else None)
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
            for artifact in [*artifacts, *session_artifact_store.list_for_session(session_id)]
        ],
    )


def _resolve_arena_artifact(session_id: str, npc_ids: list[str], payload: ArenaRespondRequest) -> ArtifactRecord:
    if payload.action == ArenaAction.start and payload.user_artifact is not None:
        if not payload.user_artifact.text.strip():
            raise HTTPException(status_code=422, detail="user_artifact.text cannot be empty")
        return session_artifact_store.create_user_artifact(
            session_id=session_id,
            title=payload.user_artifact.title,
            text=payload.user_artifact.text,
            tags=payload.user_artifact.tags,
            source_label=payload.user_artifact.source_label,
        )

    if payload.action == ArenaAction.start and not payload.artifact_id:
        return session_artifact_store.create_topic_artifact(
            session_id=session_id,
            user_message=payload.user_message or "",
        )

    if payload.artifact_id:
        session_artifact = session_artifact_store.get(session_id=session_id, artifact_id=payload.artifact_id)
        if session_artifact is not None:
            return session_artifact

        curated_artifact = get_artifact_for_npcs(npc_ids, payload.artifact_id)
        if curated_artifact is not None:
            return curated_artifact

    raise HTTPException(status_code=404, detail="Artifact not found for this session")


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
        artifact = _resolve_arena_artifact(session_id, session.npc_ids, payload)
    except ArtifactValidationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    try:
        return await arena_service.respond(
            session_id=session_id,
            session_npc_ids=session.npc_ids,
            artifact=artifact,
            action=payload.action,
            user_message=payload.user_message,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

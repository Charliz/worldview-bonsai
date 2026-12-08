from __future__ import annotations

from app.core.security import verify_token
from app.schemas.flavor import FlavorResponse
from app.worldview.bonsai_state import bonsai_state_store
from app.worldview.npc_flavor_module import npc_flavor_module
from app.worldview.session_store import session_store
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()


@router.post(
    "/sessions/{session_id}/bonsai/trees/{tree_id}/nodes/{node_id}/flavor",
    response_model=FlavorResponse,
    dependencies=[Depends(verify_token)],
)
async def read_node_flavor(
    session_id: str, tree_id: str, node_id: str
) -> FlavorResponse:
    if session_store.get(session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found")
    node = bonsai_state_store.get_node(
        session_id=session_id, tree_id=tree_id, node_id=node_id
    )
    if node is None:
        raise HTTPException(status_code=404, detail="Tree node not found")

    try:
        return await npc_flavor_module.read_full_debate(thesis=node.thesis)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

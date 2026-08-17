from __future__ import annotations

from app.core.security import verify_token
from app.schemas.bonsai import BonsaiGrowResponse, BonsaiTree, BonsaiTreeCreateRequest
from app.schemas.bonsai_analysis import (
    BonsaiAnalysis,
    BonsaiSearchPolicy,
    BonsaiSearchSuggestion,
)
from app.worldview.bonsai_engine import bonsai_engine
from app.worldview.bonsai_metrics import analyze_bonsai_tree
from app.worldview.bonsai_search import suggest_next_node
from app.worldview.bonsai_state import bonsai_state_store
from app.worldview.session_store import session_store
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()


def _require_session(session_id: str) -> None:
    if session_store.get(session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found")


@router.post(
    "/sessions/{session_id}/bonsai/trees",
    response_model=BonsaiTree,
    dependencies=[Depends(verify_token)],
)
async def create_bonsai_tree(session_id: str, payload: BonsaiTreeCreateRequest) -> BonsaiTree:
    _require_session(session_id)
    return bonsai_state_store.create_tree(session_id=session_id, seed_thesis=payload.seed_thesis)


@router.get(
    "/sessions/{session_id}/bonsai/trees/{tree_id}",
    response_model=BonsaiTree,
    dependencies=[Depends(verify_token)],
)
async def get_bonsai_tree(session_id: str, tree_id: str) -> BonsaiTree:
    _require_session(session_id)
    tree = bonsai_state_store.get_tree(session_id=session_id, tree_id=tree_id)
    if tree is None:
        raise HTTPException(status_code=404, detail="Tree not found")
    return tree


@router.get(
    "/sessions/{session_id}/bonsai/trees/{tree_id}/analysis",
    response_model=BonsaiAnalysis,
    dependencies=[Depends(verify_token)],
)
async def get_bonsai_analysis(session_id: str, tree_id: str) -> BonsaiAnalysis:
    _require_session(session_id)
    tree = bonsai_state_store.get_tree(session_id=session_id, tree_id=tree_id)
    if tree is None:
        raise HTTPException(status_code=404, detail="Tree not found")
    return analyze_bonsai_tree(tree)


@router.get(
    "/sessions/{session_id}/bonsai/trees/{tree_id}/analysis/suggestion",
    response_model=BonsaiSearchSuggestion,
    dependencies=[Depends(verify_token)],
)
async def get_bonsai_search_suggestion(
    session_id: str,
    tree_id: str,
    policy: BonsaiSearchPolicy,
) -> BonsaiSearchSuggestion:
    _require_session(session_id)
    tree = bonsai_state_store.get_tree(session_id=session_id, tree_id=tree_id)
    if tree is None:
        raise HTTPException(status_code=404, detail="Tree not found")
    if policy == BonsaiSearchPolicy.greedy_tension:
        raise HTTPException(
            status_code=422,
            detail=(
                "Greedy Tension is available only in automated experiments "
                "because it requires lineage state."
            ),
        )
    return suggest_next_node(tree, policy)


@router.post(
    "/sessions/{session_id}/bonsai/trees/{tree_id}/nodes/{node_id}/grow",
    response_model=BonsaiGrowResponse,
    dependencies=[Depends(verify_token)],
)
async def grow_bonsai_node(session_id: str, tree_id: str, node_id: str) -> BonsaiGrowResponse:
    _require_session(session_id)
    try:
        grow_result = await bonsai_engine.grow(
            session_id=session_id,
            tree_id=tree_id,
            node_id=node_id,
            schedule_evaluation=True,
        )
    except ValueError as exc:
        detail = str(exc)
        if "not found" in detail.lower():
            raise HTTPException(status_code=404, detail=detail) from exc
        if "already been expanded" in detail.lower():
            raise HTTPException(status_code=409, detail=detail) from exc
        raise HTTPException(status_code=502, detail=detail) from exc

    tree = bonsai_state_store.get_tree(session_id=session_id, tree_id=tree_id)
    if tree is None:
        raise HTTPException(status_code=404, detail="Tree not found")
    return BonsaiGrowResponse(
        tree=tree,
        created_node_ids=grow_result.created_node_ids,
        status=grow_result.status,
        error_message=grow_result.error_message,
    )

from __future__ import annotations

from app.core.security import verify_token
from app.schemas.bonsai_experiment import (
    BonsaiExperiment,
    BonsaiExperimentCreateRequest,
)
from app.worldview.bonsai_experiment import bonsai_experiment_runner
from app.worldview.session_store import session_store
from fastapi import APIRouter, Depends, HTTPException, status

router = APIRouter()


def _require_session(session_id: str) -> None:
    if session_store.get(session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found")


@router.post(
    "/sessions/{session_id}/bonsai/experiments",
    response_model=BonsaiExperiment,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_token)],
)
async def create_bonsai_experiment(
    session_id: str,
    payload: BonsaiExperimentCreateRequest,
) -> BonsaiExperiment:
    _require_session(session_id)
    try:
        return bonsai_experiment_runner.start_experiment(
            session_id=session_id,
            request=payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/sessions/{session_id}/bonsai/experiments/{experiment_id}",
    response_model=BonsaiExperiment,
    dependencies=[Depends(verify_token)],
)
async def get_bonsai_experiment(
    session_id: str,
    experiment_id: str,
) -> BonsaiExperiment:
    _require_session(session_id)
    experiment = bonsai_experiment_runner.get_experiment(
        session_id=session_id,
        experiment_id=experiment_id,
    )
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return experiment

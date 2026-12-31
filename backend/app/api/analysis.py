from __future__ import annotations

import uuid
from typing import Dict, List, Optional

import chess
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.analysis.explainer import explain_candidate_move
from app.api.deps import get_current_user
from app.core.security import analysis_rate_limiter
from app.database.session import get_db
from app.engine.stockfish_service import stockfish_service
from app.models.analysis import AnalysisJob, CandidateMove, GameAnalysis, MoveEvaluation
from app.models.game import ImportedGame
from app.models.user import User
from app.schemas.analysis import (
    AnalysisJobStatusResponse,
    AnalysisStartRequest,
    CandidateMoveResponse,
    GameAnalysisResponse,
    InstantPositionRequest,
    MoveEvaluationResponse,
)
from app.workers.analysis_worker import (
    _load_cached_position,
    _save_cached_position,
    is_job_active,
    mark_job_cancelled,
    resolve_analysis_params,
    schedule_analysis_job,
)

router = APIRouter(prefix="/analysis", tags=["analysis"])


def _job_to_response(db: Session, job: AnalysisJob) -> AnalysisJobStatusResponse:
    analysis = db.execute(
        select(GameAnalysis).where(GameAnalysis.job_id == job.id)
    ).scalar_one_or_none()
    total = max(1, job.total_plies) if job.total_plies > 0 else 1
    pct = round(min(100.0, (job.completed_plies / total) * 100.0), 1)
    if job.status == "completed":
        pct = 100.0

    return AnalysisJobStatusResponse(
        id=job.id,
        game_id=job.game_id,
        status=job.status,
        preset=job.preset,
        depth=job.depth,
        time_limit_ms=job.time_limit_ms,
        multipv=job.multipv,
        total_plies=job.total_plies,
        completed_plies=job.completed_plies,
        current_depth=job.current_depth,
        progress_percent=pct,
        engine_name=job.engine_name,
        engine_version=job.engine_version,
        error_message=job.error_message,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
        analysis=GameAnalysisResponse.model_validate(analysis) if analysis else None,
    )


def _resolve_analysis_for_user(
    db: Session, analysis_or_job_id: uuid.UUID, user_id: uuid.UUID
) -> GameAnalysis:
    analysis = db.get(GameAnalysis, analysis_or_job_id)
    if not analysis:
        analysis = db.execute(
            select(GameAnalysis).where(GameAnalysis.job_id == analysis_or_job_id)
        ).scalar_one_or_none()
    if not analysis or analysis.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    return analysis


@router.get("/engine/info")
def get_engine_info(_: User = Depends(get_current_user)) -> dict:
    return stockfish_service.get_engine_info()


@router.post(
    "/start",
    response_model=AnalysisJobStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(analysis_rate_limiter)],
)
async def start_analysis(
    payload: AnalysisStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisJobStatusResponse:
    game = db.get(ImportedGame, payload.game_id)
    if not game or game.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game not found.")

    depth, time_ms, multipv = resolve_analysis_params(
        payload.preset, payload.depth, payload.time_limit_ms, payload.multipv
    )

    if not payload.force_reanalyze:
        # Reuse existing active or completed job at the same depth/multipv
        existing_job = db.execute(
            select(AnalysisJob)
            .where(
                AnalysisJob.game_id == game.id,
                AnalysisJob.user_id == current_user.id,
                AnalysisJob.depth == depth,
                AnalysisJob.multipv == multipv,
                AnalysisJob.status.in_(["queued", "running", "completed"]),
            )
            .order_by(AnalysisJob.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if existing_job:
            if existing_job.status == "completed" or is_job_active(existing_job.id):
                return _job_to_response(db, existing_job)
            # Clean up stale/orphaned job from a prior server restart
            existing_job.status = "failed"
            existing_job.error_message = "Previous analysis was interrupted before completion."
            db.commit()

    job = AnalysisJob(
        user_id=current_user.id,
        game_id=game.id,
        status="queued",
        preset=payload.preset,
        depth=depth,
        time_limit_ms=time_ms,
        multipv=multipv,
        total_plies=game.total_plies,
        completed_plies=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    schedule_analysis_job(job.id)
    return _job_to_response(db, job)


@router.post("/position", dependencies=[Depends(analysis_rate_limiter)])
async def analyze_single_position(
    payload: InstantPositionRequest,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        board = chess.Board(payload.fen)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid FEN: {exc}") from exc

    info = stockfish_service.get_engine_info()
    if not info.get("available"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stockfish engine is not available.",
        )

    engine_version = str(info["engine_version"])
    res = _load_cached_position(db, board.fen(), payload.depth, payload.multipv, engine_version)
    if res is None:
        res = await stockfish_service.analyze_position(
            fen=board.fen(),
            depth=payload.depth,
            movetime_ms=payload.time_limit_ms,
            multipv=payload.multipv,
        )
        if res.depth_reached > 0:
            _save_cached_position(db, board.fen(), payload.depth, payload.multipv, res)

    candidates = []
    for c in res.candidates:
        exp_adv, cand_exp = explain_candidate_move(
            fen=board.fen(),
            move_uci=c.move_uci,
            move_san=c.move_san,
            eval_cp=c.eval_cp,
            eval_mate=c.eval_mate,
            pv_san=c.pv_san,
            rank=c.rank,
        )
        candidates.append(
            CandidateMoveResponse(
                rank=c.rank,
                move_san=c.move_san,
                move_uci=c.move_uci,
                eval_cp=c.eval_cp,
                eval_mate=c.eval_mate,
                pv_uci=c.pv_uci,
                pv_san=c.pv_san,
                expected_advantage=exp_adv,
                explanation=cand_exp,
                depth_reached=c.depth_reached,
            )
        )

    return {
        "fen": board.fen(),
        "engine_name": res.engine_name,
        "engine_version": res.engine_version,
        "depth_requested": res.depth_requested,
        "depth_reached": res.depth_reached,
        "duration_ms": res.duration_ms,
        "eval_cp": res.eval_cp,
        "eval_mate": res.eval_mate,
        "is_checkmate": res.is_checkmate,
        "is_stalemate": res.is_stalemate,
        "candidates": candidates,
    }


@router.get("/job/{job_id}", response_model=AnalysisJobStatusResponse)
def get_job_status(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisJobStatusResponse:
    job = db.get(AnalysisJob, job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found.")
    if job.status in {"queued", "running"} and not is_job_active(job.id):
        job.status = "failed"
        job.error_message = "Analysis worker was interrupted. Click Run Stockfish to retry."
        db.commit()
    return _job_to_response(db, job)


@router.get("/{analysis_id}", response_model=AnalysisJobStatusResponse)
def get_analysis_or_job(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisJobStatusResponse:
    job = db.get(AnalysisJob, analysis_id)
    if job and job.user_id == current_user.id:
        return _job_to_response(db, job)

    analysis = db.get(GameAnalysis, analysis_id)
    if analysis and analysis.user_id == current_user.id:
        linked_job = db.get(AnalysisJob, analysis.job_id)
        if linked_job:
            return _job_to_response(db, linked_job)

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")


@router.get("/{analysis_id}/moves", response_model=List[MoveEvaluationResponse])
def get_analysis_moves(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MoveEvaluationResponse]:
    analysis = _resolve_analysis_for_user(db, analysis_id, current_user.id)
    evals = db.execute(
        select(MoveEvaluation)
        .options(selectinload(MoveEvaluation.candidate_moves))
        .where(MoveEvaluation.analysis_id == analysis.id)
        .order_by(MoveEvaluation.ply)
    ).scalars().all()
    return [MoveEvaluationResponse.model_validate(e) for e in evals]


@router.get("/{analysis_id}/candidates")
def get_analysis_candidates(
    analysis_id: uuid.UUID,
    ply: Optional[int] = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[int, List[CandidateMoveResponse]]:
    analysis = _resolve_analysis_for_user(db, analysis_id, current_user.id)
    stmt = (
        select(MoveEvaluation)
        .options(selectinload(MoveEvaluation.candidate_moves))
        .where(MoveEvaluation.analysis_id == analysis.id)
    )
    if ply is not None:
        stmt = stmt.where(MoveEvaluation.ply == ply)
    stmt = stmt.order_by(MoveEvaluation.ply)
    evals = db.execute(stmt).scalars().all()
    return {
        ev.ply: [CandidateMoveResponse.model_validate(c) for c in ev.candidate_moves]
        for ev in evals
    }


@router.post("/{analysis_id}/cancel")
def cancel_analysis(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    job = db.get(AnalysisJob, analysis_id)
    if not job:
        analysis = db.get(GameAnalysis, analysis_id)
        if analysis:
            job = db.get(AnalysisJob, analysis.job_id)
    if not job or job.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found.")

    if job.status in {"completed", "failed", "cancelled"}:
        return {"status": job.status, "message": f"Job is already {job.status}."}

    mark_job_cancelled(job.id)
    job.cancel_requested = True
    if job.status == "queued" or not is_job_active(job.id):
        job.status = "cancelled"
    db.commit()
    return {"status": "cancelling", "job_id": str(job.id)}

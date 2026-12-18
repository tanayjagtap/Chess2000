from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.analytics import TrainingHistory, TrainingRecommendation
from app.models.user import User
from app.schemas.training import (
    TrainingAttemptRequest,
    TrainingAttemptResponse,
    TrainingHistoryItem,
    TrainingRecommendationResponse,
)

router = APIRouter(prefix="/training", tags=["training"])


@router.get("/recommendations", response_model=List[TrainingRecommendationResponse])
def get_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[TrainingRecommendationResponse]:
    rows = db.execute(
        select(TrainingRecommendation)
        .where(TrainingRecommendation.user_id == current_user.id)
        .order_by(TrainingRecommendation.status.asc(), TrainingRecommendation.priority_score.desc())
    ).scalars().all()
    return [TrainingRecommendationResponse.model_validate(r) for r in rows]


@router.post("/attempt", response_model=TrainingAttemptResponse)
def submit_training_attempt(
    payload: TrainingAttemptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrainingAttemptResponse:
    rec = db.get(TrainingRecommendation, payload.recommendation_id)
    if not rec or rec.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Training recommendation not found.",
        )

    is_correct = payload.attempted_move_uci.strip().lower() == rec.solution_uci.strip().lower()
    if is_correct:
        rec.status = "completed"

    hist = TrainingHistory(
        user_id=current_user.id,
        recommendation_id=rec.id,
        category=rec.category,
        is_correct=is_correct,
        time_spent_seconds=payload.time_spent_seconds,
        attempted_move_uci=payload.attempted_move_uci.strip().lower(),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(hist)
    db.commit()

    all_hist = db.execute(
        select(TrainingHistory).where(TrainingHistory.user_id == current_user.id)
    ).scalars().all()
    total_completed = len(all_hist)
    total_correct = sum(1 for h in all_hist if h.is_correct)
    acc = round((total_correct / total_completed) * 100.0, 1) if total_completed else 0.0

    return TrainingAttemptResponse(
        is_correct=is_correct,
        expected_move_uci=rec.solution_uci,
        expected_move_san=rec.solution_san,
        pv_san=rec.pv_san or [rec.solution_san],
        accuracy_rate=acc,
        total_completed=total_completed,
        total_correct=total_correct,
    )


@router.get("/history")
def get_training_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    rows = db.execute(
        select(TrainingHistory)
        .where(TrainingHistory.user_id == current_user.id)
        .order_by(TrainingHistory.completed_at.desc())
    ).scalars().all()

    total_attempts = len(rows)
    correct_count = sum(1 for r in rows if r.is_correct)
    total_time = round(sum(r.time_spent_seconds for r in rows), 1)
    accuracy = round((correct_count / total_attempts) * 100.0, 1) if total_attempts else 0.0

    return {
        "total_attempts": total_attempts,
        "correct_count": correct_count,
        "accuracy": accuracy,
        "total_time_seconds": total_time,
        "items": [TrainingHistoryItem.model_validate(r) for r in rows[:50]],
    }

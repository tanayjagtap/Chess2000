from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TrainingAttemptRequest(BaseModel):
    recommendation_id: uuid.UUID
    attempted_move_uci: str = Field(min_length=4, max_length=6)
    time_spent_seconds: float = Field(default=0.0, ge=0.0, le=3600.0)


class TrainingRecommendationResponse(BaseModel):
    id: uuid.UUID
    weakness_key: str
    category: str
    title: str
    description: str
    difficulty: str
    fen: str
    solution_uci: str
    solution_san: str
    pv_san: Optional[List[str]] = None
    hint: str
    source_game_id: Optional[uuid.UUID] = None
    source_ply: Optional[int] = None
    priority_score: float
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TrainingAttemptResponse(BaseModel):
    is_correct: bool
    expected_move_uci: str
    expected_move_san: str
    pv_san: List[str] = Field(default_factory=list)
    accuracy_rate: float
    total_completed: int
    total_correct: int


class TrainingHistoryItem(BaseModel):
    id: uuid.UUID
    recommendation_id: Optional[uuid.UUID] = None
    category: str
    is_correct: bool
    time_spent_seconds: float
    attempted_move_uci: str
    completed_at: datetime

    model_config = {"from_attributes": True}

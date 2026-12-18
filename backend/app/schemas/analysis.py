from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AnalysisStartRequest(BaseModel):
    game_id: uuid.UUID
    preset: str = Field(default="standard", pattern=r"^(quick|standard|deep|custom)$")
    depth: Optional[int] = Field(default=None, ge=8, le=30)
    time_limit_ms: Optional[int] = Field(default=None, ge=200, le=15000)
    multipv: int = Field(default=3, ge=1, le=5)
    force_reanalyze: bool = False


class InstantPositionRequest(BaseModel):
    fen: str = Field(min_length=10, max_length=128)
    depth: int = Field(default=14, ge=8, le=26)
    time_limit_ms: int = Field(default=1200, ge=200, le=10000)
    multipv: int = Field(default=3, ge=1, le=5)


class CandidateMoveResponse(BaseModel):
    id: Optional[uuid.UUID] = None
    rank: int
    move_san: str
    move_uci: str
    eval_cp: Optional[int] = None
    eval_mate: Optional[int] = None
    pv_uci: List[str]
    pv_san: List[str]
    expected_advantage: str
    explanation: str
    depth_reached: int

    model_config = {"from_attributes": True}


class MoveEvaluationResponse(BaseModel):
    id: uuid.UUID
    ply: int
    move_number: int
    color: str
    san: str
    uci: str
    fen_before: str
    fen_after: str
    eval_before_cp: Optional[int] = None
    eval_after_cp: Optional[int] = None
    eval_before_mate: Optional[int] = None
    eval_after_mate: Optional[int] = None
    centipawn_loss: int
    classification: str
    game_phase: str
    best_move_san: Optional[str] = None
    best_move_uci: Optional[str] = None
    explanation: str
    tactical_consequences: str
    motifs_json: Optional[List[str]] = None
    is_critical: bool
    depth_reached: int
    candidate_moves: List[CandidateMoveResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class GameAnalysisResponse(BaseModel):
    id: uuid.UUID
    game_id: uuid.UUID
    job_id: uuid.UUID
    engine_name: str
    engine_version: str
    depth: int
    multipv: int
    duration_seconds: float
    white_accuracy: float
    black_accuracy: float
    player_accuracy: Optional[float] = None
    white_acpl: float
    black_acpl: float
    player_acpl: Optional[float] = None
    opening_accuracy: Optional[float] = None
    middlegame_accuracy: Optional[float] = None
    endgame_accuracy: Optional[float] = None
    inaccuracies_count: int
    mistakes_count: int
    blunders_count: int
    white_inaccuracies: int
    white_mistakes: int
    white_blunders: int
    black_inaccuracies: int
    black_mistakes: int
    black_blunders: int
    best_move_ply: Optional[int] = None
    worst_move_ply: Optional[int] = None
    missed_opportunity_ply: Optional[int] = None
    summary_text: str
    critical_moments_json: Optional[List[Dict[str, Any]]] = None
    thresholds_used: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AnalysisJobStatusResponse(BaseModel):
    id: uuid.UUID
    game_id: uuid.UUID
    status: str
    preset: str
    depth: int
    time_limit_ms: int
    multipv: int
    total_plies: int
    completed_plies: int
    current_depth: int
    progress_percent: float
    engine_name: Optional[str] = None
    engine_version: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    analysis: Optional[GameAnalysisResponse] = None

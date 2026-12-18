from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.game import ImportedGame


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    game_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default="queued", nullable=False, index=True
    )  # 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
    preset: Mapped[str] = mapped_column(String(24), default="standard", nullable=False)
    depth: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=1200, nullable=False)
    multipv: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    total_plies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_plies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engine_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    engine_version: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    game: Mapped["ImportedGame"] = relationship(back_populates="analysis_jobs")
    analysis: Mapped[Optional["GameAnalysis"]] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class GameAnalysis(Base):
    __tablename__ = "game_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("analysis_jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    engine_name: Mapped[str] = mapped_column(String(120), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(120), nullable=False)
    depth: Mapped[int] = mapped_column(Integer, nullable=False)
    multipv: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    white_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    black_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    player_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    white_acpl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    black_acpl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    player_acpl: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    opening_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    middlegame_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    endgame_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    inaccuracies_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mistakes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blunders_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    white_inaccuracies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    white_mistakes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    white_blunders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    black_inaccuracies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    black_mistakes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    black_blunders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    best_move_ply: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    worst_move_ply: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    missed_opportunity_ply: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    summary_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    critical_moments_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    thresholds_used: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    game: Mapped["ImportedGame"] = relationship(back_populates="analyses")
    job: Mapped["AnalysisJob"] = relationship(back_populates="analysis")
    move_evaluations: Mapped[List["MoveEvaluation"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", order_by="MoveEvaluation.ply"
    )


class MoveEvaluation(Base):
    __tablename__ = "move_evaluations"
    __table_args__ = (UniqueConstraint("analysis_id", "ply", name="uq_analysis_move_ply"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("game_analysis.id", ondelete="CASCADE"), nullable=False, index=True
    )
    game_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ply: Mapped[int] = mapped_column(Integer, nullable=False)
    move_number: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str] = mapped_column(String(10), nullable=False)
    san: Mapped[str] = mapped_column(String(32), nullable=False)
    uci: Mapped[str] = mapped_column(String(16), nullable=False)
    fen_before: Mapped[str] = mapped_column(String(128), nullable=False)
    fen_after: Mapped[str] = mapped_column(String(128), nullable=False)

    # All centipawn & mate scores stored from White's perspective (+ favors White, - favors Black)
    eval_before_cp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    eval_after_cp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    eval_before_mate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    eval_after_mate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    centipawn_loss: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    classification: Mapped[str] = mapped_column(String(32), nullable=False)
    game_phase: Mapped[str] = mapped_column(String(24), nullable=False)  # 'opening'|'middlegame'|'endgame'
    best_move_san: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    best_move_uci: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    tactical_consequences: Mapped[str] = mapped_column(Text, default="", nullable=False)
    motifs_json: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    is_critical: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    depth_reached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    analysis: Mapped["GameAnalysis"] = relationship(back_populates="move_evaluations")
    candidate_moves: Mapped[List["CandidateMove"]] = relationship(
        back_populates="move_evaluation", cascade="all, delete-orphan", order_by="CandidateMove.rank"
    )


class CandidateMove(Base):
    __tablename__ = "candidate_moves"
    __table_args__ = (UniqueConstraint("move_evaluation_id", "rank", name="uq_eval_candidate_rank"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    move_evaluation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("move_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)  # 1, 2, 3
    move_san: Mapped[str] = mapped_column(String(32), nullable=False)
    move_uci: Mapped[str] = mapped_column(String(16), nullable=False)
    eval_cp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # White perspective
    eval_mate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # White perspective
    pv_uci: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    pv_san: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    expected_advantage: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    depth_reached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    move_evaluation: Mapped["MoveEvaluation"] = relationship(back_populates="candidate_moves")


class PositionCache(Base):
    __tablename__ = "position_cache"
    __table_args__ = (
        UniqueConstraint("fen_normalized", "depth", "multipv", "engine_version", name="uq_pos_cache_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    fen_normalized: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    depth: Mapped[int] = mapped_column(Integer, nullable=False)
    multipv: Mapped[int] = mapped_column(Integer, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(120), nullable=False)
    depth_reached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    eval_cp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    eval_mate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    candidates_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

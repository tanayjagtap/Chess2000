from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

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
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PlayerStatistics(Base):
    __tablename__ = "player_statistics"
    __table_args__ = (UniqueConstraint("user_id", "period", name="uq_user_stats_period"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period: Mapped[str] = mapped_column(String(16), nullable=False)  # '7d'|'30d'|'90d'|'180d'|'all'
    total_games: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    analyzed_games: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    draws: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    win_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    loss_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    draw_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_acpl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_blunders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_mistakes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_inaccuracies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    white_win_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    black_win_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    white_avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    black_avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    opening_avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    middlegame_avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    endgame_avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ml_cluster_label: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    ml_trend_label: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    ml_model_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PlayerWeakness(Base):
    __tablename__ = "player_weaknesses"
    __table_args__ = (UniqueConstraint("user_id", "weakness_key", name="uq_user_weakness_key"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    weakness_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="ml-v1", nullable=False)
    metrics_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class OpeningStatistic(Base):
    __tablename__ = "opening_statistics"
    __table_args__ = (
        UniqueConstraint("user_id", "eco_code", "opening_name", "color", name="uq_user_opening_color"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    eco_code: Mapped[str] = mapped_column(String(16), nullable=False)
    opening_name: Mapped[str] = mapped_column(String(255), nullable=False)
    color: Mapped[str] = mapped_column(String(10), nullable=False)
    games_played: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    draws: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    win_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_acpl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    common_mistakes_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    recommendation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class TrainingRecommendation(Base):
    __tablename__ = "training_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    weakness_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(24), default="intermediate", nullable=False)
    fen: Mapped[str] = mapped_column(String(128), nullable=False)
    solution_uci: Mapped[str] = mapped_column(String(16), nullable=False)
    solution_san: Mapped[str] = mapped_column(String(32), nullable=False)
    pv_san: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    hint: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_game_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("imported_games.id", ondelete="SET NULL"), nullable=True
    )
    source_ply: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    priority_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class TrainingHistory(Base):
    __tablename__ = "training_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("training_recommendations.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    time_spent_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    attempted_move_uci: Mapped[str] = mapped_column(String(16), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

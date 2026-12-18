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
    from app.models.analysis import AnalysisJob, GameAnalysis
    from app.models.user import User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ImportedGame(Base):
    __tablename__ = "imported_games"
    __table_args__ = (
        UniqueConstraint("user_id", "platform", "platform_game_id", name="uq_user_platform_game"),
        UniqueConstraint("user_id", "game_hash", name="uq_user_game_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # 'pgn' | 'chesscom' | 'lichess'
    platform_game_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    game_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    pgn_text: Mapped[str] = mapped_column(Text, nullable=False)
    white_player: Mapped[str] = mapped_column(String(120), nullable=False)
    black_player: Mapped[str] = mapped_column(String(120), nullable=False)
    white_elo: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    black_elo: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    player_color: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # 'white' | 'black'
    result: Mapped[str] = mapped_column(String(16), nullable=False)  # '1-0' | '0-1' | '1/2-1/2' | '*'
    termination: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    time_control: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    time_class: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    eco_code: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, index=True)
    opening_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    event_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    site_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    played_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    total_plies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="imported_games")
    moves: Mapped[List["GameMove"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", order_by="GameMove.ply"
    )
    analyses: Mapped[List["GameAnalysis"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )
    analysis_jobs: Mapped[List["AnalysisJob"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )


class GameMove(Base):
    __tablename__ = "game_moves"
    __table_args__ = (UniqueConstraint("game_id", "ply", name="uq_game_move_ply"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ply: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based half-move index
    move_number: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str] = mapped_column(String(10), nullable=False)  # 'white' | 'black'
    san: Mapped[str] = mapped_column(String(32), nullable=False)
    uci: Mapped[str] = mapped_column(String(16), nullable=False)
    fen_before: Mapped[str] = mapped_column(String(128), nullable=False)
    fen_after: Mapped[str] = mapped_column(String(128), nullable=False)
    clock_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_capture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_check: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_checkmate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    game: Mapped["ImportedGame"] = relationship(back_populates="moves")

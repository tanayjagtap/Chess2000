from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ImportPGNRequest(BaseModel):
    pgn: str = Field(min_length=5)
    player_username: Optional[str] = Field(default=None, max_length=120)
    player_color: Optional[str] = Field(default=None, pattern=r"^(white|black)$")


class PlatformImportRequest(BaseModel):
    username: Optional[str] = Field(default=None, max_length=100)
    max_games: int = Field(default=20, ge=1, le=100)
    since_date: Optional[str] = None  # YYYY-MM-DD
    until_date: Optional[str] = None  # YYYY-MM-DD


class GameMoveResponse(BaseModel):
    ply: int
    move_number: int
    color: str
    san: str
    uci: str
    fen_before: str
    fen_after: str
    clock_seconds: Optional[float] = None
    is_capture: bool
    is_check: bool
    is_checkmate: bool

    model_config = {"from_attributes": True}


class GameSummaryItem(BaseModel):
    id: uuid.UUID
    platform: str
    platform_game_id: Optional[str] = None
    white_player: str
    black_player: str
    white_elo: Optional[int] = None
    black_elo: Optional[int] = None
    player_color: Optional[str] = None
    result: str
    termination: Optional[str] = None
    time_control: Optional[str] = None
    time_class: Optional[str] = None
    eco_code: Optional[str] = None
    opening_name: Optional[str] = None
    played_at: Optional[datetime] = None
    total_plies: int
    created_at: datetime
    latest_analysis_id: Optional[uuid.UUID] = None
    latest_analysis_status: Optional[str] = None
    player_accuracy: Optional[float] = None
    player_acpl: Optional[float] = None
    blunders_count: Optional[int] = None
    mistakes_count: Optional[int] = None
    inaccuracies_count: Optional[int] = None


class GameDetailResponse(GameSummaryItem):
    pgn_text: str
    event_name: Optional[str] = None
    site_url: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    moves: List[GameMoveResponse] = Field(default_factory=list)


class ImportBatchResponse(BaseModel):
    imported_count: int
    skipped_duplicates: int
    failed_count: int
    games: List[GameSummaryItem] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)

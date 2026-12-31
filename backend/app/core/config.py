from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


def _default_stockfish_path() -> str:
    candidates = [
        BASE_DIR / "bin" / "stockfish" / "stockfish" / "stockfish-windows-x86-64-universal.exe",
        BASE_DIR / "bin" / "stockfish" / "stockfish-windows-x86-64-universal.exe",
        BASE_DIR / "bin" / "stockfish" / "stockfish.exe",
        Path("/usr/games/stockfish"),
        Path("/usr/bin/stockfish"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return "stockfish"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Shunya Avatarni"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    API_PREFIX: str = "/api"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/chess2000"

    @model_validator(mode="after")
    def _normalize_database_url(self) -> "Settings":
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            self.DATABASE_URL = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            self.DATABASE_URL = "postgresql+psycopg://" + url[len("postgresql://") :]
        return self

    SECRET_KEY: str = "chess2000-dev-jwt-secret-change-in-production-9f8a7c6b5d"
    ENCRYPTION_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 365

    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )

    STOCKFISH_PATH: str = Field(default_factory=_default_stockfish_path)
    ENGINE_HASH_MB: int = 128
    ENGINE_THREADS: int = 2
    MAX_CONCURRENT_ENGINES: int = max(1, min(3, (os.cpu_count() or 2) // 2))
    DEFAULT_ANALYSIS_DEPTH: int = 14
    DEFAULT_MOVE_TIME_MS: int = 1200
    DEFAULT_MULTIPV: int = 3

    CHESSCOM_USER_AGENT: str = "Chess2000-Analyzer/1.0 (contact: support@chess2000.local)"
    LICHESS_CLIENT_ID: str = "chess2000-local-analyzer"
    LICHESS_REDIRECT_URI: str = "http://localhost:5173/accounts?lichess_callback=1"

    MAX_PGN_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB

    DEFAULT_THRESHOLDS: Dict[str, int] = Field(
        default_factory=lambda: {
            "excellent_max_cp": 15,
            "good_max_cp": 40,
            "inaccuracy_max_cp": 100,
            "mistake_max_cp": 250,
        }
    )


settings = Settings()

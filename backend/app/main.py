from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import accounts, analysis, auth, games, performance, training
from app.core.config import settings
from app.database.session import engine
from app.engine.stockfish_service import stockfish_service


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    yield
    stockfish_service.shutdown()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"https://.*\.(netlify|vercel)\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(accounts.router, prefix=settings.API_PREFIX)
app.include_router(games.router, prefix=settings.API_PREFIX)
app.include_router(analysis.router, prefix=settings.API_PREFIX)
app.include_router(performance.router, prefix=settings.API_PREFIX)
app.include_router(training.router, prefix=settings.API_PREFIX)


@app.get("/api/health")
def health_check() -> dict:
    db_ok = False
    db_err = None
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception as exc:
        db_err = str(exc)

    engine_info = stockfish_service.get_engine_info()
    return {
        "status": "ok" if (db_ok and engine_info.get("available")) else "degraded",
        "database": {"connected": db_ok, "error": db_err},
        "engine": engine_info,
    }

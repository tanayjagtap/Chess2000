from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.ml.analyzer import MIN_GAMES_FOR_ML, MIN_MOVES_FOR_ML, ML_MODEL_VERSION
from app.ml.evaluate_models import run_benchmark_evaluation
from app.database.session import get_db
from app.models.analysis import GameAnalysis
from app.models.analytics import OpeningStatistic, PlayerStatistics, PlayerWeakness
from app.models.game import ImportedGame
from app.models.user import ConnectedAccount, User
from app.services.analytics_service import PERIOD_DAYS, refresh_user_analytics

router = APIRouter(prefix="/performance", tags=["performance"])


@router.get("/overview")
def get_performance_overview(
    period: str = Query(default="all", pattern=r"^(7d|30d|90d|180d|all)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stats = db.execute(
        select(PlayerStatistics).where(
            PlayerStatistics.user_id == current_user.id,
            PlayerStatistics.period == period,
        )
    ).scalar_one_or_none()

    if stats is None:
        refresh_user_analytics(db, current_user.id)
        stats = db.execute(
            select(PlayerStatistics).where(
                PlayerStatistics.user_id == current_user.id,
                PlayerStatistics.period == period,
            )
        ).scalar_one_or_none()

    accounts = db.execute(
        select(ConnectedAccount).where(ConnectedAccount.user_id == current_user.id)
    ).scalars().all()

    ratings: List[Dict[str, Any]] = []
    for acc in accounts:
        if acc.ratings_json:
            ratings.append(
                {
                    "platform": acc.platform,
                    "username": acc.platform_username,
                    "ratings": acc.ratings_json,
                }
            )

    all_stats = db.execute(
        select(PlayerStatistics).where(
            PlayerStatistics.user_id == current_user.id,
            PlayerStatistics.period == "all",
        )
    ).scalar_one_or_none()

    return {
        "period": period,
        "total_games": stats.total_games if stats else 0,
        "analyzed_games": stats.analyzed_games if stats else 0,
        "wins": stats.wins if stats else 0,
        "losses": stats.losses if stats else 0,
        "draws": stats.draws if stats else 0,
        "win_rate": stats.win_rate if stats else 0.0,
        "loss_rate": stats.loss_rate if stats else 0.0,
        "draw_rate": stats.draw_rate if stats else 0.0,
        "avg_accuracy": stats.avg_accuracy if stats else 0.0,
        "avg_acpl": stats.avg_acpl if stats else 0.0,
        "total_blunders": stats.total_blunders if stats else 0,
        "total_mistakes": stats.total_mistakes if stats else 0,
        "total_inaccuracies": stats.total_inaccuracies if stats else 0,
        "white_win_rate": stats.white_win_rate if stats else 0.0,
        "black_win_rate": stats.black_win_rate if stats else 0.0,
        "white_avg_accuracy": stats.white_avg_accuracy if stats else 0.0,
        "black_avg_accuracy": stats.black_avg_accuracy if stats else 0.0,
        "opening_avg_accuracy": stats.opening_avg_accuracy if stats else 0.0,
        "middlegame_avg_accuracy": stats.middlegame_avg_accuracy if stats else 0.0,
        "endgame_avg_accuracy": stats.endgame_avg_accuracy if stats else 0.0,
        "ml_cluster_label": all_stats.ml_cluster_label if all_stats else "Insufficient Data",
        "ml_trend_label": all_stats.ml_trend_label if all_stats else "insufficient_data",
        "platform_ratings": ratings,
        "methodology": {
            "accuracy_formula": (
                "Derived from Stockfish centipawn evaluations converted via the logistic Win% curve "
                "(Win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)). Move accuracy = "
                "clamp(103.1668 * exp(-0.04354 * win_loss) - 3.1669, 0, 100)."
            ),
            "acpl_formula": "Mean non-negative centipawn evaluation loss per player move (capped at 1500 cp per move).",
        },
    }


@router.get("/progression")
def get_performance_progression(
    period: str = Query(default="all", pattern=r"^(7d|30d|90d|180d|all)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    days = PERIOD_DAYS[period]
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days is not None else None

    games = db.execute(
        select(ImportedGame)
        .where(ImportedGame.user_id == current_user.id)
        .order_by(ImportedGame.played_at.asc().nullslast(), ImportedGame.created_at.asc())
    ).scalars().all()

    if cutoff:
        games = [g for g in games if (g.played_at or g.created_at) >= cutoff]

    analyses = db.execute(
        select(GameAnalysis)
        .where(GameAnalysis.user_id == current_user.id)
        .order_by(GameAnalysis.created_at.desc())
    ).scalars().all()
    latest_by_game = {}
    for a in analyses:
        if a.game_id not in latest_by_game:
            latest_by_game[a.game_id] = a

    timeline: List[Dict[str, Any]] = []
    for g in games:
        dt = (g.played_at or g.created_at).strftime("%Y-%m-%d")
        a = latest_by_game.get(g.id)
        player_rating = None
        if g.player_color == "white":
            player_rating = g.white_elo
        elif g.player_color == "black":
            player_rating = g.black_elo

        timeline.append(
            {
                "game_id": str(g.id),
                "date": dt,
                "label": f"{g.white_player} vs {g.black_player}",
                "platform": g.platform,
                "rating": player_rating,
                "accuracy": a.player_accuracy if a else None,
                "acpl": a.player_acpl if a else None,
                "blunders": a.blunders_count if a else None,
                "mistakes": a.mistakes_count if a else None,
                "inaccuracies": a.inaccuracies_count if a else None,
            }
        )

    return {
        "period": period,
        "points": timeline,
    }


@router.get("/weaknesses")
def get_performance_weaknesses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    weaknesses = db.execute(
        select(PlayerWeakness)
        .where(PlayerWeakness.user_id == current_user.id)
        .order_by(PlayerWeakness.severity_score.desc())
    ).scalars().all()

    all_stats = db.execute(
        select(PlayerStatistics).where(
            PlayerStatistics.user_id == current_user.id,
            PlayerStatistics.period == "all",
        )
    ).scalar_one_or_none()

    analyzed_games = all_stats.analyzed_games if all_stats else 0

    return {
        "sufficient_data": analyzed_games >= MIN_GAMES_FOR_ML and len(weaknesses) >= 0 and (
            all_stats is not None and all_stats.ml_cluster_label != "Insufficient Data"
        ),
        "min_games_required": MIN_GAMES_FOR_ML,
        "min_moves_required": MIN_MOVES_FOR_ML,
        "analyzed_games": analyzed_games,
        "model_version": ML_MODEL_VERSION,
        "cluster_label": all_stats.ml_cluster_label if all_stats else "Insufficient Data",
        "trend_label": all_stats.ml_trend_label if all_stats else "insufficient_data",
        "limitations": (
            "Weakness detection requires at least 3 Stockfish-analyzed games and 30 player moves. "
            "No official Elo rating is predicted; trends reflect accuracy progression across analyzed games."
        ),
        "weaknesses": [
            {
                "id": str(w.id),
                "weakness_key": w.weakness_key,
                "title": w.title,
                "category": w.category,
                "severity_score": w.severity_score,
                "confidence": w.confidence,
                "evidence_count": w.evidence_count,
                "description": w.description,
                "recommendation": w.recommendation,
                "metrics": w.metrics_json or {},
                "detected_at": w.detected_at,
            }
            for w in weaknesses
        ],
    }


@router.get("/openings")
def get_opening_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = db.execute(
        select(OpeningStatistic)
        .where(OpeningStatistic.user_id == current_user.id)
        .order_by(OpeningStatistic.games_played.desc())
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "eco_code": r.eco_code,
            "opening_name": r.opening_name,
            "color": r.color,
            "games_played": r.games_played,
            "wins": r.wins,
            "losses": r.losses,
            "draws": r.draws,
            "win_rate": r.win_rate,
            "avg_accuracy": r.avg_accuracy,
            "avg_acpl": r.avg_acpl,
            "common_mistakes": r.common_mistakes_json or [],
            "recommendation": r.recommendation,
        }
        for r in rows
    ]


@router.get("/ml-benchmark")
def get_ml_benchmark(_: User = Depends(get_current_user)) -> Dict[str, Any]:
    return run_benchmark_evaluation()

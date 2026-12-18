from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import chess
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ml.analyzer import ML_MODEL_VERSION, analyze_player_ml
from app.ml.features import GameFeatureRow, extract_game_features
from app.models.analysis import GameAnalysis, MoveEvaluation
from app.models.analytics import (
    OpeningStatistic,
    PlayerStatistics,
    PlayerWeakness,
    TrainingRecommendation,
)
from app.models.game import GameMove, ImportedGame


PERIOD_DAYS = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "180d": 180,
    "all": None,
}


def _game_outcome_for_player(game: ImportedGame) -> str:
    if game.result == "1/2-1/2":
        return "draw"
    if game.player_color == "white":
        return "win" if game.result == "1-0" else ("loss" if game.result == "0-1" else "other")
    if game.player_color == "black":
        return "win" if game.result == "0-1" else ("loss" if game.result == "1-0" else "other")
    return "other"


def _latest_analysis_per_game(db: Session, user_id: uuid.UUID) -> Dict[uuid.UUID, GameAnalysis]:
    rows = db.execute(
        select(GameAnalysis)
        .where(GameAnalysis.user_id == user_id)
        .order_by(GameAnalysis.created_at.desc())
    ).scalars().all()
    out: Dict[uuid.UUID, GameAnalysis] = {}
    for a in rows:
        if a.game_id not in out:
            out[a.game_id] = a
    return out


def refresh_user_analytics(db: Session, user_id: uuid.UUID) -> None:
    games = db.execute(
        select(ImportedGame).where(ImportedGame.user_id == user_id)
    ).scalars().all()
    latest_analyses = _latest_analysis_per_game(db, user_id)
    now = datetime.now(timezone.utc)

    # 1. Compute PlayerStatistics for each filter period
    for period, days in PERIOD_DAYS.items():
        cutoff = now - timedelta(days=days) if days is not None else None
        p_games = [
            g for g in games if cutoff is None or (g.played_at or g.created_at) >= cutoff
        ]
        total_games = len(p_games)
        wins = sum(1 for g in p_games if _game_outcome_for_player(g) == "win")
        losses = sum(1 for g in p_games if _game_outcome_for_player(g) == "loss")
        draws = sum(1 for g in p_games if _game_outcome_for_player(g) == "draw")
        decided = wins + losses + draws

        win_rate = round((wins / decided) * 100.0, 2) if decided else 0.0
        loss_rate = round((losses / decided) * 100.0, 2) if decided else 0.0
        draw_rate = round((draws / decided) * 100.0, 2) if decided else 0.0

        white_games = [g for g in p_games if g.player_color == "white"]
        black_games = [g for g in p_games if g.player_color == "black"]
        w_wins = sum(1 for g in white_games if _game_outcome_for_player(g) == "win")
        b_wins = sum(1 for g in black_games if _game_outcome_for_player(g) == "win")
        white_win_rate = round((w_wins / len(white_games)) * 100.0, 2) if white_games else 0.0
        black_win_rate = round((b_wins / len(black_games)) * 100.0, 2) if black_games else 0.0

        analyzed = [latest_analyses[g.id] for g in p_games if g.id in latest_analyses]
        analyzed_games = len(analyzed)

        accs = [
            a.player_accuracy if a.player_accuracy is not None else (a.white_accuracy + a.black_accuracy) / 2.0
            for a in analyzed
        ]
        acpls = [
            a.player_acpl if a.player_acpl is not None else (a.white_acpl + a.black_acpl) / 2.0
            for a in analyzed
        ]
        w_accs = [a.white_accuracy for a in analyzed if latest_analyses]
        b_accs = [a.black_accuracy for a in analyzed if latest_analyses]

        # Color-specific accuracies based on games played as White vs Black
        g_by_id = {g.id: g for g in p_games}
        player_w_accs = [
            a.white_accuracy for a in analyzed if g_by_id[a.game_id].player_color in (None, "white")
        ]
        player_b_accs = [
            a.black_accuracy for a in analyzed if g_by_id[a.game_id].player_color in (None, "black")
        ]

        open_accs = [a.opening_accuracy for a in analyzed if a.opening_accuracy is not None]
        mid_accs = [a.middlegame_accuracy for a in analyzed if a.middlegame_accuracy is not None]
        end_accs = [a.endgame_accuracy for a in analyzed if a.endgame_accuracy is not None]

        existing = db.execute(
            select(PlayerStatistics).where(
                PlayerStatistics.user_id == user_id,
                PlayerStatistics.period == period,
            )
        ).scalar_one_or_none()
        if not existing:
            existing = PlayerStatistics(user_id=user_id, period=period)
            db.add(existing)

        existing.total_games = total_games
        existing.analyzed_games = analyzed_games
        existing.wins = wins
        existing.losses = losses
        existing.draws = draws
        existing.win_rate = win_rate
        existing.loss_rate = loss_rate
        existing.draw_rate = draw_rate
        existing.avg_accuracy = round(sum(accs) / len(accs), 2) if accs else 0.0
        existing.avg_acpl = round(sum(acpls) / len(acpls), 2) if acpls else 0.0
        existing.total_blunders = sum(a.blunders_count for a in analyzed)
        existing.total_mistakes = sum(a.mistakes_count for a in analyzed)
        existing.total_inaccuracies = sum(a.inaccuracies_count for a in analyzed)
        existing.white_win_rate = white_win_rate
        existing.black_win_rate = black_win_rate
        existing.white_avg_accuracy = round(sum(player_w_accs) / len(player_w_accs), 2) if player_w_accs else (
            round(sum(w_accs) / len(w_accs), 2) if w_accs else 0.0
        )
        existing.black_avg_accuracy = round(sum(player_b_accs) / len(player_b_accs), 2) if player_b_accs else (
            round(sum(b_accs) / len(b_accs), 2) if b_accs else 0.0
        )
        existing.opening_avg_accuracy = round(sum(open_accs) / len(open_accs), 2) if open_accs else 0.0
        existing.middlegame_avg_accuracy = round(sum(mid_accs) / len(mid_accs), 2) if mid_accs else 0.0
        existing.endgame_avg_accuracy = round(sum(end_accs) / len(end_accs), 2) if end_accs else 0.0
        existing.updated_at = now

    # 2. Opening statistics
    db.execute(delete(OpeningStatistic).where(OpeningStatistic.user_id == user_id))
    opening_buckets: Dict[Tuple[str, str, str], List[ImportedGame]] = defaultdict(list)
    for g in games:
        if not g.opening_name:
            continue  # Never invent opening names when unidentified
        eco = g.eco_code or "—"
        color = g.player_color or "both"
        opening_buckets[(eco, g.opening_name, color)].append(g)

    for (eco, name, color), o_games in opening_buckets.items():
        w = sum(1 for g in o_games if _game_outcome_for_player(g) == "win")
        l = sum(1 for g in o_games if _game_outcome_for_player(g) == "loss")
        d = sum(1 for g in o_games if _game_outcome_for_player(g) == "draw")
        decided = w + l + d
        win_r = round((w / decided) * 100.0, 2) if decided else 0.0

        o_analyses = [latest_analyses[g.id] for g in o_games if g.id in latest_analyses]
        accs = [
            a.opening_accuracy if a.opening_accuracy is not None else (a.player_accuracy or a.white_accuracy)
            for a in o_analyses
        ]
        acpls = [a.player_acpl if a.player_acpl is not None else a.white_acpl for a in o_analyses]
        avg_acc = round(sum(accs) / len(accs), 2) if accs else 0.0
        avg_acpl = round(sum(acpls) / len(acpls), 2) if acpls else 0.0

        common_mistakes: List[Dict[str, Any]] = []
        for a in o_analyses:
            early_errs = db.execute(
                select(MoveEvaluation).where(
                    MoveEvaluation.analysis_id == a.id,
                    MoveEvaluation.game_phase == "opening",
                    MoveEvaluation.classification.in_(["Mistake", "Blunder", "Inaccuracy"]),
                )
            ).scalars().all()
            for e in early_errs[:3]:
                common_mistakes.append(
                    {
                        "move_number": e.move_number,
                        "played": e.san,
                        "best": e.best_move_san,
                        "cp_loss": e.centipawn_loss,
                    }
                )

        if o_analyses and avg_acc < 78.0:
            rec = f"Review early move orders in {name}; average opening accuracy is {avg_acc:.1f}%."
        elif o_analyses:
            rec = f"Solid performance in {name} ({avg_acc:.1f}% opening accuracy). Focus on middlegame transitions."
        else:
            rec = f"Analyze your {name} games with Stockfish to surface opening accuracy insights."

        db.add(
            OpeningStatistic(
                user_id=user_id,
                eco_code=eco,
                opening_name=name,
                color=color,
                games_played=len(o_games),
                wins=w,
                losses=l,
                draws=d,
                win_rate=win_r,
                avg_accuracy=avg_acc,
                avg_acpl=avg_acpl,
                common_mistakes_json=common_mistakes[:5],
                recommendation=rec,
                updated_at=now,
            )
        )

    # 3. ML Feature Extraction + Weakness Detection + Personalized Training Puzzles
    feature_rows: List[GameFeatureRow] = []
    all_critical_candidates: List[Tuple[ImportedGame, MoveEvaluation]] = []

    for g in games:
        a = latest_analyses.get(g.id)
        if not a:
            continue
        evals = db.execute(
            select(MoveEvaluation).where(MoveEvaluation.analysis_id == a.id).order_by(MoveEvaluation.ply)
        ).scalars().all()
        g_moves = db.execute(
            select(GameMove).where(GameMove.game_id == g.id).order_by(GameMove.ply)
        ).scalars().all()
        feature_rows.append(extract_game_features(g, a, evals, g_moves))

        for ev in evals:
            is_player = g.player_color is None or ev.color == g.player_color
            if is_player and ev.classification in {"Mistake", "Blunder"} and ev.best_move_uci and ev.best_move_san:
                all_critical_candidates.append((g, ev))

    ml_profile = analyze_player_ml(feature_rows)

    # Update 'all' stats row with ML cluster & trend
    all_stats = db.execute(
        select(PlayerStatistics).where(
            PlayerStatistics.user_id == user_id,
            PlayerStatistics.period == "all",
        )
    ).scalar_one_or_none()
    if all_stats:
        all_stats.ml_cluster_label = ml_profile.cluster_label
        all_stats.ml_trend_label = ml_profile.trend_label
        all_stats.ml_model_version = ml_profile.model_version

    # Store detected weaknesses (only when sufficient evidence exists)
    db.execute(delete(PlayerWeakness).where(PlayerWeakness.user_id == user_id))
    for w in ml_profile.weaknesses:
        db.add(
            PlayerWeakness(
                user_id=user_id,
                weakness_key=w.weakness_key,
                title=w.title,
                category=w.category,
                severity_score=w.severity_score,
                confidence=w.confidence,
                evidence_count=w.evidence_count,
                description=w.description,
                recommendation=w.recommendation,
                model_version=ML_MODEL_VERSION,
                metrics_json=w.metrics,
                detected_at=now,
            )
        )

    # Refresh active training puzzles derived directly from the user's own analyzed critical mistakes
    existing_recs = db.execute(
        select(TrainingRecommendation).where(TrainingRecommendation.user_id == user_id)
    ).scalars().all()
    existing_keys = {(r.source_game_id, r.source_ply) for r in existing_recs if r.source_game_id}

    all_critical_candidates.sort(key=lambda pair: pair[1].centipawn_loss, reverse=True)
    for g, ev in all_critical_candidates[:15]:
        if (g.id, ev.ply) in existing_keys:
            continue
        board = chess.Board(ev.fen_before)
        if not ev.best_move_uci:
            continue
        try:
            mv = chess.Move.from_uci(ev.best_move_uci)
            if mv not in board.legal_moves:
                continue
        except Exception:
            continue

        # Map mistake type to weakness category
        if ev.game_phase == "endgame":
            wk_key = "endgame_technique"
            cat = "Endgame"
        elif ev.game_phase == "opening":
            wk_key = "opening_preparation"
            cat = "Opening"
        elif "king" in (ev.tactical_consequences or "").lower() or "mate" in (ev.tactical_consequences or "").lower():
            wk_key = "king_safety"
            cat = "King Safety"
        elif ev.eval_after_mate is not None and ev.eval_after_mate != 0:
            wk_key = "tactical_awareness"
            cat = "Checkmate Pattern"
        else:
            wk_key = "tactical_awareness"
            cat = "Tactics"

        difficulty = "advanced" if ev.centipawn_loss >= 350 else ("intermediate" if ev.centipawn_loss >= 150 else "beginner")
        side_label = "White" if ev.color == "white" else "Black"

        db.add(
            TrainingRecommendation(
                user_id=user_id,
                weakness_key=wk_key,
                category=cat,
                title=f"Find the best move as {side_label} (Move {ev.move_number})",
                description=(
                    f"From {g.white_player} vs {g.black_player}: you played {ev.san} "
                    f"({ev.classification}, -{ev.centipawn_loss} cp). Find Stockfish's strongest continuation."
                ),
                difficulty=difficulty,
                fen=ev.fen_before,
                solution_uci=ev.best_move_uci,
                solution_san=ev.best_move_san,
                pv_san=[ev.best_move_san],
                hint=f"Look for a {cat.lower()} resource that avoids the {ev.classification.lower()} {ev.san}.",
                source_game_id=g.id,
                source_ply=ev.ply,
                priority_score=float(ev.centipawn_loss),
                status="active",
                created_at=now,
            )
        )

    db.commit()

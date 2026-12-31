from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import chess
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.analysis.classifier import (
    classify_move,
    compute_centipawn_loss,
    compute_move_accuracy,
    detect_game_phase,
)
from app.analysis.eco_openings import identify_opening
from app.analysis.explainer import (
    explain_candidate_move,
    explain_played_move,
    format_eval_label,
)
from app.core.config import settings
from app.database.session import SessionLocal
from app.engine.stockfish_service import (
    EngineAnalysisResult,
    EngineCandidate,
    normalize_fen_for_cache,
    stockfish_service,
)
from app.models.analysis import (
    AnalysisJob,
    CandidateMove,
    GameAnalysis,
    MoveEvaluation,
    PositionCache,
)
from app.models.game import GameMove, ImportedGame
from app.models.user import User

logger = logging.getLogger(__name__)

# Active asyncio tasks keyed by job UUID string
_ACTIVE_JOBS: Dict[str, asyncio.Task[None]] = {}
_CANCELLED_JOBS: set[str] = set()

PRESET_CONFIG = {
    "quick": {"depth": 10, "time_limit_ms": 350},
    "standard": {"depth": 14, "time_limit_ms": 700},
    "deep": {"depth": 20, "time_limit_ms": 1500},
}


def is_job_active(job_id: uuid.UUID) -> bool:
    t = _ACTIVE_JOBS.get(str(job_id))
    return t is not None and not t.done()


def mark_job_cancelled(job_id: uuid.UUID) -> None:
    _CANCELLED_JOBS.add(str(job_id))


def resolve_analysis_params(
    preset: str,
    depth: Optional[int],
    time_limit_ms: Optional[int],
    multipv: int,
) -> tuple[int, int, int]:
    base = PRESET_CONFIG.get(preset, PRESET_CONFIG["standard"])
    final_depth = depth if depth is not None else base["depth"]
    final_time = time_limit_ms if time_limit_ms is not None else base["time_limit_ms"]
    return final_depth, final_time, max(1, min(multipv, 5))


def _load_cached_position(
    db: Session, fen: str, depth: int, multipv: int, engine_version: str
) -> Optional[EngineAnalysisResult]:
    norm = normalize_fen_for_cache(fen)
    row = db.execute(
        select(PositionCache).where(
            PositionCache.fen_normalized == norm,
            PositionCache.depth == depth,
            PositionCache.multipv == multipv,
            PositionCache.engine_version == engine_version,
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    cands = [
        EngineCandidate(
            rank=c["rank"],
            move_uci=c["move_uci"],
            move_san=c["move_san"],
            eval_cp=c.get("eval_cp"),
            eval_mate=c.get("eval_mate"),
            pv_uci=c.get("pv_uci", []),
            pv_san=c.get("pv_san", []),
            depth_reached=c.get("depth_reached", row.depth_reached),
        )
        for c in (row.candidates_json or [])
    ]
    board = chess.Board(fen)
    return EngineAnalysisResult(
        fen=fen,
        engine_name=f"Stockfish {engine_version}",
        engine_version=engine_version,
        depth_requested=depth,
        depth_reached=row.depth_reached,
        multipv=multipv,
        eval_cp=row.eval_cp,
        eval_mate=row.eval_mate,
        candidates=cands,
        is_checkmate=board.is_checkmate(),
        is_stalemate=board.is_stalemate(),
        legal_moves_count=board.legal_moves.count(),
        duration_ms=0.0,
    )


def _save_cached_position(
    db: Session, fen: str, depth: int, multipv: int, res: EngineAnalysisResult
) -> None:
    norm = normalize_fen_for_cache(fen)
    payload = [
        {
            "rank": c.rank,
            "move_uci": c.move_uci,
            "move_san": c.move_san,
            "eval_cp": c.eval_cp,
            "eval_mate": c.eval_mate,
            "pv_uci": c.pv_uci,
            "pv_san": c.pv_san,
            "depth_reached": c.depth_reached,
        }
        for c in res.candidates
    ]
    stmt = (
        pg_insert(PositionCache)
        .values(
            id=uuid.uuid4(),
            fen_normalized=norm,
            depth=depth,
            multipv=multipv,
            engine_version=res.engine_version,
            depth_reached=res.depth_reached,
            eval_cp=res.eval_cp,
            eval_mate=res.eval_mate,
            candidates_json=payload,
            created_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_nothing(
            index_elements=["fen_normalized", "depth", "multipv", "engine_version"]
        )
    )
    db.execute(stmt)
    db.commit()


def _avg(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return round(sum(values) / len(values), 2)


async def run_analysis_job(job_id: uuid.UUID) -> None:
    from app.services.analytics_service import refresh_user_analytics

    db = SessionLocal()
    start_ts = datetime.now(timezone.utc)
    try:
        job = db.get(AnalysisJob, job_id)
        if not job:
            return

        game = db.get(ImportedGame, job.game_id)
        user = db.get(User, job.user_id)
        if not game or not user:
            job.status = "failed"
            job.error_message = "Associated game or user not found."
            db.commit()
            return

        moves = db.execute(
            select(GameMove).where(GameMove.game_id == game.id).order_by(GameMove.ply)
        ).scalars().all()
        if not moves:
            job.status = "failed"
            job.error_message = "Game has no parsed moves."
            db.commit()
            return

        eng_info = stockfish_service.get_engine_info()
        if not eng_info.get("available"):
            job.status = "failed"
            job.error_message = str(eng_info.get("error") or "Stockfish binary unavailable.")
            db.commit()
            return

        engine_name = str(eng_info["engine_name"])
        engine_version = str(eng_info["engine_version"])

        job.status = "running"
        job.started_at = start_ts
        job.total_plies = len(moves)
        job.completed_plies = 0
        job.engine_name = engine_name
        job.engine_version = engine_version
        db.commit()

        thresholds = {**settings.DEFAULT_THRESHOLDS, **(user.custom_thresholds or {})}

        # Identify book plies so early recognized opening moves are tagged cleanly
        uci_seq = [m.uci for m in moves]
        _, _, book_plies = identify_opening(uci_seq, game.eco_code, game.opening_name)

        # Evaluate positions 0..N (fen_before for ply 1..N plus final fen_after for ply N)
        fens_to_eval: List[str] = [moves[0].fen_before] + [m.fen_after for m in moves]
        eval_results: List[EngineAnalysisResult] = []

        job_key = str(job_id)

        def is_cancelled() -> bool:
            return job_key in _CANCELLED_JOBS

        for idx, fen in enumerate(fens_to_eval):
            db.refresh(job)
            if job.cancel_requested or is_cancelled():
                job.status = "cancelled"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            cached = _load_cached_position(db, fen, job.depth, job.multipv, engine_version)
            if cached is not None:
                res = cached
            else:
                res = await stockfish_service.analyze_position(
                    fen=fen,
                    depth=job.depth,
                    movetime_ms=job.time_limit_ms,
                    multipv=job.multipv,
                    cancel_check=is_cancelled,
                )
                if res.depth_reached > 0:
                    _save_cached_position(db, fen, job.depth, job.multipv, res)

            eval_results.append(res)
            job.completed_plies = idx
            job.current_depth = res.depth_reached
            db.commit()

        # Build GameAnalysis and MoveEvaluation rows
        duration_sec = round((datetime.now(timezone.utc) - start_ts).total_seconds(), 2)
        analysis = GameAnalysis(
            game_id=game.id,
            user_id=user.id,
            job_id=job.id,
            engine_name=engine_name,
            engine_version=engine_version,
            depth=job.depth,
            multipv=job.multipv,
            duration_seconds=duration_sec,
            thresholds_used=thresholds,
        )
        db.add(analysis)
        db.flush()

        white_accs: List[float] = []
        black_accs: List[float] = []
        white_losses: List[int] = []
        black_losses: List[int] = []
        phase_accs: Dict[str, List[float]] = {"opening": [], "middlegame": [], "endgame": []}

        counts = {
            "white": {"Inaccuracy": 0, "Mistake": 0, "Blunder": 0},
            "black": {"Inaccuracy": 0, "Mistake": 0, "Blunder": 0},
        }

        best_move_ply: Optional[int] = None
        best_move_score = -1.0
        worst_move_ply: Optional[int] = None
        worst_cp_loss = -1
        missed_opp_ply: Optional[int] = None
        missed_opp_loss = 0
        critical_moments: List[Dict[str, Any]] = []

        for idx, move in enumerate(moves):
            before_res = eval_results[idx]
            after_res = eval_results[idx + 1]
            board_before = chess.Board(move.fen_before)
            phase = detect_game_phase(board_before, move.ply)

            top_cand = before_res.candidates[0] if before_res.candidates else None
            best_uci = top_cand.move_uci if top_cand else None
            best_san = top_cand.move_san if top_cand else None
            best_pv_san = top_cand.pv_san if top_cand else []

            cp_loss = compute_centipawn_loss(
                move.color,
                before_res.eval_cp,
                before_res.eval_mate,
                after_res.eval_cp,
                after_res.eval_mate,
            )
            move_acc = compute_move_accuracy(
                move.color,
                before_res.eval_cp,
                before_res.eval_mate,
                after_res.eval_cp,
                after_res.eval_mate,
            )

            is_book = move.ply <= book_plies and book_plies > 0
            classification = classify_move(
                color=move.color,
                played_uci=move.uci,
                best_uci=best_uci,
                cp_loss=cp_loss,
                legal_moves_count=before_res.legal_moves_count,
                before_cp=before_res.eval_cp,
                before_mate=before_res.eval_mate,
                after_cp=after_res.eval_cp,
                after_mate=after_res.eval_mate,
                is_book_move=is_book,
                thresholds=thresholds,
            )

            opp_top = after_res.candidates[0] if after_res.candidates else None
            explanation, tactical_conseq, motifs = explain_played_move(
                fen_before=move.fen_before,
                played_uci=move.uci,
                played_san=move.san,
                classification=classification,
                cp_loss=cp_loss,
                eval_before_cp=before_res.eval_cp,
                eval_before_mate=before_res.eval_mate,
                eval_after_cp=after_res.eval_cp,
                eval_after_mate=after_res.eval_mate,
                best_move_uci=best_uci,
                best_move_san=best_san,
                best_pv_san=best_pv_san,
                opponent_reply_uci=opp_top.move_uci if opp_top else None,
                opponent_reply_san=opp_top.move_san if opp_top else None,
                opponent_pv_san=opp_top.pv_san if opp_top else None,
            )

            is_critical = classification in {"Blunder", "Mistake"} or (
                classification == "Inaccuracy" and cp_loss >= 80
            )

            mv_eval = MoveEvaluation(
                analysis_id=analysis.id,
                game_id=game.id,
                ply=move.ply,
                move_number=move.move_number,
                color=move.color,
                san=move.san,
                uci=move.uci,
                fen_before=move.fen_before,
                fen_after=move.fen_after,
                eval_before_cp=before_res.eval_cp,
                eval_after_cp=after_res.eval_cp,
                eval_before_mate=before_res.eval_before_mate if hasattr(before_res, "eval_before_mate") else before_res.eval_mate,
                eval_after_mate=after_res.eval_mate,
                centipawn_loss=cp_loss,
                classification=classification,
                game_phase=phase,
                best_move_san=best_san,
                best_move_uci=best_uci,
                explanation=explanation,
                tactical_consequences=tactical_conseq,
                motifs_json=motifs,
                is_critical=is_critical,
                depth_reached=before_res.depth_reached,
            )
            db.add(mv_eval)
            db.flush()

            # Store Top 3 MultiPV candidate moves
            for cand in before_res.candidates[:3]:
                exp_adv, cand_exp = explain_candidate_move(
                    fen=move.fen_before,
                    move_uci=cand.move_uci,
                    move_san=cand.move_san,
                    eval_cp=cand.eval_cp,
                    eval_mate=cand.eval_mate,
                    pv_san=cand.pv_san,
                    rank=cand.rank,
                )
                db.add(
                    CandidateMove(
                        move_evaluation_id=mv_eval.id,
                        rank=cand.rank,
                        move_san=cand.move_san,
                        move_uci=cand.move_uci,
                        eval_cp=cand.eval_cp,
                        eval_mate=cand.eval_mate,
                        pv_uci=cand.pv_uci,
                        pv_san=cand.pv_san,
                        expected_advantage=exp_adv,
                        explanation=cand_exp,
                        depth_reached=cand.depth_reached,
                    )
                )

            # Accumulate per-side & per-phase stats
            if move.color == "white":
                white_accs.append(move_acc)
                white_losses.append(cp_loss)
            else:
                black_accs.append(move_acc)
                black_losses.append(cp_loss)

            if game.player_color is None or move.color == game.player_color:
                phase_accs[phase].append(move_acc)

            if classification in counts[move.color]:
                counts[move.color][classification] += 1

            is_player_move = game.player_color is None or move.color == game.player_color
            if is_player_move:
                if classification in {"Best Move", "Excellent"} and move_acc > best_move_score and not is_book:
                    best_move_score = move_acc
                    best_move_ply = move.ply
                if cp_loss > worst_cp_loss:
                    worst_cp_loss = cp_loss
                    worst_move_ply = move.ply
                if (
                    classification in {"Mistake", "Blunder", "Inaccuracy"}
                    and best_uci
                    and best_uci != move.uci
                    and cp_loss > missed_opp_loss
                ):
                    missed_opp_loss = cp_loss
                    missed_opp_ply = move.ply

            if is_critical:
                critical_moments.append(
                    {
                        "ply": move.ply,
                        "move_number": move.move_number,
                        "color": move.color,
                        "played_san": move.san,
                        "best_san": best_san,
                        "classification": classification,
                        "centipawn_loss": cp_loss,
                        "eval_after_label": format_eval_label(after_res.eval_cp, after_res.eval_mate),
                        "summary": f"{move.move_number}{'.' if move.color == 'white' else '...'} {move.san}: {explanation}",
                    }
                )

        analysis.white_accuracy = _avg(white_accs) or 0.0
        analysis.black_accuracy = _avg(black_accs) or 0.0
        analysis.white_acpl = round(sum(white_losses) / len(white_losses), 2) if white_losses else 0.0
        analysis.black_acpl = round(sum(black_losses) / len(black_losses), 2) if black_losses else 0.0

        if game.player_color == "white":
            analysis.player_accuracy = analysis.white_accuracy
            analysis.player_acpl = analysis.white_acpl
        elif game.player_color == "black":
            analysis.player_accuracy = analysis.black_accuracy
            analysis.player_acpl = analysis.black_acpl
        else:
            all_accs = white_accs + black_accs
            all_losses = white_losses + black_losses
            analysis.player_accuracy = _avg(all_accs)
            analysis.player_acpl = round(sum(all_losses) / len(all_losses), 2) if all_losses else 0.0

        analysis.opening_accuracy = _avg(phase_accs["opening"])
        analysis.middlegame_accuracy = _avg(phase_accs["middlegame"])
        analysis.endgame_accuracy = _avg(phase_accs["endgame"])

        analysis.white_inaccuracies = counts["white"]["Inaccuracy"]
        analysis.white_mistakes = counts["white"]["Mistake"]
        analysis.white_blunders = counts["white"]["Blunder"]
        analysis.black_inaccuracies = counts["black"]["Inaccuracy"]
        analysis.black_mistakes = counts["black"]["Mistake"]
        analysis.black_blunders = counts["black"]["Blunder"]

        if game.player_color in {"white", "black"}:
            c = counts[game.player_color]
            analysis.inaccuracies_count = c["Inaccuracy"]
            analysis.mistakes_count = c["Mistake"]
            analysis.blunders_count = c["Blunder"]
        else:
            analysis.inaccuracies_count = counts["white"]["Inaccuracy"] + counts["black"]["Inaccuracy"]
            analysis.mistakes_count = counts["white"]["Mistake"] + counts["black"]["Mistake"]
            analysis.blunders_count = counts["white"]["Blunder"] + counts["black"]["Blunder"]

        analysis.best_move_ply = best_move_ply
        analysis.worst_move_ply = worst_move_ply
        analysis.missed_opportunity_ply = missed_opp_ply
        analysis.critical_moments_json = sorted(
            critical_moments, key=lambda x: x["centipawn_loss"], reverse=True
        )[:10]

        opening_label = f"{game.eco_code} {game.opening_name}" if game.opening_name else "Unclassified Opening"
        analysis.summary_text = (
            f"{game.white_player} vs {game.black_player} ({game.result}) — {opening_label}. "
            f"Analyzed with {engine_name} at depth {job.depth} (MultiPV {job.multipv}) in {duration_sec}s. "
            f"White accuracy: {analysis.white_accuracy:.1f}% (ACPL {analysis.white_acpl:.1f}); "
            f"Black accuracy: {analysis.black_accuracy:.1f}% (ACPL {analysis.black_acpl:.1f}). "
            f"Critical errors flagged: {len(critical_moments)}."
        )

        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        db.commit()

        # Refresh aggregated player stats, openings, ML weaknesses, and training puzzles
        refresh_user_analytics(db, user.id)
    except Exception as exc:
        logger.exception("Analysis job %s failed: %s", job_id, exc)
        db.rollback()
        job = db.get(AnalysisJob, job_id)
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        _ACTIVE_JOBS.pop(str(job_id), None)
        _CANCELLED_JOBS.discard(str(job_id))
        db.close()


def schedule_analysis_job(job_id: uuid.UUID) -> None:
    key = str(job_id)
    _CANCELLED_JOBS.discard(key)
    if key in _ACTIVE_JOBS and not _ACTIVE_JOBS[key].done():
        return
    task = asyncio.create_task(run_analysis_job(job_id))
    _ACTIVE_JOBS[key] = task

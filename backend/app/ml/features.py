from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.models.analysis import GameAnalysis, MoveEvaluation
from app.models.game import GameMove, ImportedGame


FEATURE_COLUMNS = [
    "player_accuracy",
    "player_acpl",
    "blunders_per_game",
    "mistakes_per_game",
    "inaccuracies_per_game",
    "opening_accuracy",
    "middlegame_accuracy",
    "endgame_accuracy",
    "tactical_miss_rate",
    "king_safety_error_rate",
    "material_loss_rate",
    "defensive_error_rate",
    "time_pressure_error_rate",
]


@dataclass
class GameFeatureRow:
    game_id: str
    played_at_ts: float
    player_color: Optional[str]
    result_score: float  # 1.0 win, 0.5 draw, 0.0 loss
    features: Dict[str, float]
    total_player_moves: int
    has_clock_data: bool


def _result_score_for_player(result: str, player_color: Optional[str]) -> float:
    if result == "1/2-1/2":
        return 0.5
    if player_color == "white":
        return 1.0 if result == "1-0" else 0.0
    if player_color == "black":
        return 1.0 if result == "0-1" else 0.0
    return 0.5


def extract_game_features(
    game: ImportedGame,
    analysis: GameAnalysis,
    move_evals: List[MoveEvaluation],
    game_moves: List[GameMove],
) -> GameFeatureRow:
    """Extract normalized ML features for a single analyzed game."""
    move_clock_by_ply = {m.ply: m.clock_seconds for m in game_moves}
    target_color = game.player_color

    player_evals = [
        e for e in move_evals if (target_color is None or e.color == target_color)
    ]
    n_moves = max(1, len(player_evals))

    blunders = sum(1 for e in player_evals if e.classification == "Blunder")
    mistakes = sum(1 for e in player_evals if e.classification == "Mistake")
    inaccuracies = sum(1 for e in player_evals if e.classification == "Inaccuracy")

    tactical_misses = 0
    king_safety_errors = 0
    material_losses = 0
    defensive_errors = 0
    time_pressure_moves = 0
    time_pressure_errors = 0
    has_clock_data = False

    for ev in player_evals:
        is_error = ev.classification in {"Mistake", "Blunder"}
        conseq = (ev.tactical_consequences or "").lower()
        motifs = set(ev.motifs_json or [])

        if is_error and ("missed tactical opportunity" in conseq or "fork" in motifs or "pin" in motifs):
            tactical_misses += 1
        if is_error and ("king" in conseq or "mate" in conseq or "uncastled" in conseq):
            king_safety_errors += 1
        if is_error and ("undefended" in conseq or "material" in conseq or ev.centipawn_loss >= 200):
            material_losses += 1

        # Defensive error: position was already worse or equal (<= +50 cp from player perspective) and player erred
        sign = 1 if ev.color == "white" else -1
        before_cp = (ev.eval_before_cp or 0) * sign
        if is_error and before_cp <= -50:
            defensive_errors += 1

        clk = move_clock_by_ply.get(ev.ply)
        if clk is not None:
            has_clock_data = True
            if clk <= 30.0:
                time_pressure_moves += 1
                if ev.classification in {"Inaccuracy", "Mistake", "Blunder"}:
                    time_pressure_errors += 1

    player_acc = (
        analysis.player_accuracy
        if analysis.player_accuracy is not None
        else (analysis.white_accuracy + analysis.black_accuracy) / 2.0
    )
    player_acpl = (
        analysis.player_acpl
        if analysis.player_acpl is not None
        else (analysis.white_acpl + analysis.black_acpl) / 2.0
    )

    opening_acc = analysis.opening_accuracy if analysis.opening_accuracy is not None else player_acc
    mid_acc = analysis.middlegame_accuracy if analysis.middlegame_accuracy is not None else player_acc
    end_acc = analysis.endgame_accuracy if analysis.endgame_accuracy is not None else player_acc

    tp_rate = (
        time_pressure_errors / time_pressure_moves if time_pressure_moves > 0 else 0.0
    )

    ts = (game.played_at or game.created_at).timestamp()

    feats = {
        "player_accuracy": float(player_acc),
        "player_acpl": float(player_acpl),
        "blunders_per_game": float(blunders),
        "mistakes_per_game": float(mistakes),
        "inaccuracies_per_game": float(inaccuracies),
        "opening_accuracy": float(opening_acc),
        "middlegame_accuracy": float(mid_acc),
        "endgame_accuracy": float(end_acc),
        "tactical_miss_rate": float(tactical_misses / n_moves),
        "king_safety_error_rate": float(king_safety_errors / n_moves),
        "material_loss_rate": float(material_losses / n_moves),
        "defensive_error_rate": float(defensive_errors / n_moves),
        "time_pressure_error_rate": float(tp_rate),
    }

    return GameFeatureRow(
        game_id=str(game.id),
        played_at_ts=ts,
        player_color=target_color,
        result_score=_result_score_for_player(game.result, target_color),
        features=feats,
        total_player_moves=len(player_evals),
        has_clock_data=has_clock_data,
    )


def features_to_dataframe(rows: List[GameFeatureRow]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=FEATURE_COLUMNS)
    records = [r.features for r in rows]
    df = pd.DataFrame.from_records(records, columns=FEATURE_COLUMNS)
    return df.fillna(0.0).astype(float)

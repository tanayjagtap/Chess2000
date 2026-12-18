from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

import chess


DEFAULT_THRESHOLDS: Dict[str, int] = {
    "excellent_max_cp": 15,
    "good_max_cp": 40,
    "inaccuracy_max_cp": 100,
    "mistake_max_cp": 250,
}

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


def non_pawn_material(board: chess.Board) -> Tuple[int, int]:
    """Returns (white_non_pawn_material, black_non_pawn_material) in standard piece points."""
    white_pts = 0
    black_pts = 0
    for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        val = PIECE_VALUES[pt]
        white_pts += len(board.pieces(pt, chess.WHITE)) * val
        black_pts += len(board.pieces(pt, chess.BLACK)) * val
    return white_pts, black_pts


def detect_game_phase(board: chess.Board, ply: int) -> str:
    white_npm, black_npm = non_pawn_material(board)
    total_npm = white_npm + black_npm
    queens_count = len(board.pieces(chess.QUEEN, chess.WHITE)) + len(
        board.pieces(chess.QUEEN, chess.BLACK)
    )
    if (white_npm <= 13 and black_npm <= 13) or (queens_count == 0 and total_npm <= 22):
        return "endgame"
    if ply <= 20 and total_npm >= 52:
        return "opening"
    return "middlegame"


def eval_to_effective_cp(eval_cp: Optional[int], eval_mate: Optional[int]) -> int:
    """Convert White-perspective cp/mate score into bounded effective centipawns for loss calculations."""
    if eval_mate is not None:
        if eval_mate == 0:
            return 0
        sign = 1 if eval_mate > 0 else -1
        # Map mate in N to large bounded cp score (closer mate = higher magnitude)
        return sign * max(1500, 10000 - min(abs(eval_mate), 40) * 100)
    if eval_cp is None:
        return 0
    return max(-10000, min(10000, eval_cp))


def cp_to_win_percent(cp_white: int) -> float:
    """
    Standard Lichess logistic Win% model from White's perspective:
    Win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)
    Bounded to [0, 100].
    """
    clamped = max(-3000, min(3000, cp_white))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * clamped)) - 1.0)


def compute_centipawn_loss(
    color: str,
    before_cp: Optional[int],
    before_mate: Optional[int],
    after_cp: Optional[int],
    after_mate: Optional[int],
) -> int:
    """
    Computes non-negative centipawn loss from the moving player's perspective.
    Before and after scores are in White's perspective.
    """
    sign = 1 if color == "white" else -1
    before_player = eval_to_effective_cp(before_cp, before_mate) * sign
    after_player = eval_to_effective_cp(after_cp, after_mate) * sign
    # Cap extreme mate swings so ACPL remains meaningful while blunders stay high
    loss = max(0, before_player - after_player)
    return min(loss, 1500)


def compute_move_accuracy(
    color: str,
    before_cp: Optional[int],
    before_mate: Optional[int],
    after_cp: Optional[int],
    after_mate: Optional[int],
) -> float:
    """
    Lichess-derived move accuracy formula based on Win% drop:
    Accuracy = clamp(103.1668 * exp(-0.04354 * win_loss) - 3.1669, 0, 100)
    """
    b_cp = eval_to_effective_cp(before_cp, before_mate)
    a_cp = eval_to_effective_cp(after_cp, after_mate)

    win_before = cp_to_win_percent(b_cp)
    win_after = cp_to_win_percent(a_cp)

    if color == "black":
        win_before = 100.0 - win_before
        win_after = 100.0 - win_after

    win_loss = max(0.0, win_before - win_after)
    acc = 103.1668 * math.exp(-0.04354 * win_loss) - 3.1669
    return round(max(0.0, min(100.0, acc)), 2)


def classify_move(
    color: str,
    played_uci: str,
    best_uci: Optional[str],
    cp_loss: int,
    legal_moves_count: int,
    before_cp: Optional[int],
    before_mate: Optional[int],
    after_cp: Optional[int],
    after_mate: Optional[int],
    is_book_move: bool = False,
    thresholds: Optional[Dict[str, int]] = None,
) -> str:
    """
    Classifies a move into one of:
    Forced Move, Book Move, Best Move, Excellent, Good, Inaccuracy, Mistake, Blunder.
    Accounts for forced moves, mate transitions, and position context (already winning/losing).
    """
    cfg = {**DEFAULT_THRESHOLDS, **(thresholds or {})}

    if legal_moves_count <= 1:
        return "Forced Move"

    if is_book_move and cp_loss <= 30:
        return "Book Move"

    sign = 1 if color == "white" else -1
    before_mate_player = before_mate * sign if before_mate is not None else None
    after_mate_player = after_mate * sign if after_mate is not None else None

    # Blunder into opponent's forced mate when not already getting mated
    if after_mate_player is not None and after_mate_player < 0:
        if before_mate_player is None or before_mate_player >= 0:
            return "Blunder"

    # Missing an immediate/short forced mate (mate in <= 5) and losing the winning advantage
    if before_mate_player is not None and 0 < before_mate_player <= 5:
        if after_mate_player is None and eval_to_effective_cp(after_cp, None) * sign < 400:
            return "Blunder"

    if best_uci and played_uci == best_uci:
        return "Best Move"

    if cp_loss == 0:
        return "Best Move"

    # Context scaling: in completely winning (+700cp+) or lost (-700cp-) positions,
    # small inaccuracies in exact mate distance shouldn't over-penalize unless advantage flips.
    before_player_cp = eval_to_effective_cp(before_cp, before_mate) * sign
    after_player_cp = eval_to_effective_cp(after_cp, after_mate) * sign
    effective_loss = cp_loss
    if before_player_cp >= 700 and after_player_cp >= 500:
        effective_loss = int(cp_loss * 0.5)

    if effective_loss <= cfg["excellent_max_cp"]:
        return "Excellent"
    if effective_loss <= cfg["good_max_cp"]:
        return "Good"
    if effective_loss <= cfg["inaccuracy_max_cp"]:
        return "Inaccuracy"
    if effective_loss <= cfg["mistake_max_cp"]:
        return "Mistake"
    return "Blunder"

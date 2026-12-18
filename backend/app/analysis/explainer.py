from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import chess

from app.analysis.classifier import PIECE_VALUES, eval_to_effective_cp


CENTER_SQUARES = {chess.D4, chess.D5, chess.E4, chess.E5}
EXTENDED_CENTER = {chess.C3, chess.C4, chess.C5, chess.C6, chess.F3, chess.F4, chess.F5, chess.F6}


def format_eval_label(eval_cp: Optional[int], eval_mate: Optional[int]) -> str:
    if eval_mate is not None:
        if eval_mate > 0:
            return f"White has forced mate in {eval_mate}"
        if eval_mate < 0:
            return f"Black has forced mate in {abs(eval_mate)}"
        return "Checkmate"
    if eval_cp is None:
        return "Equal"
    pawns = eval_cp / 100.0
    if abs(pawns) < 0.25:
        return "Equal position (~0.0)"
    side = "White" if pawns > 0 else "Black"
    mag = abs(pawns)
    if mag < 0.8:
        return f"Slight edge for {side} ({pawns:+.2f})"
    if mag < 2.0:
        return f"Clear advantage for {side} ({pawns:+.2f})"
    return f"Winning advantage for {side} ({pawns:+.2f})"


def _material_balance(board: chess.Board, color: chess.Color) -> int:
    total = 0
    for pt, val in PIECE_VALUES.items():
        if pt == chess.KING:
            continue
        total += len(board.pieces(pt, color)) * val
        total -= len(board.pieces(pt, not color)) * val
    return total


def _hanging_pieces(board: chess.Board, color: chess.Color) -> List[str]:
    """Find pieces belonging to `color` that are attacked by the opponent and insufficiently defended."""
    hanging: List[str] = []
    opp = not color
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if not piece or piece.color != color or piece.piece_type == chess.KING:
            continue
        attackers = board.attackers(opp, sq)
        if not attackers:
            continue
        defenders = board.attackers(color, sq)
        if not defenders:
            hanging.append(f"{chess.piece_name(piece.piece_type)} on {chess.square_name(sq)}")
        else:
            min_att_val = min(
                PIECE_VALUES[board.piece_at(a).piece_type]  # type: ignore[union-attr]
                for a in attackers
            )
            if min_att_val < PIECE_VALUES[piece.piece_type]:
                hanging.append(f"{chess.piece_name(piece.piece_type)} on {chess.square_name(sq)}")
    return hanging


def _detect_motifs(board_before: chess.Board, move: chess.Move) -> List[str]:
    """Inspect real chess board geometry after `move` to detect verified tactical/positional motifs."""
    motifs: List[str] = []
    color = board_before.turn
    opp = not color
    piece = board_before.piece_at(move.from_square)

    if board_before.is_castling(move):
        motifs.append("king_safety")
    if board_before.is_capture(move):
        captured = board_before.piece_at(move.to_square)
        if captured and piece and PIECE_VALUES[captured.piece_type] > PIECE_VALUES[piece.piece_type]:
            motifs.append("winning_capture")
        else:
            motifs.append("capture")
    if move.promotion:
        motifs.append("promotion")

    after = board_before.copy(stack=False)
    after.push(move)

    if after.is_checkmate():
        motifs.append("checkmate")
    elif after.is_check():
        motifs.append("check")

    # Fork check: moved piece attacks >= 2 opponent non-pawn/king pieces or undefended pieces
    moved_piece = after.piece_at(move.to_square)
    if moved_piece and moved_piece.piece_type != chess.KING:
        attacks = after.attacks(move.to_square)
        high_targets = 0
        for sq in attacks:
            t = after.piece_at(sq)
            if t and t.color == opp:
                if t.piece_type in (chess.KING, chess.QUEEN, chess.ROOK) or not after.attackers(opp, sq):
                    high_targets += 1
        if high_targets >= 2:
            motifs.append("fork")

    # Pin check on opponent pieces
    for sq in chess.SQUARES:
        t = after.piece_at(sq)
        if t and t.color == opp and t.piece_type not in (chess.KING, chess.PAWN):
            if after.is_pinned(opp, sq):
                motifs.append("pin")
                break

    # Center control
    if move.to_square in CENTER_SQUARES:
        motifs.append("center_control")

    # Piece development (moving knight/bishop from back rank)
    if piece and piece.piece_type in (chess.KNIGHT, chess.BISHOP):
        home_rank = 0 if color == chess.WHITE else 7
        if chess.square_rank(move.from_square) == home_rank:
            motifs.append("development")

    # Exposed king check
    opp_king_sq = after.king(opp)
    if opp_king_sq is not None and len(after.attackers(color, opp_king_sq)) > 0:
        motifs.append("king_attack")

    return list(dict.fromkeys(motifs))


def explain_candidate_move(
    fen: str,
    move_uci: str,
    move_san: str,
    eval_cp: Optional[int],
    eval_mate: Optional[int],
    pv_san: List[str],
    rank: int,
) -> Tuple[str, str]:
    """
    Returns (expected_advantage, explanation) grounded strictly in board state + Stockfish PV.
    """
    board = chess.Board(fen)
    move = chess.Move.from_uci(move_uci)
    motifs = _detect_motifs(board, move)
    expected_advantage = format_eval_label(eval_cp, eval_mate)

    reasons: List[str] = []
    piece = board.piece_at(move.from_square)
    piece_name = chess.piece_name(piece.piece_type) if piece else "piece"

    if "checkmate" in motifs:
        reasons.append(f"{move_san} delivers immediate checkmate.")
    elif eval_mate is not None:
        side = "White" if eval_mate > 0 else "Black"
        reasons.append(f"{move_san} sets up a forced mate in {abs(eval_mate)} for {side}.")
    else:
        if "king_safety" in motifs:
            reasons.append("Castles the king to safety and connects the rooks.")
        if "winning_capture" in motifs:
            reasons.append("Wins material with a favorable capture.")
        elif "capture" in motifs:
            reasons.append("Exchanges or captures on a key square.")
        if "fork" in motifs:
            reasons.append(f"Creates a double attack with the {piece_name}.")
        if "pin" in motifs:
            reasons.append("Pins an opponent piece to a higher-value target.")
        if "check" in motifs:
            reasons.append("Gains tempo with a forcing check.")
        if "development" in motifs:
            reasons.append(f"Develops the {piece_name} to an active square.")
        if "center_control" in motifs:
            reasons.append("Contests or occupies key central squares.")
        if "promotion" in motifs:
            reasons.append("Promotes a pawn to gain decisive material.")

    if not reasons:
        if piece and piece.piece_type == chess.PAWN:
            reasons.append(f"Advances the pawn to {chess.square_name(move.to_square)} to claim space and improve structure.")
        else:
            reasons.append(f"Repositions the {piece_name} to {chess.square_name(move.to_square)} to improve piece coordination.")

    if pv_san and len(pv_san) >= 2:
        continuation = " ".join(pv_san[:5])
        reasons.append(f"Engine line: {continuation}.")

    return expected_advantage, " ".join(reasons)


def explain_played_move(
    fen_before: str,
    played_uci: str,
    played_san: str,
    classification: str,
    cp_loss: int,
    eval_before_cp: Optional[int],
    eval_before_mate: Optional[int],
    eval_after_cp: Optional[int],
    eval_after_mate: Optional[int],
    best_move_uci: Optional[str],
    best_move_san: Optional[str],
    best_pv_san: List[str],
) -> Tuple[str, str, List[str]]:
    """
    Produces (explanation, tactical_consequences, motifs) grounded strictly in board state & Stockfish analysis.
    """
    board_before = chess.Board(fen_before)
    color_enum = board_before.turn
    color_name = "White" if color_enum == chess.WHITE else "Black"
    opp_name = "Black" if color_enum == chess.WHITE else "White"
    move = chess.Move.from_uci(played_uci)

    board_after = board_before.copy(stack=False)
    board_after.push(move)

    motifs = _detect_motifs(board_before, move)
    hanging_own = _hanging_pieces(board_after, color_enum)
    hanging_opp = _hanging_pieces(board_after, not color_enum)

    sign = 1 if color_enum == chess.WHITE else -1
    before_player_mate = eval_before_mate * sign if eval_before_mate is not None else None
    after_player_mate = eval_after_mate * sign if eval_after_mate is not None else None

    parts: List[str] = []
    consequences: List[str] = []

    if classification == "Forced Move":
        parts.append(f"{played_san} is the only legal move in this position.")
    elif classification == "Book Move":
        parts.append(f"{played_san} follows recognized opening theory.")
    elif classification in {"Best Move", "Excellent", "Good"}:
        if "checkmate" in motifs:
            parts.append(f"{played_san} delivers checkmate.")
        else:
            detail_bits: List[str] = []
            if "king_safety" in motifs:
                detail_bits.append("secures king safety by castling")
            if "development" in motifs:
                detail_bits.append("develops an inactive piece")
            if "center_control" in motifs:
                detail_bits.append("strengthens central control")
            if "fork" in motifs:
                detail_bits.append("creates a double attack")
            if "pin" in motifs:
                detail_bits.append("creates a tactical pin")
            if "winning_capture" in motifs:
                detail_bits.append("wins material")
            elif "capture" in motifs:
                detail_bits.append("resolves tension favorably")
            if "check" in motifs:
                detail_bits.append("keeps the initiative with check")

            if detail_bits:
                parts.append(f"{played_san} is a strong choice that {', '.join(detail_bits)}.")
            else:
                parts.append(f"{played_san} maintains piece coordination and keeps the evaluation steady.")
            if cp_loss > 0:
                parts.append(f"(Only {cp_loss} cp difference from the top engine line.)")
    else:
        # Inaccuracy / Mistake / Blunder
        severity_word = classification.lower()
        parts.append(f"{played_san} is a {severity_word} (losing {cp_loss} centipawns of evaluation).")

        if after_player_mate is not None and after_player_mate < 0:
            consequences.append(
                f"Allows {opp_name} to force checkmate in {abs(after_player_mate)} moves."
            )
        elif before_player_mate is not None and before_player_mate > 0 and (after_player_mate is None or after_player_mate < 0):
            consequences.append(
                f"Misses a forced checkmate in {before_player_mate} for {color_name}."
            )

        if hanging_own:
            consequences.append(
                f"Leaves {', '.join(hanging_own[:2])} undefended or vulnerable to capture."
            )

        if board_before.is_castling(move) is False and not board_after.has_castling_rights(color_enum):
            king_sq = board_after.king(color_enum)
            if king_sq is not None and chess.square_file(king_sq) in (3, 4):
                consequences.append("Leaves the king uncastled in the center.")

        if best_move_san and best_move_uci != played_uci:
            # Check what the best move accomplished
            best_move_obj = chess.Move.from_uci(best_move_uci) if best_move_uci else None
            if best_move_obj and best_move_obj in board_before.legal_moves:
                best_motifs = _detect_motifs(board_before, best_move_obj)
                if "winning_capture" in best_motifs or "fork" in best_motifs or "checkmate" in best_motifs:
                    consequences.append(
                        f"Missed tactical opportunity: {best_move_san} created immediate forcing threats."
                    )
                else:
                    pv_str = f" ({' '.join(best_pv_san[:4])})" if best_pv_san else ""
                    consequences.append(
                        f"Stockfish preferred {best_move_san}{pv_str} to maintain a stronger position."
                    )

    if not consequences:
        if hanging_opp:
            consequences.append(f"Targets opponent's exposed {', '.join(hanging_opp[:2])}.")
        elif board_after.is_check():
            consequences.append(f"Places {opp_name}'s king in check.")
        else:
            consequences.append(format_eval_label(eval_after_cp, eval_after_mate) + ".")

    return " ".join(parts), " ".join(consequences), motifs

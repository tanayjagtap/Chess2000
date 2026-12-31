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


def _describe_motifs_human(motifs: List[str]) -> List[str]:
    descriptions: List[str] = []
    if "king_safety" in motifs:
        descriptions.append("castles the king to safety and connects the rooks")
    if "development" in motifs:
        descriptions.append("develops a minor piece into active play")
    if "center_control" in motifs:
        descriptions.append("strengthens control of central squares")
    if "fork" in motifs:
        descriptions.append("creates a double attack (fork)")
    if "pin" in motifs:
        descriptions.append("creates a tactical pin")
    if "winning_capture" in motifs:
        descriptions.append("wins material with a favorable capture")
    elif "capture" in motifs:
        descriptions.append("captures or trades on a contested square")
    if "check" in motifs:
        descriptions.append("gains tempo with check")
    if "promotion" in motifs:
        descriptions.append("promotes a pawn for decisive material")
    if "king_attack" in motifs:
        descriptions.append("pressures squares around the opponent's king")
    return descriptions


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
    opponent_reply_uci: Optional[str] = None,
    opponent_reply_san: Optional[str] = None,
    opponent_pv_san: Optional[List[str]] = None,
) -> Tuple[str, str, List[str]]:
    """
    Produces (explanation, tactical_consequences, motifs) grounded strictly in board state & Stockfish analysis.
    Explicitly explains WHY the move is good or bad.
    """
    board_before = chess.Board(fen_before)
    color_enum = board_before.turn
    color_name = "White" if color_enum == chess.WHITE else "Black"
    opp_name = "Black" if color_enum == chess.WHITE else "White"
    move = chess.Move.from_uci(played_uci)

    board_after = board_before.copy(stack=False)
    board_after.push(move)

    motifs = _detect_motifs(board_before, move)
    hanging_before = _hanging_pieces(board_before, color_enum)
    hanging_own = _hanging_pieces(board_after, color_enum)
    hanging_opp = _hanging_pieces(board_after, not color_enum)

    sign = 1 if color_enum == chess.WHITE else -1
    before_player_mate = eval_before_mate * sign if eval_before_mate is not None else None
    after_player_mate = eval_after_mate * sign if eval_after_mate is not None else None

    moved_piece = board_after.piece_at(move.to_square)
    moved_piece_name = chess.piece_name(moved_piece.piece_type) if moved_piece else "piece"

    # Inspect opponent's top Stockfish refutation if provided
    reply_motifs: List[str] = []
    reply_captures_piece: Optional[str] = None
    if opponent_reply_uci:
        try:
            reply_move = chess.Move.from_uci(opponent_reply_uci)
            if reply_move in board_after.legal_moves:
                reply_motifs = _detect_motifs(board_after, reply_move)
                cap_target = board_after.piece_at(reply_move.to_square)
                if cap_target and cap_target.color == color_enum:
                    reply_captures_piece = f"{chess.piece_name(cap_target.piece_type)} on {chess.square_name(reply_move.to_square)}"
        except Exception:
            pass

    parts: List[str] = []
    consequences: List[str] = []

    if classification == "Forced Move":
        parts.append(f"{played_san} is the only legal move available in this position.")
    elif classification == "Book Move":
        parts.append(
            f"{played_san} follows established opening theory and keeps the position balanced ({format_eval_label(eval_after_cp, eval_after_mate)})."
        )
    elif classification in {"Best Move", "Excellent", "Good"}:
        if "checkmate" in motifs:
            parts.append(f"{played_san} is good because it delivers immediate checkmate.")
        else:
            detail_bits = _describe_motifs_human(motifs)
            # Check if the played move saved a previously hanging piece
            rescued = [h for h in hanging_before if h not in hanging_own]
            if rescued:
                detail_bits.append(f"resolves the threat against your {rescued[0]}")

            if detail_bits:
                parts.append(f"{played_san} is a strong move because it {', '.join(detail_bits[:3])}.")
            else:
                parts.append(
                    f"{played_san} is solid because it improves piece coordination and keeps your position sound."
                )

            if cp_loss == 0:
                parts.append("It matches Stockfish's #1 choice.")
            elif cp_loss <= 15:
                parts.append(f"It stays within {cp_loss} centipawns of the top engine move.")
            else:
                parts.append(f"({cp_loss} centipawns below the top engine line.)")
    else:
        # Inaccuracy / Mistake / Blunder: clearly explain WHY it is bad
        severity_word = classification.lower()
        why_bad: List[str] = []

        if after_player_mate is not None and after_player_mate < 0:
            why_bad.append(f"it allows {opp_name} to force checkmate in {abs(after_player_mate)} moves")
        elif (
            before_player_mate is not None
            and before_player_mate > 0
            and (after_player_mate is None or after_player_mate < 0)
        ):
            why_bad.append(f"it misses a forced checkmate in {before_player_mate} for {color_name}")

        if hanging_own:
            why_bad.append(f"it leaves your {', '.join(hanging_own[:2])} undefended or under-protected")

        if moved_piece and moved_piece.piece_type != chess.KING:
            attackers = board_after.attackers(not color_enum, move.to_square)
            defenders = board_after.attackers(color_enum, move.to_square)
            if attackers and not defenders:
                why_bad.append(
                    f"it places the {moved_piece_name} on {chess.square_name(move.to_square)} where it can be captured for free"
                )

        if opponent_reply_san:
            if reply_captures_piece:
                why_bad.append(f"it allows {opponent_reply_san}, winning your {reply_captures_piece}")
            elif "fork" in reply_motifs:
                why_bad.append(f"it walks into {opponent_reply_san}, creating a double attack")
            elif "pin" in reply_motifs:
                why_bad.append(f"it permits {opponent_reply_san}, pinning your piece")
            elif "check" in reply_motifs:
                why_bad.append(f"it allows {opponent_reply_san} with a forcing check")

        if board_before.is_castling(move) is False and not board_after.has_castling_rights(color_enum):
            king_sq = board_after.king(color_enum)
            if king_sq is not None and chess.square_file(king_sq) in (3, 4):
                why_bad.append("it loses castling rights while the king remains exposed in the center")

        if why_bad:
            parts.append(
                f"{played_san} is a {severity_word} (-{cp_loss} cp) because {'; '.join(why_bad[:2])}."
            )
        else:
            parts.append(
                f"{played_san} is a {severity_word} that drops {cp_loss} centipawns of evaluation "
                f"({format_eval_label(eval_before_cp, eval_before_mate)} → {format_eval_label(eval_after_cp, eval_after_mate)})."
            )

        if opponent_reply_san and not any(opponent_reply_san in w for w in why_bad):
            pv_tail = f" ({' '.join((opponent_pv_san or [])[:4])})" if opponent_pv_san else ""
            consequences.append(f"Refutation: {opp_name} can answer with {opponent_reply_san}{pv_tail}.")

        if best_move_san and best_move_uci != played_uci:
            best_move_obj = chess.Move.from_uci(best_move_uci) if best_move_uci else None
            if best_move_obj and best_move_obj in board_before.legal_moves:
                best_motifs = _detect_motifs(board_before, best_move_obj)
                best_reasons = _describe_motifs_human(best_motifs)
                pv_str = f" ({' '.join(best_pv_san[:4])})" if best_pv_san else ""
                if "winning_capture" in best_motifs or "fork" in best_motifs or "checkmate" in best_motifs:
                    consequences.append(
                        f"Missed opportunity: {best_move_san}{pv_str} was much stronger because it {', '.join(best_reasons[:2])}."
                    )
                elif best_reasons:
                    consequences.append(
                        f"Better alternative: {best_move_san}{pv_str} {', '.join(best_reasons[:2])}."
                    )
                else:
                    consequences.append(
                        f"Stockfish preferred {best_move_san}{pv_str} to keep a stronger position."
                    )

    if not consequences:
        if hanging_opp:
            consequences.append(f"Creates pressure against opponent's exposed {', '.join(hanging_opp[:2])}.")
        elif board_after.is_check():
            consequences.append(f"Places {opp_name}'s king in check.")
        else:
            consequences.append(format_eval_label(eval_after_cp, eval_after_mate) + ".")

    return " ".join(parts), " ".join(consequences), motifs

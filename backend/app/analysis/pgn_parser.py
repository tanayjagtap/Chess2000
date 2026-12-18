from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import chess
import chess.pgn

from app.analysis.eco_openings import identify_opening


CLOCK_RE = re.compile(r"\[%clk\s+(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)\]")


@dataclass
class ParsedMove:
    ply: int
    move_number: int
    color: str
    san: str
    uci: str
    fen_before: str
    fen_after: str
    clock_seconds: Optional[float]
    is_capture: bool
    is_check: bool
    is_checkmate: bool


@dataclass
class ParsedGame:
    pgn_text: str
    game_hash: str
    white_player: str
    black_player: str
    white_elo: Optional[int]
    black_elo: Optional[int]
    player_color: Optional[str]
    result: str
    termination: Optional[str]
    time_control: Optional[str]
    time_class: Optional[str]
    eco_code: Optional[str]
    opening_name: Optional[str]
    event_name: Optional[str]
    site_url: Optional[str]
    played_at: Optional[datetime]
    total_plies: int
    book_plies: int
    moves: List[ParsedMove]
    metadata_json: Dict[str, Any]


def _parse_int(val: Optional[str]) -> Optional[int]:
    if not val or val in {"?", "-", ""}:
        return None
    try:
        return int(val)
    except ValueError:
        return None


def _parse_pgn_date(date_str: Optional[str], time_str: Optional[str] = None) -> Optional[datetime]:
    if not date_str or "?" in date_str:
        return None
    parts = date_str.strip().split(".")
    if len(parts) != 3:
        return None
    try:
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        hh, mm, ss = 0, 0, 0
        if time_str and ":" in time_str and "?" not in time_str:
            tparts = time_str.strip().split(":")
            if len(tparts) >= 2:
                hh = int(tparts[0])
                mm = int(tparts[1])
                ss = int(float(tparts[2])) if len(tparts) >= 3 else 0
        return datetime(y, m, d, hh, mm, ss, tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_clock_from_comment(comment: str) -> Optional[float]:
    if not comment:
        return None
    m = CLOCK_RE.search(comment)
    if not m:
        return None
    hours = int(m.group(1)) if m.group(1) else 0
    minutes = int(m.group(2))
    seconds = float(m.group(3))
    return round(hours * 3600 + minutes * 60 + seconds, 2)


def _infer_time_class(time_control: Optional[str]) -> Optional[str]:
    if not time_control or time_control in {"-", "?"}:
        return None
    if "/" in time_control:
        return "daily"
    base_str = time_control.split("+")[0]
    try:
        base_sec = int(base_str)
    except ValueError:
        return None
    if base_sec < 180:
        return "bullet"
    if base_sec < 600:
        return "blitz"
    if base_sec < 1800:
        return "rapid"
    return "classical"


def parse_pgn_games(
    pgn_content: str,
    player_username: Optional[str] = None,
    explicit_player_color: Optional[str] = None,
    max_games: int = 50,
) -> List[ParsedGame]:
    if not pgn_content or not pgn_content.strip():
        raise ValueError("PGN content is empty.")

    # Reject binary/null bytes
    if "\x00" in pgn_content:
        raise ValueError("Invalid PGN payload: null bytes are not permitted.")

    stream = io.StringIO(pgn_content.strip())
    parsed_games: List[ParsedGame] = []

    while len(parsed_games) < max_games:
        game = chess.pgn.read_game(stream)
        if game is None:
            break

        if game.errors:
            first_err = str(game.errors[0])
            raise ValueError(f"Invalid PGN or illegal move detected: {first_err}")

        headers = game.headers
        white = headers.get("White", "White").strip() or "White"
        black = headers.get("Black", "Black").strip() or "Black"
        result = headers.get("Result", "*").strip()
        if result not in {"1-0", "0-1", "1/2-1/2", "*"}:
            result = "*"

        board = game.board()
        moves: List[ParsedMove] = []
        uci_list: List[str] = []

        ply = 0
        for node in game.mainline():
            move = node.move
            if move not in board.legal_moves:
                raise ValueError(f"Illegal move '{move.uci()}' at ply {ply + 1}.")
            ply += 1
            move_number = board.fullmove_number
            color = "white" if board.turn == chess.WHITE else "black"
            fen_before = board.fen()
            san = board.san(move)
            uci = move.uci()
            is_capture = board.is_capture(move)
            board.push(move)
            fen_after = board.fen()
            is_check = board.is_check()
            is_checkmate = board.is_checkmate()
            node_comment = " ".join(getattr(node, "comments", None) or []) or getattr(node, "comment", "") or ""
            clock_sec = _parse_clock_from_comment(node_comment)
            if clock_sec is None and hasattr(node, "clock"):
                try:
                    clk_val = node.clock()
                    if clk_val is not None:
                        clock_sec = round(float(clk_val), 2)
                except Exception:
                    pass

            moves.append(
                ParsedMove(
                    ply=ply,
                    move_number=move_number,
                    color=color,
                    san=san,
                    uci=uci,
                    fen_before=fen_before,
                    fen_after=fen_after,
                    clock_seconds=clock_sec,
                    is_capture=is_capture,
                    is_check=is_check,
                    is_checkmate=is_checkmate,
                )
            )
            uci_list.append(uci)

        if not moves:
            raise ValueError("PGN game contains no legal moves.")

        eco_code, opening_name, book_plies = identify_opening(
            uci_list,
            header_eco=headers.get("ECO"),
            header_opening=headers.get("Opening") or headers.get("Variation"),
        )

        # Determine player color if username matches White or Black
        inferred_color = explicit_player_color
        if not inferred_color and player_username:
            uname = player_username.strip().lower()
            if white.lower() == uname:
                inferred_color = "white"
            elif black.lower() == uname:
                inferred_color = "black"

        exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
        normalized_pgn = game.accept(exporter)

        played_at = _parse_pgn_date(
            headers.get("UTCDate") or headers.get("Date"),
            headers.get("UTCTime"),
        )

        hash_basis = "|".join(
            [
                white.lower(),
                black.lower(),
                headers.get("Date", ""),
                result,
                " ".join(uci_list),
            ]
        )
        game_hash = hashlib.sha256(hash_basis.encode("utf-8")).hexdigest()

        time_control = headers.get("TimeControl")
        parsed_games.append(
            ParsedGame(
                pgn_text=normalized_pgn,
                game_hash=game_hash,
                white_player=white,
                black_player=black,
                white_elo=_parse_int(headers.get("WhiteElo")),
                black_elo=_parse_int(headers.get("BlackElo")),
                player_color=inferred_color,
                result=result,
                termination=headers.get("Termination"),
                time_control=time_control,
                time_class=_infer_time_class(time_control),
                eco_code=eco_code,
                opening_name=opening_name,
                event_name=headers.get("Event"),
                site_url=headers.get("Site") or headers.get("Link"),
                played_at=played_at,
                total_plies=len(moves),
                book_plies=book_plies,
                moves=moves,
                metadata_json={k: v for k, v in headers.items() if k not in {"White", "Black", "Result"}},
            )
        )

    if not parsed_games:
        raise ValueError("No valid chess games found in the provided PGN.")

    return parsed_games

from __future__ import annotations

import asyncio
import logging
import queue
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

import chess

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class EngineCandidate:
    rank: int
    move_uci: str
    move_san: str
    eval_cp: Optional[int]  # White's perspective
    eval_mate: Optional[int]  # White's perspective (+ White mates, - Black mates)
    pv_uci: List[str]
    pv_san: List[str]
    depth_reached: int


@dataclass
class EngineAnalysisResult:
    fen: str
    engine_name: str
    engine_version: str
    depth_requested: int
    depth_reached: int
    multipv: int
    eval_cp: Optional[int]  # White's perspective (from rank 1)
    eval_mate: Optional[int]  # White's perspective (from rank 1)
    candidates: List[EngineCandidate] = field(default_factory=list)
    is_checkmate: bool = False
    is_stalemate: bool = False
    legal_moves_count: int = 0
    duration_ms: float = 0.0


def normalize_fen_for_cache(fen: str) -> str:
    """Keep board, turn, castling, ep square; omit halfmove/fullmove clocks for safe transposition caching."""
    parts = fen.strip().split()
    if len(parts) >= 4:
        return " ".join(parts[:4])
    return fen.strip()


def _parse_uci_info_line(line: str) -> Optional[Dict[str, object]]:
    if not line.startswith("info ") or " score " not in line or " pv " not in line:
        return None
    if " upperbound" in line or " lowerbound" in line:
        # Ignore bound-only lines when exact PV scores exist, unless needed
        pass

    depth_match = re.search(r"\bdepth (\d+)", line)
    if not depth_match:
        return None
    depth = int(depth_match.group(1))

    multipv_match = re.search(r"\bmultipv (\d+)", line)
    multipv = int(multipv_match.group(1)) if multipv_match else 1

    score_cp: Optional[int] = None
    score_mate: Optional[int] = None
    cp_match = re.search(r"\bscore cp (-?\d+)", line)
    mate_match = re.search(r"\bscore mate (-?\d+)", line)
    if cp_match:
        score_cp = int(cp_match.group(1))
    elif mate_match:
        score_mate = int(mate_match.group(1))
    else:
        return None

    pv_match = re.search(r"\bpv (.+)$", line)
    if not pv_match:
        return None
    pv_moves = pv_match.group(1).strip().split()
    if not pv_moves:
        return None

    return {
        "depth": depth,
        "multipv": multipv,
        "score_cp": score_cp,
        "score_mate": score_mate,
        "pv": pv_moves,
    }


def _to_white_perspective(
    turn: chess.Color, score_cp: Optional[int], score_mate: Optional[int]
) -> tuple[Optional[int], Optional[int]]:
    sign = 1 if turn == chess.WHITE else -1
    cp_white = score_cp * sign if score_cp is not None else None
    mate_white = score_mate * sign if score_mate is not None else None
    return cp_white, mate_white


def _pv_uci_to_san(board: chess.Board, pv_uci: List[str], max_moves: int = 8) -> List[str]:
    temp = board.copy(stack=False)
    san_list: List[str] = []
    for uci_str in pv_uci[:max_moves]:
        try:
            move = chess.Move.from_uci(uci_str)
            if move not in temp.legal_moves:
                break
            san_list.append(temp.san(move))
            temp.push(move)
        except Exception:
            break
    return san_list


class StockfishUCIProcess:
    """Thread-safe wrapper around a single Stockfish UCI child process."""

    def __init__(self, binary_path: str, hash_mb: int = 128, threads: int = 2) -> None:
        self.binary_path = binary_path
        self.hash_mb = hash_mb
        self.threads = threads
        self._proc: Optional[subprocess.Popen[str]] = None
        self._lock = threading.Lock()
        self._line_queue: queue.Queue[Optional[str]] = queue.Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self.engine_name = "Stockfish"
        self.engine_version = "unknown"

    def _stdout_reader(self, proc: subprocess.Popen[str], q: queue.Queue[Optional[str]]) -> None:
        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                q.put(raw_line.rstrip("\r\n").strip())
        except Exception:
            pass
        finally:
            q.put(None)

    def start(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return
        path_obj = Path(self.binary_path)
        if not path_obj.exists() and self.binary_path != "stockfish":
            raise FileNotFoundError(f"Stockfish binary not found at: {self.binary_path}")

        self._line_queue = queue.Queue()
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._proc = subprocess.Popen(
            [self.binary_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            creationflags=creation_flags,
        )
        self._reader_thread = threading.Thread(
            target=self._stdout_reader,
            args=(self._proc, self._line_queue),
            daemon=True,
        )
        self._reader_thread.start()

        self._send("uci")
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            line = self._readline(timeout=1.0)
            if line is None:
                if self._proc.poll() is not None:
                    raise RuntimeError("Stockfish exited during UCI initialization.")
                continue
            if line.startswith("id name "):
                full_name = line[len("id name ") :].strip()
                self.engine_name = full_name
                parts = full_name.split()
                self.engine_version = parts[-1] if len(parts) > 1 else full_name
            elif line == "uciok":
                break
        else:
            self.close()
            raise TimeoutError("Timed out waiting for Stockfish UCI initialization.")

        self._send(f"setoption name Hash value {self.hash_mb}")
        self._send(f"setoption name Threads value {self.threads}")
        self._send("setoption name MultiPV value 3")
        self._wait_ready(timeout=30.0)

    def _send(self, cmd: str) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise RuntimeError("Stockfish process is not running.")
        self._proc.stdin.write(cmd + "\n")
        self._proc.stdin.flush()

    def _readline(self, timeout: float = 1.0) -> Optional[str]:
        try:
            return self._line_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def _wait_ready(self, timeout: float = 15.0) -> None:
        self._send("isready")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            line = self._readline(timeout=0.5)
            if line == "readyok":
                return
            if self._proc is not None and self._proc.poll() is not None:
                raise RuntimeError("Stockfish terminated while waiting for readyok.")
        raise TimeoutError("Stockfish did not respond with readyok.")

    def close(self) -> None:
        if self._proc is None:
            return
        try:
            if self._proc.poll() is None and self._proc.stdin is not None:
                self._proc.stdin.write("quit\n")
                self._proc.stdin.flush()
                self._proc.wait(timeout=2.0)
        except Exception:
            try:
                self._proc.kill()
            except Exception:
                pass
        finally:
            self._proc = None

    def analyze_fen(
        self,
        fen: str,
        depth: int = 14,
        movetime_ms: int = 1500,
        multipv: int = 3,
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_cb: Optional[Callable[[int], None]] = None,
    ) -> EngineAnalysisResult:
        board = chess.Board(fen)
        legal_count = board.legal_moves.count()

        if board.is_checkmate():
            mate_val = -1 if board.turn == chess.WHITE else 1
            # Side to move is checkmated immediately
            return EngineAnalysisResult(
                fen=fen,
                engine_name=self.engine_name,
                engine_version=self.engine_version,
                depth_requested=depth,
                depth_reached=0,
                multipv=multipv,
                eval_cp=None,
                eval_mate=0 if mate_val == 0 else (-1 if board.turn == chess.WHITE else 1),
                candidates=[],
                is_checkmate=True,
                is_stalemate=False,
                legal_moves_count=0,
                duration_ms=0.0,
            )

        if board.is_stalemate() or board.is_insufficient_material():
            return EngineAnalysisResult(
                fen=fen,
                engine_name=self.engine_name,
                engine_version=self.engine_version,
                depth_requested=depth,
                depth_reached=0,
                multipv=multipv,
                eval_cp=0,
                eval_mate=None,
                candidates=[],
                is_checkmate=False,
                is_stalemate=board.is_stalemate(),
                legal_moves_count=legal_count,
                duration_ms=0.0,
            )

        effective_multipv = max(1, min(multipv, legal_count))
        start_t = time.monotonic()

        with self._lock:
            self.start()
            assert self._proc is not None
            try:
                self._send(f"setoption name MultiPV value {effective_multipv}")
                self._wait_ready(timeout=15.0)
                self._send(f"position fen {fen}")
                self._send(f"go depth {depth} movetime {movetime_ms}")

                pv_by_rank: Dict[int, Dict[str, object]] = {}
                max_depth_seen = 0
                hard_timeout = (movetime_ms / 1000.0) + 15.0
                stop_sent = False

                while True:
                    if cancel_check and cancel_check() and not stop_sent:
                        self._send("stop")
                        stop_sent = True

                    if time.monotonic() - start_t > hard_timeout and not stop_sent:
                        self._send("stop")
                        stop_sent = True

                    if time.monotonic() - start_t > hard_timeout + 5.0:
                        raise TimeoutError("Stockfish hung during search; restarting process.")

                    line = self._readline(timeout=0.25)
                    if line is None:
                        if self._proc.poll() is not None:
                            raise RuntimeError("Stockfish process terminated unexpectedly.")
                        continue

                    if line.startswith("info "):
                        parsed = _parse_uci_info_line(line)
                        if parsed:
                            d = int(parsed["depth"])  # type: ignore[arg-type]
                            rank = int(parsed["multipv"])  # type: ignore[arg-type]
                            existing = pv_by_rank.get(rank)
                            if existing is None or d >= int(existing["depth"]):  # type: ignore[arg-type]
                                pv_by_rank[rank] = parsed
                            if d > max_depth_seen:
                                max_depth_seen = d
                                if progress_cb:
                                    progress_cb(max_depth_seen)
                    elif line.startswith("bestmove "):
                        break
            except Exception:
                self.close()
                raise

        duration_ms = round((time.monotonic() - start_t) * 1000.0, 2)

        candidates: List[EngineCandidate] = []
        for rank in sorted(pv_by_rank.keys()):
            entry = pv_by_rank[rank]
            pv_uci: List[str] = list(entry["pv"])  # type: ignore[arg-type]
            first_uci = pv_uci[0]
            try:
                first_move = chess.Move.from_uci(first_uci)
                if first_move not in board.legal_moves:
                    continue
                first_san = board.san(first_move)
            except Exception:
                continue

            cp_w, mate_w = _to_white_perspective(
                board.turn,
                entry["score_cp"],  # type: ignore[arg-type]
                entry["score_mate"],  # type: ignore[arg-type]
            )
            pv_san = _pv_uci_to_san(board, pv_uci)

            candidates.append(
                EngineCandidate(
                    rank=len(candidates) + 1,
                    move_uci=first_uci,
                    move_san=first_san,
                    eval_cp=cp_w,
                    eval_mate=mate_w,
                    pv_uci=pv_uci[:10],
                    pv_san=pv_san,
                    depth_reached=int(entry["depth"]),  # type: ignore[arg-type]
                )
            )

        top_cp = candidates[0].eval_cp if candidates else 0
        top_mate = candidates[0].eval_mate if candidates else None

        return EngineAnalysisResult(
            fen=fen,
            engine_name=self.engine_name,
            engine_version=self.engine_version,
            depth_requested=depth,
            depth_reached=max_depth_seen,
            multipv=effective_multipv,
            eval_cp=top_cp,
            eval_mate=top_mate,
            candidates=candidates,
            is_checkmate=False,
            is_stalemate=False,
            legal_moves_count=legal_count,
            duration_ms=duration_ms,
        )


class StockfishService:
    """Manages bounded concurrent Stockfish engine instances with async dispatch."""

    def __init__(self) -> None:
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_ENGINES)
        self._pool_lock = threading.Lock()
        self._idle_engines: List[StockfishUCIProcess] = []
        self._cached_info: Optional[tuple[str, str]] = None

    def _acquire_sync(self) -> StockfishUCIProcess:
        with self._pool_lock:
            if self._idle_engines:
                return self._idle_engines.pop()
        engine = StockfishUCIProcess(
            binary_path=settings.STOCKFISH_PATH,
            hash_mb=settings.ENGINE_HASH_MB,
            threads=settings.ENGINE_THREADS,
        )
        engine.start()
        self._cached_info = (engine.engine_name, engine.engine_version)
        return engine

    def _release_sync(self, engine: StockfishUCIProcess, healthy: bool = True) -> None:
        if not healthy:
            engine.close()
            return
        with self._pool_lock:
            if len(self._idle_engines) < settings.MAX_CONCURRENT_ENGINES:
                self._idle_engines.append(engine)
            else:
                engine.close()

    def get_engine_info(self) -> Dict[str, object]:
        if self._cached_info is not None:
            return {
                "available": True,
                "engine_name": self._cached_info[0],
                "engine_version": self._cached_info[1],
                "binary_path": settings.STOCKFISH_PATH,
                "max_concurrent": settings.MAX_CONCURRENT_ENGINES,
            }
        try:
            eng = self._acquire_sync()
            info = {
                "available": True,
                "engine_name": eng.engine_name,
                "engine_version": eng.engine_version,
                "binary_path": settings.STOCKFISH_PATH,
                "max_concurrent": settings.MAX_CONCURRENT_ENGINES,
            }
            self._release_sync(eng, healthy=True)
            return info
        except Exception as exc:
            logger.exception("Stockfish health check failed: %s", exc)
            return {
                "available": False,
                "engine_name": "Stockfish",
                "engine_version": "unavailable",
                "binary_path": settings.STOCKFISH_PATH,
                "error": str(exc),
            }

    def analyze_sync(
        self,
        fen: str,
        depth: int = 14,
        movetime_ms: int = 1200,
        multipv: int = 3,
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_cb: Optional[Callable[[int], None]] = None,
    ) -> EngineAnalysisResult:
        last_exc: Optional[Exception] = None
        for _attempt in range(2):
            engine = self._acquire_sync()
            healthy = True
            try:
                return engine.analyze_fen(
                    fen=fen,
                    depth=depth,
                    movetime_ms=movetime_ms,
                    multipv=multipv,
                    cancel_check=cancel_check,
                    progress_cb=progress_cb,
                )
            except Exception as exc:
                healthy = False
                last_exc = exc
            finally:
                self._release_sync(engine, healthy=healthy)
        assert last_exc is not None
        raise last_exc

    async def analyze_position(
        self,
        fen: str,
        depth: int = 14,
        movetime_ms: int = 1200,
        multipv: int = 3,
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_cb: Optional[Callable[[int], None]] = None,
    ) -> EngineAnalysisResult:
        async with self._semaphore:
            return await asyncio.to_thread(
                self.analyze_sync,
                fen,
                depth,
                movetime_ms,
                multipv,
                cancel_check,
                progress_cb,
            )

    def shutdown(self) -> None:
        with self._pool_lock:
            while self._idle_engines:
                eng = self._idle_engines.pop()
                eng.close()


stockfish_service = StockfishService()

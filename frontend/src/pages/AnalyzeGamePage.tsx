import React, { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Chess } from "chess.js";
import type { Key } from "chessground/types";
import {
  AlertCircle,
  ArrowLeftRight,
  ChevronFirst,
  ChevronLast,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileText,
  Pause,
  Play,
  RotateCcw,
  Square,
  Upload,
} from "lucide-react";
import { api } from "@/services/api";
import { useAuth } from "@/hooks/useAuth";
import type {
  AnalysisJobStatus,
  CandidateMove,
  GameDetail,
  GameSummary,
  MoveEvaluation,
} from "@/types/chess";
import {
  classificationBadgeClass,
  formatEvalScore,
  uciToSquares,
} from "@/utils/chessFormat";
import { ChessBoardPanel, type BoardArrow } from "@/components/chess/ChessBoardPanel";
import { EvalBar } from "@/components/chess/EvalBar";
import { Badge, Button, Card, Input, ProgressBar } from "@/components/ui/Primitives";

const STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export function AnalyzeGamePage() {
  const { gameId: routeGameId } = useParams<{ gameId?: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [recentGames, setRecentGames] = useState<GameSummary[]>([]);
  const [selectedGame, setSelectedGame] = useState<GameDetail | null>(null);
  const [pgnPaste, setPgnPaste] = useState("");
  const [pgnUser, setPgnUser] = useState("");
  const [importError, setImportError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);

  const [preset, setPreset] = useState<"quick" | "standard" | "deep">(
    user?.analysis_preset || "standard"
  );
  const [jobStatus, setJobStatus] = useState<AnalysisJobStatus | null>(null);
  const [moveEvals, setMoveEvals] = useState<MoveEvaluation[]>([]);
  const [engineInfo, setEngineInfo] = useState<{
    available: boolean;
    engine_name: string;
    engine_version: string;
  } | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);

  const [currentPly, setCurrentPly] = useState<number>(0);
  const [orientation, setOrientation] = useState<"white" | "black">("white");
  const [isPlaying, setIsPlaying] = useState(false);
  const [selectedCandidateRank, setSelectedCandidateRank] = useState<number | null>(null);
  const [previewLineStep, setPreviewLineStep] = useState<number>(0);

  const [sandboxFen, setSandboxFen] = useState<string | null>(null);
  const [sandboxLastMove, setSandboxLastMove] = useState<[Key, Key] | undefined>(undefined);
  const [sandboxCandidates, setSandboxCandidates] = useState<CandidateMove[] | null>(null);
  const [sandboxLoading, setSandboxLoading] = useState(false);
  const [liveEval, setLiveEval] = useState<{
    fen: string;
    eval_cp: number | null;
    eval_mate: number | null;
    candidates: CandidateMove[];
  } | null>(null);
  const [liveEvalLoading, setLiveEvalLoading] = useState(false);
  const [centerTab, setCenterTab] = useState<"moves" | "summary">("moves");

  const pollTimerRef = useRef<number | null>(null);
  const liveEvalCacheRef = useRef<
    Map<string, { eval_cp: number | null; eval_mate: number | null; candidates: CandidateMove[] }>
  >(new Map());

  useEffect(() => {
    api.getEngineInfo().then(setEngineInfo).catch(() => {});
    api.listGames({ limit: 30 }).then(setRecentGames).catch(() => {});
  }, []);

  useEffect(() => {
    if (!routeGameId) return;
    let active = true;
    async function load() {
      setAnalysisError(null);
      setSandboxFen(null);
      setSandboxCandidates(null);
      setSelectedCandidateRank(null);
      setPreviewLineStep(0);
      try {
        const g = await api.getGame(routeGameId!);
        if (!active) return;
        setSelectedGame(g);
        setCurrentPly(0);
        setOrientation(g.player_color === "black" ? "black" : "white");

        if (g.latest_analysis_id) {
          const [statusRes, evalsRes] = await Promise.all([
            api.getAnalysis(g.latest_analysis_id),
            api.getAnalysisMoves(g.latest_analysis_id),
          ]);
          if (!active) return;
          setJobStatus(statusRes);
          setMoveEvals(evalsRes);
        } else {
          setJobStatus(null);
          setMoveEvals([]);
        }
      } catch (err) {
        if (active) setAnalysisError(err instanceof Error ? err.message : "Failed to load game.");
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [routeGameId]);

  useEffect(() => {
    if (!jobStatus || !["queued", "running"].includes(jobStatus.status)) {
      return;
    }
    const id = window.setInterval(async () => {
      try {
        const updated = await api.getAnalysisJob(jobStatus.id);
        setJobStatus(updated);
        if (updated.status === "completed" && updated.analysis) {
          const evals = await api.getAnalysisMoves(updated.analysis.id);
          setMoveEvals(evals);
          window.clearInterval(id);
        } else if (updated.status === "failed" || updated.status === "cancelled") {
          window.clearInterval(id);
          if (updated.error_message) setAnalysisError(updated.error_message);
        }
      } catch {
        // ignore transient polling errors
      }
    }, 800);
    pollTimerRef.current = id;
    return () => window.clearInterval(id);
  }, [jobStatus?.id, jobStatus?.status]);

  useEffect(() => {
    if (!isPlaying || !selectedGame) return;
    if (currentPly >= selectedGame.moves.length) {
      setIsPlaying(false);
      return;
    }
    const t = window.setTimeout(() => {
      setCurrentPly((p) => Math.min(selectedGame.moves.length, p + 1));
    }, 900);
    return () => window.clearTimeout(t);
  }, [isPlaying, currentPly, selectedGame]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLInputElement) return;
      if (!selectedGame) return;
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        goToPly(Math.max(0, currentPly - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        goToPly(Math.min(selectedGame.moves.length, currentPly + 1));
      } else if (e.key === "Home") {
        goToPly(0);
      } else if (e.key === "End") {
        goToPly(selectedGame.moves.length);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedGame, currentPly]);

  const goToPly = (ply: number) => {
    setIsPlaying(false);
    setSandboxFen(null);
    setSandboxLastMove(undefined);
    setSandboxCandidates(null);
    setSelectedCandidateRank(null);
    setPreviewLineStep(0);
    setCurrentPly(ply);
  };

  const handleStartAnalysis = async (forceReanalyze = false) => {
    if (!selectedGame) return;
    setAnalysisError(null);
    try {
      const job = await api.startAnalysis({
        game_id: selectedGame.id,
        preset,
        multipv: 3,
        force_reanalyze: forceReanalyze,
      });
      setJobStatus(job);
      if (job.status === "completed" && job.analysis) {
        const evals = await api.getAnalysisMoves(job.analysis.id);
        setMoveEvals(evals);
      }
    } catch (err) {
      setAnalysisError(err instanceof Error ? err.message : "Failed to start Stockfish analysis.");
    }
  };

  const handleCancelAnalysis = async () => {
    if (!jobStatus) return;
    await api.cancelAnalysis(jobStatus.id).catch(() => {});
  };

  const handlePgnSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pgnPaste.trim()) return;
    setImporting(true);
    setImportError(null);
    try {
      const res = await api.importPgnText({
        pgn: pgnPaste,
        player_username: pgnUser.trim() || undefined,
      });
      if (res.games.length > 0) {
        setPgnPaste("");
        navigate(`/analyze/${res.games[0].id}`);
      } else {
        setImportError("This game was already imported. Select it from Imported Games.");
        const list = await api.listGames({ limit: 30 });
        setRecentGames(list);
      }
    } catch (err) {
      setImportError(err instanceof Error ? err.message : "Invalid PGN.");
    } finally {
      setImporting(false);
    }
  };

  const handlePgnUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    setImportError(null);
    try {
      const res = await api.uploadPgnFile(file, pgnUser.trim() || undefined);
      if (res.games.length > 0) {
        navigate(`/analyze/${res.games[0].id}`);
      } else {
        setImportError("Games in this PGN were already imported. Select from the list.");
        const list = await api.listGames({ limit: 30 });
        setRecentGames(list);
      }
    } catch (err) {
      setImportError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setImporting(false);
      e.target.value = "";
    }
  };

  const playedMoveEval: MoveEvaluation | null = useMemo(() => {
    if (currentPly <= 0 || moveEvals.length === 0) return null;
    return moveEvals.find((m) => m.ply === currentPly) || null;
  }, [currentPly, moveEvals]);

  const positionCandidates: CandidateMove[] = useMemo(() => {
    if (sandboxCandidates) return sandboxCandidates;
    if (moveEvals.length > 0) {
      if (currentPly > 0) {
        return playedMoveEval?.candidate_moves || [];
      }
      return moveEvals[0]?.candidate_moves || [];
    }
    if (liveEval && liveEval.fen === displayFenFallback()) {
      return liveEval.candidates;
    }
    return [];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sandboxCandidates, moveEvals, currentPly, playedMoveEval, liveEval, selectedGame]);

  function displayFenFallback(): string {
    if (!selectedGame) return STARTING_FEN;
    return currentPly === 0
      ? selectedGame.moves[0]?.fen_before || STARTING_FEN
      : selectedGame.moves[currentPly - 1]?.fen_after || STARTING_FEN;
  }

  const activeCandidate: CandidateMove | null = useMemo(() => {
    if (selectedCandidateRank === null) return null;
    return positionCandidates.find((c) => c.rank === selectedCandidateRank) || null;
  }, [positionCandidates, selectedCandidateRank]);

  const { displayFen, displayLastMove } = useMemo(() => {
    if (sandboxFen) {
      return { displayFen: sandboxFen, displayLastMove: sandboxLastMove };
    }
    if (!selectedGame) {
      return { displayFen: STARTING_FEN, displayLastMove: undefined };
    }
    const baseFen =
      currentPly === 0
        ? selectedGame.moves[0]?.fen_before || STARTING_FEN
        : selectedGame.moves[currentPly - 1]?.fen_after || STARTING_FEN;

    const baseMove =
      currentPly > 0 ? uciToSquares(selectedGame.moves[currentPly - 1]?.uci) || undefined : undefined;

    if (activeCandidate && previewLineStep > 0) {
      const startPreviewFen =
        currentPly > 0
          ? selectedGame.moves[currentPly - 1]?.fen_before || STARTING_FEN
          : baseFen;
      try {
        const chess = new Chess(startPreviewFen);
        let lastSq: [Key, Key] | undefined = undefined;
        const steps = Math.min(previewLineStep, activeCandidate.pv_uci.length);
        for (let i = 0; i < steps; i++) {
          const uci = activeCandidate.pv_uci[i];
          const m = chess.move({
            from: uci.slice(0, 2),
            to: uci.slice(2, 4),
            promotion: uci.length > 4 ? uci[4] : undefined,
          });
          if (m) lastSq = [m.from as Key, m.to as Key];
        }
        return { displayFen: chess.fen(), displayLastMove: lastSq };
      } catch {
        return { displayFen: baseFen, displayLastMove: baseMove };
      }
    }

    return { displayFen: baseFen, displayLastMove: baseMove };
  }, [sandboxFen, sandboxLastMove, selectedGame, currentPly, activeCandidate, previewLineStep]);

  const arrows: BoardArrow[] = useMemo(() => {
    if (previewLineStep > 0) return [];
    const list: BoardArrow[] = [];
    const best = positionCandidates[0];
    if (best) {
      const sq = uciToSquares(best.move_uci);
      if (sq) list.push({ from: sq[0], to: sq[1], brush: "green" });
    }
    if (activeCandidate && activeCandidate.rank !== 1) {
      const sq = uciToSquares(activeCandidate.move_uci);
      if (sq) list.push({ from: sq[0], to: sq[1], brush: "blue" });
    }
    if (
      playedMoveEval &&
      ["Mistake", "Blunder"].includes(playedMoveEval.classification) &&
      best &&
      best.pv_uci.length >= 2 &&
      !sandboxFen
    ) {
      const threatSq = uciToSquares(best.pv_uci[1]);
      if (threatSq) list.push({ from: threatSq[0], to: threatSq[1], brush: "yellow" });
    }
    return list;
  }, [positionCandidates, activeCandidate, playedMoveEval, previewLineStep, sandboxFen]);

  const handleBoardMove = async (
    from: string,
    to: string,
    _uci: string,
    _san: string,
    nextFen: string
  ) => {
    setIsPlaying(false);
    setSelectedCandidateRank(null);
    setPreviewLineStep(0);
    setSandboxFen(nextFen);
    setSandboxLastMove([from as Key, to as Key]);
    setSandboxLoading(true);
    try {
      const res = await api.analyzePosition({
        fen: nextFen,
        depth: preset === "deep" ? 18 : preset === "quick" ? 12 : 14,
        time_limit_ms: 1000,
        multipv: 3,
      });
      setSandboxCandidates(res.candidates);
    } catch {
      setSandboxCandidates(null);
    } finally {
      setSandboxLoading(false);
    }
  };

  const boardTerminal = useMemo(() => {
    try {
      const chess = new Chess(displayFen);
      const isCheckmate = chess.isCheckmate();
      const isStalemate = chess.isStalemate();
      const checkmateWinner: "white" | "black" | null = isCheckmate
        ? chess.turn() === "w"
          ? "black"
          : "white"
        : null;
      return { isCheckmate, isStalemate, checkmateWinner };
    } catch {
      return { isCheckmate: false, isStalemate: false, checkmateWinner: null };
    }
  }, [displayFen]);

  const hasStoredGameEval =
    currentPly === 0 ? moveEvals.length > 0 : Boolean(playedMoveEval);
  const isJobActive =
    jobStatus?.status === "queued" || jobStatus?.status === "running";

  useEffect(() => {
    if (
      !selectedGame ||
      isJobActive ||
      isPlaying ||
      sandboxFen ||
      hasStoredGameEval ||
      boardTerminal.isCheckmate ||
      boardTerminal.isStalemate
    ) {
      return;
    }

    const cached = liveEvalCacheRef.current.get(displayFen);
    if (cached) {
      setLiveEval({ fen: displayFen, ...cached });
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setLiveEvalLoading(true);
      try {
        const res = await api.analyzePosition({
          fen: displayFen,
          depth: 10,
          time_limit_ms: 450,
          multipv: 3,
        });
        if (cancelled) return;
        const entry = {
          eval_cp: res.eval_cp ?? res.candidates[0]?.eval_cp ?? null,
          eval_mate: res.eval_mate ?? res.candidates[0]?.eval_mate ?? null,
          candidates: res.candidates,
        };
        liveEvalCacheRef.current.set(displayFen, entry);
        setLiveEval({ fen: displayFen, ...entry });
      } catch {
        // Silent fallback if engine is busy
      } finally {
        if (!cancelled) setLiveEvalLoading(false);
      }
    }, 300);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [
    selectedGame,
    displayFen,
    isJobActive,
    isPlaying,
    sandboxFen,
    hasStoredGameEval,
    boardTerminal.isCheckmate,
    boardTerminal.isStalemate,
  ]);

  const currentEvalCp = activeCandidate
    ? activeCandidate.eval_cp
    : sandboxCandidates?.[0]?.eval_cp ??
      (currentPly === 0 ? moveEvals[0]?.eval_before_cp : playedMoveEval?.eval_after_cp) ??
      (liveEval?.fen === displayFen ? liveEval.eval_cp : undefined);
  const currentEvalMate = activeCandidate
    ? activeCandidate.eval_mate
    : sandboxCandidates?.[0]?.eval_mate ??
      (currentPly === 0 ? moveEvals[0]?.eval_before_mate : playedMoveEval?.eval_after_mate) ??
      (liveEval?.fen === displayFen ? liveEval.eval_mate : undefined);

  const moveRows = useMemo(() => {
    if (!selectedGame) return [];
    const evalMap = new Map<number, MoveEvaluation>();
    for (const ev of moveEvals) evalMap.set(ev.ply, ev);

    const rows: Array<{
      moveNumber: number;
      white?: { ply: number; san: string; eval?: MoveEvaluation };
      black?: { ply: number; san: string; eval?: MoveEvaluation };
    }> = [];

    for (let i = 0; i < selectedGame.moves.length; i++) {
      const m = selectedGame.moves[i];
      if (m.color === "white") {
        rows.push({
          moveNumber: m.move_number,
          white: { ply: m.ply, san: m.san, eval: evalMap.get(m.ply) },
        });
      } else {
        const last = rows[rows.length - 1];
        if (last && last.moveNumber === m.move_number && !last.black) {
          last.black = { ply: m.ply, san: m.san, eval: evalMap.get(m.ply) };
        } else {
          rows.push({
            moveNumber: m.move_number,
            black: { ply: m.ply, san: m.san, eval: evalMap.get(m.ply) },
          });
        }
      }
    }
    return rows;
  }, [selectedGame, moveEvals]);

  if (!selectedGame) {
    return (
      <div className="space-y-5">
        <div className="border-b border-slate-200 pb-3 dark:border-slate-800">
          <h1 className="text-lg font-semibold tracking-tight">Analyze Game</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Upload a PGN file, paste notation, or open an imported game for Stockfish MultiPV=3 analysis.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Card className="p-4">
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Load PGN
            </h2>
            <form onSubmit={handlePgnSubmit} className="space-y-3">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <Input
                  placeholder="Your PGN username (optional)"
                  value={pgnUser}
                  onChange={(e) => setPgnUser(e.target.value)}
                />
                <label className="flex h-8 cursor-pointer items-center justify-center gap-1.5 rounded border border-dashed border-slate-300 px-3 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
                  <Upload className="h-3.5 w-3.5" /> Upload .pgn file
                  <input type="file" accept=".pgn,.txt" onChange={handlePgnUpload} className="hidden" />
                </label>
              </div>
              <textarea
                rows={8}
                placeholder='[Event "Rated Game"]&#10;1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 ...'
                value={pgnPaste}
                onChange={(e) => setPgnPaste(e.target.value)}
                className="w-full rounded border border-slate-200 bg-white p-2.5 font-mono text-xs focus:border-blue-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
              />
              {importError && (
                <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/60 dark:text-red-300">
                  {importError}
                </div>
              )}
              <Button type="submit" disabled={importing || !pgnPaste.trim()} className="w-full">
                <FileText className="h-3.5 w-3.5" />
                {importing ? "Parsing PGN..." : "Open in Analysis Board"}
              </Button>
            </form>
          </Card>

          <Card className="overflow-hidden">
            <div className="border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Imported Games
              </h2>
            </div>
            <div className="max-h-80 divide-y divide-slate-200 overflow-y-auto dark:divide-slate-800">
              {recentGames.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500">
                  No imported games found yet.
                </div>
              ) : (
                recentGames.map((g) => (
                  <button
                    key={g.id}
                    onClick={() => navigate(`/analyze/${g.id}`)}
                    className="flex w-full items-center justify-between px-4 py-2.5 text-left transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/50"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-xs font-medium">
                        {g.white_player} vs {g.black_player}{" "}
                        <span className="font-mono text-slate-500">({g.result})</span>
                      </div>
                      <div className="truncate text-[11px] text-slate-500">
                        {g.platform.toUpperCase()} · {g.opening_name || "Unclassified Opening"}
                      </div>
                    </div>
                    <Badge className="ml-2 shrink-0 border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {g.latest_analysis_id ? "Reviewed" : "Analyze"}
                    </Badge>
                  </button>
                ))
              )}
            </div>
          </Card>
        </div>
      </div>
    );
  }

  const analysis = jobStatus?.analysis || null;
  const isRunning = jobStatus?.status === "queued" || jobStatus?.status === "running";

  return (
    <div className="space-y-3">
      {/* Compact Header Strip */}
      <Card className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-2.5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-sm font-semibold tracking-tight">
              {selectedGame.white_player}{" "}
              {selectedGame.white_elo ? `(${selectedGame.white_elo})` : ""} vs{" "}
              {selectedGame.black_player}{" "}
              {selectedGame.black_elo ? `(${selectedGame.black_elo})` : ""}
            </h1>
            <Badge className="border-slate-200 bg-slate-100 font-mono text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
              {selectedGame.result}
            </Badge>
            {selectedGame.opening_name && (
              <span className="text-xs text-slate-500 dark:text-slate-400">
                {selectedGame.eco_code ? `${selectedGame.eco_code} · ` : ""}
                {selectedGame.opening_name}
              </span>
            )}
          </div>
          <div className="mt-0.5 flex flex-wrap items-center gap-3 font-mono text-[11px] text-slate-500 dark:text-slate-400">
            <span>{jobStatus?.engine_name || engineInfo?.engine_name || "Stockfish 19"}</span>
            {jobStatus && (
              <span>
                d{jobStatus.current_depth || jobStatus.depth}/{jobStatus.depth} · MultiPV{" "}
                {jobStatus.multipv}
              </span>
            )}
            {analysis && <span>{analysis.duration_seconds}s</span>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Segmented Depth Control */}
          <div className="inline-flex rounded border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-950">
            {(
              [
                { id: "quick", label: "d10 Quick" },
                { id: "standard", label: "d14 Std" },
                { id: "deep", label: "d20 Deep" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                disabled={isRunning}
                onClick={() => setPreset(opt.id)}
                className={`rounded-sm px-2 py-1 text-[11px] font-medium transition-colors ${
                  preset === opt.id
                    ? "bg-white text-slate-900 shadow-none border border-slate-200 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {isRunning ? (
            <Button variant="danger" onClick={handleCancelAnalysis}>
              <Square className="h-3 w-3" /> Cancel
            </Button>
          ) : (
            <Button onClick={() => handleStartAnalysis(Boolean(analysis))}>
              <Cpu className="h-3.5 w-3.5" />
              {analysis ? "Re-analyze" : "Run Stockfish"}
            </Button>
          )}

          <Button variant="outline" onClick={() => navigate("/analyze")}>
            Switch Game
          </Button>
        </div>
      </Card>

      {isRunning && jobStatus && (
        <Card className="px-3.5 py-2.5">
          <div className="mb-1.5 flex items-center justify-between font-mono text-[11px]">
            <span className="text-blue-600 dark:text-blue-400">
              {jobStatus.engine_name || "Stockfish"} · {jobStatus.completed_plies}/
              {jobStatus.total_plies} plies · depth {jobStatus.current_depth}
            </span>
            <span className="font-semibold tabular-nums">{jobStatus.progress_percent}%</span>
          </div>
          <ProgressBar value={jobStatus.progress_percent} />
        </Card>
      )}

      {analysisError && (
        <div className="flex items-center gap-2 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/60 dark:text-red-300">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{analysisError}</span>
        </div>
      )}

      {/* Three-Column Workbench */}
      <div className="grid grid-cols-1 gap-3.5 xl:grid-cols-12">
        {/* LEFT: EvalBar + Chessboard + Navigation */}
        <div className="xl:col-span-5">
          <Card className="p-3">
            <div className="flex items-stretch gap-2">
              <EvalBar
                evalCp={currentEvalCp}
                evalMate={currentEvalMate}
                isCheckmate={boardTerminal.isCheckmate}
                isStalemate={boardTerminal.isStalemate}
                checkmateWinner={boardTerminal.checkmateWinner}
                loading={sandboxLoading || liveEvalLoading}
                orientation={orientation}
              />
              <div className="min-w-0 flex-1 max-w-[540px]">
                <ChessBoardPanel
                  fen={displayFen}
                  orientation={orientation}
                  lastMove={displayLastMove}
                  arrows={arrows}
                  interactive={true}
                  onMove={handleBoardMove}
                />
              </div>
            </div>

            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex items-center divide-x divide-slate-200 rounded border border-slate-200 dark:divide-slate-700 dark:border-slate-700">
                <button
                  onClick={() => goToPly(0)}
                  title="Start"
                  className="px-2 py-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <ChevronFirst className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={() => goToPly(Math.max(0, currentPly - 1))}
                  title="Previous move"
                  className="px-2 py-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={() => setIsPlaying((p) => !p)}
                  title="Auto-play"
                  className="px-2 py-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                </button>
                <button
                  onClick={() => goToPly(Math.min(selectedGame.moves.length, currentPly + 1))}
                  title="Next move"
                  className="px-2 py-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={() => goToPly(selectedGame.moves.length)}
                  title="End"
                  className="px-2 py-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <ChevronLast className="h-3.5 w-3.5" />
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                {sandboxFen && (
                  <Button variant="secondary" size="sm" onClick={() => goToPly(currentPly)}>
                    <RotateCcw className="h-3 w-3" /> Reset Line
                  </Button>
                )}
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))}
                >
                  <ArrowLeftRight className="h-3 w-3" /> Flip
                </Button>
              </div>
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-2 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-sm bg-emerald-600" /> Best
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-sm bg-blue-600" /> Alternative
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-sm bg-amber-500" /> Threat
              </span>
              <span className="ml-auto font-mono text-slate-700 tabular-nums dark:text-slate-300">
                {sandboxFen
                  ? `Variation ${sandboxLoading ? "(evaluating...)" : formatEvalScore(currentEvalCp, currentEvalMate)}`
                  : `Eval ${
                      boardTerminal.isCheckmate
                        ? "#"
                        : liveEvalLoading
                          ? "..."
                          : formatEvalScore(currentEvalCp, currentEvalMate)
                    }`}
              </span>
            </div>
          </Card>
        </div>

        {/* CENTER: Move Explanation + Notation + Summary */}
        <div className="flex flex-col gap-3.5 xl:col-span-4">
          <Card className="p-3.5">
            {playedMoveEval ? (
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold">
                      {playedMoveEval.move_number}
                      {playedMoveEval.color === "white" ? "." : "..."} {playedMoveEval.san}
                    </span>
                    <Badge className={classificationBadgeClass(playedMoveEval.classification)}>
                      {playedMoveEval.classification}
                    </Badge>
                  </div>
                  <span className="font-mono text-[11px] text-slate-500 tabular-nums">
                    {formatEvalScore(playedMoveEval.eval_before_cp, playedMoveEval.eval_before_mate)} →{" "}
                    {formatEvalScore(playedMoveEval.eval_after_cp, playedMoveEval.eval_after_mate)} · -
                    {playedMoveEval.centipawn_loss} cp
                  </span>
                </div>

                {/* Why Good / Why Bad Header */}
                <div
                  className={`border-l-2 pl-2.5 ${
                    ["Inaccuracy", "Mistake", "Blunder"].includes(playedMoveEval.classification)
                      ? "border-red-500"
                      : ["Best Move", "Excellent", "Good"].includes(playedMoveEval.classification)
                        ? "border-emerald-600"
                        : "border-slate-400"
                  }`}
                >
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {["Inaccuracy", "Mistake", "Blunder"].includes(playedMoveEval.classification)
                      ? "Why this move is bad"
                      : ["Best Move", "Excellent", "Good"].includes(playedMoveEval.classification)
                        ? "Why this move is good"
                        : "Move explanation"}
                  </div>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-800 dark:text-slate-100">
                    {playedMoveEval.explanation}
                  </p>
                </div>

                {playedMoveEval.tactical_consequences && (
                  <div className="rounded-sm bg-slate-50 px-2.5 py-2 text-[11px] leading-relaxed text-slate-600 dark:bg-slate-950/60 dark:text-slate-300">
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      Position impact:{" "}
                    </span>
                    {playedMoveEval.tactical_consequences}
                  </div>
                )}

                {playedMoveEval.motifs_json && playedMoveEval.motifs_json.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {playedMoveEval.motifs_json.map((motif) => (
                      <span
                        key={motif}
                        className="rounded-sm border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] capitalize text-slate-600 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400"
                      >
                        {motif.replace(/_/g, " ")}
                      </span>
                    ))}
                  </div>
                )}

                {playedMoveEval.best_move_san &&
                  playedMoveEval.best_move_uci !== playedMoveEval.uci && (
                    <div className="flex items-center justify-between border-t border-slate-100 pt-2 text-[11px] dark:border-slate-800">
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedCandidateRank(1);
                          setPreviewLineStep(1);
                        }}
                        className="text-left font-medium text-emerald-700 hover:underline dark:text-emerald-400"
                      >
                        Preview stronger move:{" "}
                        <strong className="font-mono">{playedMoveEval.best_move_san}</strong>
                      </button>
                      <span className="capitalize text-slate-400">{playedMoveEval.game_phase}</span>
                    </div>
                  )}
              </div>
            ) : (
              <div className="text-xs text-slate-500 dark:text-slate-400">
                {analysis
                  ? "Select any move in the notation sheet to see why it is good or bad."
                  : "Run Stockfish to evaluate every move with MultiPV = 3 and detailed move explanations."}
              </div>
            )}
          </Card>

          <Card className="flex flex-1 flex-col overflow-hidden">
            <div className="flex border-b border-slate-200 dark:border-slate-800">
              <button
                onClick={() => setCenterTab("moves")}
                className={`flex-1 py-2 text-xs font-semibold transition-colors ${
                  centerTab === "moves"
                    ? "border-b-2 border-blue-600 text-slate-900 dark:text-slate-50"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                }`}
              >
                Notation ({selectedGame.moves.length} plies)
              </button>
              <button
                onClick={() => setCenterTab("summary")}
                className={`flex-1 py-2 text-xs font-semibold transition-colors ${
                  centerTab === "summary"
                    ? "border-b-2 border-blue-600 text-slate-900 dark:text-slate-50"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                }`}
              >
                Report &amp; Critical Moments
              </button>
            </div>

            {centerTab === "moves" ? (
              <div className="max-h-[440px] overflow-y-auto">
                <table className="w-full text-xs">
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                    {moveRows.map((row) => (
                      <tr key={row.moveNumber}>
                        <td className="w-9 bg-slate-50/70 py-1 pl-2.5 font-mono text-[11px] text-slate-400 dark:bg-slate-950/40">
                          {row.moveNumber}.
                        </td>
                        <td className="p-0.5">
                          {row.white && (
                            <button
                              onClick={() => goToPly(row.white!.ply)}
                              className={`flex w-full items-center justify-between rounded-sm px-2 py-1 text-left transition-colors ${
                                currentPly === row.white.ply
                                  ? "bg-blue-600 text-white"
                                  : "hover:bg-slate-100 dark:hover:bg-slate-800"
                              }`}
                            >
                              <span className="font-mono font-medium">{row.white.san}</span>
                              {row.white.eval && (
                                <span
                                  className={`font-mono text-[10px] tabular-nums ${
                                    currentPly === row.white.ply
                                      ? "text-blue-100"
                                      : row.white.eval.classification === "Blunder"
                                        ? "font-semibold text-red-600"
                                        : row.white.eval.classification === "Mistake"
                                          ? "font-semibold text-orange-500"
                                          : row.white.eval.classification === "Inaccuracy"
                                            ? "text-amber-500"
                                            : "text-slate-400"
                                  }`}
                                >
                                  {formatEvalScore(
                                    row.white.eval.eval_after_cp,
                                    row.white.eval.eval_after_mate
                                  )}
                                </span>
                              )}
                            </button>
                          )}
                        </td>
                        <td className="p-0.5 pr-1">
                          {row.black && (
                            <button
                              onClick={() => goToPly(row.black!.ply)}
                              className={`flex w-full items-center justify-between rounded-sm px-2 py-1 text-left transition-colors ${
                                currentPly === row.black.ply
                                  ? "bg-blue-600 text-white"
                                  : "hover:bg-slate-100 dark:hover:bg-slate-800"
                              }`}
                            >
                              <span className="font-mono font-medium">{row.black.san}</span>
                              {row.black.eval && (
                                <span
                                  className={`font-mono text-[10px] tabular-nums ${
                                    currentPly === row.black.ply
                                      ? "text-blue-100"
                                      : row.black.eval.classification === "Blunder"
                                        ? "font-semibold text-red-600"
                                        : row.black.eval.classification === "Mistake"
                                          ? "font-semibold text-orange-500"
                                          : row.black.eval.classification === "Inaccuracy"
                                            ? "text-amber-500"
                                            : "text-slate-400"
                                  }`}
                                >
                                  {formatEvalScore(
                                    row.black.eval.eval_after_cp,
                                    row.black.eval.eval_after_mate
                                  )}
                                </span>
                              )}
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="max-h-[440px] space-y-3.5 overflow-y-auto p-3.5 text-xs">
                {analysis ? (
                  <>
                    <p className="leading-relaxed text-slate-700 dark:text-slate-300">
                      {analysis.summary_text}
                    </p>

                    <div className="grid grid-cols-2 divide-x divide-slate-200 rounded border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                      <div className="p-2.5">
                        <div className="text-[11px] uppercase text-slate-500">White</div>
                        <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                          {analysis.white_accuracy.toFixed(1)}%
                        </div>
                        <div className="font-mono text-[11px] text-slate-500">
                          ACPL {analysis.white_acpl.toFixed(1)} · {analysis.white_blunders}B /{" "}
                          {analysis.white_mistakes}M / {analysis.white_inaccuracies}I
                        </div>
                      </div>
                      <div className="p-2.5">
                        <div className="text-[11px] uppercase text-slate-500">Black</div>
                        <div className="mt-0.5 font-mono text-base font-semibold tabular-nums">
                          {analysis.black_accuracy.toFixed(1)}%
                        </div>
                        <div className="font-mono text-[11px] text-slate-500">
                          ACPL {analysis.black_acpl.toFixed(1)} · {analysis.black_blunders}B /{" "}
                          {analysis.black_mistakes}M / {analysis.black_inaccuracies}I
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-3 divide-x divide-slate-200 rounded border border-slate-200 text-center dark:divide-slate-800 dark:border-slate-800">
                      <div className="p-2">
                        <div className="text-[11px] text-slate-500">Opening</div>
                        <div className="font-mono font-semibold tabular-nums">
                          {analysis.opening_accuracy ? `${analysis.opening_accuracy.toFixed(1)}%` : "—"}
                        </div>
                      </div>
                      <div className="p-2">
                        <div className="text-[11px] text-slate-500">Middlegame</div>
                        <div className="font-mono font-semibold tabular-nums">
                          {analysis.middlegame_accuracy
                            ? `${analysis.middlegame_accuracy.toFixed(1)}%`
                            : "—"}
                        </div>
                      </div>
                      <div className="p-2">
                        <div className="text-[11px] text-slate-500">Endgame</div>
                        <div className="font-mono font-semibold tabular-nums">
                          {analysis.endgame_accuracy ? `${analysis.endgame_accuracy.toFixed(1)}%` : "—"}
                        </div>
                      </div>
                    </div>

                    <div>
                      <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Critical Moments
                      </h3>
                      {(analysis.critical_moments_json || []).length === 0 ? (
                        <div className="text-slate-500">No major blunders or mistakes detected.</div>
                      ) : (
                        <div className="divide-y divide-slate-200 rounded border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                          {(analysis.critical_moments_json || []).map((cm) => (
                            <button
                              key={cm.ply}
                              onClick={() => {
                                goToPly(cm.ply);
                                setCenterTab("moves");
                              }}
                              className="w-full p-2.5 text-left transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/50"
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-mono font-semibold">
                                  {cm.move_number}
                                  {cm.color === "white" ? "." : "..."} {cm.played_san}
                                </span>
                                <Badge className={classificationBadgeClass(cm.classification)}>
                                  {cm.classification} (-{cm.centipawn_loss} cp)
                                </Badge>
                              </div>
                              <div className="mt-1 text-slate-600 dark:text-slate-300">
                                {cm.best_san ? `Best: ${cm.best_san} · ` : ""}
                                {cm.eval_after_label}
                              </div>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="text-slate-500">Run Stockfish analysis to generate the game report.</div>
                )}
              </div>
            )}
          </Card>
        </div>

        {/* RIGHT: Top 3 Engine Moves */}
        <div className="xl:col-span-3">
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Top 3 Engine Moves
              </h2>
              <span className="font-mono text-[11px] text-slate-400">MultiPV = 3</span>
            </div>

            {positionCandidates.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500">
                {analysis
                  ? "No candidate lines for this terminal position."
                  : "Run Stockfish or move a piece on the board to view the top 3 engine moves."}
              </div>
            ) : (
              <div className="divide-y divide-slate-200 dark:divide-slate-800">
                {positionCandidates.map((cand) => {
                  const isSelected = selectedCandidateRank === cand.rank;
                  const rankLabel =
                    cand.rank === 1 ? "BEST MOVE" : cand.rank === 2 ? "SECOND BEST" : "THIRD BEST";
                  const leftBorder =
                    cand.rank === 1
                      ? "border-l-emerald-600"
                      : cand.rank === 2
                        ? "border-l-blue-600"
                        : "border-l-slate-400";

                  return (
                    <div
                      key={cand.rank}
                      onClick={() => {
                        if (isSelected) {
                          setSelectedCandidateRank(null);
                          setPreviewLineStep(0);
                        } else {
                          setSelectedCandidateRank(cand.rank);
                          setPreviewLineStep(1);
                        }
                      }}
                      className={`cursor-pointer border-l-2 p-3 transition-colors ${leftBorder} ${
                        isSelected
                          ? "bg-blue-50/60 dark:bg-blue-950/30"
                          : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-bold tracking-wider text-slate-500 dark:text-slate-400">
                          {rankLabel}
                        </span>
                        <span className="font-mono text-xs font-semibold tabular-nums">
                          {formatEvalScore(cand.eval_cp, cand.eval_mate)}
                        </span>
                      </div>

                      <div className="mt-1 flex items-baseline justify-between">
                        <span className="font-mono text-sm font-bold">{cand.move_san}</span>
                        <span className="font-mono text-[10px] text-slate-400">
                          d{cand.depth_reached}
                        </span>
                      </div>

                      <div className="mt-0.5 text-[11px] font-medium text-slate-600 dark:text-slate-300">
                        {cand.expected_advantage}
                      </div>

                      <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                        {cand.explanation}
                      </p>

                      {cand.pv_san.length > 0 && (
                        <div className="mt-2 rounded-sm bg-slate-100 px-2 py-1 font-mono text-[11px] text-slate-700 dark:bg-slate-950 dark:text-slate-300">
                          {cand.pv_san.join(" ")}
                        </div>
                      )}

                      {isSelected && cand.pv_uci.length > 1 && (
                        <div
                          className="mt-2 flex items-center justify-between border-t border-slate-200 pt-2 dark:border-slate-700"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <span className="font-mono text-[11px] text-slate-500">
                            PV step {previewLineStep}/{cand.pv_uci.length}
                          </span>
                          <div className="flex gap-1">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setPreviewLineStep((s) => Math.max(0, s - 1))}
                            >
                              <ChevronLeft className="h-3 w-3" />
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                setPreviewLineStep((s) => Math.min(cand.pv_uci.length, s + 1))
                              }
                            >
                              <ChevronRight className="h-3 w-3" />
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}

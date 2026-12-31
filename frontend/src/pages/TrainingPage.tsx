import React, { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Chess } from "chess.js";
import { CheckCircle2, HelpCircle, RotateCcw, XCircle } from "lucide-react";
import { api } from "@/services/api";
import type { TrainingHistoryData, TrainingRecommendation } from "@/types/chess";
import { uciToSquares } from "@/utils/chessFormat";
import { ChessBoardPanel, type BoardArrow } from "@/components/chess/ChessBoardPanel";
import { Badge, Button, Card } from "@/components/ui/Primitives";

export function TrainingPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<TrainingRecommendation[]>([]);
  const [history, setHistory] = useState<TrainingHistoryData | null>(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [showHint, setShowHint] = useState(false);
  const [attemptResult, setAttemptResult] = useState<{
    is_correct: boolean;
    expected_move_san: string;
    expected_move_uci: string;
    pv_san: string[];
  } | null>(null);
  const [boardFen, setBoardFen] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const startTimeRef = useRef<number>(Date.now());

  const loadTraining = async () => {
    setLoading(true);
    try {
      const [recs, hist] = await Promise.all([
        api.getTrainingRecommendations(),
        api.getTrainingHistory(),
      ]);
      setItems(recs);
      setHistory(hist);
      if (recs.length > 0) {
        setBoardFen(recs[0].fen);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTraining();
  }, []);

  const currentPuzzle = items[selectedIdx] || null;

  useEffect(() => {
    if (currentPuzzle) {
      setBoardFen(currentPuzzle.fen);
      setAttemptResult(null);
      setShowHint(false);
      startTimeRef.current = Date.now();
    }
  }, [currentPuzzle]);

  const orientation = useMemo<"white" | "black">(() => {
    if (!currentPuzzle) return "white";
    try {
      return new Chess(currentPuzzle.fen).turn() === "b" ? "black" : "white";
    } catch {
      return "white";
    }
  }, [currentPuzzle]);

  const arrows: BoardArrow[] = useMemo(() => {
    if (!attemptResult) return [];
    const sq = uciToSquares(attemptResult.expected_move_uci);
    return sq ? [{ from: sq[0], to: sq[1], brush: "green" }] : [];
  }, [attemptResult]);

  const handleMove = async (
    _from: string,
    _to: string,
    uci: string,
    _san: string,
    nextFen: string
  ) => {
    if (!currentPuzzle || attemptResult) return;
    setBoardFen(nextFen);
    const elapsedSec = Math.max(0.5, (Date.now() - startTimeRef.current) / 1000);
    try {
      const res = await api.submitTrainingAttempt({
        recommendation_id: currentPuzzle.id,
        attempted_move_uci: uci,
        time_spent_seconds: Number(elapsedSec.toFixed(1)),
      });
      setAttemptResult(res);
      const hist = await api.getTrainingHistory();
      setHistory(hist);
      if (res.is_correct) {
        setItems((prev) =>
          prev.map((it) => (it.id === currentPuzzle.id ? { ...it, status: "completed" } : it))
        );
      }
    } catch {
      setBoardFen(currentPuzzle.fen);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 dark:border-slate-800">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Training</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Exercises generated from your analyzed mistakes and critical positions.
          </p>
        </div>

        <div className="inline-flex divide-x divide-slate-200 rounded border border-slate-200 bg-white font-mono text-xs tabular-nums dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
          <div className="px-3 py-1.5">
            <span className="text-slate-500">Completed:</span>{" "}
            <strong>{history?.total_attempts ?? 0}</strong>
          </div>
          <div className="px-3 py-1.5">
            <span className="text-slate-500">Accuracy:</span>{" "}
            <strong>{history?.accuracy ?? 0}%</strong>
          </div>
          <div className="px-3 py-1.5">
            <span className="text-slate-500">Time:</span>{" "}
            <strong>{Math.round(history?.total_time_seconds ?? 0)}s</strong>
          </div>
        </div>
      </div>

      {loading ? (
        <Card className="p-8 text-center text-xs text-slate-500">Loading exercises...</Card>
      ) : items.length === 0 ? (
        <Card className="p-8 text-xs text-slate-500">
          <div className="font-semibold text-slate-800 dark:text-slate-200">
            No personalized puzzles generated yet
          </div>
          <p className="mt-1 max-w-lg">
            Analyze at least one game with Stockfish so Shunya Avatarni can convert your missed
            opportunities and blunders into targeted exercises.
          </p>
          <Button className="mt-4" onClick={() => navigate("/analyze")}>
            Analyze a Game
          </Button>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <Card className="p-3.5">
              {currentPuzzle && (
                <>
                  <div className="mb-2.5 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Badge className="border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300">
                        {currentPuzzle.category}
                      </Badge>
                      <span className="font-mono text-[11px] capitalize text-slate-500">
                        {currentPuzzle.difficulty}
                      </span>
                    </div>
                    <span className="text-xs">
                      To move: <strong className="capitalize">{orientation}</strong>
                    </span>
                  </div>

                  <ChessBoardPanel
                    fen={boardFen || currentPuzzle.fen}
                    orientation={orientation}
                    arrows={arrows}
                    interactive={!attemptResult}
                    onMove={handleMove}
                  />

                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex gap-1.5">
                      <Button size="sm" variant="outline" onClick={() => setShowHint((h) => !h)}>
                        <HelpCircle className="h-3 w-3" /> Hint
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setBoardFen(currentPuzzle.fen);
                          setAttemptResult(null);
                          startTimeRef.current = Date.now();
                        }}
                      >
                        <RotateCcw className="h-3 w-3" /> Retry
                      </Button>
                    </div>

                    {currentPuzzle.source_game_id && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => navigate(`/analyze/${currentPuzzle.source_game_id}`)}
                      >
                        Open Source Game
                      </Button>
                    )}
                  </div>

                  {showHint && (
                    <div className="mt-2.5 border-l-2 border-slate-300 pl-2.5 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300">
                      {currentPuzzle.hint}
                    </div>
                  )}

                  {attemptResult && (
                    <div
                      className={`mt-2.5 flex items-start gap-2 rounded border p-2.5 text-xs ${
                        attemptResult.is_correct
                          ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300"
                          : "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300"
                      }`}
                    >
                      {attemptResult.is_correct ? (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      ) : (
                        <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      )}
                      <div>
                        <div className="font-semibold">
                          {attemptResult.is_correct
                            ? `Correct: ${attemptResult.expected_move_san}`
                            : `Best move was ${attemptResult.expected_move_san}.`}
                        </div>
                        {attemptResult.pv_san.length > 0 && (
                          <div className="mt-0.5 font-mono text-[11px]">
                            {attemptResult.pv_san.join(" ")}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </>
              )}
            </Card>
          </div>

          <div className="lg:col-span-6">
            <Card className="overflow-hidden">
              <div className="border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Exercise Queue ({items.length})
                </h2>
              </div>
              <div className="max-h-[540px] divide-y divide-slate-200 overflow-y-auto dark:divide-slate-800">
                {items.map((item, idx) => (
                  <button
                    key={item.id}
                    onClick={() => setSelectedIdx(idx)}
                    className={`w-full border-l-2 p-3 text-left transition-colors ${
                      idx === selectedIdx
                        ? "border-l-blue-600 bg-blue-50/50 dark:bg-blue-950/30"
                        : "border-l-transparent hover:bg-slate-50 dark:hover:bg-slate-800/40"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold">{item.title}</span>
                      <Badge
                        className={
                          item.status === "completed"
                            ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                            : "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }
                      >
                        {item.status === "completed" ? "Solved" : item.category}
                      </Badge>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                      {item.description}
                    </p>
                  </button>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}

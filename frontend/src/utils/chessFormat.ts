import type { Key } from "chessground/types";
import type { MoveClassification } from "@/types/chess";

export function formatEvalScore(evalCp?: number | null, evalMate?: number | null): string {
  if (evalMate !== undefined && evalMate !== null) {
    if (evalMate === 0) return "Mate";
    return evalMate > 0 ? `+M${evalMate}` : `-M${Math.abs(evalMate)}`;
  }
  if (evalCp === undefined || evalCp === null) return "0.0";
  const pawns = evalCp / 100;
  return pawns >= 0 ? `+${pawns.toFixed(1)}` : pawns.toFixed(1);
}

/**
 * Returns White's visual percentage [5..95] for the vertical evaluation bar.
 */
export function evalToWhiteBarPercent(evalCp?: number | null, evalMate?: number | null): number {
  if (evalMate !== undefined && evalMate !== null) {
    return evalMate > 0 ? 96 : 4;
  }
  if (evalCp === undefined || evalCp === null) return 50;
  // Smooth logistic mapping clamped to [5, 95]
  const winProb = 1 / (1 + Math.exp(-0.004 * Math.max(-1500, Math.min(1500, evalCp))));
  return Math.max(5, Math.min(95, Math.round(winProb * 100)));
}

export function uciToSquares(uci?: string | null): [Key, Key] | null {
  if (!uci || uci.length < 4) return null;
  return [uci.slice(0, 2) as Key, uci.slice(2, 4) as Key];
}

export function classificationBadgeClass(classification: MoveClassification | string): string {
  switch (classification) {
    case "Best Move":
      return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800";
    case "Excellent":
      return "bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800";
    case "Good":
      return "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800";
    case "Book Move":
      return "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700";
    case "Forced Move":
      return "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800";
    case "Inaccuracy":
      return "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800";
    case "Mistake":
      return "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800";
    case "Blunder":
      return "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800";
    default:
      return "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700";
  }
}

export function formatResultBadge(result: string, playerColor?: "white" | "black" | null): {
  label: string;
  tone: "win" | "loss" | "draw" | "neutral";
} {
  if (result === "1/2-1/2") return { label: "Draw", tone: "draw" };
  if (!playerColor) return { label: result, tone: "neutral" };
  const won = (playerColor === "white" && result === "1-0") || (playerColor === "black" && result === "0-1");
  const lost = (playerColor === "white" && result === "0-1") || (playerColor === "black" && result === "1-0");
  if (won) return { label: "Win", tone: "win" };
  if (lost) return { label: "Loss", tone: "loss" };
  return { label: result, tone: "neutral" };
}

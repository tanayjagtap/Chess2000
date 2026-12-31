import React from "react";
import { evalToWhiteBarPercent, formatEvalScore } from "@/utils/chessFormat";

interface EvalBarProps {
  evalCp?: number | null;
  evalMate?: number | null;
  isCheckmate?: boolean;
  isStalemate?: boolean;
  checkmateWinner?: "white" | "black" | null;
  loading?: boolean;
  orientation?: "white" | "black";
}

export function EvalBar({
  evalCp,
  evalMate,
  isCheckmate = false,
  isStalemate = false,
  checkmateWinner = null,
  loading = false,
  orientation = "white",
}: EvalBarProps) {
  let whitePct = evalToWhiteBarPercent(evalCp, evalMate);
  let label = formatEvalScore(evalCp, evalMate);
  let whiteAdvantage =
    (evalMate !== undefined && evalMate !== null && evalMate > 0) ||
    ((evalMate === undefined || evalMate === null) && (evalCp ?? 0) >= 0);

  if (isCheckmate && checkmateWinner) {
    whitePct = checkmateWinner === "white" ? 100 : 0;
    whiteAdvantage = checkmateWinner === "white";
    label = "#";
  } else if (isStalemate) {
    whitePct = 50;
    whiteAdvantage = true;
    label = "0.0";
  }

  const labelAtTop =
    (orientation === "white" && !whiteAdvantage) ||
    (orientation === "black" && whiteAdvantage);

  return (
    <div
      role="meter"
      aria-label="Position evaluation"
      aria-valuenow={whitePct}
      aria-valuemin={0}
      aria-valuemax={100}
      className="relative w-7 shrink-0 self-stretch overflow-hidden rounded-sm border border-slate-300 bg-slate-900 select-none sm:w-8 dark:border-slate-600"
      title={`Evaluation (White perspective): ${label}`}
    >
      {/* Absolute inset-0 ensures percentage heights resolve reliably against the stretched flex box */}
      <div className="absolute inset-0 flex flex-col">
        {orientation === "white" ? (
          <>
            <div
              className="w-full bg-slate-900 transition-[height] duration-300 ease-out"
              style={{ height: `${100 - whitePct}%` }}
            />
            <div
              className="w-full bg-white transition-[height] duration-300 ease-out dark:bg-slate-100"
              style={{ height: `${whitePct}%` }}
            />
          </>
        ) : (
          <>
            <div
              className="w-full bg-white transition-[height] duration-300 ease-out dark:bg-slate-100"
              style={{ height: `${whitePct}%` }}
            />
            <div
              className="w-full bg-slate-900 transition-[height] duration-300 ease-out"
              style={{ height: `${100 - whitePct}%` }}
            />
          </>
        )}
      </div>

      {/* Center equality tick */}
      <div className="pointer-events-none absolute left-0 right-0 top-1/2 h-px bg-slate-400/45" />

      <span
        className={`pointer-events-none absolute left-0 right-0 text-center font-mono text-[10px] font-bold leading-none tracking-tight tabular-nums ${
          labelAtTop ? "top-1.5" : "bottom-1.5"
        } ${whiteAdvantage ? "text-slate-900" : "text-slate-100"} ${
          loading ? "opacity-60" : "opacity-100"
        }`}
      >
        {label}
      </span>
    </div>
  );
}

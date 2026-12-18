import React from "react";
import { evalToWhiteBarPercent, formatEvalScore } from "@/utils/chessFormat";

interface EvalBarProps {
  evalCp?: number | null;
  evalMate?: number | null;
  orientation?: "white" | "black";
}

export function EvalBar({ evalCp, evalMate, orientation = "white" }: EvalBarProps) {
  const whitePct = evalToWhiteBarPercent(evalCp, evalMate);
  const label = formatEvalScore(evalCp, evalMate);
  const whiteAdvantage =
    (evalMate !== undefined && evalMate !== null && evalMate > 0) ||
    ((evalMate === undefined || evalMate === null) && (evalCp ?? 0) >= 0);

  return (
    <div
      className="relative flex h-full w-6 shrink-0 flex-col overflow-hidden rounded-sm border border-slate-300 bg-slate-900 select-none dark:border-slate-700"
      title={`Evaluation (White perspective): ${label}`}
    >
      {orientation === "white" ? (
        <>
          <div
            className="w-full bg-slate-800 transition-all duration-200"
            style={{ height: `${100 - whitePct}%` }}
          />
          <div
            className="w-full bg-slate-50 transition-all duration-200"
            style={{ height: `${whitePct}%` }}
          />
        </>
      ) : (
        <>
          <div
            className="w-full bg-slate-50 transition-all duration-200"
            style={{ height: `${whitePct}%` }}
          />
          <div
            className="w-full bg-slate-800 transition-all duration-200"
            style={{ height: `${100 - whitePct}%` }}
          />
        </>
      )}
      <span
        className={`absolute left-0 right-0 text-center font-mono text-[9px] font-semibold leading-tight tabular-nums ${
          whiteAdvantage
            ? orientation === "white"
              ? "bottom-1 text-slate-900"
              : "top-1 text-slate-900"
            : orientation === "white"
              ? "top-1 text-slate-100"
              : "bottom-1 text-slate-100"
        }`}
      >
        {label}
      </span>
    </div>
  );
}

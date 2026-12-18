import React, { useEffect, useMemo, useRef } from "react";
import { Chess } from "chess.js";
import { Chessground } from "chessground";
import type { Api } from "chessground/api";
import type { DrawShape } from "chessground/draw";
import type { Key } from "chessground/types";

export interface BoardArrow {
  from: Key;
  to: Key;
  brush: "green" | "blue" | "yellow" | "red";
}

interface ChessBoardPanelProps {
  fen: string;
  orientation?: "white" | "black";
  lastMove?: [Key, Key];
  arrows?: BoardArrow[];
  interactive?: boolean;
  onMove?: (from: string, to: string, uci: string, san: string, nextFen: string) => void;
}

function legalDestsForFen(fen: string): Map<Key, Key[]> {
  const dests = new Map<Key, Key[]>();
  try {
    const chess = new Chess(fen);
    for (const move of chess.moves({ verbose: true })) {
      const from = move.from as Key;
      const to = move.to as Key;
      const existing = dests.get(from) || [];
      existing.push(to);
      dests.set(from, existing);
    }
  } catch {
    // invalid FEN fallback
  }
  return dests;
}

export function ChessBoardPanel({
  fen,
  orientation = "white",
  lastMove,
  arrows = [],
  interactive = false,
  onMove,
}: ChessBoardPanelProps) {
  const boardRef = useRef<HTMLDivElement | null>(null);
  const apiRef = useRef<Api | null>(null);
  const onMoveRef = useRef(onMove);
  onMoveRef.current = onMove;

  const turnColor = useMemo<"white" | "black">(() => {
    try {
      return new Chess(fen).turn() === "w" ? "white" : "black";
    } catch {
      return "white";
    }
  }, [fen]);

  const shapes: DrawShape[] = useMemo(
    () =>
      arrows.map((a) => ({
        orig: a.from,
        dest: a.to,
        brush: a.brush,
      })),
    [arrows]
  );

  useEffect(() => {
    if (!boardRef.current) return;
    const cg = Chessground(boardRef.current, {
      fen,
      orientation,
      coordinates: true,
      animation: { enabled: true, duration: 160 },
      highlight: { lastMove: true, check: true },
      movable: {
        free: false,
        color: interactive ? turnColor : undefined,
        dests: interactive ? legalDestsForFen(fen) : new Map(),
        events: {
          after: (orig, dest) => {
            if (!onMoveRef.current) return;
            try {
              const game = new Chess(fen);
              // Try normal move, auto-promote to queen if pawn reaches back rank
              let moveObj = null;
              try {
                moveObj = game.move({ from: orig, to: dest });
              } catch {
                moveObj = game.move({ from: orig, to: dest, promotion: "q" });
              }
              if (moveObj) {
                const uci = `${moveObj.from}${moveObj.to}${moveObj.promotion || ""}`;
                onMoveRef.current(orig, dest, uci, moveObj.san, game.fen());
              }
            } catch {
              // ignore illegal move
            }
          },
        },
      },
      drawable: {
        enabled: true,
        visible: true,
        autoShapes: shapes,
      },
    });
    apiRef.current = cg;
    return () => {
      cg.destroy();
      apiRef.current = null;
    };
    // Mount once; updates handled below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const cg = apiRef.current;
    if (!cg) return;
    cg.set({
      fen,
      orientation,
      lastMove,
      turnColor,
      movable: {
        free: false,
        color: interactive ? turnColor : undefined,
        dests: interactive ? legalDestsForFen(fen) : new Map(),
        events: {
          after: (orig, dest) => {
            if (!onMoveRef.current) return;
            try {
              const game = new Chess(fen);
              let moveObj = null;
              try {
                moveObj = game.move({ from: orig, to: dest });
              } catch {
                moveObj = game.move({ from: orig, to: dest, promotion: "q" });
              }
              if (moveObj) {
                const uci = `${moveObj.from}${moveObj.to}${moveObj.promotion || ""}`;
                onMoveRef.current(orig, dest, uci, moveObj.san, game.fen());
              }
            } catch {
              // ignore
            }
          },
        },
      },
      drawable: {
        enabled: true,
        visible: true,
        autoShapes: shapes,
      },
    });
  }, [fen, orientation, lastMove, interactive, turnColor, shapes]);

  return (
    <div className="aspect-square w-full max-w-[540px] overflow-hidden rounded-sm border border-slate-300 dark:border-slate-700">
      <div ref={boardRef} className="h-full w-full" />
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { api } from "@/services/api";
import type { OpeningStat } from "@/types/chess";
import { Badge, Card } from "@/components/ui/Primitives";

export function OpeningAnalysisPage() {
  const [openings, setOpenings] = useState<OpeningStat[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getOpenings()
      .then(setOpenings)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-4">
      <div className="border-b border-slate-200 pb-3 dark:border-slate-800">
        <h1 className="text-lg font-semibold tracking-tight">Opening Analysis</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          ECO-classified opening performance, accuracy, common early mistakes, and study notes.
        </p>
      </div>

      {loading ? (
        <Card className="p-8 text-center text-xs text-slate-500">Loading opening statistics...</Card>
      ) : openings.length === 0 ? (
        <Card className="p-8 text-xs text-slate-500">
          <div className="font-semibold text-slate-800 dark:text-slate-200">
            No identified openings yet
          </div>
          <p className="mt-1 max-w-lg">
            Import and analyze games with recognized ECO openings to inspect opening win rates and
            inaccuracies. Unrecognized opening sequences are never fabricated.
          </p>
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-2 font-medium">ECO &amp; Opening</th>
                  <th className="px-4 py-2 font-medium">Color</th>
                  <th className="px-4 py-2 font-medium">Games</th>
                  <th className="px-4 py-2 font-medium">Win %</th>
                  <th className="px-4 py-2 font-medium">Avg Accuracy</th>
                  <th className="px-4 py-2 font-medium">Common Mistakes</th>
                  <th className="px-4 py-2 font-medium">Recommendation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {openings.map((op) => (
                  <tr key={op.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <Badge className="border-slate-200 bg-slate-100 font-mono text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                          {op.eco_code}
                        </Badge>
                        <span className="font-medium">{op.opening_name}</span>
                      </div>
                    </td>
                    <td className="px-4 py-2.5 capitalize">{op.color}</td>
                    <td className="px-4 py-2.5 font-mono tabular-nums">
                      {op.games_played} ({op.wins}W-{op.losses}L-{op.draws}D)
                    </td>
                    <td className="px-4 py-2.5 font-mono tabular-nums">{op.win_rate}%</td>
                    <td className="px-4 py-2.5 font-mono tabular-nums">
                      {op.avg_accuracy > 0 ? `${op.avg_accuracy}%` : "—"}
                    </td>
                    <td className="px-4 py-2.5">
                      {op.common_mistakes.length > 0 ? (
                        <div className="space-y-0.5 font-mono text-[11px]">
                          {op.common_mistakes.slice(0, 2).map((m, i) => (
                            <div key={i}>
                              #{m.move_number}: {m.played} (best {m.best || "—"})
                            </div>
                          ))}
                        </div>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="max-w-xs px-4 py-2.5 text-slate-600 dark:text-slate-300">
                      {op.recommendation}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

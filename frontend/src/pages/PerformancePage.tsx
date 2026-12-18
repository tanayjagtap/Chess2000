import React, { useEffect, useState } from "react";
import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/services/api";
import type { PerformanceOverview, ProgressionPoint, WeaknessReport } from "@/types/chess";
import { Badge, Button, Card } from "@/components/ui/Primitives";

const PERIODS = [
  { id: "7d", label: "7D" },
  { id: "30d", label: "30D" },
  { id: "90d", label: "3M" },
  { id: "180d", label: "6M" },
  { id: "all", label: "All" },
];

export function PerformancePage() {
  const [period, setPeriod] = useState("all");
  const [overview, setOverview] = useState<PerformanceOverview | null>(null);
  const [points, setPoints] = useState<ProgressionPoint[]>([]);
  const [weaknesses, setWeaknesses] = useState<WeaknessReport | null>(null);
  const [benchmark, setBenchmark] = useState<{
    dataset_note: string;
    train_samples: number;
    test_samples: number;
    models: Record<string, { precision_macro: number; recall_macro: number; f1_macro: number }>;
  } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      api.getPerformanceOverview(period),
      api.getPerformanceProgression(period),
      api.getWeaknesses(),
    ])
      .then(([ov, prog, wk]) => {
        if (!active) return;
        setOverview(ov);
        setPoints(prog.points);
        setWeaknesses(wk);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [period]);

  const loadBenchmark = async () => {
    if (benchmark) return;
    const res = await api.getMLBenchmark();
    setBenchmark(res);
  };

  const analyzedPoints = points.filter((p) => p.accuracy !== null && p.accuracy !== undefined);

  const phaseData = [
    { name: "Opening", accuracy: overview?.opening_avg_accuracy ?? 0 },
    { name: "Middlegame", accuracy: overview?.middlegame_avg_accuracy ?? 0 },
    { name: "Endgame", accuracy: overview?.endgame_avg_accuracy ?? 0 },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 dark:border-slate-800">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Performance &amp; ML Diagnostics</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Time-filtered performance trends, phase metrics, and recurring weakness detection.
          </p>
        </div>

        <div className="inline-flex rounded border border-slate-200 bg-white p-0.5 dark:border-slate-800 dark:bg-slate-950">
          {PERIODS.map((p) => (
            <button
              key={p.id}
              onClick={() => setPeriod(p.id)}
              className={`rounded-sm px-2.5 py-1 font-mono text-[11px] font-medium transition-colors ${
                period === p.id
                  ? "bg-slate-900 text-white dark:bg-slate-800 dark:text-slate-50"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <Card className="p-8 text-center text-xs text-slate-500">Loading performance metrics...</Card>
      ) : (
        <>
          <Card className="grid grid-cols-2 divide-y divide-slate-200 lg:grid-cols-5 lg:divide-x lg:divide-y-0 dark:divide-slate-800">
            <div className="p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-slate-500">Games</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums">
                {overview?.total_games} / {overview?.analyzed_games}
              </div>
              <div className="text-[11px] text-slate-500">Total / Analyzed</div>
            </div>
            <div className="p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-slate-500">W / L / D</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums">
                {overview?.win_rate}% W
              </div>
              <div className="font-mono text-[11px] text-slate-500 tabular-nums">
                {overview?.loss_rate}% L · {overview?.draw_rate}% D
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-slate-500">Accuracy</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums">
                {overview?.avg_accuracy}%
              </div>
              <div className="font-mono text-[11px] text-slate-500 tabular-nums">
                ACPL {overview?.avg_acpl}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-slate-500">White vs Black</div>
              <div className="mt-1 font-mono text-xs font-semibold tabular-nums">
                W {overview?.white_avg_accuracy}% · B {overview?.black_avg_accuracy}%
              </div>
              <div className="font-mono text-[11px] text-slate-500 tabular-nums">
                Win {overview?.white_win_rate}% / {overview?.black_win_rate}%
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-slate-500">ML Profile</div>
              <div className="mt-1 text-xs font-semibold text-blue-600 dark:text-blue-400">
                {weaknesses?.cluster_label || "Insufficient Data"}
              </div>
              <div className="mt-0.5 flex items-center gap-1 text-[11px] text-slate-500">
                {weaknesses?.trend_label === "improving" && (
                  <>
                    <TrendingUp className="h-3 w-3 text-emerald-600" /> Improving
                  </>
                )}
                {weaknesses?.trend_label === "declining" && (
                  <>
                    <TrendingDown className="h-3 w-3 text-red-600" /> Declining
                  </>
                )}
                {(weaknesses?.trend_label === "stable" ||
                  weaknesses?.trend_label === "insufficient_data") && (
                  <>
                    <Minus className="h-3 w-3 text-slate-400" /> {weaknesses.trend_label}
                  </>
                )}
              </div>
            </div>
          </Card>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card className="p-4">
              <div className="mb-3 border-b border-slate-100 pb-2 dark:border-slate-800">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Accuracy Progression
                </h2>
              </div>
              {analyzedPoints.length > 0 ? (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={analyzedPoints}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                      <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="accuracy"
                        name="Accuracy %"
                        stroke="#2563EB"
                        fill="#2563EB"
                        fillOpacity={0.1}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex h-56 items-center justify-center text-xs text-slate-500">
                  No analyzed games in this timeframe.
                </div>
              )}
            </Card>

            <Card className="p-4">
              <div className="mb-3 border-b border-slate-100 pb-2 dark:border-slate-800">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Blunders, Mistakes &amp; Inaccuracies
                </h2>
              </div>
              {analyzedPoints.length > 0 ? (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={analyzedPoints}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                      <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="blunders" name="Blunders" stroke="#DC2626" strokeWidth={1.75} />
                      <Line type="monotone" dataKey="mistakes" name="Mistakes" stroke="#F59E0B" strokeWidth={1.75} />
                      <Line type="monotone" dataKey="inaccuracies" name="Inaccuracies" stroke="#2563EB" strokeWidth={1.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex h-56 items-center justify-center text-xs text-slate-500">
                  No error data in this timeframe.
                </div>
              )}
            </Card>

            <Card className="p-4">
              <div className="mb-3 border-b border-slate-100 pb-2 dark:border-slate-800">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Phase Accuracy
                </h2>
              </div>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={phaseData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="accuracy" name="Accuracy %" fill="#2563EB" radius={[2, 2, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Recurring Weaknesses (ML)
                </h2>
                <span className="font-mono text-[11px] text-slate-400">
                  {weaknesses?.model_version}
                </span>
              </div>

              {!weaknesses?.sufficient_data ? (
                <div className="p-5 text-xs text-slate-500">
                  <p className="font-medium text-slate-700 dark:text-slate-300">
                    Insufficient analyzed game evidence ({weaknesses?.analyzed_games ?? 0} /{" "}
                    {weaknesses?.min_games_required ?? 3} games).
                  </p>
                  <p className="mt-1">{weaknesses?.limitations}</p>
                </div>
              ) : weaknesses.weaknesses.length === 0 ? (
                <div className="p-5 text-xs text-emerald-700 dark:text-emerald-300">
                  No severe recurring weaknesses crossed detection thresholds across your analyzed
                  games.
                </div>
              ) : (
                <div className="max-h-56 divide-y divide-slate-200 overflow-y-auto dark:divide-slate-800">
                  {weaknesses.weaknesses.map((w) => (
                    <div key={w.id} className="p-3.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold">{w.title}</span>
                        <Badge className="border-amber-200 bg-amber-50 font-mono text-amber-800 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                          {w.severity_score}/100 · {Math.round(w.confidence * 100)}%
                        </Badge>
                      </div>
                      <p className="mt-1 text-slate-600 dark:text-slate-300">{w.description}</p>
                      <p className="mt-1 text-blue-600 dark:text-blue-400">{w.recommendation}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <Card className="p-4 text-xs text-slate-500 dark:text-slate-400">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong className="text-slate-700 dark:text-slate-200">
                ML Methodology &amp; Validation
              </strong>
              <Button size="sm" variant="outline" onClick={loadBenchmark}>
                Inspect Baseline Model Metrics
              </Button>
            </div>
            <p className="mt-1.5">{weaknesses?.limitations}</p>

            {benchmark && (
              <div className="mt-3 space-y-2 border-t border-slate-200 pt-3 dark:border-slate-800">
                <p className="text-slate-600 dark:text-slate-300">{benchmark.dataset_note}</p>
                <div className="grid grid-cols-1 divide-y divide-slate-200 rounded border border-slate-200 sm:grid-cols-3 sm:divide-x sm:divide-y-0 dark:divide-slate-800 dark:border-slate-800">
                  {Object.entries(benchmark.models).map(([name, m]) => (
                    <div key={name} className="p-2.5">
                      <div className="font-semibold text-slate-800 dark:text-slate-200">{name}</div>
                      <div className="mt-1 font-mono text-[11px] tabular-nums">
                        P {m.precision_macro} · R {m.recall_macro} · F1 {m.f1_macro}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}

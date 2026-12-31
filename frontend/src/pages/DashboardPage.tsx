import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Cpu, Link2, Upload } from "lucide-react";
import {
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
import type { GameSummary, PerformanceOverview, ProgressionPoint } from "@/types/chess";
import { formatResultBadge } from "@/utils/chessFormat";
import { Badge, Button, Card } from "@/components/ui/Primitives";

export function DashboardPage() {
  const navigate = useNavigate();
  const [overview, setOverview] = useState<PerformanceOverview | null>(null);
  const [progression, setProgression] = useState<ProgressionPoint[]>([]);
  const [recentGames, setRecentGames] = useState<GameSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [ov, prog, games] = await Promise.all([
          api.getPerformanceOverview("all"),
          api.getPerformanceProgression("all"),
          api.listGames({ limit: 8 }),
        ]);
        if (!active) return;
        setOverview(ov);
        setProgression(prog.points);
        setRecentGames(games);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-6 w-40 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-20 animate-pulse rounded border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-slate-900" />
      </div>
    );
  }

  if (error) {
    return (
      <Card className="p-4 text-xs text-red-600 dark:text-red-400">
        Error loading dashboard: {error}
      </Card>
    );
  }

  const hasGames = (overview?.total_games ?? 0) > 0;

  if (!hasGames) {
    return (
      <div className="space-y-5">
        <div className="border-b border-slate-200 pb-3 dark:border-slate-800">
          <h1 className="text-lg font-semibold tracking-tight">Dashboard</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Import games or upload a PGN to begin Stockfish MultiPV=3 analysis.
          </p>
        </div>

        <Card className="px-6 py-10">
          <div className="max-w-lg space-y-3">
            <h2 className="text-sm font-semibold">No games imported yet</h2>
            <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">
              All metrics on Shunya Avatarni are computed strictly from imported games and Stockfish
              evaluations. Connect a Chess.com or Lichess profile or upload a PGN file to populate
              your workspace.
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button onClick={() => navigate("/analyze")}>
                <Upload className="h-3.5 w-3.5" /> Upload or Paste PGN
              </Button>
              <Button variant="outline" onClick={() => navigate("/accounts")}>
                <Link2 className="h-3.5 w-3.5" /> Connect Chess.com / Lichess
              </Button>
            </div>
          </div>
        </Card>
      </div>
    );
  }

  const primaryRating = (() => {
    const list = overview?.platform_ratings || [];
    for (const item of list) {
      for (const mode of ["rapid", "blitz", "bullet", "classical"]) {
        if (item.ratings[mode]) {
          return `${item.ratings[mode]} (${item.platform === "chesscom" ? "Chess.com" : "Lichess"} ${mode})`;
        }
      }
    }
    return "Not linked";
  })();

  const phaseData = [
    { phase: "Opening", accuracy: overview?.opening_avg_accuracy ?? 0 },
    { phase: "Middlegame", accuracy: overview?.middlegame_avg_accuracy ?? 0 },
    { phase: "Endgame", accuracy: overview?.endgame_avg_accuracy ?? 0 },
  ];

  const colorData = [
    {
      side: "White",
      winRate: overview?.white_win_rate ?? 0,
      accuracy: overview?.white_avg_accuracy ?? 0,
    },
    {
      side: "Black",
      winRate: overview?.black_win_rate ?? 0,
      accuracy: overview?.black_avg_accuracy ?? 0,
    },
  ];

  const analyzedPoints = progression.filter((p) => p.accuracy !== null && p.accuracy !== undefined);
  const ratingPoints = progression.filter((p) => p.rating !== null && p.rating !== undefined);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 dark:border-slate-800">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Dashboard</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {overview?.total_games} imported games · {overview?.analyzed_games} Stockfish-analyzed ·
            Rating: {primaryRating}
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => navigate("/accounts")}>
            <Link2 className="h-3.5 w-3.5" /> Sync Games
          </Button>
          <Button onClick={() => navigate("/analyze")}>
            <Cpu className="h-3.5 w-3.5" /> Analyze Game
          </Button>
        </div>
      </div>

      {/* Hairline-Divided Metric Strip */}
      <Card className="grid grid-cols-2 divide-y divide-slate-200 sm:grid-cols-4 sm:divide-x sm:divide-y-0 dark:divide-slate-800">
        <div className="p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Analyzed
          </div>
          <div className="mt-1 font-mono text-xl font-semibold tabular-nums">
            {overview?.analyzed_games}
            <span className="text-xs font-normal text-slate-400"> / {overview?.total_games}</span>
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">Total games</div>
        </div>

        <div className="p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Score Breakdown
          </div>
          <div className="mt-1 font-mono text-xl font-semibold tabular-nums">
            {overview?.win_rate}% <span className="text-xs font-normal text-slate-500">Win</span>
          </div>
          <div className="mt-0.5 font-mono text-[11px] text-slate-500 tabular-nums">
            {overview?.loss_rate}% L · {overview?.draw_rate}% D
          </div>
        </div>

        <div className="p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Mean Accuracy
          </div>
          <div className="mt-1 font-mono text-xl font-semibold tabular-nums">
            {overview?.analyzed_games ? `${overview.avg_accuracy}%` : "—"}
          </div>
          <div className="mt-0.5 font-mono text-[11px] text-slate-500 tabular-nums">
            ACPL {overview?.analyzed_games ? overview.avg_acpl : "—"}
          </div>
        </div>

        <div className="p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Error Totals
          </div>
          <div className="mt-1 font-mono text-xl font-semibold tabular-nums text-red-600 dark:text-red-400">
            {overview?.total_blunders}{" "}
            <span className="text-xs font-normal text-slate-500">Blunders</span>
          </div>
          <div className="mt-0.5 font-mono text-[11px] text-slate-500 tabular-nums">
            {overview?.total_mistakes}M · {overview?.total_inaccuracies}I
          </div>
        </div>
      </Card>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Accuracy Progression
            </h2>
            <span className="font-mono text-[11px] text-slate-400">Win% Curve</span>
          </div>
          {analyzedPoints.length > 0 ? (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analyzedPoints}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="accuracy"
                    name="Accuracy %"
                    stroke="#2563EB"
                    strokeWidth={1.75}
                    dot={{ r: 2.5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-52 items-center justify-center text-xs text-slate-500">
              Analyze at least one game to chart accuracy progression.
            </div>
          )}
        </Card>

        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Rating Progression
            </h2>
            <span className="font-mono text-[11px] text-slate-400">PGN Elo Headers</span>
          </div>
          {ratingPoints.length > 0 ? (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={ratingPoints}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis domain={["auto", "auto"]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="rating"
                    name="Rating"
                    stroke="#16A34A"
                    strokeWidth={1.75}
                    dot={{ r: 2.5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-52 items-center justify-center text-xs text-slate-500">
              No rating headers available in imported games yet.
            </div>
          )}
        </Card>

        <Card className="p-4">
          <div className="mb-3 border-b border-slate-100 pb-2 dark:border-slate-800">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Phase Accuracy
            </h2>
          </div>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={phaseData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                <XAxis dataKey="phase" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="accuracy" name="Avg Accuracy %" fill="#2563EB" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-4">
          <div className="mb-3 border-b border-slate-100 pb-2 dark:border-slate-800">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              White vs Black &amp; Blunders Over Time
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={colorData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                  <XAxis dataKey="side" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="winRate" name="Win %" fill="#16A34A" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="accuracy" name="Accuracy %" fill="#2563EB" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="h-48">
              {analyzedPoints.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={analyzedPoints}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.18} />
                    <XAxis dataKey="date" hide />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="blunders" name="Blunders" stroke="#DC2626" strokeWidth={1.75} />
                    <Line type="monotone" dataKey="mistakes" name="Mistakes" stroke="#F59E0B" strokeWidth={1.75} />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-xs text-slate-500">
                  No error trend yet.
                </div>
              )}
            </div>
          </div>
        </Card>
      </div>

      {/* Recent Games */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Recent Games
          </h2>
          <Button variant="ghost" size="sm" onClick={() => navigate("/games")}>
            View all <ArrowRight className="h-3 w-3" />
          </Button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
              <tr>
                <th className="px-4 py-2 font-medium">Matchup</th>
                <th className="px-4 py-2 font-medium">Source</th>
                <th className="px-4 py-2 font-medium">Result</th>
                <th className="px-4 py-2 font-medium">Accuracy</th>
                <th className="px-4 py-2 font-medium">Date</th>
                <th className="px-4 py-2 text-right font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {recentGames.map((g) => {
                const badge = formatResultBadge(g.result, g.player_color);
                return (
                  <tr key={g.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-slate-900 dark:text-slate-100">
                        {g.white_player} {g.white_elo ? `(${g.white_elo})` : ""} vs{" "}
                        {g.black_player} {g.black_elo ? `(${g.black_elo})` : ""}
                      </div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        {g.eco_code ? `${g.eco_code} · ` : ""}
                        {g.opening_name || "Unclassified Opening"}
                      </div>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] uppercase text-slate-500">
                      {g.platform}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge
                        className={
                          badge.tone === "win"
                            ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                            : badge.tone === "loss"
                              ? "border-red-200 bg-red-50 text-red-700 dark:border-red-800 dark:bg-red-950/60 dark:text-red-300"
                              : "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }
                      >
                        {badge.label} ({g.result})
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 font-mono tabular-nums">
                      {g.player_accuracy !== null && g.player_accuracy !== undefined
                        ? `${g.player_accuracy.toFixed(1)}%`
                        : "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500 tabular-nums">
                      {g.played_at ? new Date(g.played_at).toLocaleDateString() : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Button
                        size="sm"
                        variant={g.latest_analysis_id ? "outline" : "primary"}
                        onClick={() => navigate(`/analyze/${g.id}`)}
                      >
                        {g.latest_analysis_id ? "Review" : "Analyze"}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="border-t border-slate-200 pt-3 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
        <strong className="text-slate-700 dark:text-slate-300">Methodology:</strong>{" "}
        {overview?.methodology.accuracy_formula}
      </div>
    </div>
  );
}

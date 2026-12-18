import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Cpu, FileText, Search, Trash2, Upload } from "lucide-react";
import { api } from "@/services/api";
import type { GameSummary } from "@/types/chess";
import { formatResultBadge } from "@/utils/chessFormat";
import { Badge, Button, Card, Input } from "@/components/ui/Primitives";

export function GamesPage() {
  const navigate = useNavigate();
  const [games, setGames] = useState<GameSummary[]>([]);
  const [platform, setPlatform] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showImport, setShowImport] = useState(false);
  const [pgnText, setPgnText] = useState("");
  const [playerUsername, setPlayerUsername] = useState("");
  const [playerColor, setPlayerColor] = useState<"" | "white" | "black">("");
  const [importing, setImporting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadGames = async () => {
    setLoading(true);
    try {
      const list = await api.listGames({
        platform,
        search: search.trim() || undefined,
        limit: 100,
      });
      setGames(list);
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof Error ? err.message : "Failed to load games." });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGames();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [platform]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadGames();
  };

  const handlePgnImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pgnText.trim()) return;
    setImporting(true);
    setFeedback(null);
    try {
      const res = await api.importPgnText({
        pgn: pgnText,
        player_username: playerUsername.trim() || undefined,
        player_color: playerColor || undefined,
      });
      setFeedback({
        type: "ok",
        text: `Imported ${res.imported_count} game(s) (${res.skipped_duplicates} duplicates skipped).`,
      });
      setPgnText("");
      setShowImport(false);
      await loadGames();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof Error ? err.message : "PGN import failed." });
    } finally {
      setImporting(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    setFeedback(null);
    try {
      const res = await api.uploadPgnFile(
        file,
        playerUsername.trim() || undefined,
        playerColor || undefined
      );
      setFeedback({
        type: "ok",
        text: `Uploaded ${file.name}: ${res.imported_count} imported (${res.skipped_duplicates} duplicates skipped).`,
      });
      setShowImport(false);
      await loadGames();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof Error ? err.message : "File upload failed." });
    } finally {
      setImporting(false);
      e.target.value = "";
    }
  };

  const handleDelete = async (gameId: string) => {
    try {
      await api.deleteGame(gameId);
      setGames((prev) => prev.filter((g) => g.id !== gameId));
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof Error ? err.message : "Delete failed." });
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 dark:border-slate-800">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">My Games</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Chess.com, Lichess, and uploaded PGN records.
          </p>
        </div>
        <Button onClick={() => setShowImport((v) => !v)}>
          <Upload className="h-3.5 w-3.5" /> {showImport ? "Hide Import" : "Import PGN"}
        </Button>
      </div>

      {feedback && (
        <div
          className={`rounded border px-3 py-2 text-xs ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
              : "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/60 dark:text-red-300"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {showImport && (
        <Card className="p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Import PGN Text or File
          </h2>
          <form onSubmit={handlePgnImport} className="mt-3 space-y-3">
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              <Input
                placeholder="Your username in PGN (optional)"
                value={playerUsername}
                onChange={(e) => setPlayerUsername(e.target.value)}
              />
              <select
                value={playerColor}
                onChange={(e) => setPlayerColor(e.target.value as "" | "white" | "black")}
                className="h-8 rounded border border-slate-200 bg-white px-2.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="">Auto-detect your color</option>
                <option value="white">You played White</option>
                <option value="black">You played Black</option>
              </select>
              <label className="flex h-8 cursor-pointer items-center justify-center gap-1.5 rounded border border-dashed border-slate-300 px-3 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
                <FileText className="h-3.5 w-3.5" />
                Upload .pgn file
                <input
                  type="file"
                  accept=".pgn,.txt"
                  onChange={handleFileUpload}
                  className="hidden"
                />
              </label>
            </div>
            <textarea
              rows={5}
              placeholder="Paste PGN notation here..."
              value={pgnText}
              onChange={(e) => setPgnText(e.target.value)}
              className="w-full rounded border border-slate-200 bg-white p-2.5 font-mono text-xs focus:border-blue-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
            />
            <div className="flex justify-end">
              <Button type="submit" disabled={importing || !pgnText.trim()}>
                {importing ? "Importing..." : "Import PGN"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded border border-slate-200 bg-white p-0.5 dark:border-slate-800 dark:bg-slate-950">
          {[
            { id: "all", label: "All" },
            { id: "chesscom", label: "Chess.com" },
            { id: "lichess", label: "Lichess" },
            { id: "pgn", label: "PGN" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setPlatform(tab.id)}
              className={`rounded-sm px-3 py-1 text-xs font-medium transition-colors ${
                platform === tab.id
                  ? "bg-slate-900 text-white dark:bg-slate-800 dark:text-slate-50"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearch} className="flex w-full gap-1.5 sm:w-72">
          <Input
            placeholder="Filter player, ECO, opening..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Button type="submit" variant="outline">
            <Search className="h-3.5 w-3.5" />
          </Button>
        </form>
      </div>

      {/* Table */}
      <Card className="overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs text-slate-500">Loading games...</div>
        ) : games.length === 0 ? (
          <div className="p-10 text-center text-xs text-slate-500">
            No games match your filter. Import a PGN or sync your Chess.com / Lichess account.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-2 font-medium">Matchup &amp; Opening</th>
                  <th className="px-4 py-2 font-medium">Source</th>
                  <th className="px-4 py-2 font-medium">Result</th>
                  <th className="px-4 py-2 font-medium">Accuracy / ACPL</th>
                  <th className="px-4 py-2 font-medium">Errors</th>
                  <th className="px-4 py-2 font-medium">Moves</th>
                  <th className="px-4 py-2 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {games.map((g) => {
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
                          ? `${g.player_accuracy.toFixed(1)}% · ${g.player_acpl?.toFixed(0)} ACPL`
                          : "—"}
                      </td>
                      <td className="px-4 py-2.5 font-mono tabular-nums">
                        {g.latest_analysis_id ? (
                          <span>
                            <span className="text-red-600">{g.blunders_count ?? 0}B</span> ·{" "}
                            <span className="text-orange-500">{g.mistakes_count ?? 0}M</span> ·{" "}
                            <span className="text-amber-500">{g.inaccuracies_count ?? 0}I</span>
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-slate-500 tabular-nums">
                        {Math.ceil(g.total_plies / 2)}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <div className="inline-flex gap-1">
                          <Button size="sm" onClick={() => navigate(`/analyze/${g.id}`)}>
                            <Cpu className="h-3 w-3" />
                            {g.latest_analysis_id ? "Open" : "Analyze"}
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="text-red-600 hover:bg-red-50"
                            onClick={() => handleDelete(g.id)}
                          >
                            <Trash2 className="h-3 w-3" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

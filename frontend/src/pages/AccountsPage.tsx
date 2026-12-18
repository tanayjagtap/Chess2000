import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, ExternalLink, Link2, RefreshCw, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import type { ConnectedAccount } from "@/types/chess";
import { Badge, Button, Card, Input } from "@/components/ui/Primitives";

export function AccountsPage() {
  const [accounts, setAccounts] = useState<ConnectedAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [chessComUser, setChessComUser] = useState("");
  const [lichessUser, setLichessUser] = useState("");
  const [lichessToken, setLichessToken] = useState("");
  const [sinceDate, setSinceDate] = useState("");
  const [untilDate, setUntilDate] = useState("");
  const [maxGames, setMaxGames] = useState(20);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadAccounts = async () => {
    try {
      const list = await api.listAccounts();
      setAccounts(list);
    } catch (err) {
      setMessage({ type: "err", text: err instanceof Error ? err.message : "Failed to load accounts." });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAccounts();
  }, []);

  const handleConnectChessCom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chessComUser.trim()) return;
    setBusy("connect-chesscom");
    setMessage(null);
    try {
      const acc = await api.connectChessCom(chessComUser.trim());
      setChessComUser("");
      setMessage({ type: "ok", text: `Connected Chess.com account @${acc.platform_username}.` });
      await loadAccounts();
    } catch (err) {
      setMessage({ type: "err", text: err instanceof Error ? err.message : "Connection failed." });
    } finally {
      setBusy(null);
    }
  };

  const handleConnectLichess = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lichessUser.trim()) return;
    setBusy("connect-lichess");
    setMessage(null);
    try {
      const acc = await api.connectLichess(lichessUser.trim(), lichessToken.trim() || undefined);
      setLichessUser("");
      setLichessToken("");
      setMessage({ type: "ok", text: `Connected Lichess account @${acc.platform_username}.` });
      await loadAccounts();
    } catch (err) {
      setMessage({ type: "err", text: err instanceof Error ? err.message : "Connection failed." });
    } finally {
      setBusy(null);
    }
  };

  const handleImport = async (acc: ConnectedAccount) => {
    setBusy(`import-${acc.id}`);
    setMessage(null);
    try {
      const payload = {
        username: acc.platform_username,
        max_games: maxGames,
        since_date: sinceDate || undefined,
        until_date: untilDate || undefined,
      };
      const res =
        acc.platform === "chesscom"
          ? await api.importChessComGames(payload)
          : await api.importLichessGames(payload);
      setMessage({
        type: "ok",
        text: `Imported ${res.imported_count} new games from ${acc.platform === "chesscom" ? "Chess.com" : "Lichess"} (${res.skipped_duplicates} duplicates skipped).`,
      });
      await loadAccounts();
    } catch (err) {
      setMessage({ type: "err", text: err instanceof Error ? err.message : "Import failed." });
    } finally {
      setBusy(null);
    }
  };

  const handleRefresh = async (acc: ConnectedAccount) => {
    setBusy(`refresh-${acc.id}`);
    setMessage(null);
    try {
      await api.refreshAccount(acc.id);
      setMessage({ type: "ok", text: `Refreshed ratings and profile for @${acc.platform_username}.` });
      await loadAccounts();
    } catch (err) {
      setMessage({ type: "err", text: err instanceof Error ? err.message : "Refresh failed." });
    } finally {
      setBusy(null);
    }
  };

  const handleDisconnect = async (acc: ConnectedAccount) => {
    setBusy(`del-${acc.id}`);
    setMessage(null);
    try {
      await api.disconnectAccount(acc.id);
      setMessage({ type: "ok", text: `Disconnected @${acc.platform_username}.` });
      await loadAccounts();
    } catch (err) {
      setMessage({ type: "err", text: err instanceof Error ? err.message : "Disconnect failed." });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="border-b border-slate-200 pb-3 dark:border-slate-800">
        <h1 className="text-lg font-semibold tracking-tight">Connected Accounts</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Connect Chess.com and Lichess via official APIs or OAuth2 tokens. Passwords are never requested or stored.
        </p>
      </div>

      {message && (
        <div
          className={`rounded border px-3 py-2 text-xs ${
            message.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
              : "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/60 dark:text-red-300"
          }`}
        >
          {message.text}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Chess.com (Published-Data API)
          </h2>
          <form onSubmit={handleConnectChessCom} className="mt-3 flex gap-2">
            <Input
              placeholder="Chess.com username"
              value={chessComUser}
              onChange={(e) => setChessComUser(e.target.value)}
              required
            />
            <Button type="submit" disabled={busy === "connect-chesscom"}>
              <Link2 className="h-3.5 w-3.5" />
              {busy === "connect-chesscom" ? "Connecting..." : "Connect"}
            </Button>
          </form>
        </Card>

        <Card className="p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Lichess (Public API / OAuth2 Token)
          </h2>
          <form onSubmit={handleConnectLichess} className="mt-3 space-y-2">
            <div className="flex gap-2">
              <Input
                placeholder="Lichess username"
                value={lichessUser}
                onChange={(e) => setLichessUser(e.target.value)}
                required
              />
              <Button type="submit" disabled={busy === "connect-lichess"}>
                <Link2 className="h-3.5 w-3.5" />
                {busy === "connect-lichess" ? "Connecting..." : "Connect"}
              </Button>
            </div>
            <Input
              type="password"
              placeholder="Optional Lichess OAuth2 Bearer token"
              value={lichessToken}
              onChange={(e) => setLichessToken(e.target.value)}
            />
          </form>
        </Card>
      </div>

      <Card className="p-4">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
          Sync Parameters
        </h2>
        <div className="mt-2.5 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Max Games</label>
            <Input
              type="number"
              min={1}
              max={100}
              value={maxGames}
              onChange={(e) => setMaxGames(Number(e.target.value) || 20)}
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Since Date (optional)</label>
            <Input type="date" value={sinceDate} onChange={(e) => setSinceDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Until Date (optional)</label>
            <Input type="date" value={untilDate} onChange={(e) => setUntilDate(e.target.value)} />
          </div>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Linked Profiles
          </h2>
        </div>
        {loading ? (
          <div className="p-6 text-xs text-slate-500">Loading connected accounts...</div>
        ) : accounts.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No connected accounts yet.
          </div>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {accounts.map((acc) => (
              <div
                key={acc.id}
                className="flex flex-wrap items-center justify-between gap-4 px-4 py-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">
                      {acc.platform === "chesscom" ? "Chess.com" : "Lichess"} — @{acc.platform_username}
                    </span>
                    <Badge className="border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
                      <CheckCircle2 className="mr-1 h-2.5 w-2.5" /> {acc.status}
                    </Badge>
                    {acc.has_oauth_token && (
                      <Badge className="border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300">
                        OAuth2
                      </Badge>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-3 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    <span>
                      Sync:{" "}
                      {acc.last_synced_at
                        ? new Date(acc.last_synced_at).toLocaleString()
                        : "Never"}
                    </span>
                    {acc.ratings_json &&
                      Object.entries(acc.ratings_json).map(([k, v]) => (
                        <span key={k}>
                          {k}:{v}
                        </span>
                      ))}
                    {acc.profile_url && (
                      <a
                        href={acc.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-blue-600 hover:underline"
                      >
                        Profile <ExternalLink className="h-2.5 w-2.5" />
                      </a>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  <Button size="sm" onClick={() => handleImport(acc)} disabled={busy !== null}>
                    <Download className="h-3 w-3" />
                    {busy === `import-${acc.id}` ? "Importing..." : `Import (${maxGames})`}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleRefresh(acc)}
                    disabled={busy !== null}
                  >
                    <RefreshCw className="h-3 w-3" /> Refresh
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-red-600 hover:bg-red-50"
                    onClick={() => handleDisconnect(acc)}
                    disabled={busy !== null}
                  >
                    <Trash2 className="h-3 w-3" /> Disconnect
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

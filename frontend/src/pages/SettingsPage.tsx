import React, { useState } from "react";
import { Save, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAuth } from "@/hooks/useAuth";
import { Button, Card, Input } from "@/components/ui/Primitives";

export function SettingsPage() {
  const { user, theme, setTheme, refreshUser, logout } = useAuth();
  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [preset, setPreset] = useState<"quick" | "standard" | "deep">(
    user?.analysis_preset || "standard"
  );
  const [thresholds, setThresholds] = useState({
    excellent_max_cp: user?.custom_thresholds?.excellent_max_cp ?? 15,
    good_max_cp: user?.custom_thresholds?.good_max_cp ?? 40,
    inaccuracy_max_cp: user?.custom_thresholds?.inaccuracy_max_cp ?? 100,
    mistake_max_cp: user?.custom_thresholds?.mistake_max_cp ?? 250,
  });
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      await api.updateSettings({
        display_name: displayName,
        preferred_theme: theme,
        analysis_preset: preset,
        custom_thresholds: thresholds,
      });
      await refreshUser();
      setStatusMsg("Settings saved.");
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteAccount = async () => {
    await api.deleteAccount();
    logout();
  };

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="border-b border-slate-200 pb-3 dark:border-slate-800">
        <h1 className="text-lg font-semibold tracking-tight">Settings</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Theme, Stockfish analysis depth presets, and move classification thresholds.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-4">
        <Card className="space-y-4 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Profile &amp; Engine Defaults
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-500">
                Display Name
              </label>
              <Input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-500">
                Color Theme
              </label>
              <select
                value={theme}
                onChange={(e) => setTheme(e.target.value as "light" | "dark")}
                className="h-8 w-full rounded border border-slate-200 bg-white px-2.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="light">Light (#F8FAFC)</option>
                <option value="dark">Dark (#0F172A)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-500">
              Default Stockfish Preset (MultiPV = 3)
            </label>
            <select
              value={preset}
              onChange={(e) => setPreset(e.target.value as "quick" | "standard" | "deep")}
              className="h-8 w-full rounded border border-slate-200 bg-white px-2.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="quick">Quick Analysis (Depth 12)</option>
              <option value="standard">Standard Analysis (Depth 18)</option>
              <option value="deep">Deep Analysis (Depth 25)</option>
            </select>
          </div>
        </Card>

        <Card className="space-y-3 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Classification Thresholds (Centipawn Loss)
          </h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <label className="mb-1 block text-[11px] text-slate-500">Excellent &le;</label>
              <Input
                type="number"
                value={thresholds.excellent_max_cp}
                onChange={(e) =>
                  setThresholds({ ...thresholds, excellent_max_cp: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-500">Good &le;</label>
              <Input
                type="number"
                value={thresholds.good_max_cp}
                onChange={(e) =>
                  setThresholds({ ...thresholds, good_max_cp: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-500">Inaccuracy &le;</label>
              <Input
                type="number"
                value={thresholds.inaccuracy_max_cp}
                onChange={(e) =>
                  setThresholds({ ...thresholds, inaccuracy_max_cp: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-500">Mistake &le;</label>
              <Input
                type="number"
                value={thresholds.mistake_max_cp}
                onChange={(e) =>
                  setThresholds({ ...thresholds, mistake_max_cp: Number(e.target.value) })
                }
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-1">
            <span className="text-xs text-emerald-600 dark:text-emerald-400">{statusMsg}</span>
            <Button type="submit" disabled={saving}>
              <Save className="h-3.5 w-3.5" />
              {saving ? "Saving..." : "Save Settings"}
            </Button>
          </div>
        </Card>
      </form>

      <Card className="border-red-200 p-4 dark:border-red-900/60">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-red-600 dark:text-red-400">
          Delete Account
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Permanently remove your Shunya Avatarni account, imported games, connected tokens, and analysis history.
        </p>
        <div className="mt-3">
          {!confirmDelete ? (
            <Button variant="danger" size="sm" onClick={() => setConfirmDelete(true)}>
              <Trash2 className="h-3 w-3" /> Delete Account &amp; Data
            </Button>
          ) : (
            <div className="flex items-center gap-2">
              <Button variant="danger" size="sm" onClick={handleDeleteAccount}>
                Confirm Permanent Deletion
              </Button>
              <Button variant="outline" size="sm" onClick={() => setConfirmDelete(false)}>
                Cancel
              </Button>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}

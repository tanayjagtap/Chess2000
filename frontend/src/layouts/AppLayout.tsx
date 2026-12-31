import React, { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  BookOpen,
  Cpu,
  Dumbbell,
  FolderKanban,
  LayoutDashboard,
  Link2,
  LogOut,
  Menu,
  Moon,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/utils/cn";

const NAV_ITEMS = [
  { to: "/analyze", label: "Analyze Game", icon: Cpu },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/games", label: "My Games", icon: FolderKanban },
  { to: "/performance", label: "Performance", icon: Activity },
  { to: "/training", label: "Training", icon: Dumbbell },
  { to: "/openings", label: "Opening Analysis", icon: BookOpen },
  { to: "/accounts", label: "Connected Accounts", icon: Link2 },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Chess2000Logo({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      className={cn("h-5 w-5", className)}
      aria-hidden="true"
    >
      <path
        d="M6 4h3v2.5h2V4h2v2.5h2V4h3v4.5l-2 2v6.5l2 2v1H6v-1l2-2V10.5l-2-2V4z"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinejoin="miter"
      />
    </svg>
  );
}

export function AppLayout() {
  const { user, theme, setTheme, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-white px-2.5 py-3.5 dark:bg-slate-950">
      <div>
        {/* Brand */}
        <div className="mb-5 flex items-center justify-between border-b border-slate-200 px-2 pb-3 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <Chess2000Logo className="shrink-0 text-blue-600 dark:text-blue-500" />
            <span className="truncate text-[13px] font-bold tracking-tight text-slate-900 dark:text-slate-50">
              Shunya Avatarni
            </span>
          </div>
          <button
            className="rounded p-1 text-slate-500 hover:bg-slate-100 lg:hidden dark:hover:bg-slate-800"
            onClick={() => setMobileOpen(false)}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation */}
        <nav className="space-y-0.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded px-2.5 py-1.5 text-[13px] font-medium transition-colors",
                  isActive
                    ? "bg-slate-100 text-slate-900 border-l-2 border-blue-600 rounded-l-none dark:bg-slate-800/80 dark:text-slate-50 dark:border-blue-500"
                    : "text-slate-600 hover:bg-slate-100/70 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-900 dark:hover:text-slate-200"
                )
              }
            >
              <Icon className="h-3.5 w-3.5 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      {/* Bottom Profile + Theme */}
      <div className="space-y-2 border-t border-slate-200 pt-3 dark:border-slate-800">
        <div className="flex items-center justify-between px-2">
          <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Appearance
          </span>
          <button
            type="button"
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-900"
          >
            {theme === "light" ? (
              <>
                <Moon className="h-3 w-3" /> Dark
              </>
            ) : (
              <>
                <Sun className="h-3 w-3" /> Light
              </>
            )}
          </button>
        </div>

        <div className="flex items-center justify-between rounded border border-slate-200 bg-slate-50 px-2.5 py-2 dark:border-slate-800 dark:bg-slate-900">
          <div className="min-w-0">
            <div className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
              {user?.display_name || user?.username}
            </div>
            <div className="truncate font-mono text-[11px] text-slate-500 dark:text-slate-400">
              @{user?.username}
            </div>
          </div>
          <button
            type="button"
            onClick={logout}
            title="Sign out"
            className="rounded p-1 text-slate-500 hover:bg-slate-200 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-900 dark:text-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-56 shrink-0 border-r border-slate-200 lg:block dark:border-slate-800">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/50"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-60 border-r border-slate-200 dark:border-slate-800">
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 items-center justify-between border-b border-slate-200 bg-white px-4 lg:hidden dark:border-slate-800 dark:bg-slate-950">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded p-1 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Menu className="h-4 w-4" />
            </button>
            <Chess2000Logo className="h-4 w-4 text-blue-600" />
            <span className="text-sm font-bold tracking-tight">Shunya Avatarni</span>
          </div>
          <button
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            className="rounded p-1 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
          </button>
        </header>

        <main className="mx-auto w-full max-w-[1520px] flex-1 p-4 sm:p-5">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

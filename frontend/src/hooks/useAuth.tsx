import React, { createContext, useContext, useEffect, useState } from "react";
import {
  ApiError,
  api,
  getAuthToken,
  getStoredUser,
  setAuthToken,
  setStoredUser,
} from "@/services/api";
import type { User } from "@/types/chess";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  theme: "light" | "dark";
  setTheme: (theme: "light" | "dark") => void;
  login: (emailOrUsername: string, password: string) => Promise<void>;
  register: (email: string, username: string, password: string, displayName?: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(() => {
    return getAuthToken() ? getStoredUser() : null;
  });
  const [loading, setLoading] = useState<boolean>(() => {
    const hasToken = Boolean(getAuthToken());
    const hasCachedUser = Boolean(getStoredUser());
    return hasToken && !hasCachedUser;
  });
  const [theme, setThemeState] = useState<"light" | "dark">(() => {
    const saved =
      localStorage.getItem("shunya_avatarni_theme") || localStorage.getItem("chess2000_theme");
    return saved === "dark" ? "dark" : "light";
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem("shunya_avatarni_theme", theme);
  }, [theme]);

  const setTheme = (next: "light" | "dark") => {
    setThemeState(next);
    if (user) {
      api.updateSettings({ preferred_theme: next }).catch(() => {});
    }
  };

  const refreshUser = async () => {
    const token = getAuthToken();
    if (!token) {
      setUser(null);
      setStoredUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.getMe();
      setUser(me);
      setStoredUser(me);
      if (me.preferred_theme === "dark" || me.preferred_theme === "light") {
        setThemeState(me.preferred_theme);
      }
    } catch (err) {
      // Only clear saved session if server explicitly rejects the token (401).
      // Transient 5xx / Render cold-start / network errors keep the remembered user signed in.
      if (err instanceof ApiError && err.status === 401) {
        setAuthToken(null);
        setStoredUser(null);
        setUser(null);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  const login = async (emailOrUsername: string, password: string) => {
    const res = await api.login({ email_or_username: emailOrUsername, password });
    setAuthToken(res.access_token);
    setStoredUser(res.user);
    setUser(res.user);
    if (res.user.preferred_theme === "dark" || res.user.preferred_theme === "light") {
      setThemeState(res.user.preferred_theme);
    }
  };

  const register = async (email: string, username: string, password: string, displayName?: string) => {
    const res = await api.register({ email, username, password, display_name: displayName });
    setAuthToken(res.access_token);
    setStoredUser(res.user);
    setUser(res.user);
  };

  const logout = () => {
    api.logout().catch(() => {});
    setAuthToken(null);
    setStoredUser(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, theme, setTheme, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

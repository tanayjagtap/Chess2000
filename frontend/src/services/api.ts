import type {
  AnalysisJobStatus,
  AuthResponse,
  CandidateMove,
  ConnectedAccount,
  GameDetail,
  GameSummary,
  MoveEvaluation,
  OpeningStat,
  PerformanceOverview,
  ProgressionPoint,
  TrainingHistoryData,
  TrainingRecommendation,
  User,
  WeaknessReport,
} from "@/types/chess";

const TOKEN_KEY = "shunya_avatarni_token";
const LEGACY_TOKEN_KEY = "chess2000_token";
const USER_CACHE_KEY = "shunya_avatarni_user";
const API_BASE = ((import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getAuthToken(): string | null {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) return token;
  const legacy = localStorage.getItem(LEGACY_TOKEN_KEY);
  if (legacy) {
    localStorage.setItem(TOKEN_KEY, legacy);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
    return legacy;
  }
  return null;
}

export function setAuthToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
    localStorage.removeItem(USER_CACHE_KEY);
  }
}

export function getStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_CACHE_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function setStoredUser(user: User | null): void {
  if (user) {
    localStorage.setItem(USER_CACHE_KEY, JSON.stringify(user));
  } else {
    localStorage.removeItem(USER_CACHE_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const resp = await fetch(`${API_BASE}/api${path}`, {
    ...options,
    headers,
  });

  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const errData = await resp.json();
      if (typeof errData?.detail === "string") {
        detail = errData.detail;
      }
    } catch {
      // ignore JSON parse error
    }
    throw new ApiError(detail, resp.status);
  }

  return resp.json() as Promise<T>;
}

export const api = {
  health: () =>
    request<{
      status: string;
      database: { connected: boolean };
      engine: { available: boolean; engine_name: string; engine_version: string };
    }>("/health"),

  // Auth
  register: (body: { email: string; username: string; display_name?: string; password: string }) =>
    request<AuthResponse>("/auth/register", { method: "POST", body: JSON.stringify(body) }),

  login: (body: { email_or_username: string; password: string }) =>
    request<AuthResponse>("/auth/login", { method: "POST", body: JSON.stringify(body) }),

  logout: () => request<{ status: string }>("/auth/logout", { method: "POST" }),

  getMe: () => request<User>("/auth/me"),

  updateSettings: (body: {
    display_name?: string;
    preferred_theme?: "light" | "dark";
    analysis_preset?: "quick" | "standard" | "deep";
    custom_thresholds?: Record<string, number>;
  }) => request<User>("/auth/settings", { method: "PATCH", body: JSON.stringify(body) }),

  deleteAccount: () => request<{ status: string }>("/auth/account", { method: "DELETE" }),

  // Connected Accounts
  listAccounts: () => request<ConnectedAccount[]>("/accounts"),

  connectChessCom: (username: string) =>
    request<ConnectedAccount>("/accounts/chesscom/connect", {
      method: "POST",
      body: JSON.stringify({ username }),
    }),

  connectLichess: (username: string, access_token?: string) =>
    request<ConnectedAccount>("/accounts/lichess/connect", {
      method: "POST",
      body: JSON.stringify({ username, access_token: access_token || undefined }),
    }),

  exchangeLichessOAuth: (body: { code: string; code_verifier: string; redirect_uri: string }) =>
    request<ConnectedAccount>("/accounts/lichess/oauth/exchange", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  refreshAccount: (accountId: string) =>
    request<ConnectedAccount>(`/accounts/${accountId}/refresh`, { method: "POST" }),

  disconnectAccount: (accountId: string) =>
    request<{ status: string }>(`/accounts/${accountId}`, { method: "DELETE" }),

  // Games
  listGames: (params?: { platform?: string; search?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.platform && params.platform !== "all") qs.set("platform", params.platform);
    if (params?.search) qs.set("search", params.search);
    if (params?.limit) qs.set("limit", String(params.limit));
    const q = qs.toString();
    return request<GameSummary[]>(`/games${q ? `?${q}` : ""}`);
  },

  getGame: (gameId: string) => request<GameDetail>(`/games/${gameId}`),

  deleteGame: (gameId: string) => request<{ status: string }>(`/games/${gameId}`, { method: "DELETE" }),

  importPgnText: (body: { pgn: string; player_username?: string; player_color?: string }) =>
    request<{ imported_count: number; skipped_duplicates: number; games: GameSummary[] }>(
      "/games/import/pgn",
      { method: "POST", body: JSON.stringify(body) }
    ),

  uploadPgnFile: (file: File, player_username?: string, player_color?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (player_username) fd.append("player_username", player_username);
    if (player_color) fd.append("player_color", player_color);
    return request<{ imported_count: number; skipped_duplicates: number; games: GameSummary[] }>(
      "/games/import/pgn/upload",
      { method: "POST", body: fd }
    );
  },

  importChessComGames: (body: {
    username?: string;
    max_games?: number;
    since_date?: string;
    until_date?: string;
  }) =>
    request<{ imported_count: number; skipped_duplicates: number; failed_count: number; games: GameSummary[] }>(
      "/games/import/chesscom",
      { method: "POST", body: JSON.stringify(body) }
    ),

  importLichessGames: (body: {
    username?: string;
    max_games?: number;
    since_date?: string;
    until_date?: string;
  }) =>
    request<{ imported_count: number; skipped_duplicates: number; failed_count: number; games: GameSummary[] }>(
      "/games/import/lichess",
      { method: "POST", body: JSON.stringify(body) }
    ),

  // Analysis
  getEngineInfo: () =>
    request<{ available: boolean; engine_name: string; engine_version: string }>("/analysis/engine/info"),

  startAnalysis: (body: {
    game_id: string;
    preset: "quick" | "standard" | "deep" | "custom";
    depth?: number;
    time_limit_ms?: number;
    multipv?: number;
    force_reanalyze?: boolean;
  }) => request<AnalysisJobStatus>("/analysis/start", { method: "POST", body: JSON.stringify(body) }),

  getAnalysisJob: (jobId: string) => request<AnalysisJobStatus>(`/analysis/job/${jobId}`),

  getAnalysis: (analysisId: string) => request<AnalysisJobStatus>(`/analysis/${analysisId}`),

  getAnalysisMoves: (analysisId: string) => request<MoveEvaluation[]>(`/analysis/${analysisId}/moves`),

  cancelAnalysis: (jobId: string) =>
    request<{ status: string }>(`/analysis/${jobId}/cancel`, { method: "POST" }),

  analyzePosition: (body: { fen: string; depth?: number; time_limit_ms?: number; multipv?: number }) =>
    request<{
      fen: string;
      engine_name: string;
      engine_version: string;
      depth_reached: number;
      duration_ms: number;
      eval_cp?: number | null;
      eval_mate?: number | null;
      candidates: CandidateMove[];
    }>("/analysis/position", { method: "POST", body: JSON.stringify(body) }),

  // Performance
  getPerformanceOverview: (period = "all") =>
    request<PerformanceOverview>(`/performance/overview?period=${period}`),

  getPerformanceProgression: (period = "all") =>
    request<{ period: string; points: ProgressionPoint[] }>(`/performance/progression?period=${period}`),

  getWeaknesses: () => request<WeaknessReport>("/performance/weaknesses"),

  getOpenings: () => request<OpeningStat[]>("/performance/openings"),

  getMLBenchmark: () =>
    request<{
      dataset_note: string;
      train_samples: number;
      test_samples: number;
      models: Record<string, { precision_macro: number; recall_macro: number; f1_macro: number }>;
    }>("/performance/ml-benchmark"),

  // Training
  getTrainingRecommendations: () => request<TrainingRecommendation[]>("/training/recommendations"),

  submitTrainingAttempt: (body: {
    recommendation_id: string;
    attempted_move_uci: string;
    time_spent_seconds: number;
  }) =>
    request<{
      is_correct: boolean;
      expected_move_uci: string;
      expected_move_san: string;
      pv_san: string[];
      accuracy_rate: number;
      total_completed: number;
      total_correct: number;
    }>("/training/attempt", { method: "POST", body: JSON.stringify(body) }),

  getTrainingHistory: () => request<TrainingHistoryData>("/training/history"),
};

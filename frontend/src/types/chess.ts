export interface User {
  id: string;
  email: string;
  username: string;
  display_name: string;
  preferred_theme: "light" | "dark";
  analysis_preset: "quick" | "standard" | "deep";
  custom_thresholds?: Record<string, number> | null;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface ConnectedAccount {
  id: string;
  platform: "chesscom" | "lichess";
  platform_username: string;
  status: string;
  has_oauth_token: boolean;
  ratings_json?: Record<string, number> | null;
  profile_url?: string | null;
  avatar_url?: string | null;
  last_synced_at?: string | null;
  created_at: string;
}

export interface GameMove {
  ply: number;
  move_number: number;
  color: "white" | "black";
  san: string;
  uci: string;
  fen_before: string;
  fen_after: string;
  clock_seconds?: number | null;
  is_capture: boolean;
  is_check: boolean;
  is_checkmate: boolean;
}

export interface GameSummary {
  id: string;
  platform: string;
  platform_game_id?: string | null;
  white_player: string;
  black_player: string;
  white_elo?: number | null;
  black_elo?: number | null;
  player_color?: "white" | "black" | null;
  result: string;
  termination?: string | null;
  time_control?: string | null;
  time_class?: string | null;
  eco_code?: string | null;
  opening_name?: string | null;
  played_at?: string | null;
  total_plies: number;
  created_at: string;
  latest_analysis_id?: string | null;
  latest_analysis_status?: string | null;
  player_accuracy?: number | null;
  player_acpl?: number | null;
  blunders_count?: number | null;
  mistakes_count?: number | null;
  inaccuracies_count?: number | null;
}

export interface GameDetail extends GameSummary {
  pgn_text: string;
  event_name?: string | null;
  site_url?: string | null;
  metadata_json?: Record<string, unknown> | null;
  moves: GameMove[];
}

export interface CandidateMove {
  id?: string;
  rank: number;
  move_san: string;
  move_uci: string;
  eval_cp?: number | null;
  eval_mate?: number | null;
  pv_uci: string[];
  pv_san: string[];
  expected_advantage: string;
  explanation: string;
  depth_reached: number;
}

export type MoveClassification =
  | "Best Move"
  | "Excellent"
  | "Good"
  | "Inaccuracy"
  | "Mistake"
  | "Blunder"
  | "Book Move"
  | "Forced Move";

export interface MoveEvaluation {
  id: string;
  ply: number;
  move_number: number;
  color: "white" | "black";
  san: string;
  uci: string;
  fen_before: string;
  fen_after: string;
  eval_before_cp?: number | null;
  eval_after_cp?: number | null;
  eval_before_mate?: number | null;
  eval_after_mate?: number | null;
  centipawn_loss: number;
  classification: MoveClassification;
  game_phase: "opening" | "middlegame" | "endgame";
  best_move_san?: string | null;
  best_move_uci?: string | null;
  explanation: string;
  tactical_consequences: string;
  motifs_json?: string[] | null;
  is_critical: boolean;
  depth_reached: number;
  candidate_moves: CandidateMove[];
}

export interface CriticalMoment {
  ply: number;
  move_number: number;
  color: "white" | "black";
  played_san: string;
  best_san?: string | null;
  classification: string;
  centipawn_loss: number;
  eval_after_label: string;
  summary: string;
}

export interface GameAnalysis {
  id: string;
  game_id: string;
  job_id: string;
  engine_name: string;
  engine_version: string;
  depth: number;
  multipv: number;
  duration_seconds: number;
  white_accuracy: number;
  black_accuracy: number;
  player_accuracy?: number | null;
  white_acpl: number;
  black_acpl: number;
  player_acpl?: number | null;
  opening_accuracy?: number | null;
  middlegame_accuracy?: number | null;
  endgame_accuracy?: number | null;
  inaccuracies_count: number;
  mistakes_count: number;
  blunders_count: number;
  white_inaccuracies: number;
  white_mistakes: number;
  white_blunders: number;
  black_inaccuracies: number;
  black_mistakes: number;
  black_blunders: number;
  best_move_ply?: number | null;
  worst_move_ply?: number | null;
  missed_opportunity_ply?: number | null;
  summary_text: string;
  critical_moments_json?: CriticalMoment[] | null;
  thresholds_used?: Record<string, number> | null;
  created_at: string;
}

export interface AnalysisJobStatus {
  id: string;
  game_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  preset: string;
  depth: number;
  time_limit_ms: number;
  multipv: number;
  total_plies: number;
  completed_plies: number;
  current_depth: number;
  progress_percent: number;
  engine_name?: string | null;
  engine_version?: string | null;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  analysis?: GameAnalysis | null;
}

export interface PerformanceOverview {
  period: string;
  total_games: number;
  analyzed_games: number;
  wins: number;
  losses: number;
  draws: number;
  win_rate: number;
  loss_rate: number;
  draw_rate: number;
  avg_accuracy: number;
  avg_acpl: number;
  total_blunders: number;
  total_mistakes: number;
  total_inaccuracies: number;
  white_win_rate: number;
  black_win_rate: number;
  white_avg_accuracy: number;
  black_avg_accuracy: number;
  opening_avg_accuracy: number;
  middlegame_avg_accuracy: number;
  endgame_avg_accuracy: number;
  ml_cluster_label: string;
  ml_trend_label: string;
  platform_ratings: Array<{
    platform: string;
    username: string;
    ratings: Record<string, number>;
  }>;
  methodology: {
    accuracy_formula: string;
    acpl_formula: string;
  };
}

export interface ProgressionPoint {
  game_id: string;
  date: string;
  label: string;
  platform: string;
  rating?: number | null;
  accuracy?: number | null;
  acpl?: number | null;
  blunders?: number | null;
  mistakes?: number | null;
  inaccuracies?: number | null;
}

export interface PlayerWeakness {
  id: string;
  weakness_key: string;
  title: string;
  category: string;
  severity_score: number;
  confidence: number;
  evidence_count: number;
  description: string;
  recommendation: string;
  metrics: Record<string, number>;
  detected_at: string;
}

export interface WeaknessReport {
  sufficient_data: boolean;
  min_games_required: number;
  min_moves_required: number;
  analyzed_games: number;
  model_version: string;
  cluster_label: string;
  trend_label: string;
  limitations: string;
  weaknesses: PlayerWeakness[];
}

export interface OpeningStat {
  id: string;
  eco_code: string;
  opening_name: string;
  color: string;
  games_played: number;
  wins: number;
  losses: number;
  draws: number;
  win_rate: number;
  avg_accuracy: number;
  avg_acpl: number;
  common_mistakes: Array<{
    move_number: number;
    played: string;
    best?: string | null;
    cp_loss: number;
  }>;
  recommendation: string;
}

export interface TrainingRecommendation {
  id: string;
  weakness_key: string;
  category: string;
  title: string;
  description: string;
  difficulty: string;
  fen: string;
  solution_uci: string;
  solution_san: string;
  pv_san?: string[] | null;
  hint: string;
  source_game_id?: string | null;
  source_ply?: number | null;
  priority_score: number;
  status: string;
  created_at: string;
}

export interface TrainingHistoryData {
  total_attempts: number;
  correct_count: number;
  accuracy: number;
  total_time_seconds: number;
  items: Array<{
    id: string;
    recommendation_id?: string | null;
    category: string;
    is_correct: boolean;
    time_spent_seconds: number;
    attempted_move_uci: string;
    completed_at: string;
  }>;
}

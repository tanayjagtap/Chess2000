"""Initial Chess2000 schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-18 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("preferred_theme", sa.String(16), nullable=False, server_default="light"),
        sa.Column("analysis_preset", sa.String(24), nullable=False, server_default="standard"),
        sa.Column("custom_thresholds", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_username", "users", ["username"])

    op.create_table(
        "connected_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform", sa.String(24), nullable=False),
        sa.Column("platform_username", sa.String(100), nullable=False),
        sa.Column("platform_user_id", sa.String(128), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="connected"),
        sa.Column("access_token_encrypted", sa.Text(), nullable=True),
        sa.Column("token_scope", sa.String(255), nullable=True),
        sa.Column("ratings_json", sa.JSON(), nullable=True),
        sa.Column("profile_url", sa.String(255), nullable=True),
        sa.Column("avatar_url", sa.String(512), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "platform", "platform_username", name="uq_user_platform_username"),
    )
    op.create_index("ix_connected_accounts_user_id", "connected_accounts", ["user_id"])

    op.create_table(
        "imported_games",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform", sa.String(24), nullable=False),
        sa.Column("platform_game_id", sa.String(128), nullable=True),
        sa.Column("game_hash", sa.String(64), nullable=False),
        sa.Column("pgn_text", sa.Text(), nullable=False),
        sa.Column("white_player", sa.String(120), nullable=False),
        sa.Column("black_player", sa.String(120), nullable=False),
        sa.Column("white_elo", sa.Integer(), nullable=True),
        sa.Column("black_elo", sa.Integer(), nullable=True),
        sa.Column("player_color", sa.String(10), nullable=True),
        sa.Column("result", sa.String(16), nullable=False),
        sa.Column("termination", sa.String(120), nullable=True),
        sa.Column("time_control", sa.String(64), nullable=True),
        sa.Column("time_class", sa.String(32), nullable=True),
        sa.Column("eco_code", sa.String(16), nullable=True),
        sa.Column("opening_name", sa.String(255), nullable=True),
        sa.Column("event_name", sa.String(255), nullable=True),
        sa.Column("site_url", sa.String(512), nullable=True),
        sa.Column("played_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_plies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "platform", "platform_game_id", name="uq_user_platform_game"),
        sa.UniqueConstraint("user_id", "game_hash", name="uq_user_game_hash"),
    )
    op.create_index("ix_imported_games_user_id", "imported_games", ["user_id"])
    op.create_index("ix_imported_games_platform", "imported_games", ["platform"])
    op.create_index("ix_imported_games_platform_game_id", "imported_games", ["platform_game_id"])
    op.create_index("ix_imported_games_eco_code", "imported_games", ["eco_code"])
    op.create_index("ix_imported_games_played_at", "imported_games", ["played_at"])

    op.create_table(
        "game_moves",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ply", sa.Integer(), nullable=False),
        sa.Column("move_number", sa.Integer(), nullable=False),
        sa.Column("color", sa.String(10), nullable=False),
        sa.Column("san", sa.String(32), nullable=False),
        sa.Column("uci", sa.String(16), nullable=False),
        sa.Column("fen_before", sa.String(128), nullable=False),
        sa.Column("fen_after", sa.String(128), nullable=False),
        sa.Column("clock_seconds", sa.Float(), nullable=True),
        sa.Column("is_capture", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_check", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_checkmate", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("game_id", "ply", name="uq_game_move_ply"),
    )
    op.create_index("ix_game_moves_game_id", "game_moves", ["game_id"])

    op.create_table(
        "analysis_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("game_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("preset", sa.String(24), nullable=False, server_default="standard"),
        sa.Column("depth", sa.Integer(), nullable=False, server_default="14"),
        sa.Column("time_limit_ms", sa.Integer(), nullable=False, server_default="1200"),
        sa.Column("multipv", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("total_plies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_plies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_depth", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("engine_name", sa.String(120), nullable=True),
        sa.Column("engine_version", sa.String(120), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_analysis_jobs_user_id", "analysis_jobs", ["user_id"])
    op.create_index("ix_analysis_jobs_game_id", "analysis_jobs", ["game_id"])
    op.create_index("ix_analysis_jobs_status", "analysis_jobs", ["status"])

    op.create_table(
        "game_analysis",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("engine_name", sa.String(120), nullable=False),
        sa.Column("engine_version", sa.String(120), nullable=False),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("multipv", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("white_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("black_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("player_accuracy", sa.Float(), nullable=True),
        sa.Column("white_acpl", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("black_acpl", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("player_acpl", sa.Float(), nullable=True),
        sa.Column("opening_accuracy", sa.Float(), nullable=True),
        sa.Column("middlegame_accuracy", sa.Float(), nullable=True),
        sa.Column("endgame_accuracy", sa.Float(), nullable=True),
        sa.Column("inaccuracies_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mistakes_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("blunders_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("white_inaccuracies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("white_mistakes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("white_blunders", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("black_inaccuracies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("black_mistakes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("black_blunders", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("best_move_ply", sa.Integer(), nullable=True),
        sa.Column("worst_move_ply", sa.Integer(), nullable=True),
        sa.Column("missed_opportunity_ply", sa.Integer(), nullable=True),
        sa.Column("summary_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("critical_moments_json", sa.JSON(), nullable=True),
        sa.Column("thresholds_used", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_game_analysis_game_id", "game_analysis", ["game_id"])
    op.create_index("ix_game_analysis_user_id", "game_analysis", ["user_id"])

    op.create_table(
        "move_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("game_analysis.id", ondelete="CASCADE"), nullable=False),
        sa.Column("game_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("imported_games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ply", sa.Integer(), nullable=False),
        sa.Column("move_number", sa.Integer(), nullable=False),
        sa.Column("color", sa.String(10), nullable=False),
        sa.Column("san", sa.String(32), nullable=False),
        sa.Column("uci", sa.String(16), nullable=False),
        sa.Column("fen_before", sa.String(128), nullable=False),
        sa.Column("fen_after", sa.String(128), nullable=False),
        sa.Column("eval_before_cp", sa.Integer(), nullable=True),
        sa.Column("eval_after_cp", sa.Integer(), nullable=True),
        sa.Column("eval_before_mate", sa.Integer(), nullable=True),
        sa.Column("eval_after_mate", sa.Integer(), nullable=True),
        sa.Column("centipawn_loss", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("classification", sa.String(32), nullable=False),
        sa.Column("game_phase", sa.String(24), nullable=False),
        sa.Column("best_move_san", sa.String(32), nullable=True),
        sa.Column("best_move_uci", sa.String(16), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("tactical_consequences", sa.Text(), nullable=False, server_default=""),
        sa.Column("motifs_json", sa.JSON(), nullable=True),
        sa.Column("is_critical", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("depth_reached", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("analysis_id", "ply", name="uq_analysis_move_ply"),
    )
    op.create_index("ix_move_evaluations_analysis_id", "move_evaluations", ["analysis_id"])
    op.create_index("ix_move_evaluations_game_id", "move_evaluations", ["game_id"])

    op.create_table(
        "candidate_moves",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("move_evaluation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("move_evaluations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("move_san", sa.String(32), nullable=False),
        sa.Column("move_uci", sa.String(16), nullable=False),
        sa.Column("eval_cp", sa.Integer(), nullable=True),
        sa.Column("eval_mate", sa.Integer(), nullable=True),
        sa.Column("pv_uci", sa.JSON(), nullable=False),
        sa.Column("pv_san", sa.JSON(), nullable=False),
        sa.Column("expected_advantage", sa.String(64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("depth_reached", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("move_evaluation_id", "rank", name="uq_eval_candidate_rank"),
    )
    op.create_index("ix_candidate_moves_move_evaluation_id", "candidate_moves", ["move_evaluation_id"])

    op.create_table(
        "position_cache",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("fen_normalized", sa.String(128), nullable=False),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("multipv", sa.Integer(), nullable=False),
        sa.Column("engine_version", sa.String(120), nullable=False),
        sa.Column("depth_reached", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("eval_cp", sa.Integer(), nullable=True),
        sa.Column("eval_mate", sa.Integer(), nullable=True),
        sa.Column("candidates_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("fen_normalized", "depth", "multipv", "engine_version", name="uq_pos_cache_key"),
    )
    op.create_index("ix_position_cache_fen_normalized", "position_cache", ["fen_normalized"])

    op.create_table(
        "player_statistics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period", sa.String(16), nullable=False),
        sa.Column("total_games", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("analyzed_games", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("draws", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("win_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("loss_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("draw_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_acpl", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("total_blunders", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_mistakes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_inaccuracies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("white_win_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("black_win_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("white_avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("black_avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("opening_avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("middlegame_avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("endgame_avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("ml_cluster_label", sa.String(64), nullable=True),
        sa.Column("ml_trend_label", sa.String(32), nullable=True),
        sa.Column("ml_model_version", sa.String(64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "period", name="uq_user_stats_period"),
    )
    op.create_index("ix_player_statistics_user_id", "player_statistics", ["user_id"])

    op.create_table(
        "player_weaknesses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weakness_key", sa.String(64), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("severity_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("evidence_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("recommendation", sa.Text(), nullable=False, server_default=""),
        sa.Column("model_version", sa.String(64), nullable=False, server_default="ml-v1"),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "weakness_key", name="uq_user_weakness_key"),
    )
    op.create_index("ix_player_weaknesses_user_id", "player_weaknesses", ["user_id"])

    op.create_table(
        "opening_statistics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eco_code", sa.String(16), nullable=False),
        sa.Column("opening_name", sa.String(255), nullable=False),
        sa.Column("color", sa.String(10), nullable=False),
        sa.Column("games_played", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("draws", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("win_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_acpl", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("common_mistakes_json", sa.JSON(), nullable=True),
        sa.Column("recommendation", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "eco_code", "opening_name", "color", name="uq_user_opening_color"),
    )
    op.create_index("ix_opening_statistics_user_id", "opening_statistics", ["user_id"])

    op.create_table(
        "training_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weakness_key", sa.String(64), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.String(24), nullable=False, server_default="intermediate"),
        sa.Column("fen", sa.String(128), nullable=False),
        sa.Column("solution_uci", sa.String(16), nullable=False),
        sa.Column("solution_san", sa.String(32), nullable=False),
        sa.Column("pv_san", sa.JSON(), nullable=True),
        sa.Column("hint", sa.Text(), nullable=False, server_default=""),
        sa.Column("source_game_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("imported_games.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_ply", sa.Integer(), nullable=True),
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_training_recommendations_user_id", "training_recommendations", ["user_id"])
    op.create_index("ix_training_recommendations_weakness_key", "training_recommendations", ["weakness_key"])

    op.create_table(
        "training_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("training_recommendations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("time_spent_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("attempted_move_uci", sa.String(16), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_training_history_user_id", "training_history", ["user_id"])


def downgrade() -> None:
    op.drop_table("training_history")
    op.drop_table("training_recommendations")
    op.drop_table("opening_statistics")
    op.drop_table("player_weaknesses")
    op.drop_table("player_statistics")
    op.drop_table("position_cache")
    op.drop_table("candidate_moves")
    op.drop_table("move_evaluations")
    op.drop_table("game_analysis")
    op.drop_table("analysis_jobs")
    op.drop_table("game_moves")
    op.drop_table("imported_games")
    op.drop_table("connected_accounts")
    op.drop_table("users")

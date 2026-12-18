from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from app.ml.features import FEATURE_COLUMNS, GameFeatureRow, features_to_dataframe


ML_MODEL_VERSION = "chess2000-ml-v1.0"
MIN_GAMES_FOR_ML = 3
MIN_MOVES_FOR_ML = 30


@dataclass
class DetectedWeakness:
    weakness_key: str
    title: str
    category: str
    severity_score: float  # 0-100
    confidence: float  # 0-1
    evidence_count: int
    description: str
    recommendation: str
    metrics: Dict[str, Any]


@dataclass
class MLPlayerProfile:
    sufficient_data: bool
    games_analyzed: int
    total_player_moves: int
    cluster_label: str
    trend_label: str  # 'improving' | 'declining' | 'stable' | 'insufficient_data'
    trend_slope_acc_per_game: float
    model_version: str
    weaknesses: List[DetectedWeakness]
    limitations_note: str


# Reference archetype centroids in standardized feature space
# Used when user has >= MIN_GAMES_FOR_ML games to assign interpretable playing profile
ARCHETYPE_PROFILES = {
    "Tactical Fighter": np.array([78.0, 42.0, 1.4, 2.0, 3.0, 82.0, 76.0, 74.0, 0.08, 0.04, 0.06, 0.05, 0.08]),
    "Solid Positional": np.array([86.0, 24.0, 0.4, 1.1, 2.2, 87.0, 86.0, 84.0, 0.02, 0.02, 0.02, 0.03, 0.04]),
    "Endgame Technician": np.array([82.0, 30.0, 0.7, 1.5, 2.4, 80.0, 80.0, 88.0, 0.04, 0.03, 0.03, 0.03, 0.05]),
    "Developing Tactician": np.array([68.0, 68.0, 2.3, 3.2, 3.8, 71.0, 66.0, 65.0, 0.12, 0.08, 0.10, 0.09, 0.12]),
}


def _classify_player_archetype(df: pd.DataFrame) -> str:
    """
    Combines intra-user KMeans stability check with standardized distance to chess performance archetypes.
    """
    mean_vec = df[FEATURE_COLUMNS].mean().to_numpy(dtype=float)

    # Fit StandardScaler across archetype basis + player's own game rows
    basis_matrix = np.vstack([v for v in ARCHETYPE_PROFILES.values()] + [df[FEATURE_COLUMNS].to_numpy()])
    scaler = StandardScaler()
    scaled_all = scaler.fit_transform(basis_matrix)

    # If user has >= 6 games, also run KMeans(n_clusters=2) to identify dominant session cluster centroid
    if len(df) >= 6:
        user_scaled = scaled_all[len(ARCHETYPE_PROFILES) :]
        kmeans = KMeans(n_clusters=2, n_init=10, random_state=42)
        labels = kmeans.fit_predict(user_scaled)
        counts = np.bincount(labels)
        dominant_cluster = int(np.argmax(counts))
        player_rep = kmeans.cluster_centers_[dominant_cluster]
    else:
        player_rep = scaler.transform(mean_vec.reshape(1, -1))[0]

    best_name = "Balanced Player"
    best_dist = float("inf")
    for idx, name in enumerate(ARCHETYPE_PROFILES.keys()):
        dist = float(np.linalg.norm(player_rep - scaled_all[idx]))
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def _estimate_progress_trend(rows: List[GameFeatureRow]) -> tuple[str, float]:
    """
    Uses Ridge regression over chronological game index to estimate accuracy progression slope.
    Never extrapolates Elo ratings.
    """
    if len(rows) < MIN_GAMES_FOR_ML:
        return "insufficient_data", 0.0

    ordered = sorted(rows, key=lambda r: r.played_at_ts)
    x = np.arange(len(ordered), dtype=float).reshape(-1, 1)
    y = np.array([r.features["player_accuracy"] for r in ordered], dtype=float)

    model = Ridge(alpha=1.0)
    model.fit(x, y)
    slope = float(model.coef_[0])

    if slope >= 0.6:
        return "improving", round(slope, 3)
    if slope <= -0.6:
        return "declining", round(slope, 3)
    return "stable", round(slope, 3)


def analyze_player_ml(rows: List[GameFeatureRow]) -> MLPlayerProfile:
    total_games = len(rows)
    total_moves = sum(r.total_player_moves for r in rows)

    limitations = (
        "ML weakness detection requires at least 3 Stockfish-analyzed games and 30 player moves. "
        "Progress trend measures accuracy slope across analyzed games rather than predicting official Elo ratings."
    )

    if total_games < MIN_GAMES_FOR_ML or total_moves < MIN_MOVES_FOR_ML:
        return MLPlayerProfile(
            sufficient_data=False,
            games_analyzed=total_games,
            total_player_moves=total_moves,
            cluster_label="Insufficient Data",
            trend_label="insufficient_data",
            trend_slope_acc_per_game=0.0,
            model_version=ML_MODEL_VERSION,
            weaknesses=[],
            limitations_note=limitations,
        )

    df = features_to_dataframe(rows)
    cluster_label = _classify_player_archetype(df)
    trend_label, trend_slope = _estimate_progress_trend(rows)

    confidence = round(min(0.95, 0.45 + 0.05 * total_games), 2)
    weaknesses: List[DetectedWeakness] = []

    avg_tactical = float(df["tactical_miss_rate"].mean())
    avg_blunders = float(df["blunders_per_game"].mean())
    if avg_tactical >= 0.04 or avg_blunders >= 1.2:
        sev = min(100.0, round(avg_tactical * 450 + avg_blunders * 18, 1))
        evidence = int(round(avg_tactical * total_moves + avg_blunders * total_games))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="tactical_awareness",
                title="Tactical Awareness & Missed Tactics",
                category="Tactics",
                severity_score=sev,
                confidence=confidence,
                evidence_count=max(1, evidence),
                description=(
                    f"Across {total_games} analyzed games, you averaged {avg_blunders:.2f} blunders/game "
                    f"and missed tactical continuations on {avg_tactical * 100:.1f}% of your moves."
                ),
                recommendation="Practice fork, pin, and forcing-check tactical puzzles from your own critical moments.",
                metrics={"avg_blunders_per_game": round(avg_blunders, 2), "tactical_miss_rate": round(avg_tactical, 4)},
            )
        )

    avg_king = float(df["king_safety_error_rate"].mean())
    if avg_king >= 0.03:
        sev = min(100.0, round(avg_king * 700, 1))
        evidence = max(1, int(round(avg_king * total_moves)))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="king_safety",
                title="King Safety & Castling Discipline",
                category="King Safety",
                severity_score=sev,
                confidence=confidence,
                evidence_count=evidence,
                description=(
                    f"King-exposure or mate-allowing errors occurred on {avg_king * 100:.1f}% of your moves."
                ),
                recommendation="Prioritize early castling and check opponent checks/mate threats before launching flank attacks.",
                metrics={"king_safety_error_rate": round(avg_king, 4)},
            )
        )

    avg_open = float(df["opening_accuracy"].mean())
    avg_mid = float(df["middlegame_accuracy"].mean())
    avg_end = float(df["endgame_accuracy"].mean())

    if avg_end < 76.0 or (avg_mid - avg_end) >= 6.0:
        sev = min(100.0, round(max(15.0, (85.0 - avg_end) * 2.5), 1))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="endgame_technique",
                title="Endgame Technique",
                category="Endgame",
                severity_score=sev,
                confidence=confidence,
                evidence_count=total_games,
                description=(
                    f"Your endgame accuracy ({avg_end:.1f}%) trails your middlegame accuracy ({avg_mid:.1f}%)."
                ),
                recommendation="Study king activity, opposition, and rook endgame conversion drills.",
                metrics={"endgame_accuracy": round(avg_end, 2), "middlegame_accuracy": round(avg_mid, 2)},
            )
        )

    if avg_open < 78.0:
        sev = min(100.0, round(max(15.0, (86.0 - avg_open) * 2.4), 1))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="opening_preparation",
                title="Opening Preparation & Early Development",
                category="Opening",
                severity_score=sev,
                confidence=confidence,
                evidence_count=total_games,
                description=(
                    f"Your opening phase accuracy averages {avg_open:.1f}%, indicating early deviations or development mistakes."
                ),
                recommendation="Review your highest-loss openings in the Opening Analysis page.",
                metrics={"opening_accuracy": round(avg_open, 2)},
            )
        )

    avg_mat = float(df["material_loss_rate"].mean())
    if avg_mat >= 0.04:
        sev = min(100.0, round(avg_mat * 650, 1))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="material_management",
                title="Hanging Pieces & Material Management",
                category="Material",
                severity_score=sev,
                confidence=confidence,
                evidence_count=max(1, int(round(avg_mat * total_moves))),
                description=(
                    f"Significant material losses (>=200 cp or hanging pieces) appeared on {avg_mat * 100:.1f}% of your moves."
                ),
                recommendation="Perform a blunder-check (checks, captures, undefended pieces) before confirming each move.",
                metrics={"material_loss_rate": round(avg_mat, 4)},
            )
        )

    avg_def = float(df["defensive_error_rate"].mean())
    if avg_def >= 0.04:
        sev = min(100.0, round(avg_def * 600, 1))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="defensive_resilience",
                title="Defensive Accuracy Under Pressure",
                category="Defense",
                severity_score=sev,
                confidence=confidence,
                evidence_count=max(1, int(round(avg_def * total_moves))),
                description=(
                    f"When defending equal or slightly worse positions, mistakes occurred on {avg_def * 100:.1f}% of moves."
                ),
                recommendation="Practice defensive consolidation exercises focused on neutralizing opponent threats.",
                metrics={"defensive_error_rate": round(avg_def, 4)},
            )
        )

    has_clock = any(r.has_clock_data for r in rows)
    avg_tp = float(df["time_pressure_error_rate"].mean())
    if has_clock and avg_tp >= 0.15:
        sev = min(100.0, round(avg_tp * 220, 1))
        weaknesses.append(
            DetectedWeakness(
                weakness_key="time_management",
                title="Time Trouble Accuracy Drop",
                category="Time Management",
                severity_score=sev,
                confidence=confidence,
                evidence_count=sum(1 for r in rows if r.has_clock_data),
                description=(
                    f"Under 30 seconds remaining, your error rate climbed to {avg_tp * 100:.1f}%."
                ),
                recommendation="Allocate less time to routine opening moves and play slower time controls for practice.",
                metrics={"time_pressure_error_rate": round(avg_tp, 4)},
            )
        )

    weaknesses.sort(key=lambda w: w.severity_score, reverse=True)

    return MLPlayerProfile(
        sufficient_data=True,
        games_analyzed=total_games,
        total_player_moves=total_moves,
        cluster_label=cluster_label,
        trend_label=trend_label,
        trend_slope_acc_per_game=trend_slope,
        model_version=ML_MODEL_VERSION,
        weaknesses=weaknesses,
        limitations_note=limitations,
    )

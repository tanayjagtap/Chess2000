"""
Baseline ML Model Evaluation & Leakage-Free Validation Script.

Compares LogisticRegression, RandomForestClassifier, and XGBoost (when available)
for classifying primary player weakness profiles from multi-game feature vectors.

Uses GroupShuffleSplit grouped by synthetic `player_id` so games from the same player
never leak between train and test splits. Explicitly discloses that this benchmark
uses rule-generated validation distributions until large real-world labeled cohorts
are collected.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.features import FEATURE_COLUMNS

try:
    from xgboost import XGBClassifier

    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False


WEAKNESS_CLASSES = [
    "tactical_awareness",
    "king_safety",
    "endgame_technique",
    "opening_preparation",
]


def _generate_grouped_benchmark(n_players: int = 80, games_per_player: int = 8, seed: int = 42) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    rows: List[Dict[str, float]] = []
    labels: List[int] = []
    groups: List[int] = []

    for pid in range(n_players):
        cls_idx = pid % len(WEAKNESS_CLASSES)
        for _ in range(games_per_player):
            base_acc = float(rng.normal(78.0, 5.5))
            row = {
                "player_accuracy": np.clip(base_acc, 45.0, 98.0),
                "player_acpl": np.clip(rng.normal(40.0, 14.0), 8.0, 140.0),
                "blunders_per_game": np.clip(rng.poisson(0.8), 0, 6),
                "mistakes_per_game": np.clip(rng.poisson(1.6), 0, 8),
                "inaccuracies_per_game": np.clip(rng.poisson(2.5), 0, 10),
                "opening_accuracy": np.clip(rng.normal(82.0, 6.0), 40.0, 99.0),
                "middlegame_accuracy": np.clip(rng.normal(78.0, 6.0), 40.0, 99.0),
                "endgame_accuracy": np.clip(rng.normal(79.0, 6.0), 40.0, 99.0),
                "tactical_miss_rate": np.clip(rng.uniform(0.01, 0.04), 0.0, 0.4),
                "king_safety_error_rate": np.clip(rng.uniform(0.005, 0.025), 0.0, 0.3),
                "material_loss_rate": np.clip(rng.uniform(0.01, 0.04), 0.0, 0.3),
                "defensive_error_rate": np.clip(rng.uniform(0.01, 0.04), 0.0, 0.3),
                "time_pressure_error_rate": np.clip(rng.uniform(0.02, 0.12), 0.0, 0.5),
            }

            if cls_idx == 0:  # tactical_awareness
                row["tactical_miss_rate"] = float(np.clip(rng.normal(0.11, 0.03), 0.04, 0.35))
                row["blunders_per_game"] = float(np.clip(rng.normal(2.4, 0.8), 1.0, 7.0))
            elif cls_idx == 1:  # king_safety
                row["king_safety_error_rate"] = float(np.clip(rng.normal(0.09, 0.025), 0.035, 0.3))
            elif cls_idx == 2:  # endgame_technique
                row["endgame_accuracy"] = float(np.clip(rng.normal(63.0, 5.5), 35.0, 75.0))
                row["middlegame_accuracy"] = float(np.clip(rng.normal(82.0, 4.5), 65.0, 96.0))
            elif cls_idx == 3:  # opening_preparation
                row["opening_accuracy"] = float(np.clip(rng.normal(64.0, 5.5), 35.0, 76.0))

            rows.append(row)
            labels.append(cls_idx)
            groups.append(pid)

    return pd.DataFrame(rows, columns=FEATURE_COLUMNS), np.array(labels), np.array(groups)


def run_benchmark_evaluation() -> Dict[str, Any]:
    X, y, groups = _generate_grouped_benchmark()
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_idx, test_idx = next(splitter.split(X, y, groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]

    models = {
        "LogisticRegression (Baseline)": Pipeline(
            [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]
        ),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=150, max_depth=8, random_state=42
        ),
    }
    if HAS_XGBOOST:
        models["XGBoostClassifier"] = XGBClassifier(
            n_estimators=120,
            max_depth=4,
            learning_rate=0.08,
            eval_metric="mlogloss",
            random_state=42,
        )

    results: Dict[str, Any] = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        results[name] = {
            "precision_macro": round(float(precision_score(y_test, preds, average="macro")), 4),
            "recall_macro": round(float(recall_score(y_test, preds, average="macro")), 4),
            "f1_macro": round(float(f1_score(y_test, preds, average="macro")), 4),
            "per_class": classification_report(
                y_test, preds, target_names=WEAKNESS_CLASSES, output_dict=True
            ),
        }

    return {
        "dataset_note": (
            "Benchmark evaluated on synthetic grouped player-game feature distributions "
            "(80 players, 640 games) with GroupShuffleSplit by player_id to prevent leakage. "
            "Not a claim of accuracy on unlabelled external user cohorts."
        ),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "train_players": int(len(np.unique(groups[train_idx]))),
        "test_players": int(len(np.unique(groups[test_idx]))),
        "models": results,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(run_benchmark_evaluation(), indent=2))

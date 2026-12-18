# Chess2000 System Architecture & Calculation Methodology

## 1. Engine & Evaluation Normalization
- Engine: Official Stockfish 19 UCI binary (`stockfish-windows-x86-64-universal.exe`).
- Every analyzed position is evaluated with `MultiPV = 3` (clamped to `legal_moves_count` when fewer than 3 legal moves exist).
- All UCI scores (`score cp` and `score mate`) are converted from side-to-move perspective to **White's perspective** (`+` favors White, `-` favors Black).
- Analyzed positions are cached in `position_cache` keyed on `(fen_normalized, depth, multipv, engine_version)`.

## 2. Accuracy & Centipawn Loss Formulas
- Centipawn loss (`cp_loss`) converts White-perspective evaluations into the moving side's perspective, maps mate scores smoothly (`10000 - min(|mate|, 40) * 100`), and computes `max(0, eval_before - eval_after)` capped at `1500 cp`.
- Move accuracy uses the logistic Win% model:
  - `Win%(cp) = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)`
  - `Accuracy = clamp(103.1668 * exp(-0.04354 * max(0, Win_before - Win_after)) - 3.1669, 0, 100)`

## 3. Machine Learning Diagnostics & Limitations
- Minimum evidence requirement: **at least 3 Stockfish-analyzed games** and **at least 30 player moves** before emitting weakness alerts or archetype clustering (`MIN_GAMES_FOR_ML = 3`, `MIN_MOVES_FOR_ML = 30`).
- Trend estimation uses `Ridge` regression over chronological game index to measure accuracy slope (`improving` >= +0.6%/game, `declining` <= -0.6%/game, else `stable`). It intentionally does **not** predict official Elo ratings.
- Model comparison (`app/ml/evaluate_models.py`) uses `GroupShuffleSplit` grouped by `player_id` to prevent cross-game player leakage, evaluated on synthetic grouped feature distributions and explicitly disclosed as such.

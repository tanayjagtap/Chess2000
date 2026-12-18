# Chess2000 — AI-Based Chess Performance Analyzer

Chess2000 is a full-stack chess analysis and player improvement platform built with **React + TypeScript + Chessground**, **FastAPI**, **PostgreSQL 17**, **Stockfish 19** (`MultiPV = 3`), and **scikit-learn / XGBoost**.

## Architecture

- **Frontend** (`frontend/`): React 18, TypeScript, Tailwind CSS, Chessground interactive board, chess.js legal move engine, Recharts visualizations, Lucide icons, and Light/Dark themes.
- **Backend** (`backend/`): FastAPI REST API, SQLAlchemy 2.0 ORM, Alembic migrations, Argon2 password hashing, JWT authentication, Fernet-encrypted OAuth2 token storage, and sliding-window rate limiting.
- **Chess Engine** (`backend/app/engine/stockfish_service.py`): Official Stockfish 19 UCI binary (`MultiPV = 3`), configurable depth/time presets (`Quick`, `Standard`, `Deep`), position transposition caching (`position_cache`), cancellation support, and White-perspective centipawn/mate normalization.
- **Machine Learning** (`backend/app/ml/`): Multi-game feature extraction (`features.py`), minimum-evidence-gated weakness detection & Ridge accuracy trend estimation & KMeans/archetype profiling (`analyzer.py`), and leakage-free `GroupShuffleSplit` baseline model evaluation (`evaluate_models.py`).
- **Platform Integrations** (`backend/app/services/`): Official Chess.com Published-Data API and Lichess API (public exports + OAuth2 Bearer support) with unique game ID & hash deduplication.

## Quick Start (Local Windows Setup)

1. **Stockfish 19**:
   Download the official Stockfish 19 release (`stockfish-windows-x86-64-universal.exe`) into `backend/bin/stockfish/stockfish/` (or set `STOCKFISH_PATH` in `.env`). In Docker (`backend/Dockerfile`), Stockfish is installed automatically via `apt-get install stockfish`.

2. **PostgreSQL 17**:
   Portable PostgreSQL is initialized under `.local/pgsql` and `.local/pgdata`.
   ```powershell
   .\.local\pgsql\bin\pg_ctl.exe -D .\.local\pgdata -l .\.local\pg.log -o "-p 5432 -h 127.0.0.1" start
   ```
   *(Or use `docker compose up -d` for Docker PostgreSQL.)*

2. **Backend**:
   ```powershell
   cd backend
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

3. **Frontend**:
   ```powershell
   cd frontend
   npm.cmd run dev
   ```
   Open `http://localhost:5173`.

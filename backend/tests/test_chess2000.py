from __future__ import annotations

import time
import uuid

import chess
import pytest
from fastapi.testclient import TestClient

from app.analysis.classifier import (
    classify_move,
    compute_centipawn_loss,
    compute_move_accuracy,
)
from app.analysis.eco_openings import identify_opening
from app.analysis.explainer import explain_played_move
from app.analysis.pgn_parser import parse_pgn_games
from app.engine.stockfish_service import StockfishService
from app.main import app
from app.ml.evaluate_models import run_benchmark_evaluation


SAMPLE_PGN_1 = """[Event "Rated Blitz game"]
[Site "https://lichess.org/test001"]
[Date "2026.12.01"]
[White "testplayer"]
[Black "opponent1"]
[Result "1-0"]
[WhiteElo "1520"]
[BlackElo "1505"]
[TimeControl "180+2"]

1. e4 {[%clk 0:03:00]} e5 {[%clk 0:03:00]} 2. Nf3 {[%clk 0:02:58]} Nc6 {[%clk 0:02:57]} 3. Bb5 {[%clk 0:02:55]} a6 {[%clk 0:02:54]} 4. Ba4 {[%clk 0:02:53]} Nf6 {[%clk 0:02:52]} 5. O-O {[%clk 0:02:50]} b5 {[%clk 0:02:48]} 6. Bb3 {[%clk 0:02:47]} Be7 {[%clk 0:02:45]} 1-0
"""

SAMPLE_PGN_2 = """[Event "Casual Game"]
[Date "2026.12.02"]
[White "opponent2"]
[Black "testplayer"]
[Result "0-1"]
[WhiteElo "1490"]
[BlackElo "1525"]
[TimeControl "600+0"]

1. e4 e5 2. Qh5 Nc6 3. Bc4 g6 4. Qf3 Nf6 5. d3 Nd4 6. Qd1 d5 7. exd5 Nxd5 0-1
"""

SAMPLE_PGN_3 = """[Event "Tactical Blunder Game"]
[Date "2026.12.03"]
[White "testplayer"]
[Black "opponent3"]
[Result "0-1"]
[WhiteElo "1510"]
[BlackElo "1540"]
[TimeControl "300+0"]

1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6 6. Bg5 e6 7. f4 Qb6 8. Qd2 Qxb2 9. Rb1 Qa3 10. Be2 Be7 11. O-O O-O 12. Kh1 Nc6 13. Nxc6 bxc6 14. Rb3 Qa5 15. Bxf6 Bxf6 16. Qxd6 Bxc3 17. Rxc3 Qxc3 18. Bd3 Qa5 0-1
"""


def test_stockfish_multipv3_and_perspective() -> None:
    svc = StockfishService()
    try:
        info = svc.get_engine_info()
        assert info["available"] is True
        assert "Stockfish" in str(info["engine_name"])

        # Starting position: White to move -> 3 candidate moves
        res = svc.analyze_sync(chess.STARTING_FEN, depth=10, movetime_ms=1000, multipv=3)
        assert res.depth_reached >= 1
        assert len(res.candidates) == 3
        assert res.candidates[0].rank == 1
        assert res.candidates[1].rank == 2
        assert res.candidates[2].rank == 3

        # Mate in 1 position for Black (Fool's mate before Qh4#)
        board = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2")
        mate_res = svc.analyze_sync(board.fen(), depth=10, movetime_ms=800, multipv=3)
        assert mate_res.candidates[0].move_san == "Qh4#"
        # White perspective: Black mates in 1 => eval_mate == -1
        assert mate_res.candidates[0].eval_mate == -1
    finally:
        svc.shutdown()


def test_pgn_parser_validation_and_openings() -> None:
    games = parse_pgn_games(SAMPLE_PGN_1, player_username="testplayer")
    assert len(games) == 1
    g = games[0]
    assert g.player_color == "white"
    assert g.eco_code in {"C70", "C78"}
    assert "Ruy Lopez" in (g.opening_name or "")
    assert g.moves[0].clock_seconds == 180.0

    # Uncommon sequence without headers should NOT invent an opening name
    eco, name, book = identify_opening(["a2a3", "h7h5", "g2g4", "a7a5"])
    assert eco is None and name is None and book == 0

    # Invalid PGN raises ValueError
    with pytest.raises(ValueError):
        parse_pgn_games("1. e4 e999 2. Nf3")


def test_classifier_and_accuracy() -> None:
    assert classify_move(
        color="white",
        played_uci="e2e4",
        best_uci="e2e4",
        cp_loss=0,
        legal_moves_count=20,
        before_cp=20,
        before_mate=None,
        after_cp=20,
        after_mate=None,
    ) == "Best Move"

    assert classify_move(
        color="white",
        played_uci="g1h3",
        best_uci="g1f3",
        cp_loss=300,
        legal_moves_count=20,
        before_cp=30,
        before_mate=None,
        after_cp=-270,
        after_mate=None,
    ) == "Blunder"

    assert classify_move(
        color="white",
        played_uci="h1g1",
        best_uci="h1g1",
        cp_loss=0,
        legal_moves_count=1,
        before_cp=-500,
        before_mate=None,
        after_cp=-500,
        after_mate=None,
    ) == "Forced Move"

    loss = compute_centipawn_loss("black", -50, None, 150, None)
    assert loss == 200
    acc = compute_move_accuracy("white", 20, None, 20, None)
    assert acc >= 99.0

    # Grounded move explanations (good & bad)
    good_exp, _, good_motifs = explain_played_move(
        fen_before=chess.STARTING_FEN,
        played_uci="e2e4",
        played_san="e4",
        classification="Best Move",
        cp_loss=0,
        eval_before_cp=25,
        eval_before_mate=None,
        eval_after_cp=25,
        eval_after_mate=None,
        best_move_uci="e2e4",
        best_move_san="e4",
        best_pv_san=["e4", "e5", "Nf3"],
    )
    assert "strong move" in good_exp.lower()
    assert "center_control" in good_motifs

    bad_fen = "rnbqkbnr/pppp1ppp/8/4p3/6P1/8/PPPPPP1P/RNBQKBNR w KQkq - 0 2"
    bad_exp, bad_conseq, _ = explain_played_move(
        fen_before=bad_fen,
        played_uci="f2f3",
        played_san="f3",
        classification="Blunder",
        cp_loss=1000,
        eval_before_cp=-150,
        eval_before_mate=None,
        eval_after_cp=None,
        eval_after_mate=-1,
        best_move_uci="d2d3",
        best_move_san="d3",
        best_pv_san=["d3", "d5"],
        opponent_reply_uci="d8h4",
        opponent_reply_san="Qh4#",
        opponent_pv_san=["Qh4#"],
    )
    assert "blunder" in bad_exp.lower()
    assert "checkmate" in bad_exp.lower() or "mate" in bad_conseq.lower()


def test_ml_benchmark_no_leakage() -> None:
    report = run_benchmark_evaluation()
    assert report["train_players"] + report["test_players"] == 80
    assert "LogisticRegression (Baseline)" in report["models"]
    assert "RandomForestClassifier" in report["models"]
    for metrics in report["models"].values():
        assert 0.0 <= metrics["f1_macro"] <= 1.0


def test_full_api_flow_with_postgres_and_stockfish() -> None:
    uniq = uuid.uuid4().hex[:8]
    with TestClient(app) as client:
        # 1. Health check
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["database"]["connected"] is True
        assert h.json()["engine"]["available"] is True

        # 2. Register & login
        reg = client.post(
            "/api/auth/register",
            json={
                "email": f"tester_{uniq}@example.com",
                "username": f"tester_{uniq}",
                "display_name": "Test Player",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 201, reg.text
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Import 3 PGN games + test duplicate prevention
        imp1 = client.post(
            "/api/games/import/pgn",
            json={"pgn": SAMPLE_PGN_1, "player_username": "testplayer"},
            headers=headers,
        )
        assert imp1.status_code == 200
        assert imp1.json()["imported_count"] == 1
        game1_id = imp1.json()["games"][0]["id"]

        imp_dup = client.post(
            "/api/games/import/pgn",
            json={"pgn": SAMPLE_PGN_1, "player_username": "testplayer"},
            headers=headers,
        )
        assert imp_dup.status_code == 200
        assert imp_dup.json()["imported_count"] == 0
        assert imp_dup.json()["skipped_duplicates"] == 1

        imp2 = client.post(
            "/api/games/import/pgn",
            json={"pgn": SAMPLE_PGN_2, "player_username": "testplayer"},
            headers=headers,
        )
        game2_id = imp2.json()["games"][0]["id"]

        imp3 = client.post(
            "/api/games/import/pgn",
            json={"pgn": SAMPLE_PGN_3, "player_username": "testplayer"},
            headers=headers,
        )
        game3_id = imp3.json()["games"][0]["id"]

        # 4. Run Stockfish analysis on all 3 games (quick depth=10 for test speed)
        job_ids = []
        for gid in (game1_id, game2_id, game3_id):
            start_r = client.post(
                "/api/analysis/start",
                json={"game_id": gid, "preset": "custom", "depth": 10, "time_limit_ms": 500, "multipv": 3},
                headers=headers,
            )
            assert start_r.status_code == 202
            job_ids.append(start_r.json()["id"])

        analysis_ids = []
        for jid in job_ids:
            deadline = time.monotonic() + 60.0
            final_status = None
            while time.monotonic() < deadline:
                st = client.get(f"/api/analysis/job/{jid}", headers=headers)
                assert st.status_code == 200
                data = st.json()
                if data["status"] in {"completed", "failed", "cancelled"}:
                    final_status = data
                    break
                time.sleep(0.3)
            assert final_status is not None
            assert final_status["status"] == "completed", final_status.get("error_message")
            analysis_ids.append(final_status["analysis"]["id"])

        # 5. Verify move evaluations & MultiPV=3 candidates
        moves_r = client.get(f"/api/analysis/{analysis_ids[0]}/moves", headers=headers)
        assert moves_r.status_code == 200
        moves = moves_r.json()
        assert len(moves) == 12
        assert len(moves[0]["candidate_moves"]) == 3

        # 6. Instant board position analysis
        pos_r = client.post(
            "/api/analysis/position",
            json={"fen": chess.STARTING_FEN, "depth": 10, "time_limit_ms": 500, "multipv": 3},
            headers=headers,
        )
        assert pos_r.status_code == 200
        assert len(pos_r.json()["candidates"]) == 3

        # 7. Performance overview, openings, weaknesses (with 3 games >= MIN_GAMES_FOR_ML)
        ov = client.get("/api/performance/overview?period=all", headers=headers)
        assert ov.status_code == 200
        assert ov.json()["total_games"] == 3
        assert ov.json()["analyzed_games"] == 3

        wk = client.get("/api/performance/weaknesses", headers=headers)
        assert wk.status_code == 200
        assert wk.json()["sufficient_data"] is True

        op = client.get("/api/performance/openings", headers=headers)
        assert op.status_code == 200
        assert len(op.json()) >= 1

        # 8. Training recommendations & attempt tracking
        recs = client.get("/api/training/recommendations", headers=headers)
        assert recs.status_code == 200
        rec_list = recs.json()
        if len(rec_list) > 0:
            first_rec = rec_list[0]
            att = client.post(
                "/api/training/attempt",
                json={
                    "recommendation_id": first_rec["id"],
                    "attempted_move_uci": first_rec["solution_uci"],
                    "time_spent_seconds": 4.2,
                },
                headers=headers,
            )
            assert att.status_code == 200
            assert att.json()["is_correct"] is True
            hist = client.get("/api/training/history", headers=headers)
            assert hist.status_code == 200
            assert hist.json()["total_attempts"] == 1

        # 9. Settings update & custom thresholds
        upd = client.patch(
            "/api/auth/settings",
            json={
                "preferred_theme": "dark",
                "analysis_preset": "standard",
                "custom_thresholds": {
                    "excellent_max_cp": 15,
                    "good_max_cp": 40,
                    "inaccuracy_max_cp": 100,
                    "mistake_max_cp": 250,
                },
            },
            headers=headers,
        )
        assert upd.status_code == 200
        assert upd.json()["preferred_theme"] == "dark"

        # 10. Delete own test account cleanly
        del_r = client.delete("/api/auth/account", headers=headers)
        assert del_r.status_code == 200

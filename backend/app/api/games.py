from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.analysis.pgn_parser import ParsedGame, parse_pgn_games
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import decrypt_secret, import_rate_limiter
from app.database.session import get_db
from app.models.analysis import AnalysisJob, GameAnalysis
from app.models.game import GameMove, ImportedGame
from app.models.user import ConnectedAccount, User
from app.schemas.games import (
    GameDetailResponse,
    GameMoveResponse,
    GameSummaryItem,
    ImportBatchResponse,
    ImportPGNRequest,
    PlatformImportRequest,
)
from app.services.analytics_service import refresh_user_analytics
from app.services.chesscom_service import fetch_chesscom_games
from app.services.lichess_service import fetch_lichess_games

router = APIRouter(prefix="/games", tags=["games"])


def _build_game_summary(db: Session, game: ImportedGame) -> GameSummaryItem:
    latest_analysis = db.execute(
        select(GameAnalysis)
        .where(GameAnalysis.game_id == game.id)
        .order_by(GameAnalysis.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    latest_job = db.execute(
        select(AnalysisJob)
        .where(AnalysisJob.game_id == game.id)
        .order_by(AnalysisJob.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    return GameSummaryItem(
        id=game.id,
        platform=game.platform,
        platform_game_id=game.platform_game_id,
        white_player=game.white_player,
        black_player=game.black_player,
        white_elo=game.white_elo,
        black_elo=game.black_elo,
        player_color=game.player_color,
        result=game.result,
        termination=game.termination,
        time_control=game.time_control,
        time_class=game.time_class,
        eco_code=game.eco_code,
        opening_name=game.opening_name,
        played_at=game.played_at,
        total_plies=game.total_plies,
        created_at=game.created_at,
        latest_analysis_id=latest_analysis.id if latest_analysis else None,
        latest_analysis_status=latest_job.status if latest_job else None,
        player_accuracy=latest_analysis.player_accuracy if latest_analysis else None,
        player_acpl=latest_analysis.player_acpl if latest_analysis else None,
        blunders_count=latest_analysis.blunders_count if latest_analysis else None,
        mistakes_count=latest_analysis.mistakes_count if latest_analysis else None,
        inaccuracies_count=latest_analysis.inaccuracies_count if latest_analysis else None,
    )


def _persist_parsed_game(
    db: Session,
    user_id: uuid.UUID,
    parsed: ParsedGame,
    platform: str,
    platform_game_id: Optional[str] = None,
    time_class_override: Optional[str] = None,
    site_url_override: Optional[str] = None,
) -> Optional[ImportedGame]:
    if platform_game_id:
        dup_platform = db.execute(
            select(ImportedGame).where(
                ImportedGame.user_id == user_id,
                ImportedGame.platform == platform,
                ImportedGame.platform_game_id == platform_game_id,
            )
        ).scalar_one_or_none()
        if dup_platform:
            return None

    dup_hash = db.execute(
        select(ImportedGame).where(
            ImportedGame.user_id == user_id,
            ImportedGame.game_hash == parsed.game_hash,
        )
    ).scalar_one_or_none()
    if dup_hash:
        return None

    game = ImportedGame(
        user_id=user_id,
        platform=platform,
        platform_game_id=platform_game_id,
        game_hash=parsed.game_hash,
        pgn_text=parsed.pgn_text,
        white_player=parsed.white_player,
        black_player=parsed.black_player,
        white_elo=parsed.white_elo,
        black_elo=parsed.black_elo,
        player_color=parsed.player_color,
        result=parsed.result,
        termination=parsed.termination,
        time_control=parsed.time_control,
        time_class=time_class_override or parsed.time_class,
        eco_code=parsed.eco_code,
        opening_name=parsed.opening_name,
        event_name=parsed.event_name,
        site_url=site_url_override or parsed.site_url,
        played_at=parsed.played_at,
        total_plies=parsed.total_plies,
        metadata_json=parsed.metadata_json,
    )
    db.add(game)
    db.flush()

    for m in parsed.moves:
        db.add(
            GameMove(
                game_id=game.id,
                ply=m.ply,
                move_number=m.move_number,
                color=m.color,
                san=m.san,
                uci=m.uci,
                fen_before=m.fen_before,
                fen_after=m.fen_after,
                clock_seconds=m.clock_seconds,
                is_capture=m.is_capture,
                is_check=m.is_check,
                is_checkmate=m.is_checkmate,
            )
        )
    return game


@router.post(
    "/import/pgn",
    response_model=ImportBatchResponse,
    dependencies=[Depends(import_rate_limiter)],
)
def import_pgn_text(
    payload: ImportPGNRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImportBatchResponse:
    if len(payload.pgn.encode("utf-8")) > settings.MAX_PGN_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PGN text exceeds maximum allowed size (5 MB).",
        )

    try:
        parsed_list = parse_pgn_games(
            payload.pgn,
            player_username=payload.player_username or current_user.username,
            explicit_player_color=payload.player_color,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    imported: List[ImportedGame] = []
    skipped = 0
    for parsed in parsed_list:
        row = _persist_parsed_game(db, current_user.id, parsed, platform="pgn")
        if row:
            imported.append(row)
        else:
            skipped += 1

    db.commit()
    if imported:
        refresh_user_analytics(db, current_user.id)

    return ImportBatchResponse(
        imported_count=len(imported),
        skipped_duplicates=skipped,
        failed_count=0,
        games=[_build_game_summary(db, g) for g in imported],
    )


@router.post(
    "/import/pgn/upload",
    response_model=ImportBatchResponse,
    dependencies=[Depends(import_rate_limiter)],
)
async def upload_pgn_file(
    file: UploadFile = File(...),
    player_username: Optional[str] = Form(default=None),
    player_color: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImportBatchResponse:
    filename = (file.filename or "").lower()
    if not (filename.endswith(".pgn") or filename.endswith(".txt")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .pgn or .txt files are allowed.",
        )

    raw = await file.read()
    if len(raw) > settings.MAX_PGN_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Uploaded file exceeds 5 MB limit.",
        )

    try:
        pgn_text = raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            pgn_text = raw.decode("latin-1")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File is not a valid text PGN.",
            ) from exc

    return import_pgn_text(
        ImportPGNRequest(pgn=pgn_text, player_username=player_username, player_color=player_color),
        current_user=current_user,
        db=db,
    )


@router.post(
    "/import/chesscom",
    response_model=ImportBatchResponse,
    dependencies=[Depends(import_rate_limiter)],
)
async def import_from_chesscom(
    payload: PlatformImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImportBatchResponse:
    username = payload.username
    acc = None
    if not username:
        acc = db.execute(
            select(ConnectedAccount).where(
                ConnectedAccount.user_id == current_user.id,
                ConnectedAccount.platform == "chesscom",
            )
        ).scalar_one_or_none()
        if not acc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No Chess.com account connected and no username provided.",
            )
        username = acc.platform_username
    else:
        acc = db.execute(
            select(ConnectedAccount).where(
                ConnectedAccount.user_id == current_user.id,
                ConnectedAccount.platform == "chesscom",
                ConnectedAccount.platform_username == username.strip().lower(),
            )
        ).scalar_one_or_none()

    try:
        raw_games = await fetch_chesscom_games(
            username=username,
            max_games=payload.max_games,
            since_date=payload.since_date,
            until_date=payload.until_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    imported: List[ImportedGame] = []
    skipped = 0
    failed = 0
    errors: List[str] = []

    for item in raw_games:
        try:
            parsed_list = parse_pgn_games(item["pgn"], player_username=username, max_games=1)
            parsed = parsed_list[0]
            saved = _persist_parsed_game(
                db,
                current_user.id,
                parsed,
                platform="chesscom",
                platform_game_id=item.get("platform_game_id"),
                time_class_override=item.get("time_class"),
                site_url_override=item.get("site_url"),
            )
            if saved:
                imported.append(saved)
            else:
                skipped += 1
        except Exception as exc:
            failed += 1
            errors.append(str(exc))

    if acc:
        acc.last_synced_at = datetime.now(timezone.utc)
    db.commit()
    if imported:
        refresh_user_analytics(db, current_user.id)

    return ImportBatchResponse(
        imported_count=len(imported),
        skipped_duplicates=skipped,
        failed_count=failed,
        games=[_build_game_summary(db, g) for g in imported],
        errors=errors[:5],
    )


@router.post(
    "/import/lichess",
    response_model=ImportBatchResponse,
    dependencies=[Depends(import_rate_limiter)],
)
async def import_from_lichess(
    payload: PlatformImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImportBatchResponse:
    username = payload.username
    acc = None
    if not username:
        acc = db.execute(
            select(ConnectedAccount).where(
                ConnectedAccount.user_id == current_user.id,
                ConnectedAccount.platform == "lichess",
            )
        ).scalar_one_or_none()
        if not acc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No Lichess account connected and no username provided.",
            )
        username = acc.platform_username
    else:
        acc = db.execute(
            select(ConnectedAccount).where(
                ConnectedAccount.user_id == current_user.id,
                ConnectedAccount.platform == "lichess",
                ConnectedAccount.platform_username == username.strip().lower(),
            )
        ).scalar_one_or_none()

    token = decrypt_secret(acc.access_token_encrypted) if acc else None

    try:
        raw_games = await fetch_lichess_games(
            username=username,
            max_games=payload.max_games,
            since_date=payload.since_date,
            until_date=payload.until_date,
            access_token=token,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    imported: List[ImportedGame] = []
    skipped = 0
    failed = 0
    errors: List[str] = []

    for item in raw_games:
        try:
            parsed_list = parse_pgn_games(item["pgn"], player_username=username, max_games=1)
            parsed = parsed_list[0]
            saved = _persist_parsed_game(
                db,
                current_user.id,
                parsed,
                platform="lichess",
                platform_game_id=item.get("platform_game_id"),
                time_class_override=item.get("time_class"),
                site_url_override=item.get("site_url"),
            )
            if saved:
                imported.append(saved)
            else:
                skipped += 1
        except Exception as exc:
            failed += 1
            errors.append(str(exc))

    if acc:
        acc.last_synced_at = datetime.now(timezone.utc)
    db.commit()
    if imported:
        refresh_user_analytics(db, current_user.id)

    return ImportBatchResponse(
        imported_count=len(imported),
        skipped_duplicates=skipped,
        failed_count=failed,
        games=[_build_game_summary(db, g) for g in imported],
        errors=errors[:5],
    )


@router.get("", response_model=List[GameSummaryItem])
def list_games(
    platform: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[GameSummaryItem]:
    stmt = select(ImportedGame).where(ImportedGame.user_id == current_user.id)
    if platform and platform != "all":
        stmt = stmt.where(ImportedGame.platform == platform)
    if search and search.strip():
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                ImportedGame.white_player.ilike(q),
                ImportedGame.black_player.ilike(q),
                ImportedGame.opening_name.ilike(q),
                ImportedGame.eco_code.ilike(q),
            )
        )
    stmt = stmt.order_by(ImportedGame.played_at.desc().nullslast(), ImportedGame.created_at.desc())
    rows = db.execute(stmt.offset(offset).limit(limit)).scalars().all()
    return [_build_game_summary(db, g) for g in rows]


@router.get("/{game_id}", response_model=GameDetailResponse)
def get_game_detail(
    game_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameDetailResponse:
    game = db.get(ImportedGame, game_id)
    if not game or game.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game not found.")

    summary = _build_game_summary(db, game)
    moves = db.execute(
        select(GameMove).where(GameMove.game_id == game.id).order_by(GameMove.ply)
    ).scalars().all()

    return GameDetailResponse(
        **summary.model_dump(),
        pgn_text=game.pgn_text,
        event_name=game.event_name,
        site_url=game.site_url,
        metadata_json=game.metadata_json,
        moves=[GameMoveResponse.model_validate(m) for m in moves],
    )


@router.delete("/{game_id}")
def delete_game(
    game_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    game = db.get(ImportedGame, game_id)
    if not game or game.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game not found.")
    db.delete(game)
    db.commit()
    refresh_user_analytics(db, current_user.id)
    return {"status": "deleted", "id": str(game_id)}

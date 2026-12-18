from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import decrypt_secret, encrypt_secret, import_rate_limiter
from app.database.session import get_db
from app.models.user import ConnectedAccount, User
from app.schemas.auth import (
    ConnectChessComRequest,
    ConnectLichessRequest,
    ConnectedAccountResponse,
)
from app.services.chesscom_service import fetch_chesscom_profile
from app.services.lichess_service import exchange_lichess_oauth_code, fetch_lichess_profile

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _to_response(acc: ConnectedAccount) -> ConnectedAccountResponse:
    return ConnectedAccountResponse(
        id=acc.id,
        platform=acc.platform,
        platform_username=acc.platform_username,
        status=acc.status,
        has_oauth_token=bool(acc.access_token_encrypted),
        ratings_json=acc.ratings_json,
        profile_url=acc.profile_url,
        avatar_url=acc.avatar_url,
        last_synced_at=acc.last_synced_at,
        created_at=acc.created_at,
    )


@router.get("", response_model=List[ConnectedAccountResponse])
def list_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConnectedAccountResponse]:
    rows = db.execute(
        select(ConnectedAccount)
        .where(ConnectedAccount.user_id == current_user.id)
        .order_by(ConnectedAccount.created_at.desc())
    ).scalars().all()
    return [_to_response(r) for r in rows]


@router.post(
    "/chesscom/connect",
    response_model=ConnectedAccountResponse,
    dependencies=[Depends(import_rate_limiter)],
)
async def connect_chesscom(
    payload: ConnectChessComRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectedAccountResponse:
    try:
        profile = await fetch_chesscom_profile(payload.username)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to query Chess.com API: {exc}",
        ) from exc

    uname = profile["username"].lower()
    existing = db.execute(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == current_user.id,
            ConnectedAccount.platform == "chesscom",
            ConnectedAccount.platform_username == uname,
        )
    ).scalar_one_or_none()

    if existing:
        existing.ratings_json = profile["ratings"]
        existing.profile_url = profile["profile_url"]
        existing.avatar_url = profile["avatar_url"]
        existing.status = "connected"
        acc = existing
    else:
        acc = ConnectedAccount(
            user_id=current_user.id,
            platform="chesscom",
            platform_username=uname,
            platform_user_id=profile["player_id"],
            status="connected",
            ratings_json=profile["ratings"],
            profile_url=profile["profile_url"],
            avatar_url=profile["avatar_url"],
        )
        db.add(acc)

    db.commit()
    db.refresh(acc)
    return _to_response(acc)


@router.post(
    "/lichess/connect",
    response_model=ConnectedAccountResponse,
    dependencies=[Depends(import_rate_limiter)],
)
async def connect_lichess(
    payload: ConnectLichessRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectedAccountResponse:
    try:
        profile = await fetch_lichess_profile(
            username=payload.username, access_token=payload.access_token
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to query Lichess API: {exc}",
        ) from exc

    uname = profile["username"].lower()
    existing = db.execute(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == current_user.id,
            ConnectedAccount.platform == "lichess",
            ConnectedAccount.platform_username == uname,
        )
    ).scalar_one_or_none()

    enc_token = encrypt_secret(payload.access_token) if payload.access_token else None

    if existing:
        existing.ratings_json = profile["ratings"]
        existing.profile_url = profile["profile_url"]
        existing.status = "connected"
        if enc_token:
            existing.access_token_encrypted = enc_token
        acc = existing
    else:
        acc = ConnectedAccount(
            user_id=current_user.id,
            platform="lichess",
            platform_username=uname,
            platform_user_id=profile["player_id"],
            status="connected",
            access_token_encrypted=enc_token,
            token_scope="read" if enc_token else None,
            ratings_json=profile["ratings"],
            profile_url=profile["profile_url"],
        )
        db.add(acc)

    db.commit()
    db.refresh(acc)
    return _to_response(acc)


class LichessOAuthExchangeRequest(BaseModel):
    code: str
    code_verifier: str
    redirect_uri: str


@router.post("/lichess/oauth/exchange", response_model=ConnectedAccountResponse)
async def lichess_oauth_exchange(
    payload: LichessOAuthExchangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectedAccountResponse:
    try:
        token_data = await exchange_lichess_oauth_code(
            code=payload.code,
            code_verifier=payload.code_verifier,
            redirect_uri=payload.redirect_uri,
        )
        access_token = token_data.get("access_token")
        if not access_token:
            raise ValueError("Lichess did not return an access_token.")
        profile = await fetch_lichess_profile(access_token=access_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    uname = profile["username"].lower()
    existing = db.execute(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == current_user.id,
            ConnectedAccount.platform == "lichess",
            ConnectedAccount.platform_username == uname,
        )
    ).scalar_one_or_none()

    if existing:
        existing.access_token_encrypted = encrypt_secret(access_token)
        existing.ratings_json = profile["ratings"]
        existing.profile_url = profile["profile_url"]
        existing.status = "connected"
        acc = existing
    else:
        acc = ConnectedAccount(
            user_id=current_user.id,
            platform="lichess",
            platform_username=uname,
            platform_user_id=profile["player_id"],
            status="connected",
            access_token_encrypted=encrypt_secret(access_token),
            token_scope="read",
            ratings_json=profile["ratings"],
            profile_url=profile["profile_url"],
        )
        db.add(acc)

    db.commit()
    db.refresh(acc)
    return _to_response(acc)


@router.post("/{account_id}/refresh", response_model=ConnectedAccountResponse)
async def refresh_account(
    account_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectedAccountResponse:
    acc = db.get(ConnectedAccount, account_id)
    if not acc or acc.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connected account not found.")

    try:
        if acc.platform == "chesscom":
            profile = await fetch_chesscom_profile(acc.platform_username)
            acc.avatar_url = profile["avatar_url"]
        else:
            token = decrypt_secret(acc.access_token_encrypted)
            profile = await fetch_lichess_profile(username=acc.platform_username, access_token=token)
        acc.ratings_json = profile["ratings"]
        acc.profile_url = profile["profile_url"]
        acc.last_synced_at = datetime.now(timezone.utc)
        acc.status = "connected"
        db.commit()
        db.refresh(acc)
        return _to_response(acc)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.delete("/{account_id}")
def disconnect_account(
    account_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    acc = db.get(ConnectedAccount, account_id)
    if not acc or acc.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connected account not found.")
    db.delete(acc)
    db.commit()
    return {"status": "disconnected", "id": str(account_id)}

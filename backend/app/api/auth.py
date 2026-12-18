from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import (
    auth_rate_limiter,
    create_access_token,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdateSettings,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limiter)],
)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> AuthTokenResponse:
    existing = db.execute(
        select(User).where(
            or_(
                User.email == payload.email.lower(),
                User.username == payload.username.lower(),
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email or username already exists.",
        )

    user = User(
        email=payload.email.lower(),
        username=payload.username.lower(),
        display_name=(payload.display_name or payload.username).strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id))
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    dependencies=[Depends(auth_rate_limiter)],
)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> AuthTokenResponse:
    ident = payload.email_or_username.strip().lower()
    user = db.execute(
        select(User).where(or_(User.email == ident, User.username == ident))
    ).scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
        )

    token = create_access_token(str(user.id))
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(_: User = Depends(get_current_user)) -> dict:
    return {"status": "ok", "message": "Signed out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch("/settings", response_model=UserResponse)
def update_settings(
    payload: UserUpdateSettings,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    if payload.display_name is not None and payload.display_name.strip():
        current_user.display_name = payload.display_name.strip()
    if payload.preferred_theme is not None:
        current_user.preferred_theme = payload.preferred_theme
    if payload.analysis_preset is not None:
        current_user.analysis_preset = payload.analysis_preset
    if payload.custom_thresholds is not None:
        allowed_keys = {"excellent_max_cp", "good_max_cp", "inaccuracy_max_cp", "mistake_max_cp"}
        sanitized = {k: int(v) for k, v in payload.custom_thresholds.items() if k in allowed_keys}
        current_user.custom_thresholds = sanitized

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.delete("/account")
def delete_own_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.delete(current_user)
    db.commit()
    return {"status": "deleted", "message": "Your account and all associated data have been deleted."}

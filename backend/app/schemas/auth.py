from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    display_name: Optional[str] = Field(default=None, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email_or_username: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserUpdateSettings(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=120)
    preferred_theme: Optional[str] = Field(default=None, pattern=r"^(light|dark)$")
    analysis_preset: Optional[str] = Field(default=None, pattern=r"^(quick|standard|deep)$")
    custom_thresholds: Optional[Dict[str, int]] = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    username: str
    display_name: str
    preferred_theme: str
    analysis_preset: str
    custom_thresholds: Optional[Dict[str, int]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ConnectChessComRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)


class ConnectLichessRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    access_token: Optional[str] = Field(default=None, max_length=512)


class ConnectedAccountResponse(BaseModel):
    id: uuid.UUID
    platform: str
    platform_username: str
    status: str
    has_oauth_token: bool = False
    ratings_json: Optional[Dict[str, Any]] = None
    profile_url: Optional[str] = None
    avatar_url: Optional[str] = None
    last_synced_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}

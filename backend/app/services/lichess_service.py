from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


LICHESS_API_BASE = "https://lichess.org"


def _headers(access_token: Optional[str] = None) -> Dict[str, str]:
    headers = {
        "User-Agent": settings.CHESSCOM_USER_AGENT,
        "Accept": "application/json",
    }
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    return headers


async def fetch_lichess_profile(
    username: Optional[str] = None, access_token: Optional[str] = None
) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15.0, headers=_headers(access_token)) as client:
        if access_token and not username:
            resp = await client.get(f"{LICHESS_API_BASE}/api/account")
        else:
            if not username:
                raise ValueError("Lichess username or OAuth access token is required.")
            resp = await client.get(f"{LICHESS_API_BASE}/api/user/{username.strip()}")

        if resp.status_code == 404:
            raise ValueError(f"Lichess user '{username}' was not found.")
        if resp.status_code == 401:
            raise ValueError("Lichess authorization token is invalid or expired.")
        if resp.status_code == 429:
            raise RuntimeError("Lichess API rate limit reached. Please try again shortly.")
        resp.raise_for_status()
        data = resp.json()

        perfs = data.get("perfs") or {}
        ratings: Dict[str, Any] = {}
        for key in ("rapid", "blitz", "bullet", "classical", "correspondence"):
            if key in perfs and isinstance(perfs[key], dict) and "rating" in perfs[key]:
                ratings[key] = perfs[key]["rating"]

        return {
            "username": data.get("username", username or ""),
            "player_id": data.get("id", ""),
            "profile_url": data.get("url") or f"https://lichess.org/@/{data.get('username', username)}",
            "avatar_url": None,
            "ratings": ratings,
        }


async def exchange_lichess_oauth_code(
    code: str, code_verifier: str, redirect_uri: str
) -> Dict[str, Any]:
    """Exchange PKCE OAuth2 code for a Lichess Bearer token (no client secret needed)."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{LICHESS_API_BASE}/api/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": code_verifier,
                "redirect_uri": redirect_uri,
                "client_id": settings.LICHESS_CLIENT_ID,
            },
            headers={"Accept": "application/json"},
        )
        if resp.status_code >= 400:
            raise ValueError(f"Lichess OAuth2 token exchange failed ({resp.status_code}).")
        return resp.json()


async def fetch_lichess_games(
    username: str,
    max_games: int = 20,
    since_date: Optional[str] = None,
    until_date: Optional[str] = None,
    access_token: Optional[str] = None,
) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {
        "max": max_games,
        "pgnInJson": "true",
        "clocks": "true",
        "opening": "true",
        "perfType": "ultraBullet,bullet,blitz,rapid,classical,correspondence",
    }
    if since_date:
        dt = datetime.strptime(since_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        params["since"] = int(dt.timestamp() * 1000)
    if until_date:
        dt = datetime.strptime(until_date, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, tzinfo=timezone.utc
        )
        params["until"] = int(dt.timestamp() * 1000)

    headers = _headers(access_token)
    headers["Accept"] = "application/x-ndjson"

    async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
        resp = await client.get(
            f"{LICHESS_API_BASE}/api/games/user/{username.strip()}",
            params=params,
        )
        if resp.status_code == 404:
            raise ValueError(f"Lichess user '{username}' was not found.")
        if resp.status_code == 429:
            raise RuntimeError("Lichess API rate limit reached. Please try again in a minute.")
        resp.raise_for_status()

        collected: List[Dict[str, Any]] = []
        for line in resp.text.splitlines():
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            pgn = item.get("pgn")
            if not pgn:
                continue
            gid = item.get("id")
            collected.append(
                {
                    "platform_game_id": str(gid) if gid else None,
                    "pgn": pgn,
                    "time_class": item.get("speed"),
                    "site_url": f"https://lichess.org/{gid}" if gid else None,
                }
            )
        return collected

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


CHESSCOM_API_BASE = "https://api.chess.com/pub"


def _headers() -> Dict[str, str]:
    return {
        "User-Agent": settings.CHESSCOM_USER_AGENT,
        "Accept": "application/json",
    }


async def fetch_chesscom_profile(username: str) -> Dict[str, Any]:
    uname = username.strip().lower()
    async with httpx.AsyncClient(timeout=15.0, headers=_headers()) as client:
        resp = await client.get(f"{CHESSCOM_API_BASE}/player/{uname}")
        if resp.status_code == 404:
            raise ValueError(f"Chess.com user '{username}' was not found.")
        if resp.status_code == 429:
            raise RuntimeError("Chess.com API rate limit reached. Please try again shortly.")
        resp.raise_for_status()
        profile = resp.json()

        # Polite delay between Chess.com requests
        await asyncio.sleep(0.15)
        stats_resp = await client.get(f"{CHESSCOM_API_BASE}/player/{uname}/stats")
        ratings: Dict[str, Any] = {}
        if stats_resp.status_code == 200:
            stats = stats_resp.json()
            for key, label in (
                ("chess_rapid", "rapid"),
                ("chess_blitz", "blitz"),
                ("chess_bullet", "bullet"),
                ("chess_daily", "daily"),
            ):
                if key in stats and isinstance(stats[key], dict):
                    last = stats[key].get("last") or {}
                    if "rating" in last:
                        ratings[label] = last["rating"]

        return {
            "username": profile.get("username", uname),
            "player_id": str(profile.get("player_id", "")),
            "profile_url": profile.get("url"),
            "avatar_url": profile.get("avatar"),
            "ratings": ratings,
        }


async def fetch_chesscom_games(
    username: str,
    max_games: int = 20,
    since_date: Optional[str] = None,
    until_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    uname = username.strip().lower()
    since_dt = (
        datetime.strptime(since_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if since_date
        else None
    )
    until_dt = (
        datetime.strptime(until_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
        if until_date
        else None
    )

    async with httpx.AsyncClient(timeout=20.0, headers=_headers()) as client:
        arch_resp = await client.get(f"{CHESSCOM_API_BASE}/player/{uname}/games/archives")
        if arch_resp.status_code == 404:
            raise ValueError(f"Chess.com user '{username}' was not found.")
        if arch_resp.status_code == 429:
            raise RuntimeError("Chess.com API rate limit reached. Please retry in a moment.")
        arch_resp.raise_for_status()

        archives: List[str] = arch_resp.json().get("archives", [])
        archives.reverse()  # newest month first

        collected: List[Dict[str, Any]] = []
        for archive_url in archives:
            # Archive URL ends with /YYYY/MM
            parts = archive_url.rstrip("/").split("/")
            if len(parts) >= 2:
                try:
                    arch_year, arch_month = int(parts[-2]), int(parts[-1])
                    if since_dt and (arch_year, arch_month) < (since_dt.year, since_dt.month):
                        break
                    if until_dt and (arch_year, arch_month) > (until_dt.year, until_dt.month):
                        continue
                except ValueError:
                    pass

            await asyncio.sleep(0.15)
            m_resp = await client.get(archive_url)
            if m_resp.status_code == 429:
                await asyncio.sleep(1.5)
                m_resp = await client.get(archive_url)
            if m_resp.status_code != 200:
                continue

            games = m_resp.json().get("games", [])
            games.reverse()
            for g in games:
                if g.get("rules") not in (None, "chess"):
                    continue
                pgn = g.get("pgn")
                if not pgn:
                    continue
                end_ts = g.get("end_time")
                if end_ts:
                    g_dt = datetime.fromtimestamp(int(end_ts), tz=timezone.utc)
                    if since_dt and g_dt < since_dt:
                        continue
                    if until_dt and g_dt > until_dt:
                        continue

                url = g.get("url") or ""
                game_id = g.get("uuid") or (url.rstrip("/").split("/")[-1] if url else None)
                collected.append(
                    {
                        "platform_game_id": str(game_id) if game_id else None,
                        "pgn": pgn,
                        "time_class": g.get("time_class"),
                        "site_url": url,
                    }
                )
                if len(collected) >= max_games:
                    return collected

        return collected

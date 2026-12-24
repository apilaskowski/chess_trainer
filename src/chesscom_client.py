"""Polite Chess.com Published-Data API client with monthly archive caching."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from src.config import CHESSCOM_USERNAME, MONTHLY_CACHE_DIR, USER_AGENT


def fetch_json(url: str, retries: int = 3, timeout: int = 30) -> dict:
    """Fetch JSON from Chess.com public API with polite User-Agent and 429 backoff."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < retries - 1:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
    return {}


def sync_chesscom_data(
    username: str = CHESSCOM_USERNAME,
    cache_dir: Path = MONTHLY_CACHE_DIR,
    refresh_all: bool = False,
) -> tuple[dict, dict, list[dict]]:
    """Return (profile, stats, sorted_standard_games) for the given Chess.com player."""
    uname = username.lower()
    cache_dir.mkdir(parents=True, exist_ok=True)

    profile = fetch_json(f"https://api.chess.com/pub/player/{uname}")
    stats = fetch_json(f"https://api.chess.com/pub/player/{uname}/stats")
    archives_resp = fetch_json(f"https://api.chess.com/pub/player/{uname}/games/archives")
    archive_urls: list[str] = archives_resp.get("archives", [])

    now_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    all_games: list[dict] = []

    for idx, url in enumerate(archive_urls):
        parts = url.rstrip("/").split("/")
        ym = f"{parts[-2]}-{parts[-1]}"
        cache_file = cache_dir / f"{ym}.json"
        is_latest = (idx == len(archive_urls) - 1) or (ym == now_ym)

        if cache_file.exists() and not refresh_all and not is_latest:
            month_data = json.loads(cache_file.read_text(encoding="utf-8"))
        else:
            month_data = fetch_json(url)
            cache_file.write_text(json.dumps(month_data), encoding="utf-8")
            time.sleep(0.2)

        for g in month_data.get("games", []):
            if g.get("rules") == "chess" and g.get("pgn"):
                all_games.append(g)

    all_games.sort(key=lambda g: g.get("end_time", 0))
    return profile, stats, all_games

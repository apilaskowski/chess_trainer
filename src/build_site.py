#!/usr/bin/env python3
"""Sync Chess.com games, incrementally extract Stockfish puzzles, and emit public/data.json."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# Ensure project root is importable when invoked as `python src/build_site.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import chess.engine

from src.analyzer import (
    compute_coaching_kpis,
    compute_puzzle_tags,
    enrich_puzzle_candidates,
    extract_puzzles_from_game,
    rank_and_select_puzzles,
)
from src.chesscom_client import sync_chesscom_data
from src.config import (
    ANALYZED_CACHE_PATH,
    BLUNDER_WP_DROP_MIN,
    CHESSCOM_USERNAME,
    LOCAL_TIMEZONE,
    MAX_NEW_GAMES_PER_RUN,
    MAX_PUZZLES_PUBLISHED,
    MONTHLY_CACHE_DIR,
    PUBLIC_DATA_PATH,
    SCHEMA_VERSION,
    THINK_GATE_DEFAULT_SECONDS,
)


def find_stockfish_binary() -> str | None:
    candidates = [
        os.environ.get("STOCKFISH_PATH"),
        shutil.which("stockfish"),
        "/usr/games/stockfish",
        "/usr/local/bin/stockfish",
        "/app/workspace/chess_coach/bin/stockfish",
    ]
    for path in candidates:
        if path and Path(path).is_file() and os.access(path, os.X_OK):
            return path
    return None


def load_analyzed_cache(cache_path: Path = ANALYZED_CACHE_PATH) -> tuple[int, dict[str, list[dict]]]:
    if not cache_path.exists():
        return SCHEMA_VERSION, {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return SCHEMA_VERSION, {}
        return int(data.get("schema_version", 1)), data.get("games", {})
    except (json.JSONDecodeError, OSError, ValueError):
        return SCHEMA_VERSION, {}


def save_analyzed_cache(analyzed_map: dict[str, list[dict]], cache_path: Path = ANALYZED_CACHE_PATH) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    # Keep cache bounded to most recent 400 analyzed game keys so repo/cache stays lightweight
    keys = list(analyzed_map.keys())[-400:]
    trimmed = {k: analyzed_map[k] for k in keys}
    cache_path.write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "games": trimmed}, separators=(",", ":")),
        encoding="utf-8",
    )


def re_enrich_cached_puzzle(pz: dict, eng: chess.engine.SimpleEngine) -> dict | None:
    """Upgrade a cached puzzle in-place with v2 null-move threats, animated steps, and 2-stage hints."""
    board_before = chess.Board(pz["fen"])
    root_meta, solution, candidates = enrich_puzzle_candidates(
        board_before=board_before,
        played_uci=pz["played_uci"],
        eng=eng,
    )
    played_cand = candidates.get(pz["played_uci"])
    if not played_cand or played_cand["ok"]:
        return None
    actual_drop = round(root_meta["best_wp"] - played_cand["wp"], 1)
    if actual_drop < BLUNDER_WP_DROP_MIN - 4.0:
        return None
    pz["best_uci"] = root_meta["best_uci"]
    pz["best_san"] = root_meta["best_san"]
    pz["wp_before"] = root_meta["best_wp"]
    pz["wp_played"] = played_cand["wp"]
    pz["wp_drop"] = actual_drop
    pz["motif"] = played_cand["motif"]
    pz["solution"] = solution
    pz["candidates"] = candidates
    pz["tags"] = compute_puzzle_tags(
        time_class=pz.get("time_class", "rapid"),
        is_fast=bool(pz.get("fast_blunder")),
        missed_gift=bool(pz.get("missed_opp_blunder")),
        in_check=bool(pz.get("in_check")),
        motif=played_cand["motif"],
        uncastled_late=bool(pz.get("uncastled")),
        fullmove=int(pz.get("fullmove", 15)),
        solution_tag=solution["tag"],
        opening_fam=pz.get("opening", ""),
    )
    return pz


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Chess Trainer static data payload.")
    parser.add_argument("--username", default=CHESSCOM_USERNAME)
    parser.add_argument("--max-new-games", type=int, default=MAX_NEW_GAMES_PER_RUN)
    parser.add_argument("--refresh-archives", action="store_true")
    parser.add_argument("--re-enrich-cached", action="store_true")
    args = parser.parse_args()

    print(f"Syncing Chess.com archives for '{args.username}'...", flush=True)
    profile, stats, games = sync_chesscom_data(
        username=args.username,
        cache_dir=MONTHLY_CACHE_DIR,
        refresh_all=args.refresh_archives,
    )
    print(f"Loaded {len(games)} standard chess games.", flush=True)

    kpis = compute_coaching_kpis(games, stats, username=args.username)
    cached_ver, analyzed_map = load_analyzed_cache()
    needs_re_enrich = args.re_enrich_cached or (cached_ver < SCHEMA_VERSION)

    # Focus puzzle extraction on most recent Rapid & Blitz games
    eligible_rb = [g for g in games if g.get("time_class") in {"rapid", "blitz"} and g.get("url")]
    # Prioritize recent Rapid games + recent Blitz games
    recent_rapid = [g for g in eligible_rb if g.get("time_class") == "rapid"][-85:]
    recent_blitz = [g for g in eligible_rb if g.get("time_class") == "blitz"][-55:]
    target_pool = sorted(
        {g["url"]: g for g in (recent_rapid + recent_blitz)}.values(),
        key=lambda x: x.get("end_time", 0),
    )

    all_pending = [g for g in target_pool if g["url"] not in analyzed_map]
    pending = all_pending[-args.max_new_games :] if args.max_new_games > 0 else []
    sf_bin = find_stockfish_binary()

    if (pending or (needs_re_enrich and analyzed_map)) and sf_bin:
        eng = chess.engine.SimpleEngine.popen_uci(sf_bin)
        eng.configure({"Threads": 1, "Hash": 32})
        try:
            if needs_re_enrich and analyzed_map:
                total_cached_pzs = sum(len(v) for v in analyzed_map.values())
                print(f"Re-enriching {total_cached_pzs} cached puzzles to schema v{SCHEMA_VERSION}...", flush=True)
                done_pzs = 0
                for g_url in list(analyzed_map.keys()):
                    upgraded = []
                    for pz in analyzed_map[g_url]:
                        up = re_enrich_cached_puzzle(pz, eng)
                        if up is not None:
                            upgraded.append(up)
                        done_pzs += 1
                        if done_pzs % 30 == 0:
                            print(f"  Re-enriched {done_pzs}/{total_cached_pzs} puzzles...", flush=True)
                    analyzed_map[g_url] = upgraded

            if pending:
                print(f"Analyzing {len(pending)} new Rapid/Blitz games with Stockfish ({sf_bin})...", flush=True)
                for idx, g in enumerate(pending, 1):
                    pzs = extract_puzzles_from_game(g, eng, username=args.username)
                    analyzed_map[g["url"]] = pzs
                    if idx % 15 == 0 or idx == len(pending):
                        print(f"  [{idx}/{len(pending)}] analyzed...", flush=True)
        finally:
            eng.quit()
        save_analyzed_cache(analyzed_map)
    elif (pending or (needs_re_enrich and analyzed_map)) and not sf_bin:
        print("Warning: Stockfish binary not found; using existing cached puzzles without schema upgrade.", flush=True)

    all_cached_puzzles = [pz for pzs in analyzed_map.values() for pz in pzs]
    published_puzzles = rank_and_select_puzzles(all_cached_puzzles, limit=MAX_PUZZLES_PUBLISHED)

    # Compute motif distribution summary across published puzzles
    motif_counts: dict[str, int] = {}
    tag_counts: dict[str, int] = {}
    for p in published_puzzles:
        motif_counts[p["motif"]] = motif_counts.get(p["motif"], 0) + 1
        for t in p.get("tags", []):
            tag_counts[t] = tag_counts.get(t, 0) + 1

    now_local = datetime.now(timezone.utc).astimezone(ZoneInfo(LOCAL_TIMEZONE))
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_local.isoformat(timespec="seconds"),
        "generated_display": now_local.strftime("%b %d, %Y • %H:%M %Z"),
        "player": {
            "username": profile.get("username", args.username),
            "name": profile.get("name", args.username),
            "avatar": profile.get("avatar", ""),
            "url": profile.get("url", f"https://www.chess.com/member/{args.username}"),
        },
        "settings": {
            "think_gate_seconds": THINK_GATE_DEFAULT_SECONDS,
        },
        "kpis": kpis,
        "puzzle_stats": {
            "total_published": len(published_puzzles),
            "by_motif": motif_counts,
            "by_tag": tag_counts,
        },
        "puzzles": published_puzzles,
    }

    PUBLIC_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_PATH.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    size_kb = PUBLIC_DATA_PATH.stat().st_size / 1024.0
    print(
        f"Emitted {len(published_puzzles)} enriched puzzles and KPIs to {PUBLIC_DATA_PATH} ({size_kb:.1f} KB).",
        flush=True,
    )


if __name__ == "__main__":
    main()

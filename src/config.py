"""Central configuration for Chess Trainer (My Blunder Dojo)."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"
MONTHLY_CACHE_DIR = CACHE_DIR / "monthly"
ANALYZED_CACHE_PATH = CACHE_DIR / "analyzed_games.json"
PUBLIC_DIR = ROOT_DIR / "public"
PUBLIC_DATA_PATH = PUBLIC_DIR / "data.json"

CHESSCOM_USERNAME = "apilaskowski"
USER_AGENT = "ChessTrainerBlunderDojo/2.0 (https://github.com/apilaskowski/chess_trainer)"
LOCAL_TIMEZONE = "Europe/Warsaw"
SCHEMA_VERSION = 2

# Stockfish & Blunder Extraction Thresholds
STOCKFISH_SCAN_NODES = 4500
STOCKFISH_CANDIDATE_NODES = 2800
MAX_NEW_GAMES_PER_RUN = 140
MAX_PUZZLES_PUBLISHED = 120
MAX_PUZZLES_PER_GAME = 2

# Minimum win-probability drop (%) to classify as an instructive blunder puzzle
BLUNDER_WP_DROP_MIN = 22.0
# Do not generate puzzles from already-lost positions (<38% win prob before move)
PLAYABLE_WP_BEFORE_MIN = 38.0
# Candidate moves within this win-prob tolerance of the best move are accepted
ACCEPTED_MOVE_WP_TOLERANCE = 6.5

# UI & Habit Targets (derived from personal baseline diagnosis)
THINK_GATE_DEFAULT_SECONDS = 5
HABIT_TARGETS = {
    "rapid_fast_moves_under_3s_pct": {"target": 18.0, "direction": "below", "label": "Rapid moves < 3s"},
    "rapid_loss_median_clock_sec": {"target": 180.0, "direction": "below", "label": "Clock left in Rapid losses"},
    "uncastled_rate_pct": {"target": 12.0, "direction": "below", "label": "Uncastled games (12+ moves)"},
    "black_win_pct": {"target": 48.0, "direction": "above", "label": "Black win rate (Rapid + Blitz)"},
}

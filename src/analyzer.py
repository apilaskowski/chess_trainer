"""KPI computation and Stockfish blunder-puzzle extraction engine."""

from __future__ import annotations

import io
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import chess
import chess.engine
import chess.pgn

from src.config import (
    ACCEPTED_MOVE_WP_TOLERANCE,
    BLUNDER_WP_DROP_MIN,
    CHESSCOM_USERNAME,
    HABIT_TARGETS,
    LOCAL_TIMEZONE,
    MAX_PUZZLES_PER_GAME,
    MAX_PUZZLES_PUBLISHED,
    PLAYABLE_WP_BEFORE_MIN,
    STOCKFISH_CANDIDATE_NODES,
    STOCKFISH_SCAN_NODES,
)
from src.motif_explainer import (
    analyze_opponent_null_threat,
    explain_bad_candidate,
    explain_best_move,
    win_prob,
)

OPENING_FAMILIES = [
    "Italian Game",
    "Giuoco Piano",
    "Queens Gambit Declined",
    "Queens Gambit Accepted",
    "Queens Pawn Opening",
    "Caro Kann Defense",
    "Scandinavian Defense",
    "Sicilian Defense",
    "French Defense",
    "Ruy Lopez",
    "Scotch Game",
    "Four Knights Game",
    "Three Knights Opening",
    "Philidor Defense",
    "Petrov",
    "Vienna Game",
    "Bishops Opening",
    "Kings Gambit",
    "London System",
    "Slav Defense",
    "Indian Game",
    "Kings Indian",
    "Nimzowitsch Defense",
    "Pirc Defense",
    "Modern Defense",
    "English Opening",
    "Center Game",
    "Englund Gambit",
    "Ponziani Opening",
]


def parse_time_control(tc: str) -> tuple[float, float]:
    if "/" in tc:
        return (86400.0, 0.0)
    if "+" in tc:
        b, inc = tc.split("+", 1)
        try:
            return (float(b), float(inc))
        except ValueError:
            return (600.0, 0.0)
    try:
        return (float(tc), 0.0)
    except ValueError:
        return (600.0, 0.0)


def outcome_bucket(player_result: str) -> str:
    if player_result == "win":
        return "win"
    if player_result in {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}:
        return "draw"
    return "loss"


def clean_opening_family(eco_url: str) -> str:
    if not eco_url:
        return "Unknown Opening"
    slug = eco_url.rstrip("/").split("/")[-1]
    parts = slug.split("-")
    kept = []
    for p in parts:
        if p and (p[0].isdigit() or "..." in p):
            break
        kept.append(p)
    name = " ".join(kept) if kept else slug.replace("-", " ")
    for fam in OPENING_FAMILIES:
        if name.lower().startswith(fam.lower()):
            return fam
    return " ".join(kept[:4]) if kept else name


def _summarize_subset(items: list[dict]) -> dict:
    n = len(items)
    if n == 0:
        return {"games": 0, "win": 0, "draw": 0, "loss": 0, "win_pct": 0.0, "score_pct": 0.0, "avg_acc": None}
    w = sum(1 for x in items if x["bucket"] == "win")
    d = sum(1 for x in items if x["bucket"] == "draw")
    l = sum(1 for x in items if x["bucket"] == "loss")
    accs = [x["user_acc"] for x in items if x["user_acc"] is not None]
    return {
        "games": n,
        "win": w,
        "draw": d,
        "loss": l,
        "win_pct": round(100.0 * w / n, 1),
        "score_pct": round(100.0 * (w + 0.5 * d) / n, 1),
        "avg_acc": round(statistics.mean(accs), 1) if accs else None,
    }


def parse_game_metadata(g: dict, username: str = CHESSCOM_USERNAME) -> dict | None:
    """Parse clocks, castling, opening, and result metadata for a standard Chess.com game."""
    if g.get("rules") != "chess":
        return None
    pgn_text = g.get("pgn", "")
    if not pgn_text:
        return None
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        return None

    uname = username.lower()
    w_info = g.get("white", {})
    b_info = g.get("black", {})
    is_white = w_info.get("username", "").lower() == uname
    u_info = w_info if is_white else b_info
    o_info = b_info if is_white else w_info

    raw_res = u_info.get("result", "")
    bkt = outcome_bucket(raw_res)
    accs = g.get("accuracies") or {}
    u_acc = accs.get("white" if is_white else "black")

    end_ts = g.get("end_time", 0)
    tz = ZoneInfo(LOCAL_TIMEZONE)
    dt_local = datetime.fromtimestamp(end_ts, tz=timezone.utc).astimezone(tz)

    eco_url = g.get("eco") or game.headers.get("ECOUrl", "")
    opening_fam = clean_opening_family(eco_url)

    tc_str = g.get("time_control", "600")
    base_sec, inc_sec = parse_time_control(tc_str)
    prev_clk = {chess.WHITE: base_sec, chess.BLACK: base_sec}
    user_color = chess.WHITE if is_white else chess.BLACK

    board = game.board()
    node = game
    user_clocks: list[float] = []
    user_spents: list[float] = []
    castled_move: int | None = None
    total_fullmoves = 0

    while node.variations:
        nxt = node.variation(0)
        mv = nxt.move
        turn = board.turn
        fm = board.fullmove_number
        total_fullmoves = fm

        clk = nxt.clock()
        spent = None
        if clk is not None:
            if prev_clk[turn] is not None:
                raw_sp = prev_clk[turn] - clk + (inc_sec if fm > 1 else 0.0)
                spent = max(0.0, raw_sp)
            prev_clk[turn] = clk

        if turn == user_color:
            if clk is not None:
                user_clocks.append(clk)
            if spent is not None:
                user_spents.append(spent)
            if board.is_castling(mv) and castled_move is None:
                castled_move = fm

        board.push(mv)
        node = nxt

    return {
        "url": g.get("url", ""),
        "end_ts": end_ts,
        "date": dt_local.strftime("%Y-%m-%d"),
        "ym": dt_local.strftime("%Y-%m"),
        "hour": dt_local.hour,
        "time_class": g.get("time_class", "rapid"),
        "time_control": tc_str,
        "is_white": is_white,
        "color": "white" if is_white else "black",
        "user_rating": u_info.get("rating", 0),
        "opp_rating": o_info.get("rating", 0),
        "opp_username": o_info.get("username", "Opponent"),
        "raw_result": raw_res,
        "bucket": bkt,
        "user_acc": u_acc,
        "opening": opening_fam,
        "total_moves": total_fullmoves,
        "castled_move": castled_move,
        "final_clock": user_clocks[-1] if user_clocks else None,
        "user_spents": user_spents,
    }


def compute_coaching_kpis(games: list[dict], stats: dict, username: str = CHESSCOM_USERNAME) -> dict:
    """Compute all-time vs rolling-window habit KPIs, rating snapshots, and opening leak tables."""
    parsed = [m for g in games if (m := parse_game_metadata(g, username)) is not None]
    parsed.sort(key=lambda x: x["end_ts"])

    rapid_all = [p for p in parsed if p["time_class"] == "rapid"]
    blitz_all = [p for p in parsed if p["time_class"] == "blitz"]
    rb_all = [p for p in parsed if p["time_class"] in {"rapid", "blitz"}]

    rapid_roll = rapid_all[-25:]
    rb_roll = rb_all[-40:]

    def _rapid_fast_pct(sub: list[dict]) -> float:
        sp = [s for p in sub for s in p["user_spents"]]
        return round(100.0 * sum(1 for s in sp if s < 3.0) / len(sp), 1) if sp else 0.0

    def _rapid_loss_clock(sub: list[dict]) -> float:
        clks = [
            p["final_clock"]
            for p in sub
            if p["bucket"] == "loss"
            and p["raw_result"] in {"checkmated", "resigned"}
            and p["final_clock"] is not None
            and p["total_moves"] >= 15
        ]
        return round(statistics.median(clks), 0) if clks else 0.0

    def _uncastled_pct(sub: list[dict]) -> float:
        ge12 = [p for p in sub if p["total_moves"] >= 12]
        return round(100.0 * sum(1 for p in ge12 if p["castled_move"] is None) / len(ge12), 1) if ge12 else 0.0

    def _black_win_pct(sub: list[dict]) -> float:
        blk = [p for p in sub if not p["is_white"]]
        return round(100.0 * sum(1 for p in blk if p["bucket"] == "win") / len(blk), 1) if blk else 0.0

    habits = [
        {
            "id": "rapid_fast_moves_under_3s_pct",
            "label": "Rapid Moves < 3s",
            "unit": "%",
            "baseline": _rapid_fast_pct(rapid_all),
            "rolling": _rapid_fast_pct(rapid_roll),
            "target": HABIT_TARGETS["rapid_fast_moves_under_3s_pct"]["target"],
            "direction": "below",
            "window_label": f"Last {len(rapid_roll)} Rapid",
            "tip": "Spend >= 8s on middlegame moves (10-25). Don't play Bullet before Rapid.",
        },
        {
            "id": "rapid_loss_median_clock_sec",
            "label": "Clock Left in Rapid Losses",
            "unit": "sec",
            "baseline": _rapid_loss_clock(rapid_all),
            "rolling": _rapid_loss_clock(rapid_roll),
            "target": HABIT_TARGETS["rapid_loss_median_clock_sec"]["target"],
            "direction": "below",
            "window_label": f"Last {len(rapid_roll)} Rapid",
            "tip": "Use your 10-minute clock — losing with >5:00 unused means moving on Bullet autopilot.",
        },
        {
            "id": "uncastled_rate_pct",
            "label": "Uncastled Games (12+ moves)",
            "unit": "%",
            "baseline": _uncastled_pct(rb_all),
            "rolling": _uncastled_pct(rb_roll),
            "target": HABIT_TARGETS["uncastled_rate_pct"]["target"],
            "direction": "below",
            "window_label": f"Last {len(rb_roll)} R+B",
            "tip": "Make 'Castle by move 10' mandatory (+13.2% higher historical win rate).",
        },
        {
            "id": "black_win_pct",
            "label": "Black Win Rate",
            "unit": "%",
            "baseline": _black_win_pct(rb_all),
            "rolling": _black_win_pct(rb_roll),
            "target": HABIT_TARGETS["black_win_pct"]["target"],
            "direction": "above",
            "window_label": f"Last {len(rb_roll)} R+B",
            "tip": "Play 2...e6 (QGD, never QGA 2...dxc4) vs 1.d4, and keep King safe early vs 1.e4.",
        },
    ]

    for h in habits:
        val = h["rolling"]
        tgt = h["target"]
        if h["direction"] == "below":
            h["status"] = "good" if val <= tgt else ("improving" if val < h["baseline"] else "attention")
        else:
            h["status"] = "good" if val >= tgt else ("improving" if val > h["baseline"] else "attention")

    # Opening spotlight tables (Rapid + Blitz)
    def _top_openings(is_w: bool, min_g: int = 12) -> list[dict]:
        groups = defaultdict(list)
        for p in rb_all:
            if p["is_white"] == is_w:
                groups[p["opening"]].append(p)
        rows = [{"opening": op, **_summarize_subset(items)} for op, items in groups.items() if len(items) >= min_g]
        rows.sort(key=lambda r: r["games"], reverse=True)
        return rows[:10]

    ratings_snapshot = {}
    for key, mode in [("chess_rapid", "rapid"), ("chess_blitz", "blitz"), ("chess_bullet", "bullet")]:
        st = stats.get(key, {})
        sub = [p for p in parsed if p["time_class"] == mode]
        ratings_snapshot[mode] = {
            "current": st.get("last", {}).get("rating") or (sub[-1]["user_rating"] if sub else 0),
            "best": st.get("best", {}).get("rating") or (max((x["user_rating"] for x in sub), default=0)),
            **_summarize_subset(sub),
        }
    ratings_snapshot["puzzles_best"] = stats.get("tactics", {}).get("highest", {}).get("rating", 0)

    return {
        "total_games": len(parsed),
        "ratings": ratings_snapshot,
        "habits": habits,
        "color_split": {
            "rapid_white": _summarize_subset([p for p in rapid_all if p["is_white"]]),
            "rapid_black": _summarize_subset([p for p in rapid_all if not p["is_white"]]),
            "blitz_white": _summarize_subset([p for p in blitz_all if p["is_white"]]),
            "blitz_black": _summarize_subset([p for p in blitz_all if not p["is_white"]]),
        },
        "time_controls": {
            "rapid_10_0": _summarize_subset([p for p in parsed if p["time_control"] == "600"]),
            "blitz_5_0": _summarize_subset([p for p in parsed if p["time_control"] == "300"]),
            "blitz_3_2": _summarize_subset([p for p in parsed if p["time_control"] == "180+2"]),
            "bullet_2_1": _summarize_subset([p for p in parsed if p["time_control"] == "120+1"]),
        },
        "openings": {
            "white": _top_openings(True, min_g=10),
            "black": _top_openings(False, min_g=10),
        },
    }


def enrich_puzzle_candidates(
    board_before: chess.Board,
    played_uci: str,
    eng: chess.engine.SimpleEngine,
    candidate_nodes: int = STOCKFISH_CANDIDATE_NODES,
) -> tuple[dict, dict, dict[str, dict]]:
    """Evaluate every legal move in board_before so any move the user tries has instant refutation & explanation."""
    user_color = board_before.turn
    sign = 1 if user_color == chess.WHITE else -1

    # Evaluate root position with deeper scan to lock best move & PV
    root_info = eng.analyse(board_before, chess.engine.Limit(nodes=candidate_nodes * 3))
    root_sc = root_info["score"].white()
    best_cp = root_sc.score(mate_score=10000) * sign
    best_mate_w = root_sc.mate()
    best_mate = (best_mate_w * sign) if best_mate_w is not None else None
    best_wp = win_prob(best_cp)
    root_pv = [m.uci() for m in root_info.get("pv", [])[:5]]
    best_uci = root_pv[0] if root_pv else next(iter(board_before.legal_moves)).uci()
    best_move = chess.Move.from_uci(best_uci)

    # Null-move probe: discover what opponent threatens if the user passes their turn
    opp_threat = None
    if not board_before.is_check():
        b_null = board_before.copy()
        b_null.push(chess.Move.null())
        b_null.clear_stack()
        if not b_null.is_game_over():
            null_inf = eng.analyse(b_null, chess.engine.Limit(nodes=candidate_nodes))
            n_sc = null_inf["score"].white()
            n_cp_user = n_sc.score(mate_score=10000) * sign
            n_mw = n_sc.mate()
            n_mate_user = (n_mw * sign) if n_mw is not None else None
            n_pv = [m.uci() for m in null_inf.get("pv", [])[:4]]
            opp_threat = analyze_opponent_null_threat(
                board_before=board_before,
                best_wp=best_wp,
                null_info={
                    "cp_user": n_cp_user,
                    "wp_user": win_prob(n_cp_user),
                    "mate_user": n_mate_user,
                    "pv_uci": n_pv,
                },
            )

    best_solution = explain_best_move(board_before, best_move, best_cp, best_mate, root_pv, opp_threat=opp_threat)
    best_wp_rounded = round(best_wp, 1)

    candidates: dict[str, dict] = {}
    for mv in board_before.legal_moves:
        u = mv.uci()
        san = board_before.san(mv)
        if u == best_uci:
            candidates[u] = {
                "s": san,
                "ok": True,
                "best": True,
                "game": (u == played_uci),
                "cp": best_cp,
                "wp": best_wp_rounded,
                "pv": best_solution["pv_san"],
                "steps": best_solution["steps"],
                "motif": best_solution["tag"],
                "why": best_solution["text"],
                "arr": best_solution["arrows"],
            }
            continue

        b_after = board_before.copy()
        b_after.push(mv)

        if b_after.is_game_over():
            out = b_after.outcome()
            if out and out.winner == user_color:
                cp_user = 10000
                mate_user = 0
            elif out and out.winner is not None:
                cp_user = -10000
                mate_user = 0
            else:
                cp_user = 0
                mate_user = None
            opp_pv: list[str] = []
        else:
            inf = eng.analyse(b_after, chess.engine.Limit(nodes=candidate_nodes))
            sc = inf["score"].white()
            cp_user = sc.score(mate_score=10000) * sign
            mw = sc.mate()
            mate_user = (mw * sign) if mw is not None else None
            opp_pv = [m.uci() for m in inf.get("pv", [])[:5]]

        wp_user = round(win_prob(cp_user), 1)
        is_accepted = (best_wp - wp_user) <= ACCEPTED_MOVE_WP_TOLERANCE and wp_user >= 45.0

        if is_accepted:
            pre_move_mate = mate_user
            if mate_user is not None and (mate_user > 0 or (mate_user == 0 and b_after.is_checkmate())):
                pre_move_mate = mate_user + 1
            exp_good = explain_best_move(board_before, mv, cp_user, pre_move_mate, [u] + opp_pv, opp_threat=opp_threat)
            candidates[u] = {
                "s": san,
                "ok": True,
                "best": False,
                "game": (u == played_uci),
                "cp": cp_user,
                "wp": wp_user,
                "pv": exp_good["pv_san"],
                "steps": exp_good["steps"],
                "motif": exp_good["tag"],
                "why": exp_good["text"],
                "arr": exp_good["arrows"],
            }
        else:
            exp_bad = explain_bad_candidate(
                board_before=board_before,
                candidate_move=mv,
                best_move=best_move,
                cp_before=best_cp,
                cp_after=cp_user,
                mate_before=best_mate,
                mate_after=mate_user,
                opp_pv_uci=opp_pv,
            )
            candidates[u] = {
                "s": san,
                "ok": False,
                "best": False,
                "game": (u == played_uci),
                "cp": cp_user,
                "wp": wp_user,
                "ru": exp_bad["refutation_uci"],
                "rs": exp_bad["refutation_san"],
                "pv": exp_bad["pv_san"],
                "steps": exp_bad["steps"],
                "motif": exp_bad["motif"],
                "why": exp_bad["why"],
                "arr": exp_bad["arrows"],
            }

    root_meta = {
        "best_uci": best_uci,
        "best_san": board_before.san(best_move),
        "best_cp": best_cp,
        "best_wp": best_wp_rounded,
    }
    return root_meta, best_solution, candidates


def compute_puzzle_tags(
    time_class: str,
    is_fast: bool,
    missed_gift: bool,
    in_check: bool,
    motif: str,
    uncastled_late: bool,
    fullmove: int,
    solution_tag: str,
    opening_fam: str,
) -> list[str]:
    """Derive weakness filter tags consistently for new and re-enriched puzzles."""
    tags = [time_class]
    if is_fast:
        tags.append("fast_reflex")
    if missed_gift:
        tags.append("missed_gift")
    if (
        in_check
        or "mate" in motif
        or motif in {"king_safety_collapse", "allowed_perpetual_check"}
        or uncastled_late
        or solution_tag in {"castle_safety", "parry_mate_threat"}
    ):
        tags.append("king_danger")
    if motif in {
        "moved_onto_attacked_square",
        "losing_trade",
        "pinned_defender_tactic",
        "abandoned_defense",
        "outnumbered_defender",
        "left_piece_hanging",
        "missed_free_capture",
        "allowed_fork",
        "allowed_pin",
        "allowed_skewer",
        "multi_move_tactic",
    }:
        tags.append("tactics_hangs")
    if fullmove <= 12 or opening_fam in {
        "Queens Gambit Accepted",
        "Scotch Game",
        "Englund Gambit",
        "Bishops Opening",
        "Giuoco Piano",
        "Italian Game",
        "Ponziani Opening",
    }:
        tags.append("opening_leak")
    return tags


def extract_puzzles_from_game(
    g: dict,
    eng: chess.engine.SimpleEngine,
    username: str = CHESSCOM_USERNAME,
    scan_nodes: int = STOCKFISH_SCAN_NODES,
    candidate_nodes: int = STOCKFISH_CANDIDATE_NODES,
) -> list[dict]:
    """Scan a single game with Stockfish and return up to MAX_PUZZLES_PER_GAME enriched personal puzzles."""
    if g.get("rules") != "chess" or g.get("time_class") not in {"rapid", "blitz"}:
        return []
    pgn_text = g.get("pgn", "")
    game = chess.pgn.read_game(io.StringIO(pgn_text)) if pgn_text else None
    if game is None:
        return []

    uname = username.lower()
    w_info = g.get("white", {})
    b_info = g.get("black", {})
    is_white = w_info.get("username", "").lower() == uname
    u_info = w_info if is_white else b_info
    o_info = b_info if is_white else w_info
    user_color = chess.WHITE if is_white else chess.BLACK

    tc_str = g.get("time_control", "600")
    base_sec, inc_sec = parse_time_control(tc_str)
    prev_clk = {chess.WHITE: base_sec, chess.BLACK: base_sec}

    end_ts = g.get("end_time", 0)
    dt_local = datetime.fromtimestamp(end_ts, tz=timezone.utc).astimezone(ZoneInfo(LOCAL_TIMEZONE))
    eco_url = g.get("eco") or game.headers.get("ECOUrl", "")
    opening_fam = clean_opening_family(eco_url)
    game_url = g.get("url", "")
    game_id = game_url.rstrip("/").split("/")[-1] or str(end_ts)

    # Walk game plies
    plies = []
    board = game.board()
    node = game
    user_has_castled = False

    while node.variations:
        nxt = node.variation(0)
        mv = nxt.move
        turn = board.turn
        fm = board.fullmove_number
        clk = nxt.clock()
        spent = None
        if clk is not None:
            if prev_clk[turn] is not None:
                spent = round(max(0.0, prev_clk[turn] - clk + (inc_sec if fm > 1 else 0.0)), 1)
            prev_clk[turn] = clk

        plies.append(
            {
                "fm": fm,
                "turn": turn,
                "is_user": (turn == user_color),
                "uci": mv.uci(),
                "san": board.san(mv),
                "fen_before": board.fen(),
                "in_check": board.is_check(),
                "clock": clk,
                "spent": spent,
                "uncastled": (not user_has_castled),
            }
        )
        if turn == user_color and board.is_castling(mv):
            user_has_castled = True
        board.push(mv)
        node = nxt

    if len(plies) < 8:
        return []

    # Fast ply-by-ply scan
    game_token = object()
    b_scan = game.board()
    evals_cp_white: list[int] = []
    best_ucis: list[str | None] = []

    inf0 = eng.analyse(b_scan, chess.engine.Limit(nodes=scan_nodes), game=game_token)
    evals_cp_white.append(inf0["score"].white().score(mate_score=10000))
    pv0 = inf0.get("pv", [])
    best_ucis.append(pv0[0].uci() if pv0 else None)

    for pl in plies:
        b_scan.push(chess.Move.from_uci(pl["uci"]))
        if b_scan.is_game_over():
            out = b_scan.outcome()
            if out and out.winner == chess.WHITE:
                evals_cp_white.append(10000)
            elif out and out.winner == chess.BLACK:
                evals_cp_white.append(-10000)
            else:
                evals_cp_white.append(0)
            best_ucis.append(None)
        else:
            inf = eng.analyse(b_scan, chess.engine.Limit(nodes=scan_nodes))
            evals_cp_white.append(inf["score"].white().score(mate_score=10000))
            pv = inf.get("pv", [])
            best_ucis.append(pv[0].uci() if pv else None)

    raw_blunders = []
    opp_just_blundered = False

    for i, pl in enumerate(plies):
        mover_sign = 1 if pl["turn"] == chess.WHITE else -1
        cp_bef = evals_cp_white[i] * mover_sign
        cp_aft = evals_cp_white[i + 1] * mover_sign
        wp_bef = win_prob(cp_bef)
        wp_aft = win_prob(cp_aft)
        drop = wp_bef - wp_aft

        if not pl["is_user"]:
            opp_just_blundered = drop >= 20.0
            continue

        if (
            drop >= BLUNDER_WP_DROP_MIN
            and wp_bef >= PLAYABLE_WP_BEFORE_MIN
            and best_ucis[i] is not None
            and best_ucis[i] != pl["uci"]
        ):
            raw_blunders.append((drop, i, opp_just_blundered))
        opp_just_blundered = False

    raw_blunders.sort(key=lambda t: t[0], reverse=True)
    selected = raw_blunders[:MAX_PUZZLES_PER_GAME]

    puzzles: list[dict] = []
    for _, idx, missed_gift in selected:
        pl = plies[idx]
        prev_pl = plies[idx - 1] if idx > 0 else None
        board_before = chess.Board(pl["fen_before"])
        if sum(1 for _ in board_before.legal_moves) <= 1:
            continue

        root_meta, solution, candidates = enrich_puzzle_candidates(
            board_before=board_before,
            played_uci=pl["uci"],
            eng=eng,
            candidate_nodes=candidate_nodes,
        )
        played_cand = candidates.get(pl["uci"])
        if not played_cand or played_cand["ok"]:
            continue

        actual_drop = round(root_meta["best_wp"] - played_cand["wp"], 1)
        if actual_drop < BLUNDER_WP_DROP_MIN - 4.0:
            continue

        t_class = g.get("time_class", "rapid")
        spent = pl["spent"]
        fast_thr = 5.0 if t_class == "rapid" else 2.5
        is_fast = spent is not None and spent < fast_thr
        fm = pl["fm"]
        phase = "opening" if fm <= 10 else ("middlegame" if fm <= 25 else "endgame")
        motif = played_cand["motif"]

        tags = compute_puzzle_tags(
            time_class=t_class,
            is_fast=is_fast,
            missed_gift=missed_gift,
            in_check=pl["in_check"],
            motif=motif,
            uncastled_late=(pl["uncastled"] and fm >= 11),
            fullmove=fm,
            solution_tag=solution["tag"],
            opening_fam=opening_fam,
        )

        color_str = "white" if is_white else "black"
        setup_san = None
        if prev_pl:
            prefix = f"{prev_pl['fm']}." if prev_pl["turn"] == chess.WHITE else f"{prev_pl['fm']}..."
            setup_san = f"{prefix} {prev_pl['san']}"

        puzzles.append(
            {
                "id": f"{game_id}_m{fm}{color_str[0]}",
                "game_url": game_url,
                "end_ts": end_ts,
                "date": dt_local.strftime("%Y-%m-%d"),
                "time_class": t_class,
                "time_control": tc_str,
                "user_color": color_str,
                "user_rating": u_info.get("rating", 0),
                "opp_username": o_info.get("username", "Opponent"),
                "opp_rating": o_info.get("rating", 0),
                "game_result": outcome_bucket(u_info.get("result", "")),
                "opening": opening_fam,
                "fullmove": fm,
                "phase": phase,
                "fen_setup": prev_pl["fen_before"] if prev_pl else pl["fen_before"],
                "setup_move_uci": prev_pl["uci"] if prev_pl else None,
                "setup_move_san": setup_san,
                "fen": pl["fen_before"],
                "in_check": pl["in_check"],
                "clock_left_sec": pl["clock"],
                "spent_sec": spent,
                "fast_blunder": is_fast,
                "missed_opp_blunder": missed_gift,
                "uncastled": pl["uncastled"] and fm >= 11,
                "played_uci": pl["uci"],
                "played_san": pl["san"],
                "best_uci": root_meta["best_uci"],
                "best_san": root_meta["best_san"],
                "wp_before": root_meta["best_wp"],
                "wp_played": played_cand["wp"],
                "wp_drop": actual_drop,
                "motif": motif,
                "tags": tags,
                "solution": solution,
                "candidates": candidates,
            }
        )

    return puzzles


def rank_and_select_puzzles(all_puzzles: list[dict], limit: int = MAX_PUZZLES_PUBLISHED) -> list[dict]:
    """Prioritize recent Rapid blunders and high-win-probability-drop instructive moments."""
    def _priority(p: dict) -> tuple:
        is_rapid = 1 if p.get("time_class") == "rapid" else 0
        recency_bucket = p.get("end_ts", 0) // (86400 * 14)  # 2-week recency tiers
        return (is_rapid, recency_bucket, p.get("wp_drop", 0.0), p.get("end_ts", 0))

    dedup: dict[str, dict] = {}
    for p in all_puzzles:
        dedup[p["id"]] = p

    ranked = sorted(dedup.values(), key=_priority, reverse=True)
    return ranked[:limit]

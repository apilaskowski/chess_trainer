"""Deterministic python-chess + Stockfish PV to plain-English coaching explainer (v2).

Features:
- Null-move opponent threat analysis (explains WHY defensive/prophylactic moves work).
- Pin, skewer, fork, outnumbered-defender, multi-ply exchange, perpetual-check, and
  king-exposure detection so non-obvious blunders get concrete explanations.
- Multi-ply animated step timelines (per-move board captions + arrows) so users can
  watch sequences on the board instead of mentally parsing algebraic notation.
- Two-stage Socratic hints where Stage 1 NEVER names the moving piece or origin square.
"""

from __future__ import annotations

import math
import chess

PIECE_VALUES: dict[int, int] = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}

PIECE_NAMES: dict[int, str] = {
    chess.PAWN: "Pawn",
    chess.KNIGHT: "Knight",
    chess.BISHOP: "Bishop",
    chess.ROOK: "Rook",
    chess.QUEEN: "Queen",
    chess.KING: "King",
}


def win_prob(cp: int) -> float:
    """Convert centipawns to Lichess win probability percentage [0.0, 100.0]."""
    clamped = max(-4000, min(4000, cp))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * clamped)) - 1.0)


def sq_name(sq: int) -> str:
    return chess.square_name(sq)


def piece_label(piece: chess.Piece | None) -> str:
    if piece is None:
        return "piece"
    return PIECE_NAMES.get(piece.piece_type, "piece")


def material_diff(board: chess.Board, pov_color: chess.Color) -> int:
    own = sum(len(board.pieces(pt, pov_color)) * val for pt, val in PIECE_VALUES.items())
    opp = sum(len(board.pieces(pt, not pov_color)) * val for pt, val in PIECE_VALUES.items())
    return own - opp


def format_pv_san(board: chess.Board, pv_uci: list[str], max_plies: int = 4) -> list[str]:
    """Convert UCI move list to SAN list safely from board state."""
    b = board.copy()
    sans: list[str] = []
    for u in pv_uci[:max_plies]:
        try:
            mv = chess.Move.from_uci(u)
        except ValueError:
            break
        if mv not in b.legal_moves:
            break
        sans.append(b.san(mv))
        b.push(mv)
    return sans


def _is_back_rank_mate(board_after_mate: chess.Board, mated_color: chess.Color) -> bool:
    if not board_after_mate.is_checkmate():
        return False
    king_sq = board_after_mate.king(mated_color)
    if king_sq is None:
        return False
    back_rank = 0 if mated_color == chess.WHITE else 7
    pawn_rank = 1 if mated_color == chess.WHITE else 6
    if chess.square_rank(king_sq) != back_rank:
        return False
    checkers = board_after_mate.checkers()
    if not checkers:
        return False
    checker_sq = next(iter(checkers))
    checker_piece = board_after_mate.piece_at(checker_sq)
    if not checker_piece or checker_piece.piece_type not in (chess.ROOK, chess.QUEEN):
        return False
    if chess.square_rank(checker_sq) != back_rank:
        return False
    king_file = chess.square_file(king_sq)
    blockers = 0
    for df in (-1, 0, 1):
        f = king_file + df
        if 0 <= f <= 7:
            front_sq = chess.square(f, pawn_rank)
            p = board_after_mate.piece_at(front_sq)
            if p and p.color == mated_color:
                blockers += 1
    return blockers >= 2


def _connects_back_rank_rooks(board_before: chess.Board, board_after: chess.Board, color: chess.Color) -> bool:
    """Return True if moving cleared the back rank so two friendly Rooks newly defend each other."""
    back_rank = 0 if color == chess.WHITE else 7
    rooks_before = [sq for sq in board_before.pieces(chess.ROOK, color) if chess.square_rank(sq) == back_rank]
    rooks_after = [sq for sq in board_after.pieces(chess.ROOK, color) if chess.square_rank(sq) == back_rank]
    if len(rooks_before) < 2 or len(rooks_after) < 2:
        return False
    r1_b, r2_b = rooks_before[0], rooks_before[1]
    r1_a, r2_a = rooks_after[0], rooks_after[1]
    connected_before = r2_b in board_before.attacks(r1_b)
    connected_after = r2_a in board_after.attacks(r1_a)
    return (not connected_before) and connected_after


def _detect_fork_targets(board_after_move: chess.Board, attacker_sq: int, target_color: chess.Color) -> list[int]:
    """Return squares of valuable or undefended target_color pieces simultaneously attacked by attacker_sq."""
    attacker = board_after_move.piece_at(attacker_sq)
    if not attacker:
        return []
    att_val = PIECE_VALUES.get(attacker.piece_type, 1)
    targets: list[int] = []
    for sq in board_after_move.attacks(attacker_sq):
        p = board_after_move.piece_at(sq)
        if not p or p.color != target_color:
            continue
        if p.piece_type == chess.KING:
            targets.append(sq)
        else:
            p_val = PIECE_VALUES.get(p.piece_type, 1)
            defended = board_after_move.is_attacked_by(target_color, sq)
            if p_val >= 3 and (not defended or p_val > att_val):
                targets.append(sq)
    targets.sort(
        key=lambda s: (
            100 if (board_after_move.piece_at(s) and board_after_move.piece_at(s).piece_type == chess.KING) else 0,
            PIECE_VALUES.get(board_after_move.piece_at(s).piece_type, 0) if board_after_move.piece_at(s) else 0,
        ),
        reverse=True,
    )
    return targets


def _detect_pin_against(
    board_prev: chess.Board,
    board_curr: chess.Board,
    last_move: chess.Move,
    victim_color: chess.Color,
) -> dict | None:
    """Detect if last_move newly created or exploited an absolute pin against a valuable victim_color piece."""
    king_sq = board_curr.king(victim_color)
    if king_sq is None:
        return None
    attacker_color = not victim_color

    best_hit: dict | None = None
    best_val = 0
    for sq, p in board_curr.piece_map().items():
        if p.color != victim_color or p.piece_type in (chess.KING, chess.PAWN):
            continue
        if not board_curr.is_pinned(victim_color, sq):
            continue
        # Step outward from pinned piece away from King to find the nearest pinning slider
        kf, kr = chess.square_file(king_sq), chess.square_rank(king_sq)
        sf, sr = chess.square_file(sq), chess.square_rank(sq)
        df = 1 if sf > kf else (-1 if sf < kf else 0)
        dr = 1 if sr > kr else (-1 if sr < kr else 0)
        pinner_sq = None
        cf, cr = sf + df, sr + dr
        while 0 <= cf <= 7 and 0 <= cr <= 7:
            r_sq = chess.square(cf, cr)
            rp = board_curr.piece_at(r_sq)
            if rp:
                if rp.color == attacker_color:
                    pinner_sq = r_sq
                break
            cf += df
            cr += dr
        if pinner_sq is None:
            continue
        was_already_same_pin = (
            board_prev.is_pinned(victim_color, sq)
            and pinner_sq != last_move.to_square
            and board_prev.piece_at(pinner_sq) == board_curr.piece_at(pinner_sq)
        )
        if was_already_same_pin:
            continue

        pinner_p = board_curr.piece_at(pinner_sq)
        p_val = PIECE_VALUES.get(p.piece_type, 3)
        pinner_val = PIECE_VALUES.get(pinner_p.piece_type, 3) if pinner_p else 3
        defended = board_curr.is_attacked_by(victim_color, sq)
        n_att = len(board_curr.attackers(attacker_color, sq))
        n_def = len(board_curr.attackers(victim_color, sq))

        if p_val > pinner_val or not defended or n_att > n_def:
            if p_val > best_val:
                best_val = p_val
                best_hit = {
                    "pinner_sq": pinner_sq,
                    "pinner_name": piece_label(pinner_p),
                    "pinned_sq": sq,
                    "pinned_name": piece_label(p),
                    "king_sq": king_sq,
                }
    return best_hit


def _detect_skewer(board_curr: chess.Board, last_move: chess.Move, victim_color: chess.Color) -> dict | None:
    """Detect if last_move by a slider attacks King/Queen and X-rays a valuable piece behind it."""
    att_sq = last_move.to_square
    att_p = board_curr.piece_at(att_sq)
    if not att_p or att_p.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        return None
    att_val = PIECE_VALUES.get(att_p.piece_type, 5)
    af, ar = chess.square_file(att_sq), chess.square_rank(att_sq)

    for front_sq in board_curr.attacks(att_sq):
        fp = board_curr.piece_at(front_sq)
        if not fp or fp.color != victim_color:
            continue
        f_val = 100 if fp.piece_type == chess.KING else PIECE_VALUES.get(fp.piece_type, 0)
        if f_val < 5:
            continue
        ff, fr = chess.square_file(front_sq), chess.square_rank(front_sq)
        df = (1 if ff > af else (-1 if ff < af else 0))
        dr = (1 if fr > ar else (-1 if fr < ar else 0))
        cf, cr = ff + df, fr + dr
        while 0 <= cf <= 7 and 0 <= cr <= 7:
            bsq = chess.square(cf, cr)
            bp = board_curr.piece_at(bsq)
            if bp:
                if bp.color == victim_color:
                    b_val = PIECE_VALUES.get(bp.piece_type, 0)
                    defended = board_curr.is_attacked_by(victim_color, bsq)
                    if b_val >= 3 and f_val > b_val and (not defended or b_val > att_val):
                        return {
                            "att_sq": att_sq,
                            "front_sq": front_sq,
                            "front_name": piece_label(fp),
                            "back_sq": bsq,
                            "back_name": piece_label(bp),
                        }
                break
            cf += df
            cr += dr
    return None


def analyze_opponent_null_threat(
    board_before: chess.Board,
    best_wp: float,
    null_info: dict | None,
) -> dict | None:
    """Inspect what opponent threatens if the user passes their turn (null move)."""
    if not null_info or board_before.is_check():
        return None
    pv_uci = null_info.get("pv_uci") or []
    if not pv_uci:
        return None
    if (best_wp - null_info.get("wp_user", best_wp)) < 16.0:
        return None

    b_null = board_before.copy()
    b_null.push(chess.Move.null())
    try:
        tmv = chess.Move.from_uci(pv_uci[0])
    except ValueError:
        return None
    if tmv not in b_null.legal_moves:
        return None

    user_color = board_before.turn
    tsan = b_null.san(tmv)
    b_after = b_null.copy()
    b_after.push(tmv)

    mate_u = null_info.get("mate_user")
    if mate_u is not None and -4 <= mate_u <= 0:
        king_sq = b_null.king(user_color)
        is_br = abs(mate_u) <= 1 and _is_back_rank_mate(b_after, user_color)
        return {
            "kind": "back_rank_mate" if is_br else "mate",
            "san": tsan,
            "from_sq": sq_name(tmv.from_square),
            "to_sq": sq_name(tmv.to_square),
            "king_sq": sq_name(king_sq) if king_sq is not None else "your King",
            "mate_in": max(1, abs(mate_u)),
        }

    fork_sqs = _detect_fork_targets(b_after, tmv.to_square, user_color)
    if len(fork_sqs) >= 2:
        t1 = f"{piece_label(b_after.piece_at(fork_sqs[0]))} ({sq_name(fork_sqs[0])})"
        t2 = f"{piece_label(b_after.piece_at(fork_sqs[1]))} ({sq_name(fork_sqs[1])})"
        return {
            "kind": "fork",
            "san": tsan,
            "from_sq": sq_name(tmv.from_square),
            "to_sq": sq_name(tmv.to_square),
            "targets_desc": f"{t1} and {t2}",
        }

    pin_hit = _detect_pin_against(b_null, b_after, tmv, user_color)
    if pin_hit:
        return {
            "kind": "pin",
            "san": tsan,
            "from_sq": sq_name(tmv.from_square),
            "to_sq": sq_name(tmv.to_square),
            "pinned_desc": f"{pin_hit['pinned_name']} on {sq_name(pin_hit['pinned_sq'])}",
        }

    if b_null.is_capture(tmv):
        cap_p = b_null.piece_at(tmv.to_square)
        if cap_p and PIECE_VALUES.get(cap_p.piece_type, 0) >= 3:
            return {
                "kind": "capture",
                "san": tsan,
                "from_sq": sq_name(tmv.from_square),
                "to_sq": sq_name(tmv.to_square),
                "target_sq": tmv.to_square,
                "target_sq_name": sq_name(tmv.to_square),
                "piece_name": piece_label(cap_p),
            }

    if b_after.is_check():
        return {
            "kind": "check_attack",
            "san": tsan,
            "from_sq": sq_name(tmv.from_square),
            "to_sq": sq_name(tmv.to_square),
        }
    return None


def build_animated_steps(
    board_before: chess.Board,
    uci_seq: list[str],
    is_good_line: bool,
    max_plies: int = 5,
) -> list[dict]:
    """Build a multi-ply step-by-step board animation timeline with plain-English captions & arrows."""
    user_color = board_before.turn
    b = board_before.copy()
    steps: list[dict] = []

    for idx, u in enumerate(uci_seq[:max_plies]):
        try:
            mv = chess.Move.from_uci(u)
        except ValueError:
            break
        if mv not in b.legal_moves:
            break

        mover_is_user = (b.turn == user_color)
        actor = "You" if mover_is_user else "Opponent"
        possessive = "your" if not mover_is_user else "their"
        san = b.san(mv)
        move_label = f"{b.fullmove_number}. {san}" if b.turn == chess.WHITE else f"{b.fullmove_number}... {san}"

        moved_p = b.piece_at(mv.from_square)
        moved_name = piece_label(moved_p)
        is_cap = b.is_capture(mv)
        cap_p = (
            chess.Piece(chess.PAWN, not b.turn)
            if b.is_en_passant(mv)
            else b.piece_at(mv.to_square)
        ) if is_cap else None
        cap_name = piece_label(cap_p) if cap_p else ""
        is_castle = b.is_castling(mv)
        from_s, to_s = sq_name(mv.from_square), sq_name(mv.to_square)

        b_next = b.copy()
        b_next.push(mv)

        base_color = ("green" if is_good_line else "amber") if mover_is_user else ("blue" if is_good_line else "red")
        step_arrows: list[list[str]] = [[from_s, to_s, base_color]]

        # Describe this exact ply concretely
        pin_hit = _detect_pin_against(b, b_next, mv, not b.turn)
        fork_sqs = _detect_fork_targets(b_next, mv.to_square, not b.turn)
        skewer_hit = _detect_skewer(b_next, mv, not b.turn)

        if b_next.is_checkmate():
            if _is_back_rank_mate(b_next, not b.turn):
                caption = f"{actor} {'deliver' if mover_is_user else 'delivers'} back-rank checkmate on {to_s}!"
            else:
                caption = f"{actor} {'deliver' if mover_is_user else 'delivers'} checkmate with {san}!"
        elif is_castle:
            caption = f"{actor} {'castle' if mover_is_user else 'castles'} ({san}), securing the King and connecting Rooks."
        elif mv.promotion:
            promo_n = PIECE_NAMES.get(mv.promotion, "Queen")
            caption = f"{actor} {'promote' if mover_is_user else 'promotes'} the pawn on {to_s} to a {promo_n}!"
        elif pin_hit:
            pinner_s = sq_name(pin_hit["pinner_sq"])
            p_sq_s = sq_name(pin_hit["pinned_sq"])
            k_sq_s = sq_name(pin_hit["king_sq"])
            step_arrows.append([pinner_s, p_sq_s, "red" if not mover_is_user else "green"])
            step_arrows.append([p_sq_s, k_sq_s, "amber"])
            caption = (
                f"{actor} {'play' if mover_is_user else 'plays'} {san}, pinning {possessive} "
                f"{pin_hit['pinned_name']} on {p_sq_s} directly to the King on {k_sq_s}!"
            )
        elif skewer_hit:
            f_s = sq_name(skewer_hit["front_sq"])
            bk_s = sq_name(skewer_hit["back_sq"])
            step_arrows.append([to_s, f_s, "red" if not mover_is_user else "green"])
            step_arrows.append([f_s, bk_s, "amber"])
            caption = (
                f"{actor} {'play' if mover_is_user else 'plays'} {san}, skewering {possessive} "
                f"{skewer_hit['front_name']} ({f_s}) to win the {skewer_hit['back_name']} behind it on {bk_s}!"
            )
        elif len(fork_sqs) >= 2:
            t1 = f"{piece_label(b_next.piece_at(fork_sqs[0]))} ({sq_name(fork_sqs[0])})"
            t2 = f"{piece_label(b_next.piece_at(fork_sqs[1]))} ({sq_name(fork_sqs[1])})"
            for fsq in fork_sqs[:2]:
                step_arrows.append([to_s, sq_name(fsq), "amber" if not mover_is_user else "blue"])
            caption = f"{actor} {'play' if mover_is_user else 'plays'} {san}, attacking {t1} and {t2} at the same time!"
        elif is_cap:
            chk_suffix = " with check!" if b_next.is_check() else "."
            caption = (
                f"{actor} {'capture' if mover_is_user else 'captures'} {possessive} {cap_name} on {to_s} "
                f"with the {moved_name}{chk_suffix}"
            )
        elif b_next.is_check():
            caption = f"{actor} {'check' if mover_is_user else 'checks'} the King from {to_s} ({san})."
        else:
            # Check if this quiet move attacks a high-value enemy piece
            high_targets = [
                sq for sq in b_next.attacks(mv.to_square)
                if (tp := b_next.piece_at(sq))
                and tp.color != b.turn
                and PIECE_VALUES.get(tp.piece_type, 0) > PIECE_VALUES.get(moved_p.piece_type if moved_p else 1, 1)
            ]
            if high_targets:
                ht = high_targets[0]
                ht_name = piece_label(b_next.piece_at(ht))
                step_arrows.append([to_s, sq_name(ht), "amber" if not mover_is_user else "blue"])
                caption = (
                    f"{actor} {'move' if mover_is_user else 'moves'} {moved_name} to {to_s}, "
                    f"attacking {possessive} {ht_name} on {sq_name(ht)}."
                )
            else:
                caption = f"{actor} {'move' if mover_is_user else 'moves'} {moved_name} from {from_s} to {to_s} ({san})."

        steps.append(
            {
                "u": u,
                "s": move_label,
                "c": caption,
                "a": step_arrows,
            }
        )
        b = b_next

    return steps


def _build_two_stage_hints(
    board_before: chess.Board,
    best_move: chess.Move,
    tag: str,
    opp_threat: dict | None,
) -> list[str]:
    """Return [hint_stage_1, hint_stage_2] where Stage 1 NEVER names the moving piece or origin square."""
    moved_p = board_before.piece_at(best_move.from_square)
    moved_name = piece_label(moved_p)

    # Stage 1: Pure Board / Threat / Concept Focus (zero piece/square spoiler!)
    if board_before.is_check():
        h1 = (
            "You are in check. Pause before moving your King — compare all three legal ways to answer a check: "
            "can the checking piece be captured, can the line be blocked, or which escape square keeps everything defended?"
        )
    elif tag in ("checkmate", "forced_mate"):
        h1 = "Look at the squares around your opponent's King — you have a forcing attacking sequence!"
    elif opp_threat and opp_threat["kind"] in ("back_rank_mate", "mate"):
        h1 = (
            "Danger check: ask yourself what your opponent threatens to play on their very next move against your King "
            "or back rank if you ignore defense!"
        )
    elif opp_threat and opp_threat["kind"] == "capture":
        h1 = (
            "Threat check: scan your pieces and count attackers vs. defenders — one of your pieces "
            "is under direct threat on your opponent's next move!"
        )
    elif opp_threat and opp_threat["kind"] in ("fork", "pin", "check_attack"):
        h1 = (
            "Prophylaxis check: look at the unpleasant check, fork, or pin your opponent wants to play next move, "
            "and find a way to defuse it first."
        )
    elif tag in ("win_hanging_piece", "winning_exchange"):
        h1 = "Tactical scan: inspect every enemy piece — one of them is undefended or poorly guarded!"
    elif tag == "create_fork":
        h1 = "Geometry scan: two valuable enemy targets can be attacked simultaneously with one move."
    elif tag == "create_pin_or_skewer":
        h1 = "Line-up scan: notice how two important enemy pieces stand on the same file, rank, or diagonal."
    elif tag == "castle_safety":
        h1 = "King safety check: your King is still uncastled in the center while lines are opening."
    elif tag == "attack_with_tempo":
        h1 = "Initiative scan: look for a safe move that challenges or kicks one of your opponent's active pieces."
    else:
        h1 = (
            "Evaluate what your opponent's last move changed: look for a move that keeps all your pieces protected "
            "while neutralizing your opponent's most dangerous idea."
        )

    # Stage 2: Stronger Piece-Type & Purpose Nudge (still never names the destination square!)
    goal_map = {
        "checkmate": "delivers checkmate",
        "forced_mate": "starts the mating attack with check",
        "capture_checker": "captures the checking attacker directly",
        "castle_safety": "castles to safety and connects your Rooks",
        "win_hanging_piece": "captures the undefended enemy piece",
        "winning_exchange": "wins a higher-value enemy piece",
        "tactical_capture": "makes the key capture that keeps your structure and King safe",
        "create_fork": "attacks two enemy targets at once",
        "create_pin_or_skewer": "pins or skewers the enemy pieces along a line",
        "parry_mate_threat": "stops the checkmate threat (by guarding the mating square, making luft, or connecting Rooks)",
        "save_threatened_piece": "rescues or adds a defender to your threatened piece",
        "evade_tactical_trap": "steps out of your opponent's fork/check threat",
        "attack_with_tempo": "attacks an active enemy piece with tempo",
        "forcing_check_initiative": "gives an active forcing check to seize the initiative",
        "push_passed_pawn": "advances to cramp your opponent or push toward promotion",
        "connect_rooks": "develops off the back rank so your Rooks connect and protect each other",
        "win_material_in_pv": "creates an unstoppable material-winning threat",
    }
    goal_phrase = goal_map.get(tag, "improves coordination and prevents counterplay")
    h2 = f"Piece nudge: look for a {moved_name} move that {goal_phrase}."

    return [h1, h2]


def explain_best_move(
    board_before: chess.Board,
    best_move: chess.Move,
    cp_before: int,
    mate_before: int | None,
    best_pv_uci: list[str],
    opp_threat: dict | None = None,
) -> dict:
    """Explain concretely WHY Stockfish's best move works, with animated steps and 2-stage hints."""
    user_color = board_before.turn
    opp_color = not user_color
    best_san = board_before.san(best_move)
    from_s = sq_name(best_move.from_square)
    to_s = sq_name(best_move.to_square)
    moved_piece = board_before.piece_at(best_move.from_square)
    moved_name = piece_label(moved_piece)

    b_after = board_before.copy()
    b_after.push(best_move)
    full_uci = [best_move.uci()] + [u for u in best_pv_uci[1:5]]
    pv_sans = [best_san] + format_pv_san(b_after, best_pv_uci[1:], max_plies=4)
    steps = build_animated_steps(board_before, full_uci, is_good_line=True, max_plies=5)

    arrows: list[list[str]] = [[from_s, to_s, "green"]]
    tag = "solid_improvement"
    title = "Best Coordination & Defense"
    text = ""

    # 1. Immediate Checkmate or Forced Mate
    if b_after.is_checkmate():
        tag = "checkmate"
        title = "Immediate Checkmate"
        text = f"{best_san} delivers immediate checkmate!"
    elif mate_before is not None and 0 < mate_before <= 4:
        tag = "forced_mate"
        title = f"Forced Mate in {mate_before}"
        text = f"{best_san} launches a forced checkmate sequence — click Play Line below to watch every move on the board."

    # 2. In Check: Capturing the Checking Piece
    elif board_before.is_check() and board_before.is_capture(best_move):
        cap_p = board_before.piece_at(best_move.to_square)
        cap_name = piece_label(cap_p)
        tag = "capture_checker"
        title = f"Capture the Checking {cap_name}"
        text = (
            f"{best_san} directly eliminates the checking {cap_name} on {to_s}, solving the check while winning "
            f"material and keeping your King and Rooks safe."
        )

    # 3. Castling to Safety
    elif board_before.is_castling(best_move):
        tag = "castle_safety"
        title = "Castle to Safety & Connect Rooks"
        text = (
            f"{best_san} tucks your King away from central danger, brings your Rook into the game, and protects "
            f"your back-rank corner squares."
        )

    # 4. Captures (Hanging Piece / Winning Exchange / Safe Recapture)
    elif board_before.is_capture(best_move):
        if board_before.is_en_passant(best_move):
            cap_name, cap_val = "Pawn", 1
        else:
            cap_p = board_before.piece_at(best_move.to_square)
            cap_name = piece_label(cap_p)
            cap_val = PIECE_VALUES.get(cap_p.piece_type, 1) if cap_p else 1
        mov_val = PIECE_VALUES.get(moved_piece.piece_type, 1) if moved_piece else 1
        opp_defended = board_before.is_attacked_by(opp_color, best_move.to_square)

        if not opp_defended and cap_val >= 3:
            tag = "win_hanging_piece"
            title = f"Win Undefended {cap_name}"
            text = f"{best_san} captures the completely undefended {cap_name} on {to_s} for free."
        elif cap_val > mov_val:
            tag = "winning_exchange"
            title = f"Win {cap_name} for {moved_name}"
            text = f"{best_san} trades your {moved_name} for a more valuable {cap_name} on {to_s}."
        else:
            tag = "tactical_capture"
            title = "Clean Capture"
            extra_why = ""
            king_sq_before = board_before.king(user_color)
            has_risky_king_pawn_recapture = (
                moved_piece is not None
                and moved_piece.piece_type != chess.PAWN
                and king_sq_before is not None
                and any(
                    alt_m != best_move
                    and alt_m.to_square == best_move.to_square
                    and (alt_p := board_before.piece_at(alt_m.from_square)) is not None
                    and alt_p.piece_type == chess.PAWN
                    and abs(chess.square_file(alt_m.from_square) - chess.square_file(king_sq_before)) <= 1
                    for alt_m in board_before.legal_moves
                )
            )
            if has_risky_king_pawn_recapture:
                title = "Clean Capture Keeping King Shelter Intact"
                extra_why = " without opening dangerous pawn files in front of your King"
            text = (
                f"{best_san} removes the enemy {cap_name} on {to_s}{extra_why}, maintaining a clean advantage."
            )

    # 5. Creates a Fork / Double Attack
    elif len(fork_sqs := _detect_fork_targets(b_after, best_move.to_square, opp_color)) >= 2:
        t1 = f"{piece_label(b_after.piece_at(fork_sqs[0]))} on {sq_name(fork_sqs[0])}"
        t2 = f"{piece_label(b_after.piece_at(fork_sqs[1]))} on {sq_name(fork_sqs[1])}"
        for fsq in fork_sqs[:2]:
            arrows.append([to_s, sq_name(fsq), "blue"])
        tag = "create_fork"
        title = "Double Attack / Fork"
        text = f"{best_san} attacks both the {t1} and {t2} simultaneously, forcing material gain."

    # 6. Creates a Pin or Skewer
    elif (pin_hit := _detect_pin_against(board_before, b_after, best_move, opp_color)) is not None:
        pinner_s = sq_name(pin_hit["pinner_sq"])
        p_sq_s = sq_name(pin_hit["pinned_sq"])
        k_sq_s = sq_name(pin_hit["king_sq"])
        if pinner_s != to_s:
            arrows.append([pinner_s, p_sq_s, "blue"])
        else:
            arrows.append([to_s, p_sq_s, "blue"])
        arrows.append([p_sq_s, k_sq_s, "amber"])
        tag = "create_pin_or_skewer"
        title = f"Pin {pin_hit['pinned_name']} to Enemy King"
        text = f"{best_san} pins your opponent's {pin_hit['pinned_name']} on {p_sq_s} to their King on {k_sq_s}!"

    # 7. Pawn Promotion
    elif best_move.promotion:
        promo_name = PIECE_NAMES.get(best_move.promotion, "Queen")
        tag = "promotion"
        title = f"Promote to {promo_name}"
        text = f"{best_san} promotes your passed pawn into a {promo_name}."

    # 8. Stops Opponent's Checkmate Threat (Discovered via Null-Move!)
    elif opp_threat and opp_threat["kind"] in ("back_rank_mate", "mate"):
        tag = "parry_mate_threat"
        if opp_threat["kind"] == "back_rank_mate":
            title = "Stop Back-Rank Checkmate Threat"
            how = (
                "clears the back rank so your Rooks connect and defend each other"
                if moved_piece and moved_piece.piece_type in (chess.BISHOP, chess.KNIGHT, chess.QUEEN)
                else "creates an escape square / guards the mating square"
            )
            text = (
                f"Your opponent was threatening immediate back-rank checkmate ({opp_threat['san']})! "
                f"{best_san} {how}, completely neutralizing the mate threat."
            )
        else:
            title = "Neutralize Checkmate Threat"
            text = (
                f"Your opponent was threatening forced checkmate starting with {opp_threat['san']}! "
                f"{best_san} defends the critical mating squares and keeps you alive."
            )

    # 9. Saves or Reinforces a Threatened / Outnumbered Piece (Discovered via Null-Move!)
    elif opp_threat and opp_threat["kind"] == "capture":
        tag = "save_threatened_piece"
        t_name = opp_threat["piece_name"]
        t_sq_s = opp_threat["target_sq_name"]
        title = f"Protect Your Threatened {t_name} ({t_sq_s})"
        if best_move.from_square == opp_threat["target_sq"]:
            text = (
                f"Your {t_name} on {t_sq_s} was under direct threat ({opp_threat['san']}). "
                f"{best_san} moves it out of danger to a safe, active square."
            )
        else:
            arrows.append([to_s, t_sq_s, "blue"])
            text = (
                f"Your {t_name} on {t_sq_s} was outnumbered and about to fall to {opp_threat['san']}. "
                f"{best_san} adds crucial protection so your opponent cannot win material."
            )

    # 10. Evades Opponent's Fork / Pin / Check Trap (Discovered via Null-Move!)
    elif opp_threat and opp_threat["kind"] in ("fork", "pin", "check_attack"):
        tag = "evade_tactical_trap"
        if opp_threat["kind"] == "fork":
            title = "Step Out of Opponent's Fork Threat"
            text = (
                f"Your opponent was threatening {opp_threat['san']} (forking {opp_threat['targets_desc']}). "
                f"{best_san} breaks that fork geometry ahead of time while keeping your position solid."
            )
        elif opp_threat["kind"] == "pin":
            title = "Prevent Dangerous Pin"
            text = (
                f"Your opponent wanted to play {opp_threat['san']}, pinning your {opp_threat['pinned_desc']}. "
                f"{best_san} sidesteps the pin proactively."
            )
        else:
            title = "Pre-empt Opponent's Check Attack"
            text = (
                f"Your opponent was setting up a dangerous check ({opp_threat['san']}). "
                f"{best_san} secures your King and shuts down their counterplay."
            )

    # 11. In Check: Safe Evasion Keeping Pieces Defended
    elif board_before.is_check():
        tag = "safe_check_evasion"
        title = "Safe Check Evasion"
        text = (
            f"{best_san} steps out of check onto a square where your King is safe AND every one of your "
            f"other pieces stays defended against follow-up checks or captures."
        )

    # 12. Delivers a Safe Forcing Check
    elif b_after.is_check():
        tag = "forcing_check_initiative"
        if not b_after.is_attacked_by(opp_color, best_move.to_square):
            title = "Safe Check Keeping Initiative"
            text = (
                f"{best_san} checks the enemy King from {to_s} — an unguarded square — keeping forcing pressure "
                f"without exposing your {moved_name} to capture."
            )
        else:
            title = "Forcing Check Seizing Initiative"
            text = (
                f"{best_san} delivers a forcing check from {to_s}, seizing the initiative and disrupting "
                f"your opponent's coordination."
            )

    # 13. Attacks a Higher-Value or Undefended Enemy Piece With Tempo
    else:
        mov_val = PIECE_VALUES.get(moved_piece.piece_type, 1) if moved_piece else 1
        tempo_targets = []
        for sq in b_after.attacks(best_move.to_square):
            tp = b_after.piece_at(sq)
            if not tp or tp.color != opp_color or tp.piece_type == chess.KING:
                continue
            t_val = PIECE_VALUES.get(tp.piece_type, 1)
            t_def = b_after.is_attacked_by(opp_color, sq)
            if t_val > mov_val or (t_val >= 3 and not t_def):
                tempo_targets.append((t_val, sq, tp))
        tempo_targets.sort(reverse=True)

        if tempo_targets:
            _, t_sq, tp = tempo_targets[0]
            arrows.append([to_s, sq_name(t_sq), "blue"])
            tag = "attack_with_tempo"
            title = f"Attack Enemy {piece_label(tp)} With Tempo"
            text = (
                f"{best_san} challenges the active enemy {piece_label(tp)} on {sq_name(t_sq)}, forcing it to "
                f"retreat or trade on your terms."
            )
        elif _connects_back_rank_rooks(board_before, b_after, user_color):
            tag = "connect_rooks"
            title = "Develop & Connect Back-Rank Rooks"
            text = (
                f"{best_san} clears your back rank so your two Rooks connect and protect each other — completing "
                f"development and preventing back-rank checkmate tactics!"
            )
        elif moved_piece and moved_piece.piece_type == chess.PAWN and chess.square_rank(best_move.to_square) in (
            (4, 5, 6) if user_color == chess.WHITE else (3, 2, 1)
        ):
            tag = "push_passed_pawn"
            title = "Advance Central / Passed Pawn"
            text = (
                f"{best_san} pushes your pawn forward to {to_s}, cramping enemy defenders and gaining key space."
            )
        else:
            # Check if material increases along the 4-ply PV
            b_sim = board_before.copy()
            mat0 = material_diff(b_sim, user_color)
            for u in full_uci:
                m_obj = chess.Move.from_uci(u)
                if m_obj not in b_sim.legal_moves:
                    break
                b_sim.push(m_obj)
            mat_gain = material_diff(b_sim, user_color) - mat0
            if mat_gain >= 2:
                tag = "win_material_in_pv"
                title = "Set Up Unstoppable Material Gain"
                text = (
                    f"{best_san} creates threats your opponent cannot all parry — watch the animated line below "
                    f"to see how it wins material (+{mat_gain} pts)."
                )
            else:
                text = (
                    f"{best_san} places your {moved_name} on {to_s}, covering key squares and denying your "
                    f"opponent any tactical targets."
                )

    hints = _build_two_stage_hints(board_before, best_move, tag, opp_threat)
    return {
        "tag": tag,
        "title": title,
        "text": text,
        "hint": hints[0],
        "hints": hints,
        "arrows": arrows,
        "pv_san": pv_sans,
        "pv_uci": full_uci,
        "steps": steps,
    }


def explain_bad_candidate(
    board_before: chess.Board,
    candidate_move: chess.Move,
    best_move: chess.Move,
    cp_before: int,
    cp_after: int,
    mate_before: int | None,
    mate_after: int | None,
    opp_pv_uci: list[str],
) -> dict:
    """Explain concretely WITHOUT spoiling best_move why candidate_move fails, with animated steps."""
    user_color = board_before.turn
    opp_color = not user_color
    cand_san = board_before.san(candidate_move)
    moved_piece = board_before.piece_at(candidate_move.from_square)
    moved_name = piece_label(moved_piece)
    to_s = sq_name(candidate_move.to_square)

    b_after = board_before.copy()
    b_after.push(candidate_move)

    opp_pv_sans = format_pv_san(b_after, opp_pv_uci, max_plies=4)
    ref_uci = opp_pv_uci[0] if opp_pv_uci else None
    ref_san = opp_pv_sans[0] if opp_pv_sans else None
    opp_reply = chess.Move.from_uci(ref_uci) if ref_uci else None
    if opp_reply and opp_reply not in b_after.legal_moves:
        opp_reply = None
        ref_uci = None
        ref_san = None

    full_uci = [candidate_move.uci()] + ([u for u in opp_pv_uci[:4]] if opp_reply else [])
    steps = build_animated_steps(board_before, full_uci, is_good_line=False, max_plies=5)

    arrows: list[list[str]] = []
    if opp_reply:
        arrows.append([sq_name(opp_reply.from_square), sq_name(opp_reply.to_square), "red"])

    def _pack(motif: str, why: str) -> dict:
        return {
            "motif": motif,
            "why": why,
            "arrows": arrows,
            "refutation_uci": ref_uci,
            "refutation_san": ref_san,
            "pv_san": opp_pv_sans,
            "pv_uci": full_uci,
            "steps": steps,
        }

    # 1. Allowed Immediate or Forced Checkmate
    if opp_reply and mate_after is not None and -4 <= mate_after <= 0:
        b_after_opp = b_after.copy()
        b_after_opp.push(opp_reply)
        king_sq = b_after.king(user_color)
        king_s = sq_name(king_sq) if king_sq is not None else "your King"
        n_mate = max(1, abs(mate_after))
        if n_mate == 1 and _is_back_rank_mate(b_after_opp, user_color):
            return _pack(
                "back_rank_mate",
                f"{cand_san} walks straight into {ref_san} back-rank checkmate! Your King on {king_s} "
                f"is trapped behind its own pawns with no escape square.",
            )
        return _pack(
            f"allowed_mate_in_{n_mate}",
            f"{cand_san} allows immediate checkmate ({ref_san})!"
            if n_mate == 1
            else f"{cand_san} allows a forced checkmate in {n_mate} starting with {ref_san} — step through the animation below to see the mate net.",
        )

    # 2. Reflex King Move Out of Check (Losing Material / Castling)
    if (
        board_before.is_check()
        and moved_piece
        and moved_piece.piece_type == chess.KING
        and not board_before.is_capture(candidate_move)
        and board_before.is_capture(best_move)
    ):
        extra = ""
        if opp_reply and b_after.is_capture(opp_reply):
            lost_p = b_after.piece_at(opp_reply.to_square)
            extra = f" and lets your opponent play {ref_san}, winning your {piece_label(lost_p)} on {sq_name(opp_reply.to_square)}"
        elif board_before.has_castling_rights(user_color):
            extra = " and forfeits your castling rights while leaving your opponent's attacker alive"
        return _pack(
            "reflex_check_evasion",
            f"Stepping your King with {cand_san} is an automatic check reaction{extra}. Look at the piece giving check!",
        )

    # Compute net material swing across [candidate_move] + opp_pv_uci[:3]
    mat_before = material_diff(board_before, user_color)
    b_sim = board_before.copy()
    sim_boards = [b_sim.copy()]
    sim_moves: list[chess.Move] = []
    for u in full_uci:
        m_obj = chess.Move.from_uci(u)
        if m_obj not in b_sim.legal_moves:
            break
        sim_moves.append(m_obj)
        b_sim.push(m_obj)
        sim_boards.append(b_sim.copy())
    net_mat_delta = material_diff(b_sim, user_color) - mat_before

    # 3. Opponent Immediately Captures on candidate_move.to_square (Direct Hang / Losing Trade / Pinned Defender)
    if opp_reply and b_after.is_capture(opp_reply) and opp_reply.to_square == candidate_move.to_square:
        att_p = b_after.piece_at(opp_reply.from_square)
        att_name = piece_label(att_p)
        att_s = sq_name(opp_reply.from_square)
        cap_val = PIECE_VALUES.get(moved_piece.piece_type, 1) if moved_piece else 1
        att_val = PIECE_VALUES.get(att_p.piece_type, 1) if att_p else 1
        defended_after = b_after.is_attacked_by(user_color, candidate_move.to_square)

        if not defended_after and cap_val >= 3:
            return _pack(
                "moved_onto_attacked_square",
                f"{cand_san} places your {moved_name} directly on {to_s}, which is watched by the enemy "
                f"{att_name} on {att_s} — {ref_san} wins it for free.",
            )
        if cap_val > att_val:
            return _pack(
                "losing_trade",
                f"{cand_san} puts your {moved_name} on {to_s}, where the enemy {att_name} on {att_s} "
                f"captures it profitably with {ref_san} (losing a {moved_name} for a {att_name}).",
            )
        # Check if recapture fails because user's apparent defender is PINNED or outnumbered!
        if net_mat_delta <= -2:
            pinned_defs = [
                sq for sq in b_after.attackers(user_color, candidate_move.to_square)
                if b_after.is_pinned(user_color, sq)
            ]
            if pinned_defs:
                pdef_sq = pinned_defs[0]
                pdef_name = piece_label(b_after.piece_at(pdef_sq))
                return _pack(
                    "pinned_defender_tactic",
                    f"{cand_san} assumes {to_s} is protected by your {pdef_name} on {sq_name(pdef_sq)}, "
                    f"but that {pdef_name} is PINNED to your King! After {ref_san}, you cannot recapture and lose material.",
                )
            return _pack(
                "losing_trade",
                f"{cand_san} loses the battle for {to_s}: enemy attackers outnumber your defenders, so after "
                f"{ref_san} you come out down material ({net_mat_delta} pts).",
            )

    # 4. Opponent Immediately Captures ANOTHER Piece (Hanging / Pinned Defender / Abandoned / Outnumbered!)
    if opp_reply and b_after.is_capture(opp_reply) and opp_reply.to_square != candidate_move.to_square:
        lost_sq = opp_reply.to_square
        lost_p = b_after.piece_at(lost_sq)
        att_p = b_after.piece_at(opp_reply.from_square)
        lost_val = PIECE_VALUES.get(lost_p.piece_type, 1) if lost_p else 1
        att_val = PIECE_VALUES.get(att_p.piece_type, 1) if att_p else 1
        n_opp_att = len(b_after.attackers(opp_color, lost_sq))
        raw_defs = list(b_after.attackers(user_color, lost_sq))
        pinned_defs = [
            sq for sq in raw_defs
            if b_after.is_pinned(user_color, sq) and lost_sq not in chess.SquareSet(b_after.pin(user_color, sq))
        ]
        n_eff_def = len(raw_defs) - len(pinned_defs)
        n_usr_def_before = len(board_before.attackers(user_color, lost_sq))

        if lost_val >= 3 and pinned_defs and (n_eff_def == 0 or (n_opp_att > n_eff_def and net_mat_delta <= -2)):
            lost_name = piece_label(lost_p)
            lost_s = sq_name(lost_sq)
            pdef_sq = pinned_defs[0]
            pdef_name = piece_label(b_after.piece_at(pdef_sq))
            return _pack(
                "pinned_defender_tactic",
                f"{cand_san} leaves your {lost_name} on {lost_s} relying on your {pdef_name} on {sq_name(pdef_sq)}, "
                f"which is PINNED to your King! {ref_san} wins the {lost_name} because recapturing is illegal.",
            )

        if lost_val >= 3 and (n_eff_def == 0 or lost_val > att_val or (n_opp_att > n_eff_def and net_mat_delta <= -2)):
            lost_name = piece_label(lost_p)
            lost_s = sq_name(lost_sq)
            att_s = sq_name(opp_reply.from_square)
            if n_usr_def_before > n_eff_def and len(raw_defs) < n_usr_def_before:
                return _pack(
                    "abandoned_defense",
                    f"{cand_san} pulls a needed defender away from your {lost_name} on {lost_s} "
                    f"({n_opp_att} attacker{'s' if n_opp_att != 1 else ''} vs. {n_eff_def} defender{'s' if n_eff_def != 1 else ''}), "
                    f"allowing {ref_san} from {att_s} to win material!",
                )
            if n_eff_def > 0 and n_opp_att > n_eff_def:
                return _pack(
                    "outnumbered_defender",
                    f"{cand_san} leaves your {lost_name} on {lost_s} outnumbered ({n_opp_att} enemy attackers vs. "
                    f"only {n_eff_def} defender) — {ref_san} wins the {lost_name}!",
                )
            return _pack(
                "left_piece_hanging",
                f"{cand_san} ignores the direct threat to your undefended {lost_name} on {lost_s} — your opponent "
                f"plays {ref_san} (from {att_s}) and wins it.",
            )

    # 5. Opponent Replies With a Pin, Skewer, or Fork!
    if opp_reply:
        b_after_opp = b_after.copy()
        b_after_opp.push(opp_reply)

        pin_hit = _detect_pin_against(b_after, b_after_opp, opp_reply, user_color)
        if pin_hit:
            p_sq_s = sq_name(pin_hit["pinned_sq"])
            k_sq_s = sq_name(pin_hit["king_sq"])
            arrows.append([p_sq_s, k_sq_s, "amber"])
            return _pack(
                "allowed_pin",
                f"{cand_san} opens the line for {ref_san}, which pins your {pin_hit['pinned_name']} on {p_sq_s} "
                f"directly to your King on {k_sq_s} and wins decisive material!",
            )

        skewer_hit = _detect_skewer(b_after_opp, opp_reply, user_color)
        if skewer_hit:
            f_s = sq_name(skewer_hit["front_sq"])
            bk_s = sq_name(skewer_hit["back_sq"])
            arrows.append([f_s, bk_s, "amber"])
            return _pack(
                "allowed_skewer",
                f"{cand_san} walks into {ref_san}, skewering your {skewer_hit['front_name']} ({f_s}) and winning "
                f"your {skewer_hit['back_name']} behind it on {bk_s}!",
            )

        fork_sqs = _detect_fork_targets(b_after_opp, opp_reply.to_square, user_color)
        if len(fork_sqs) >= 2:
            t1 = f"{piece_label(b_after_opp.piece_at(fork_sqs[0]))} on {sq_name(fork_sqs[0])}"
            t2 = f"{piece_label(b_after_opp.piece_at(fork_sqs[1]))} on {sq_name(fork_sqs[1])}"
            for fsq in fork_sqs[:2]:
                arrows.append([sq_name(opp_reply.to_square), sq_name(fsq), "amber"])
            return _pack(
                "allowed_fork",
                f"{cand_san} walks into {ref_san}, which simultaneously attacks your {t1} and {t2}!",
            )

        # Check if opponent's move rescues the exact piece user SHOULD have captured
        if board_before.is_capture(best_move) and opp_reply.from_square == best_move.to_square:
            rescued_p = board_before.piece_at(best_move.to_square)
            return _pack(
                "missed_free_capture",
                f"{cand_san} lets your opponent off the hook — they reply {ref_san}, escaping with their "
                f"vulnerable {piece_label(rescued_p)} from {sq_name(best_move.to_square)}!",
            )

    # 6. Missed Forced Checkmate Window
    if mate_before is not None and 0 < mate_before <= 4:
        return _pack(
            "missed_mate",
            f"{cand_san} misses a forcing checkmate sequence and gives your opponent breathing room with {ref_san or 'defense'}.",
        )

    # 7. Multi-Move Tactical Material Loss on Ply 4+ (Opponent's 2nd move: Check-then-Capture, Deflection, Trapped Piece)
    if net_mat_delta <= -2 and len(sim_moves) >= 4:
        for ply_i in range(3, len(sim_moves)):
            b_pre_ply = sim_boards[ply_i]
            mv_ply = sim_moves[ply_i]
            if b_pre_ply.turn == opp_color and b_pre_ply.is_capture(mv_ply):
                lost_p = b_pre_ply.piece_at(mv_ply.to_square)
                if lost_p and PIECE_VALUES.get(lost_p.piece_type, 0) >= 3:
                    win_san = b_pre_ply.san(mv_ply)
                    arrows.append([sq_name(mv_ply.from_square), sq_name(mv_ply.to_square), "amber"])
                    return _pack(
                        "multi_move_tactic",
                        f"{cand_san} fails to a 2-step tactic starting with {ref_san}, which forces a concession "
                        f"and wins your {piece_label(lost_p)} on {sq_name(mv_ply.to_square)} ({win_san}). Watch the animation!",
                    )

    # 8. Threw Away Winning Position Into Perpetual Check or Equal Draw!
    if cp_before >= 280 and -45 <= cp_after <= 45:
        opp_checks = sum(
            1 for i in range(1, len(sim_boards)) if sim_boards[i - 1].turn == opp_color and sim_boards[i].is_check()
        )
        if opp_checks >= 2:
            return _pack(
                "allowed_perpetual_check",
                f"{cand_san} leaves your King exposed to repeated checks starting with {ref_san}, letting your "
                f"opponent escape a lost game with a perpetual-check draw!",
            )
        return _pack(
            "missed_winning_shot",
            f"You had a decisive winning move available, whereas {cand_san} allows {ref_san} and lets your "
            f"opponent equalize the game completely.",
        )

    # 9. Passive Move Missing a Tactical Win (Position stays playable, but missed big gain)
    if cp_before >= 240 and cp_after >= -70:
        return _pack(
            "missed_winning_shot",
            f"{cand_san} doesn't hang anything immediately, but it misses a strong tactical opportunity and "
            f"gives your opponent time to consolidate with {ref_san or 'defense'}.",
        )

    # 10. King Exposure / Mating Attack Unleashed (Even before material falls within 4 plies)
    opp_checks_count = sum(
        1 for i in range(1, len(sim_boards)) if sim_boards[i - 1].turn == opp_color and sim_boards[i].is_check()
    )
    if opp_checks_count >= 1 and cp_after <= -180:
        return _pack(
            "king_safety_collapse",
            f"{cand_san} dangerously weakens your King safety — {ref_san} drags your King under direct fire "
            f"and gives your opponent a winning attack. Watch the animated continuation!",
        )

    # 11. Enemy Promotion / Passed-Pawn Breakthrough
    if opp_reply:
        opp_pushed_pawn = b_after.piece_at(opp_reply.from_square)
        if opp_reply.promotion or (
            opp_pushed_pawn
            and opp_pushed_pawn.piece_type == chess.PAWN
            and chess.square_rank(opp_reply.to_square) in ((0, 1) if opp_color == chess.BLACK else (6, 7))
        ):
            return _pack(
                "allowed_passed_pawn",
                f"{cand_san} fails to stop your opponent's passed pawn — {ref_san} races toward promotion!",
            )

    # 12. Concrete Positional / Structural Breakdown (Named opponent reply threat)
    if opp_reply:
        b_after_opp = b_after.copy()
        b_after_opp.push(opp_reply)
        opp_moved_p = b_after.piece_at(opp_reply.from_square)
        opp_to_s = sq_name(opp_reply.to_square)
        threatened_after = [
            f"{piece_label(tp)} on {sq_name(sq)}"
            for sq in b_after_opp.attacks(opp_reply.to_square)
            if (tp := b_after_opp.piece_at(sq))
            and tp.color == user_color
            and PIECE_VALUES.get(tp.piece_type, 0) >= 3
        ]
        if threatened_after:
            return _pack(
                "tactical_concession",
                f"{cand_san} lets your opponent's {piece_label(opp_moved_p)} jump to {opp_to_s} ({ref_san}), "
                f"creating unbearable pressure against your {', '.join(threatened_after[:2])}.",
            )
        return _pack(
            "tactical_concession",
            f"{cand_san} cedes critical control of {opp_to_s} — your opponent replies {ref_san} and takes over "
            f"the initiative. Step through the animated line below to see why your position unravels.",
        )

    return _pack("tactical_concession", f"{cand_san} drops your position significantly.")

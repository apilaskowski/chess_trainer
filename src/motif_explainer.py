"""Deterministic python-chess + Stockfish PV to plain-English coaching explainer.

Translates raw centipawn evaluations and principal variations into zero-hallucination,
human-readable explanations, Socratic hints, and color-coded visual board arrows.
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
    # Check at least two friendly blocking pawns/pieces in front of king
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
    # Sort King first, then highest value
    targets.sort(
        key=lambda s: (
            100 if (board_after_move.piece_at(s) and board_after_move.piece_at(s).piece_type == chess.KING) else 0,
            PIECE_VALUES.get(board_after_move.piece_at(s).piece_type, 0) if board_after_move.piece_at(s) else 0,
        ),
        reverse=True,
    )
    return targets


def explain_best_move(
    board_before: chess.Board,
    best_move: chess.Move,
    cp_before: int,
    mate_before: int | None,
    best_pv_uci: list[str],
) -> dict:
    """Explain why Stockfish's best move works, returning {tag, title, text, hint, arrows}."""
    user_color = board_before.turn
    opp_color = not user_color
    best_san = board_before.san(best_move)
    from_s = sq_name(best_move.from_square)
    to_s = sq_name(best_move.to_square)
    moved_piece = board_before.piece_at(best_move.from_square)
    moved_name = piece_label(moved_piece)

    b_after = board_before.copy()
    b_after.push(best_move)
    pv_sans = [best_san] + format_pv_san(b_after, best_pv_uci[1:], max_plies=3)
    pv_line = " ".join(pv_sans)

    arrows: list[list[str]] = [[from_s, to_s, "green"]]

    # 1. Delivers Checkmate or Forced Mate
    if b_after.is_checkmate():
        return {
            "tag": "checkmate",
            "title": "Immediate Checkmate",
            "text": f"{best_san} delivers immediate checkmate!",
            "hint": "Look closely at the enemy King — you have checkmate in 1 move!",
            "arrows": arrows,
            "pv_san": pv_sans,
        }
    if mate_before is not None and 0 < mate_before <= 4:
        return {
            "tag": "forced_mate",
            "title": f"Forced Mate in {mate_before}",
            "text": f"{best_san} launches an unstoppable checkmate sequence ({pv_line}).",
            "hint": f"Look for a forcing check against the enemy King — there is a forced mate in {mate_before}!",
            "arrows": arrows,
            "pv_san": pv_sans,
        }

    # 2. In Check: Capturing the Checking Piece!
    if board_before.is_check() and board_before.is_capture(best_move):
        cap_p = board_before.piece_at(best_move.to_square)
        cap_name = piece_label(cap_p)
        return {
            "tag": "capture_checker",
            "title": "Eliminate the Checking Piece",
            "text": (
                f"{best_san} directly captures the checking {cap_name} on {to_s}, solving the check while winning "
                f"material and keeping your pieces coordinated."
            ),
            "hint": "You are in check! Before moving your King, check whether one of your pieces can capture the attacker.",
            "arrows": arrows,
            "pv_san": pv_sans,
        }

    # 3. Castling to Safety
    if board_before.is_castling(best_move):
        return {
            "tag": "castle_safety",
            "title": "Castle to Safety & Connect Rooks",
            "text": (
                f"{best_san} tucks your King to safety, activates and connects your Rooks, and shuts down central "
                f"and back-rank tactics."
            ),
            "hint": "Your King is still in the center — how can you secure your King and activate a Rook in one move?",
            "arrows": arrows,
            "pv_san": pv_sans,
        }

    # 4. Winning Capture
    if board_before.is_capture(best_move):
        if board_before.is_en_passant(best_move):
            cap_name = "Pawn"
            cap_val = 1
        else:
            cap_p = board_before.piece_at(best_move.to_square)
            cap_name = piece_label(cap_p)
            cap_val = PIECE_VALUES.get(cap_p.piece_type, 1) if cap_p else 1
        mov_val = PIECE_VALUES.get(moved_piece.piece_type, 1) if moved_piece else 1
        opp_defended = board_before.is_attacked_by(opp_color, best_move.to_square)

        if not opp_defended and cap_val >= 3:
            return {
                "tag": "win_hanging_piece",
                "title": f"Win Undefended {cap_name}",
                "text": f"{best_san} captures the undefended {cap_name} on {to_s} cleanly ({pv_line}).",
                "hint": "Scan every enemy piece — your opponent left a piece completely undefended!",
                "arrows": arrows,
                "pv_san": pv_sans,
            }
        if cap_val > mov_val:
            return {
                "tag": "winning_exchange",
                "title": f"Win {cap_name} for {moved_name}",
                "text": f"{best_san} wins a higher-value {cap_name} on {to_s} using your {moved_name} ({pv_line}).",
                "hint": f"Look for a high-value enemy piece you can profitably capture!",
                "arrows": arrows,
                "pv_san": pv_sans,
            }
        return {
            "tag": "tactical_capture",
            "title": "Winning Tactical Capture",
            "text": f"{best_san} removes a key defender/attacker on {to_s} and keeps a clear advantage ({pv_line}).",
            "hint": "Check your available captures — one of them wins material or neutralizes your opponent's threat.",
            "arrows": arrows,
            "pv_san": pv_sans,
        }

    # 5. Creates a Fork / Double Attack
    fork_sqs = _detect_fork_targets(b_after, best_move.to_square, opp_color)
    if len(fork_sqs) >= 2:
        t1 = f"{piece_label(b_after.piece_at(fork_sqs[0]))} on {sq_name(fork_sqs[0])}"
        t2 = f"{piece_label(b_after.piece_at(fork_sqs[1]))} on {sq_name(fork_sqs[1])}"
        for fsq in fork_sqs[:2]:
            arrows.append([to_s, sq_name(fsq), "blue"])
        return {
            "tag": "create_fork",
            "title": "Double Attack / Fork",
            "text": f"{best_san} creates a double attack against the {t1} and {t2} ({pv_line}).",
            "hint": f"Look for a square where your {moved_name} can attack two enemy targets at once!",
            "arrows": arrows,
            "pv_san": pv_sans,
        }

    # 6. Pawn Promotion
    if best_move.promotion:
        promo_name = PIECE_NAMES.get(best_move.promotion, "Queen")
        return {
            "tag": "promotion",
            "title": f"Promote to {promo_name}",
            "text": f"{best_san} promotes your passed pawn directly into a {promo_name} ({pv_line}).",
            "hint": "Your passed pawn is ready to decide the game!",
            "arrows": arrows,
            "pv_san": pv_sans,
        }

    # 7. Defensive / Prophylactic / Developing Move
    if board_before.is_check():
        hint = "You are in check — find the safest square or block that keeps all your pieces protected."
        title = "Safe Check Evasion"
        text = f"{best_san} resolves the check safely without leaving any of your pieces or rooks hanging ({pv_line})."
    else:
        hint = (
            f"Think about piece coordination and threats — look for an active move with your {moved_name} "
            f"from {from_s} that keeps your position solid."
        )
        title = "Best Coordination & Defense"
        text = (
            f"{best_san} improves your {moved_name} while neutralizing your opponent's counterplay "
            f"(best continuation: {pv_line})."
        )
    return {
        "tag": "solid_improvement",
        "title": title,
        "text": text,
        "hint": hint,
        "arrows": arrows,
        "pv_san": pv_sans,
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
    """Explain WITHOUT spoiling best_move why candidate_move fails, returning {motif, why, arrows, refutation_uci, refutation_san, pv_san}."""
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

    arrows: list[list[str]] = []
    if opp_reply:
        arrows.append([sq_name(opp_reply.from_square), sq_name(opp_reply.to_square), "red"])

    # 1. Allowed Immediate or Forced Checkmate
    if opp_reply and mate_after is not None and -4 <= mate_after <= 0:
        b_after_opp = b_after.copy()
        b_after_opp.push(opp_reply)
        king_sq = b_after.king(user_color)
        king_s = sq_name(king_sq) if king_sq is not None else "your King"
        n_mate = max(1, abs(mate_after))
        if n_mate == 1 and _is_back_rank_mate(b_after_opp, user_color):
            return {
                "motif": "back_rank_mate",
                "why": (
                    f"{cand_san} walks straight into {ref_san} back-rank checkmate! Your King on {king_s} "
                    f"is trapped behind its own pawns with no escape square."
                ),
                "arrows": arrows,
                "refutation_uci": ref_uci,
                "refutation_san": ref_san,
                "pv_san": opp_pv_sans,
            }
        pv_str = " ".join(opp_pv_sans)
        return {
            "motif": f"allowed_mate_in_{n_mate}",
            "why": (
                f"{cand_san} allows immediate checkmate ({ref_san})!"
                if n_mate == 1
                else f"{cand_san} allows a forced checkmate in {n_mate} starting with {ref_san} ({pv_str})."
            ),
            "arrows": arrows,
            "refutation_uci": ref_uci,
            "refutation_san": ref_san,
            "pv_san": opp_pv_sans,
        }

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
        return {
            "motif": "reflex_check_evasion",
            "why": f"Stepping your King with {cand_san} is an automatic check reaction{extra}. Look at the piece giving check!",
            "arrows": arrows,
            "refutation_uci": ref_uci,
            "refutation_san": ref_san,
            "pv_san": opp_pv_sans,
        }

    # 3. Opponent Immediately Captures on the Square User Just Moved To (Direct Hang / Losing Trade)
    if opp_reply and b_after.is_capture(opp_reply) and opp_reply.to_square == candidate_move.to_square:
        att_p = b_after.piece_at(opp_reply.from_square)
        att_name = piece_label(att_p)
        att_s = sq_name(opp_reply.from_square)
        cap_val = PIECE_VALUES.get(moved_piece.piece_type, 1) if moved_piece else 1
        att_val = PIECE_VALUES.get(att_p.piece_type, 1) if att_p else 1
        defended_after = b_after.is_attacked_by(user_color, candidate_move.to_square)

        if not defended_after and cap_val >= 3:
            return {
                "motif": "moved_onto_attacked_square",
                "why": (
                    f"{cand_san} places your {moved_name} directly on {to_s}, which is watched by the enemy "
                    f"{att_name} on {att_s} — {ref_san} wins it for free."
                ),
                "arrows": arrows,
                "refutation_uci": ref_uci,
                "refutation_san": ref_san,
                "pv_san": opp_pv_sans,
            }
        if cap_val > att_val:
            return {
                "motif": "losing_trade",
                "why": (
                    f"{cand_san} puts your {moved_name} on {to_s}, where the enemy {att_name} on {att_s} "
                    f"captures it profitably with {ref_san}."
                ),
                "arrows": arrows,
                "refutation_uci": ref_uci,
                "refutation_san": ref_san,
                "pv_san": opp_pv_sans,
            }

    # 4. Opponent Immediately Captures ANOTHER Piece Left Hanging / Abandoned
    if opp_reply and b_after.is_capture(opp_reply) and opp_reply.to_square != candidate_move.to_square:
        lost_sq = opp_reply.to_square
        lost_p = b_after.piece_at(lost_sq)
        att_p = b_after.piece_at(opp_reply.from_square)
        lost_val = PIECE_VALUES.get(lost_p.piece_type, 1) if lost_p else 1
        att_val = PIECE_VALUES.get(att_p.piece_type, 1) if att_p else 1
        defended_after = b_after.is_attacked_by(user_color, lost_sq)
        defended_before = board_before.is_attacked_by(user_color, lost_sq)

        if lost_val >= 3 and (not defended_after or lost_val > att_val):
            lost_name = piece_label(lost_p)
            lost_s = sq_name(lost_sq)
            att_s = sq_name(opp_reply.from_square)
            if defended_before and not defended_after:
                return {
                    "motif": "abandoned_defense",
                    "why": (
                        f"{cand_san} abandons defense of your {lost_name} on {lost_s}, allowing {ref_san} "
                        f"from {att_s}."
                    ),
                    "arrows": arrows,
                    "refutation_uci": ref_uci,
                    "refutation_san": ref_san,
                    "pv_san": opp_pv_sans,
                }
            return {
                "motif": "left_piece_hanging",
                "why": (
                    f"{cand_san} ignores the threat to your {lost_name} on {lost_s} — your opponent plays "
                    f"{ref_san} (from {att_s}) and wins material."
                ),
                "arrows": arrows,
                "refutation_uci": ref_uci,
                "refutation_san": ref_san,
                "pv_san": opp_pv_sans,
            }

    # 5. Opponent Plays a Fork / Double Attack or Discovered Check
    if opp_reply:
        b_after_opp = b_after.copy()
        b_after_opp.push(opp_reply)
        fork_sqs = _detect_fork_targets(b_after_opp, opp_reply.to_square, user_color)
        if len(fork_sqs) >= 2:
            t1 = f"{piece_label(b_after_opp.piece_at(fork_sqs[0]))} on {sq_name(fork_sqs[0])}"
            t2 = f"{piece_label(b_after_opp.piece_at(fork_sqs[1]))} on {sq_name(fork_sqs[1])}"
            for fsq in fork_sqs[:2]:
                arrows.append([sq_name(opp_reply.to_square), sq_name(fsq), "amber"])
            return {
                "motif": "allowed_fork",
                "why": f"{cand_san} walks into {ref_san}, which simultaneously attacks your {t1} and {t2}!",
                "arrows": arrows,
                "refutation_uci": ref_uci,
                "refutation_san": ref_san,
                "pv_san": opp_pv_sans,
            }

        # Check if opponent's move rescues the exact piece user SHOULD have captured!
        if board_before.is_capture(best_move) and opp_reply.from_square == best_move.to_square:
            rescued_p = board_before.piece_at(best_move.to_square)
            return {
                "motif": "missed_free_capture",
                "why": (
                    f"{cand_san} lets your opponent off the hook — they reply {ref_san}, rescuing their "
                    f"vulnerable {piece_label(rescued_p)} from {sq_name(best_move.to_square)}!"
                ),
                "arrows": arrows,
                "refutation_uci": ref_uci,
                "refutation_san": ref_san,
                "pv_san": opp_pv_sans,
            }

    # 6. Missed Forced Checkmate Window
    if mate_before is not None and 0 < mate_before <= 4:
        return {
            "motif": "missed_mate",
            "why": (
                f"{cand_san} misses a forcing checkmate opportunity, allowing your opponent to defend "
                f"with {ref_san or 'counterplay'}."
            ),
            "arrows": arrows,
            "refutation_uci": ref_uci,
            "refutation_san": ref_san,
            "pv_san": opp_pv_sans,
        }

    # 7. Multi-move tactical refutation (e.g. check + capture on ply 3)
    if len(opp_pv_uci) >= 3:
        b_sim = b_after.copy()
        for idx, u in enumerate(opp_pv_uci[:3]):
            mv = chess.Move.from_uci(u)
            if mv not in b_sim.legal_moves:
                break
            if idx == 2 and b_sim.is_capture(mv):
                lost_p = b_sim.piece_at(mv.to_square)
                if lost_p and PIECE_VALUES.get(lost_p.piece_type, 0) >= 3:
                    arrows.append([sq_name(mv.from_square), sq_name(mv.to_square), "amber"])
                    pv_str = " ".join(opp_pv_sans[:3])
                    return {
                        "motif": "multi_move_tactic",
                        "why": (
                            f"{cand_san} allows the tactical sequence {pv_str}, winning your "
                            f"{piece_label(lost_p)} on {sq_name(mv.to_square)}."
                        ),
                        "arrows": arrows,
                        "refutation_uci": ref_uci,
                        "refutation_san": ref_san,
                        "pv_san": opp_pv_sans,
                    }
            b_sim.push(mv)

    pv_str = " ".join(opp_pv_sans) if opp_pv_sans else (ref_san or "")
    return {
        "motif": "positional_or_tactical_collapse",
        "why": (
            f"{cand_san} surrenders your advantage and gives your opponent strong counterplay "
            f"with {pv_str}."
            if pv_str
            else f"{cand_san} drops your position significantly."
        ),
        "arrows": arrows,
        "refutation_uci": ref_uci,
        "refutation_san": ref_san,
        "pv_san": opp_pv_sans,
    }

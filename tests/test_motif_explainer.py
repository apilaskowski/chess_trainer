"""Unit tests for v2 deterministic motif explanations, animated steps, arrows, and 2-stage hints."""

from __future__ import annotations

import unittest
import chess

from src.motif_explainer import explain_bad_candidate, explain_best_move


class TestMotifExplainer(unittest.TestCase):
    def test_reflex_check_evasion_vs_capture_checker(self) -> None:
        # Game 190277505578 @ 18W: Black just played 17...Bxc3+, Qc2 can capture Bxc3!
        fen = "r2q1rk1/2p2pp1/1p2p2p/1P1pB3/3P4/2b1P2P/2Q2PP1/R3K2R w KQ - 0 18"
        board = chess.Board(fen)
        best_mv = chess.Move.from_uci("c2c3")
        bad_mv = chess.Move.from_uci("e1e2")

        good = explain_best_move(board, best_mv, 606, None, ["c2c3", "c7c5"])
        self.assertEqual(good["tag"], "capture_checker")
        self.assertIn("Qxc3", good["text"])
        self.assertEqual(len(good["hints"]), 2)
        self.assertNotIn("Qxc3", good["hints"][0])
        self.assertNotIn("Queen", good["hints"][0])
        self.assertNotIn("c2", good["hints"][0])

        bad = explain_bad_candidate(
            board_before=board,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=606,
            cp_after=-702,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["c3a1", "h1a1", "a8a1"],
        )
        self.assertEqual(bad["motif"], "reflex_check_evasion")
        self.assertEqual(bad["refutation_san"], "Bxa1")
        self.assertIn(["c3", "a1", "red"], bad["arrows"])
        self.assertNotIn("Qxc3", bad["why"])
        self.assertGreaterEqual(len(bad["steps"]), 2)

    def test_back_rank_checkmate_and_connect_rooks(self) -> None:
        # Game 190257129234 @ 18W: 18. Be3! connects Rooks vs 18. Nxd6?? walking into 18...Rxe1#
        fen = "r2qrk2/1bp2ppp/p2b2n1/1p1P4/4N3/P1N5/1PQ2PPP/R1B1R1K1 w - - 9 18"
        board = chess.Board(fen)
        best_mv = chess.Move.from_uci("c1e3")
        bad_mv = chess.Move.from_uci("e4d6")

        good = explain_best_move(board, best_mv, 14, None, ["c1e3", "f8g8"])
        self.assertEqual(good["tag"], "connect_rooks")
        self.assertIn("Rooks connect", good["text"])
        self.assertNotIn("Bishop", good["hints"][0])
        self.assertNotIn("c1", good["hints"][0])

        bad = explain_bad_candidate(
            board_before=board,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=14,
            cp_after=-10000,
            mate_before=None,
            mate_after=-1,
            opp_pv_uci=["e8e1"],
        )
        self.assertEqual(bad["motif"], "back_rank_mate")
        self.assertIn("back-rank checkmate", bad["why"])
        self.assertIn("Rxe1#", bad["why"])
        self.assertIn(["e8", "e1", "red"], bad["arrows"])

    def test_allowed_pin_detection_with_animated_steps(self) -> None:
        # Game 190083662856 @ 22W: 22. gxh3?? opens g-file for 22...Rag8! pinning Qg3 to Kg1
        fen = "r6r/1p1k4/p1n1p3/5p1q/3P1B2/4P1Qp/PPP2PP1/R4RK1 w - - 2 22"
        board = chess.Board(fen)
        best_mv = chess.Move.from_uci("g3h3")
        bad_mv = chess.Move.from_uci("g2h3")

        bad = explain_bad_candidate(
            board_before=board,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=140,
            cp_after=-666,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["a8g8", "d4d5", "g8g3"],
        )
        self.assertEqual(bad["motif"], "allowed_pin")
        self.assertIn("pins your Queen on g3", bad["why"])
        self.assertEqual(len(bad["steps"]), 4)
        self.assertIn("pinning your Queen on g3", bad["steps"][1]["c"])

    def test_moved_onto_attacked_square(self) -> None:
        # Game 190535513170 @ 34B: 34...Nxa2+?? captured by White's Rook on d2
        fen = "5r2/4k2p/p3b1p1/2p1P3/1n6/1PK5/P2R2PP/4R3 b - - 1 34"
        board = chess.Board(fen)
        best_mv = chess.Move.from_uci("f8f5")
        bad_mv = chess.Move.from_uci("b4a2")

        bad = explain_bad_candidate(
            board_before=board,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=212,
            cp_after=-444,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["d2a2", "f8a8"],
        )
        self.assertEqual(bad["motif"], "moved_onto_attacked_square")
        self.assertIn("Rook on d2", bad["why"])
        self.assertIn(["d2", "a2", "red"], bad["arrows"])

    def test_castling_best_and_left_rook_hanging(self) -> None:
        # Game 190214816282 @ 18B: 18...O-O! vs 18...Qd4?? allowing 19. Qxa8+
        fen = "r3k2r/p3bppp/4b3/2p5/4QB2/8/PqPN1PPP/R3R1K1 b kq - 1 18"
        board = chess.Board(fen)
        best_mv = chess.Move.from_uci("e8g8")
        bad_mv = chess.Move.from_uci("b2d4")

        good = explain_best_move(board, best_mv, 10, None, ["e8g8", "f4e5"])
        self.assertEqual(good["tag"], "castle_safety")
        self.assertIn("O-O", good["text"])

        bad = explain_bad_candidate(
            board_before=board,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=10,
            cp_after=-838,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["e4a8", "e7d8"],
        )
        self.assertIn(bad["motif"], {"left_piece_hanging", "abandoned_defense"})
        self.assertIn("Rook on a8", bad["why"])
        self.assertIn(["e4", "a8", "red"], bad["arrows"])

    def test_allowed_knight_fork_emits_fork_arrows(self) -> None:
        board = chess.Board("4k3/8/8/4n3/8/6P1/3Q1P1P/6K1 w - - 0 1")
        best_mv = chess.Move.from_uci("g1g2")
        bad_mv = chess.Move.from_uci("h2h3")

        bad = explain_bad_candidate(
            board_before=board,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=300,
            cp_after=-500,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["e5f3", "g1g2", "f3d2"],
        )
        self.assertEqual(bad["motif"], "allowed_fork")
        self.assertIn("Nf3+", bad["why"])
        self.assertTrue(any(a[2] == "amber" for a in bad["arrows"]))

    def test_pinned_defender_on_other_square_and_stage1_threat_hint_no_leak(self) -> None:
        # 1) Pinned e6 pawn cannot recapture on f5 because Re1 pins e6 to Ke8
        board_pin_def = chess.Board("r2qk2r/ppp3pp/4p3/5n2/8/3P4/PPP2PPP/R3R1K1 b kq - 0 12")
        best_mv = chess.Move.from_uci("e8f7")
        bad_mv = chess.Move.from_uci("a7a6")
        bad = explain_bad_candidate(
            board_before=board_pin_def,
            candidate_move=bad_mv,
            best_move=best_mv,
            cp_before=-20,
            cp_after=-450,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["e1e6", "f7e6"],  # Or bishop capture on f5 when bishop present
        )
        self.assertNotIn("2-step tactic starting with Rxe6", bad["why"])

        board_bxf5 = chess.Board("r2qk2r/ppp3pp/4p3/5n2/8/2PB4/PP3PPP/R1B1R1K1 b kq - 0 12")
        bad2 = explain_bad_candidate(
            board_before=board_bxf5,
            candidate_move=chess.Move.from_uci("a7a6"),
            best_move=chess.Move.from_uci("e8g8"),
            cp_before=-10,
            cp_after=-420,
            mate_before=None,
            mate_after=None,
            opp_pv_uci=["d3f5", "d8f6"],
        )
        self.assertEqual(bad2["motif"], "pinned_defender_tactic")
        self.assertIn("PINNED to your King", bad2["why"])

        # 2) Stage-1 hint when threatened piece must move must NOT leak piece or origin square
        board_threat = chess.Board("6k1/R7/8/8/8/8/r7/6K1 w - - 0 1")
        good = explain_best_move(
            board_before=board_threat,
            best_move=chess.Move.from_uci("a7a5"),
            cp_before=0,
            mate_before=None,
            best_pv_uci=["a7a5", "a2b2"],
            opp_threat={
                "kind": "capture",
                "san": "Rxa7",
                "from_sq": "a2",
                "to_sq": "a7",
                "target_sq": chess.A7,
                "target_sq_name": "a7",
                "piece_name": "Rook",
            },
        )
        self.assertNotIn("a7", good["hints"][0].lower())
        self.assertNotIn("rook", good["hints"][0].lower())

    def test_doubled_slider_pin_picks_nearest_attacker(self) -> None:
        # Black Qg6 pinned to Kg8 by White Rg3 (backed by Rg1) after White plays a2a3
        b_prev = chess.Board("6k1/8/6q1/8/8/6R1/P7/6R1 w - - 0 1")
        mv = chess.Move.from_uci("a2a3")
        b_curr = b_prev.copy()
        b_curr.push(mv)
        from src.motif_explainer import _detect_pin_against

        b_unpinned = chess.Board("6k1/8/6q1/6P1/8/6R1/8/6R1 w - - 0 1")
        mv_open = chess.Move.from_uci("g5f6")  # pretend capture opened g-file
        b_unpinned_prev = chess.Board("6k1/8/5pq1/6P1/8/6R1/8/6R1 w - - 0 1")
        b_opened = b_unpinned_prev.copy()
        b_opened.push(mv_open)
        hit = _detect_pin_against(b_unpinned_prev, b_opened, mv_open, chess.BLACK)
        self.assertIsNotNone(hit)
        self.assertEqual(chess.square_name(hit["pinner_sq"]), "g3")


if __name__ == "__main__":
    unittest.main()

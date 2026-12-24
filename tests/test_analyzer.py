"""Offline unit tests for game metadata parsing, habit KPIs, and puzzle ranking."""

from __future__ import annotations

import unittest

from src.analyzer import (
    clean_opening_family,
    compute_coaching_kpis,
    parse_game_metadata,
    parse_time_control,
    rank_and_select_puzzles,
)

SAMPLE_RAPID_PGN_CASTLED = """[Event "Live Chess"]
[Site "Chess.com"]
[Date "2026.12.23"]
[White "apilaskowski"]
[Black "opp1"]
[Result "1-0"]
[ECOUrl "https://www.chess.com/openings/Queens-Gambit-Declined-3.Nc3-Nf6"]
[TimeControl "600"]

1. d4 {[%clk 0:09:58.0]} 1... d5 {[%clk 0:09:57.0]} 2. c4 {[%clk 0:09:50.0]} 2... e6 {[%clk 0:09:50.0]}
3. Nf3 {[%clk 0:09:40.0]} 3... Nf6 {[%clk 0:09:45.0]} 4. e3 {[%clk 0:09:30.0]} 4... Be7 {[%clk 0:09:40.0]}
5. Bd3 {[%clk 0:09:20.0]} 5... O-O {[%clk 0:09:35.0]} 6. O-O {[%clk 0:09:10.0]} 6... c6 {[%clk 0:09:30.0]} 1-0
"""

SAMPLE_RAPID_LOSS_UNCASTLED = """[Event "Live Chess"]
[Site "Chess.com"]
[Date "2026.12.22"]
[White "opp2"]
[Black "apilaskowski"]
[Result "1-0"]
[ECOUrl "https://www.chess.com/openings/Scotch-Game-4.Nxd4"]
[TimeControl "600"]

1. e4 {[%clk 0:09:59.0]} 1... e5 {[%clk 0:09:58.0]} 2. Nf3 {[%clk 0:09:55.0]} 2... Nc6 {[%clk 0:09:56.0]}
3. d4 {[%clk 0:09:50.0]} 3... exd4 {[%clk 0:09:54.5]} 4. Nxd4 {[%clk 0:09:48.0]} 4... Bc5 {[%clk 0:09:53.0]}
5. Be3 {[%clk 0:09:40.0]} 5... Qf6 {[%clk 0:09:51.0]} 6. c3 {[%clk 0:09:35.0]} 6... Nge7 {[%clk 0:09:49.5]}
7. Bc4 {[%clk 0:09:30.0]} 7... d6 {[%clk 0:09:48.0]} 8. O-O {[%clk 0:09:25.0]} 8... Ne5 {[%clk 0:09:46.0]}
9. Bb3 {[%clk 0:09:20.0]} 9... Bg4 {[%clk 0:09:44.0]} 10. f3 {[%clk 0:09:15.0]} 10... Bd7 {[%clk 0:09:42.0]}
11. Nd2 {[%clk 0:09:10.0]} 11... h6 {[%clk 0:09:40.0]} 12. Nc4 {[%clk 0:09:05.0]} 12... Nxc4 {[%clk 0:09:38.0]}
13. Bxc4 {[%clk 0:09:00.0]} 13... Nc6 {[%clk 0:09:36.0]} 14. Qd2 {[%clk 0:08:55.0]} 14... Nxd4 {[%clk 0:09:34.0]}
15. cxd4 {[%clk 0:08:50.0]} 15... Bb6 {[%clk 0:09:32.0]} 1-0
"""


class TestAnalyzer(unittest.TestCase):
    def test_parse_time_control(self) -> None:
        self.assertEqual(parse_time_control("600"), (600.0, 0.0))
        self.assertEqual(parse_time_control("180+2"), (180.0, 2.0))
        self.assertEqual(parse_time_control("1/86400"), (86400.0, 0.0))

    def test_clean_opening_family(self) -> None:
        self.assertEqual(
            clean_opening_family("https://www.chess.com/openings/Queens-Gambit-Declined-3.Nc3-Nf6"),
            "Queens Gambit Declined",
        )
        self.assertEqual(
            clean_opening_family("https://www.chess.com/openings/Scotch-Game-4.Nxd4-Bc5"),
            "Scotch Game",
        )

    def test_parse_game_and_compute_kpis(self) -> None:
        g1 = {
            "url": "https://www.chess.com/game/live/1",
            "end_time": 1798000000,
            "time_class": "rapid",
            "time_control": "600",
            "rules": "chess",
            "pgn": SAMPLE_RAPID_PGN_CASTLED,
            "white": {"username": "apilaskowski", "rating": 990, "result": "win"},
            "black": {"username": "opp1", "rating": 985, "result": "resigned"},
        }
        g2 = {
            "url": "https://www.chess.com/game/live/2",
            "end_time": 1798005000,
            "time_class": "rapid",
            "time_control": "600",
            "rules": "chess",
            "pgn": SAMPLE_RAPID_LOSS_UNCASTLED,
            "white": {"username": "opp2", "rating": 995, "result": "win"},
            "black": {"username": "apilaskowski", "rating": 982, "result": "resigned"},
        }

        m1 = parse_game_metadata(g1)
        self.assertIsNotNone(m1)
        self.assertEqual(m1["castled_move"], 6)
        self.assertEqual(m1["bucket"], "win")

        m2 = parse_game_metadata(g2)
        self.assertIsNotNone(m2)
        self.assertIsNone(m2["castled_move"])
        self.assertEqual(m2["final_clock"], 572.0)

        kpis = compute_coaching_kpis([g1, g2], {"chess_rapid": {"last": {"rating": 982}, "best": {"rating": 1034}}})
        self.assertEqual(kpis["total_games"], 2)
        habits_by_id = {h["id"]: h for h in kpis["habits"]}
        self.assertEqual(habits_by_id["rapid_loss_median_clock_sec"]["rolling"], 572.0)
        self.assertEqual(habits_by_id["uncastled_rate_pct"]["rolling"], 100.0)

    def test_rank_and_select_puzzles_prefers_rapid(self) -> None:
        p_blitz = {"id": "b1", "time_class": "blitz", "end_ts": 1798000000, "wp_drop": 70.0}
        p_rapid = {"id": "r1", "time_class": "rapid", "end_ts": 1797000000, "wp_drop": 40.0}
        ranked = rank_and_select_puzzles([p_blitz, p_rapid], limit=2)
        self.assertEqual(ranked[0]["id"], "r1")


if __name__ == "__main__":
    unittest.main()

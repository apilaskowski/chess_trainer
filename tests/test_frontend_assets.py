"""Contract and integrity tests for v2 public/data.json, zero-spoiler hints, animated steps, and PWA assets."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import chess

from src.analyzer import compute_puzzle_tags
from src.config import BLUNDER_WP_DROP_MIN

ROOT_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT_DIR / "public"


class TestFrontendAssets(unittest.TestCase):
    def test_required_pwa_files_exist(self) -> None:
        required = [
            "index.html",
            "style.css",
            "chess_rules.js",
            "board.js",
            "app.js",
            "manifest.json",
            "sw.js",
            "icon.svg",
            "data.json",
        ]
        for fname in required:
            path = PUBLIC_DIR / fname
            self.assertTrue(path.is_file(), f"Missing required public asset: {fname}")
            self.assertGreater(path.stat().st_size, 50, f"Asset suspiciously empty: {fname}")

    def test_index_html_hooks(self) -> None:
        html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
        for hook in [
            'id="think-gate-toggle"',
            'id="board-stage"',
            'id="coach-body"',
            'id="habits-grid"',
            'chess_rules.js',
            'board.js',
            'app.js',
        ]:
            self.assertIn(hook, html)

    def test_pwa_caching_animation_and_interaction_regressions(self) -> None:
        sw_js = (PUBLIC_DIR / "sw.js").read_text(encoding="utf-8")
        self.assertIn("DATA_CACHE_KEY = './data.json'", sw_js)
        self.assertIn("if (!resp.ok)", sw_js)
        self.assertIn("c.put(DATA_CACHE_KEY, clone)", sw_js)
        self.assertIn("c.match(DATA_CACHE_KEY)", sw_js)

        board_js = (PUBLIC_DIR / "board.js").read_text(encoding="utf-8")
        self.assertIn("pointercancel", board_js)
        self.assertIn("_clearDragGhost", board_js)
        self.assertIn("e.isPrimary", board_js)
        self.assertIn("animateFromTo", board_js)

        app_js = (PUBLIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("clearGateTimer()", app_js)
        self.assertIn("snapBoardToPuzzleTarget", app_js)
        self.assertIn("solvedWithUci", app_js)
        self.assertIn("startLineAutoPlay", app_js)
        self.assertIn("btn-show-hint-2", app_js)
        self.assertNotIn("data.json?t=", app_js)

    def test_published_data_json_contract_steps_and_zero_spoiler_hints(self) -> None:
        data = json.loads((PUBLIC_DIR / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("schema_version"), 2)
        self.assertEqual(data["player"]["username"].lower(), "apilaskowski")

        kpis = data["kpis"]
        self.assertGreater(kpis["total_games"], 1000)
        self.assertEqual(len(kpis["habits"]), 4)

        puzzles = data["puzzles"]
        self.assertGreaterEqual(len(puzzles), 50)

        for pz in puzzles:
            board = chess.Board(pz["fen"])
            legal_ucis = {m.uci() for m in board.legal_moves}
            cand_ucis = set(pz["candidates"].keys())
            self.assertEqual(
                legal_ucis,
                cand_ucis,
                f"Puzzle {pz['id']} candidate set does not match python-chess legal_moves!",
            )
            self.assertIn(pz["best_uci"], pz["candidates"])
            best_cand = pz["candidates"][pz["best_uci"]]
            self.assertTrue(best_cand["ok"])
            self.assertEqual(pz["solution"]["text"], best_cand["why"])
            self.assertEqual(pz["solution"]["pv_san"], best_cand["pv"])

            # Verify 2-stage hints & Stage-1 strict zero-spoiler invariant (no origin/dest square or move leak)
            hints = pz["solution"].get("hints", [])
            self.assertEqual(len(hints), 2, f"Puzzle {pz['id']} missing 2-stage hints")
            from_sq = pz["best_uci"][:2]
            to_sq = pz["best_uci"][2:4]
            self.assertIsNone(
                re.search(rf"\b{from_sq}\b", hints[0], re.IGNORECASE),
                f"Stage-1 hint leaked origin square {from_sq} on {pz['id']}: {hints[0]}",
            )
            self.assertIsNone(
                re.search(rf"\b{to_sq}\b", hints[0], re.IGNORECASE),
                f"Stage-1 hint leaked destination square {to_sq} on {pz['id']}: {hints[0]}",
            )
            self.assertNotIn(pz["best_san"], hints[0], f"Stage-1 hint spoiled best_san on {pz['id']}")
            self.assertNotIn(pz["best_san"], hints[1], f"Stage-2 hint spoiled destination move on {pz['id']}")

            # Verify tags are freshly derived from v2 motif/solution_tag & wp_drop meets minimum
            expected_tags = compute_puzzle_tags(
                time_class=pz["time_class"],
                is_fast=bool(pz["fast_blunder"]),
                missed_gift=bool(pz["missed_opp_blunder"]),
                in_check=bool(pz["in_check"]),
                motif=pz["motif"],
                uncastled_late=bool(pz["uncastled"]),
                fullmove=int(pz["fullmove"]),
                solution_tag=pz["solution"]["tag"],
                opening_fam=pz["opening"],
            )
            self.assertEqual(pz["tags"], expected_tags, f"Stale filter tags on {pz['id']}")
            self.assertGreaterEqual(pz["wp_drop"], BLUNDER_WP_DROP_MIN - 4.0, f"Low wp_drop on {pz['id']}")
            self.assertNotIn("pvu", best_cand, f"Unused pvu key present on {pz['id']}")

            # Verify legal step-by-step animation timeline on best move and played game blunder
            for u_check in (pz["best_uci"], pz["played_uci"]):
                steps = pz["candidates"][u_check].get("steps", [])
                self.assertGreaterEqual(len(steps), 1, f"Missing animated steps on {pz['id']} {u_check}")
                b_sim = board.copy()
                for st in steps:
                    mv = chess.Move.from_uci(st["u"])
                    self.assertIn(mv, b_sim.legal_moves, f"Illegal animated step {st['u']} in {pz['id']}")
                    self.assertTrue(st["c"], f"Empty step caption in {pz['id']}")
                    b_sim.push(mv)

            self.assertIn(pz["played_uci"], pz["candidates"])
            self.assertFalse(pz["candidates"][pz["played_uci"]]["ok"])


if __name__ == "__main__":
    unittest.main()

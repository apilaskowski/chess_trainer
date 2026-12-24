"""Contract and integrity tests for public/data.json and PWA frontend assets."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import chess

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

    def test_pwa_caching_and_interaction_regressions(self) -> None:
        sw_js = (PUBLIC_DIR / "sw.js").read_text(encoding="utf-8")
        self.assertIn("DATA_CACHE_KEY = './data.json'", sw_js)
        self.assertIn("if (!resp.ok)", sw_js)
        self.assertIn("c.put(DATA_CACHE_KEY, clone)", sw_js)
        self.assertIn("c.match(DATA_CACHE_KEY)", sw_js)

        board_js = (PUBLIC_DIR / "board.js").read_text(encoding="utf-8")
        self.assertIn("pointercancel", board_js)
        self.assertIn("_clearDragGhost", board_js)
        self.assertIn("e.isPrimary", board_js)

        app_js = (PUBLIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("clearGateTimer()", app_js)
        self.assertIn("snapBoardToPuzzleTarget", app_js)
        self.assertIn("solvedWithUci", app_js)
        self.assertNotIn("data.json?t=", app_js)

    def test_published_data_json_contract_and_complete_candidates(self) -> None:
        data = json.loads((PUBLIC_DIR / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("schema_version"), 1)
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
            # Every FIDE-legal move in the puzzle FEN must have a pre-computed interactive entry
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
            self.assertIn(pz["played_uci"], pz["candidates"])
            self.assertFalse(pz["candidates"][pz["played_uci"]]["ok"])
            self.assertTrue(pz["solution"]["text"])
            self.assertTrue(pz["solution"]["hint"])


if __name__ == "__main__":
    unittest.main()

# Chess Trainer (My Blunder Dojo) — Agent Guidelines & System Invariants

This document defines architecture invariants, coaching rules, and mandatory execution boundaries for AI agents working in `chess_trainer`.

---

## 1. Architectural & Pedagogical Invariants

1. **Zero-Server Static Deployment (`public/`)**:
   - The live app runs 100% statically on GitHub Pages (`gh-pages` branch published from `./public`).
   - Do not introduce external runtime servers, paid databases, or unpinned third-party JS CDN dependencies that could break offline PWA loading.
2. **100% FIDE-Legal Candidate Coverage, Animated Steps & Two-Stage Zero-Spoiler Hints (`public/data.json`, Schema v2)**:
   - Every puzzle in `public/data.json` must contain a pre-evaluated `candidates` entry for **every legal move** in `chess.Board(puzzle["fen"]).legal_moves` (enforced by `tests/test_frontend_assets.py`), complete with legal multi-ply `steps` (`[{"u", "s", "c", "a"}, ...]`) for step-by-step board animation.
   - Wrong-move explanations (`candidates[u]["why"]` where `ok == False`) must remain zero-spoiler.
   - Every puzzle `solution["hints"]` must provide a 2-stage Socratic ladder `[hint_stage_1, hint_stage_2]`: **Stage 1 (`hints[0]`)** focuses strictly on opponent threats and board concepts (never naming `best_san`, the moving piece, or `from <square>`), and **Stage 2 (`hints[1]`)** nudges the piece type and goal without revealing the destination square.
3. **Deterministic Zero-Hallucination Explanations (`src/motif_explainer.py`)**:
   - Every move explanation and visual arrow (`red`, `green`, `amber`, `blue`) must derive deterministically from `python-chess` board geometry and Stockfish's principal variation (`PV`). Never emit unverified or illegal SAN moves.
4. **Offline Deterministic Unit Tests (`tests/`)**:
   - `python -m unittest discover -s tests -v` must run completely offline with zero live HTTP calls to `api.chess.com`.

---

## 2. Mandatory Execution Boundaries & Git Workflow

1. **Docker Sandbox Runner**:
   - Never run shell commands, Python scripts, Stockfish, or Git commands directly on the host. Always prefix with `sandbox-run` (using a virtualenv with `chess` installed):
     ```bash
     sandbox-run python3 -m unittest discover -s tests -v
     sandbox-run python3 src/build_site.py
     ```
2. **Git & GitHub Identity**:
   - Authenticate strictly as `apilaskowski-agent` via `/run/agent-git/id_ed25519`:
     ```bash
     export GIT_SSH_COMMAND="ssh -i /run/agent-git/id_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/run/agent-git/known_hosts"
     ```
   - Never push directly to `main` or use personal host SSH keys.
3. **Branch & PR Hygiene**:
   - Always `git fetch origin main` and verify prior PRs/branches are merged or closed before starting new work.
   - Branch off updated `main` (`feature/*`, `fix/*`, `refactor/*`), open a Pull Request targeting `main`, and **always assign `@apilaskowski`**.
   - Whenever addressing PR review comments, always reply explicitly on the PR explaining the changes made.

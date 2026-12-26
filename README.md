# ♞ Chess Trainer — My Blunder Dojo

[![Sync Chess.com Games and Deploy Blunder Dojo](https://github.com/apilaskowski/chess_trainer/actions/workflows/sync-and-deploy.yml/badge.svg)](https://github.com/apilaskowski/chess_trainer/actions/workflows/sync-and-deploy.yml)
[![Live App](https://img.shields.io/badge/Live_PWA-GitHub_Pages-2563eb?style=flat&logo=github)](https://apilaskowski.github.io/chess_trainer/)

A zero-server, interactive personal chess trainer connected to **`apilaskowski`'s Chess.com** game archive. Instead of generic puzzles, it turns your own costly middlegame, check-evasion, king-safety, and opening blunders into an interactive Dojo that **makes you think first** and **explains in plain English *why* each candidate move fails or succeeds**.

🔗 **Live Web App / Mobile PWA**: [https://apilaskowski.github.io/chess_trainer/](https://apilaskowski.github.io/chess_trainer/)  
📋 **Baseline Coaching Diagnosis & 4-Week Plan**: [docs/IMPROVEMENT_PLAN.md](docs/IMPROVEMENT_PLAN.md)

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Source["1. Public Game Archive"]
        A["Chess.com Published-Data API\n(api.chess.com/pub/player/apilaskowski)"]
    end

    subgraph CI["2. GitHub Actions Pipeline (Every 6h & On-Push)"]
        B["Incremental Archive Sync\n(src/chesscom_client.py)"]
        C["Stockfish Ply-by-Ply Blunder Scanner\n(src/analyzer.py)"]
        D["Full Legal-Move Candidate Evaluator\n& Deterministic Motif Explainer\n(src/motif_explainer.py)"]
        E["Rolling Habit & Opening Leak KPIs\n(Rapid <3s %, Loss Clock, Castling %, Black %)"]
        A --> B --> C --> D
        B --> E
        D & E --> F["Emit Static Payload (public/data.json)"]
    end

    subgraph PWA["3. Zero-Server Static PWA (GitHub Pages)"]
        F --> G["Deploy ./public to gh-pages"]
        G --> H["📱 Interactive SVG Board + 5s Think Gate\n+ Live Refutations + Spaced Repetition"]
    end
```

---

## ✨ Key Training Features

- **5-Second "Think Gate" (Toggleable):** Gently locks piece input for 5 seconds when a puzzle loads while reminding you to scan *1) What changed? • 2) Checks & Captures • 3) Target-square & back-rank safety* — retraining `< 3s` Bullet autopilot reflexes in Rapid.
- **Interactive Animated Move-by-Move Breakdown (`steps`):** Every explanation (wrong-move refutations, best-move continuations, your original game blunder, and any "What-If" candidate) automatically animates the 2–5 ply sequence step-by-step on the board with smooth piece gliding, synchronized per-move arrows, clickable move pills, `⏮ ◀ ▶` controls, and plain-English step captions — so you never have to translate algebraic notation in your head.
- **Deep Threat & Exchange Explanations (`src/motif_explainer.py`):** Uses Stockfish null-move threat probing and multi-ply exchange tracking to explain *non-obvious* moves — including opponent threats stopped (back-rank mates, threatened/outnumbered pieces, incoming forks/pins), pins & skewers created along opened files, pinned defenders, king-exposure attacks, perpetual-check throws, tempo attacks, and connecting back-rank Rooks.
- **Two-Stage Non-Spoiling Hints:** **Hint 1** focuses strictly on board threats and tactical concepts (never naming which piece to move or its square); **Hint 2** (optional second tap) nudges the piece type and goal without revealing the destination square.
- **Targeted Weakness Filters & Spaced Repetition:** Filter by *Priority Queue (Anki SRS)*, *Fast Reflex (`<5s`)*, *Missed Opponent Gift*, *King & Mate Danger*, *Hangs & Tactics*, *Opening Leaks*, or *Rapid Only*. Mastery and streak state persist privately in `localStorage`.
- **Rolling Habit & Opening KPIs Tab:** Tracks your 4 core improvement targets (*Rapid moves `<3s`*, *Median clock left in Rapid losses*, *Uncastled game rate*, and *Black win rate*) across a rolling recent window vs. your all-time baseline.

---

## 📂 Repository Structure

```text
chess_trainer/
├── .github/workflows/
│   └── sync-and-deploy.yml     # CI/CD: Unit tests + 6h Stockfish sync + gh-pages deploy
├── cache/
│   └── analyzed_games.json     # Incremental Stockfish puzzle cache keyed by Chess.com game URL
├── docs/
│   └── IMPROVEMENT_PLAN.md     # Baseline statistical & Stockfish 19 coaching report
├── public/                     # Zero-dependency static PWA published to GitHub Pages
│   ├── index.html              # Dojo & Habit KPIs responsive markup
│   ├── style.css               # High-contrast light theme + tournament green board styling
│   ├── chess_rules.js          # Pure-JS FEN parser & UCI move applicator (castling, EP, promo)
│   ├── board.js                # High-DPI interactive SVG Staunton board + tactical arrow overlay
│   ├── app.js                  # Think Gate, refutation playout, What-If explorer, Anki SRS
│   ├── manifest.json           # Mobile home-screen PWA manifest
│   ├── sw.js                   # Service worker (offline shell + network-first data.json)
│   ├── icon.svg                # Vector app icon
│   └── data.json               # Pre-computed personal puzzles, candidate refutations, and KPIs
├── src/                        # Python + Stockfish analytics & puzzle pipeline
│   ├── config.py               # Username, thresholds, and habit targets
│   ├── chesscom_client.py      # Polite Chess.com API fetcher with monthly archive caching
│   ├── motif_explainer.py      # Deterministic PV -> plain-English coaching & arrow translator
│   ├── analyzer.py             # Rolling KPI calculator & Stockfish candidate enricher
│   └── build_site.py           # Top-level incremental builder generating public/data.json
└── tests/                      # Offline unit & contract test suite
    ├── test_motif_explainer.py # Real-game motif, arrow, and zero-spoiler unit tests
    ├── test_analyzer.py        # Clock spending, castling, KPI, and ranking unit tests
    └── test_frontend_assets.py # Schema & 100%-legal-candidate completeness contract tests
```

---

## 📱 Installing on Mobile (iOS / Android)

1. Open **[https://apilaskowski.github.io/chess_trainer/](https://apilaskowski.github.io/chess_trainer/)** in Safari (iOS) or Chrome (Android) *(after enabling GitHub Pages from the `gh-pages` branch in repository settings)*.
2. Tap **Share → Add to Home Screen**.
3. Launch **Blunder Dojo** full-screen like a native app before a Rapid session to warm up your board scan!

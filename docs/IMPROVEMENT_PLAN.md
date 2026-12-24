# Personalized Chess Improvement Plan for `apilaskowski` (Artur Laskowski)

*Generated on 2026-12-24 from **1,307 standard Chess.com games** (Sep 2024 – Dec 2026) + **Stockfish 19** ply-by-ply audit of your **100 most recent Rapid & Blitz games**.*

---

## 1. Executive Snapshot: Where You Stand Right Now

| Metric | Current | Peak | All-Time Record | Recent (Aug–Dec 2026) | Avg Accuracy |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Rapid (`10+0`)** | **986** *(hit 998 on Dec 22!)* | **1079** *(1034 official)* | 144W – 17D – 140L (47.8% W) | **20W – 3D – 15L (52.6% W / 56.6% score)** | **73.6%** |
| **Blitz (`3+2` & `5+0`)** | **702** | **869** *(Jan 2026)* | 383W – 31D – 389L (47.7% W) | 172W – 10D – 180L (47.5% W) | **72.0%** |
| **Bullet (`2+1` & `1+0`)** | **657** | **753** | 98W – 9D – 96L (48.3% W) | 89W – 9D – 89L (47.6% W) | **73.9%** |
| **Puzzles / Tactics** | — | **1534** | — | — | — |

### What Is Already Strong in Your Game (Keep Doing This!)
1. **Your Tactical Ceiling Is Already ~1150–1250 Rapid Strength:** A **1534 Puzzles peak** proves you already know tactical motifs (forks, pins, mates) when you pause to look for them.
2. **Your White `1. d4` Repertoire Is Legitimately Strong:** You play `1. d4` in **93% of your White games** (512 games) and score **52.5% wins (55.1% score)** all-time — and **66.7% wins (14W–1D–6L, 77.4% accuracy)** as White in recent Rapid!
3. **Resilient Endgame Fighter:** When entering an endgame up +2 or more points of material (147 games), you convert **73.5% wins (75.9% score)**. You generated **0 premature resignations** across 100 Stockfish-audited games, threw away **0 Rapid stalemates**, and *saved* **18 stalemates** from lost positions across all modes.
4. **Healthy Session Discipline (Low Tilt):** Across 777 sessions, you average ~1.7 games per session. After 1 loss, your win rate actually stays solid (**48.5%** vs **47.5%** after a win) and only drops steeply after **3+ consecutive losses (33.3%)**.

---

## 2. The 5 Biggest Rating Leaks Holding You Under 1000–1200

### Leak #1: "Bullet Speed Bleed" Into Rapid (Your #1 Fastest +150 Elo Fix)
In December 2026, you played **35 Rapid games** (climbing from 867 to **998**) alongside **131 Bullet games**. Your Bullet pacing is bleeding straight into your 10-minute Rapid games:
- **34.4% of all your Rapid moves** are played in **under 3 seconds** (median Rapid move time: **4.8 seconds**).
- In your recent Rapid losses on the board (checkmate/resignation), your **median remaining clock when you lost was 5m 06s (`306.4s`)** — more than half your clock unused! **57.1%** of recent Rapid losses ended with **> 5 minutes left**.
- **Stockfish 19 finding:** **72.9% of all your Rapid blunders** happened while you had **> 5 minutes on your clock**, and **24.3%** were played in **under 5 seconds**.

### Leak #2: Tunnel Vision Right After Opponent Blunders & Checks
Stockfish 19 revealed a striking pattern across your last 100 Rapid & Blitz games:
- **Opening moves (1–10) are relatively clean:** 52.3 ACPL and only a 2.4% blunder rate in Rapid.
- **Middlegame moves (11–25) double your error rate:** **98.7 ACPL** and **10.1% mistakes/blunders** (1 in every 10 middlegame moves).
- **Missing free gifts:** **21.4% of your Rapid blunders** and **43.5% of your Blitz blunders** happened **on the immediately following move after your opponent just blundered!** Instead of scanning what your opponent's move changed or hung, you execute your pre-planned move or reflex-move out of check.

### Leak #3: A Massive White vs. Black Gap (-12% to -31% Win Rate)
| Cohort | White Win % (Score %) | White Accuracy | Black Win % (Score %) | Black Accuracy | Net Gap |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **All-Time Rapid** | **51.3%** (54.3%) | **76.0%** | **44.3%** (47.0%) | **70.6%** | **-7.0% W / -5.4 acc** |
| **Recent Rapid** | **66.7%** (69.0%) | **77.4%** | **35.3%** (41.2%) | **64.9%** | **-31.4% W / -12.5 acc** |
| **All-Time Blitz** | **53.9%** (56.1%, +49 net) | 71.7% | **41.6%** (43.2%, **-55 net**) | 72.2% | **-12.3% W (-104 net games)** |

Why Black bleeds points:
1. **Vs `1. d4` — Stop Playing the Queen's Gambit Accepted (`2...dxc4`):**
   - When you play **Queen's Gambit Accepted as Black**, you are **5W – 14L (26.3%) all-time** and **0W – 5L (0%) since Aug 2026**!
   - When you play **Queen's Gambit Declined (`2...e6`) as Black**, you score **50.0% wins (53.6% score)**! Since you already play QGD as White (scoring **56.1% wins**), **always reply `1. d4 d5 2. c4 e6` (never `2...dxc4`)**.
2. **Vs `1. e4` — Open `1...e5` Tactical Chaos Doesn't Fit Your `1. d4` Style:**
   - You play `1...e5` in 326 games (**43.9% wins**), getting dragged into sharp open traps where you struggle recently: **Scotch Game (`31.2%` recent wins)**, **Ponziani (`27.3%`)**, **Italian / Giuoco Piano (`33–40%` in main lines)**, and **Bishop's Opening (`41.7%`, 3 quick losses <= 20 moves)**.
   - **Two easy fixes (pick one):**
     - *Option A (Best Structural Match for a `1. d4` Player):* Switch to the **Caro-Kann Defense (`1. e4 c6 2. d4 d5`)**. It immediately gives you the exact solid `d5` pawn structure and light-squared bishop development you already love in `1. d4`!
     - *Option B (Stay in `1...e5` with 2 concrete fixes):* Against the **Scotch (`3. d4`)**, always take `3...exd4 4. Nxd4 Nf6` (or `4...Bc5`) and castle by move 7; against `2. Bc4` (Bishop's/Italian), play `2...Nf6` (Two Knights / Berlin setup) to blunt slow `f7` setups.
3. **One White `1. d4` Trap to Patch — The Englund Gambit (`1. d4 e5?!`):**
   - It is your **#2 most faced defense as White** (48 games!), yet recently you scored only **43.8%** (7W–1D–8L, 67.4% accuracy, 5 quick losses <= 20 moves all-time).
   - Memorize one 7-move line and `1...e5` becomes free rating:
     `1. d4 e5 2. dxe5 Nc6 3. Nf3 Qe7 4. Bf4 Qb4+ 5. Bd2 Qxb2 6. Nc3!` (Do NOT play `Bc3?` because of `...Bb4!`; after `6. Nc3 Bb4 7. Rb1 Qa3 8. Rb3 Qa5 9. a3!`, Black's queen/bishop are trapped and White is completely winning).

### Leak #4: Uncastled King in 32% of Your Games (-13.2% Win Rate)
Across 1,032 Rapid & Blitz games lasting 12+ moves:
- **Castled by move 10 (219 games):** **53.4% win rate** (55.9% score)
- **Castled after move 10 (485 games):** **48.9% win rate** (52.1% score)
- **Never castled (328 games — nearly 1 in 3 games!):** **40.2% win rate** (132W – 6D – 190L)

Leaving your king on `e1`/`e8` both exposes your king to central checks and traps your `a1`/`h1` (`a8`/`h8`) rooks out of the game (or leaves them undefended on the back rank).

### Leak #5: Wrong Blitz Time Control (`3+2` vs `5+0`)
Look at your all-time Blitz split:
- **`5+0` Blitz (323 games):** **52.0% win rate** (`168W – 16D – 139L = +29 net wins`, **54.5% score**) — this is what carried you to your **869 Blitz peak**!
- **`3+2` Blitz (471 games):** **45.4% win rate** (`214W – 15D – 242L = -28 net losses`, **47.0% score**) — switching almost exclusively to `3+2` (338 games since Aug 2026) and `2+1` Bullet is why your Blitz rating sits at 702 instead of 850+.

---

## 3. Four Concrete Lessons From Your Games This Week (Dec 20–23, 2026)

Every single leak above showed up in your Rapid games over the last 4 days — fixing just these 4 habits would have pushed you well past **1020+ Rapid** this week:

### Example 1: Reflex King Move Out of Check (2.8s Spent With 8m 50s Left!)
- **Game:** [vs. iamalhelo_103 (2026-12-20, Rapid 10+0, White)](https://www.chess.com/game/live/190277505578) — **Move 18**
- **What happened:** Still uncastled on move 18, Black played `17...Bxc3+` (checking your king and attacking `Ra1`). Your Queen was sitting right on `c2` (`Qc2`)! Simply taking **`18. Qxc3!`** captured the checking bishop for free (`+6.06`, 90% win probability). Instead, in **2.8 seconds** (with **8:50 left on your clock**), you played **`18. Ke2??`**, allowing `18...Rxa1 19. Rxa1 Bxa1` (`-7.02`).
- **Habit Rule:** *When checked, ALWAYS check **1) Can I CAPTURE the checking piece? -> 2) Can I BLOCK? -> 3) Move King** — and spend at least 10 seconds!*

### Example 2: Missing What Your Opponent's Last Move Uncovered (Back-Rank Mate-in-1)
- **Game:** [vs. is07k (2026-12-20, Rapid 10+0, White)](https://www.chess.com/game/live/190257129234) — **Move 18**
- **What happened:** Black played `17...Kf8`, stepping out of the way of their `e8` rook so `Re8` now stared directly down the open e-file at your `Re1` (while your `Bc1` was still undeveloped blocking `Ra1`, and your king had no `h3` escape square). With **7:20 left**, you grabbed **`18. Nxd6??`** and got hit with **`18...Rxe1#`** checkmate (`18. Bg5!` developing the last bishop and connecting rooks kept equality).
- **Habit Rule:** *Before every capture in the middlegame, ask: **"What new line/attack did my opponent's last move just open, and is my back rank safe?"***

### Example 3: Delaying Castling to Hunt `b2` Pawns With Your Queen
- **Game:** [vs. ModernGum3 (2026-12-20, Rapid 10+0, Black — Scotch Game)](https://www.chess.com/game/live/190214816282) — **Move 18**
- **What happened:** Uncastled on move 18 after grabbing `17...Qxb2`, White played `18. Nd2` (opening `Qe4`'s long diagonal toward `a8`). Stockfish says **`18...O-O!`** (`0.00`, king safe, rooks connected, `a8` protected). With **7:06 left**, you played **`18...Qd4??`**, walking straight into **`19. Qxa8+!`** (`-8.38`).
- **Habit Rule:** *Make **"Castle by Move 10"** non-negotiable, and never go `Qxb2`/`Qxb7` pawn-hunting while your own king is still in the center.*

### Example 4: 1.4-Second "Bullet Check" in a Winning Rapid Endgame
- **Game:** [vs. Mozartinho95 (2026-12-23, Rapid 10+0, Black, Rating 987)](https://www.chess.com/game/live/190535513170) — **Move 34**
- **What happened:** Up a full piece in the endgame (`+2.12`) with **5:17 left on the clock**, you spent **1.4 seconds** to play **`34...Nxa2+??`**, overlooking that White's Rook on `d2` defended `a2` horizontally along the 2nd rank (`35. Rxa2`, `-4.44`).
- **Habit Rule:** *Never play a move in under 5 seconds in Rapid (unless recapturing an obvious trade under <30s time scramble). Check the **entire rank and file** of target squares.*

---

## 4. Your 4-Week Action Plan to Break 1100+ Rapid & 850+ Blitz

### Rule 1: The "15+10 or Hands-Off-Mouse 10+0" Pacing Protocol
- **Separate Rapid and Bullet sessions:** Never play Bullet right before a Rapid game. If you want fast dopamine chess, play Bullet at the *end* of your session, never as a warm-up.
- **Minimum 8-second rule on moves 8–25 in Rapid (`10+0`):** Before clicking *any* move in the middlegame, run the **10-Second "C-C-T-H" Scan**:
  1. **What changed?** What does my opponent's last move threaten *and* what square/line did it just leave undefended?
  2. **Checks & Captures (mine):** Do I have a free capture (like `Qxc3!` or `Nxb1!`) before I auto-react?
  3. **Hanging check (theirs):** On the square I want to move to, is ANY enemy Rook/Bishop/Queen/Knight watching it from across the board? Is my back rank guarded?
- **Switch Blitz from `3+2` back to `5+0`:** Your historical win rate jumps from **45.4% -> 52.0%** immediately in `5+0`.

### Rule 2: Three High-ROI Opening Adjustments (Zero Heavy Memorization)
1. **Black vs `1. d4`:** Delete `2...dxc4` (QGA, 26% wins). Play **`1. d4 d5 2. c4 e6` (QGD)** 100% of the time — use the exact setups (`...Nf6`, `...Be7`, `...O-O`, `...c6`/`...Nbd7`) you already play well as White.
2. **Black vs `1. e4`:** Test the **Caro-Kann (`1. e4 c6 2. d4 d5`)** for 20 games (or tighten your `1...e5` Scotch `3...exd4 4. Nxd4 Nf6` + early `...O-O`).
3. **White `1. d4` vs Englund Gambit (`1...e5`):** Drill the `4. Bf4 Qb4+ 5. Bd2 Qxb2 6. Nc3!` refutation once in a Lichess/Chess.com analysis board (takes 10 minutes, fixes 48 games' worth of traps).

### Rule 3: The "Castle by Move 10" Benchmark
- Track one simple KPI over your next 20 Rapid games: **Did I castle by move 10, and did I connect my rooks by move 15?** Getting your uncastled rate down from **32% -> <10%** alone is worth ~50–75 Elo.

### Rule 4: Play Your Peak Window & Review 1 Blunder Per Loss
- **Best playing window (Warsaw time):** You score **56.6% wins (59.1% score)** in the **Morning (06:00–12:00)** and **49.1% wins** in the **Evening (18:00–23:00)**, vs **44.5%** in the **Afternoon (12:00–18:00)** and **70.9% accuracy Late Night (after 23:00)**. Play your serious Rapid games in the morning or early evening, and **stop any session if you hit 3 losses in a row**.
- **Weekly 30-Minute Habit:** Instead of grinding 20 mindless Blitz/Bullet games, play **2–3 focused Rapid `10+0` (or `15+10`) games**, spend 3 minutes after each game finding the *first* move that dropped the eval bar, and write a 1-line note ("moved in 2s out of check", "forgot back rank", "didn't castle").

---

## 5. Re-Running Your Analytics Anytime

Your game sync, Stockfish puzzle generator, and rolling KPI engine live in `src/build_site.py` (automatically executed every 6 hours by `.github/workflows/sync-and-deploy.yml`). After 20–30 new Rapid games, run `python src/build_site.py` (or check the **Habits & Leaks** tab of the live web app) to track:
- **Rapid median clock left in losses:** Target `< 180s` (currently `306s` recently!)
- **Rapid moves played under 3 seconds:** Target `< 18%` (currently `34.4%`)
- **Uncastled game rate:** Target `< 12%` (currently `31.8%`)
- **Black win rate in Rapid/Blitz:** Target `> 48%` (currently `35.3%` recent Rapid / `41.6%` Blitz)

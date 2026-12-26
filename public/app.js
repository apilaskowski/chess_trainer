/**
 * My Blunder Dojo — Main Application Controller (v2)
 * Features:
 *  - 5-second toggleable Think Gate (anti-Bullet impulse retraining)
 *  - Multi-ply Interactive Animated Line Player (smooth piece gliding + step controls + live captions)
 *  - Two-stage Socratic Hint ladder (Stage 1: zero piece/square spoilers; Stage 2: piece nudge)
 *  - Side-by-side "Why Best Move Works" vs. "Why Your Game Move Failed" + What-If Explorer
 */
(function () {
  'use strict';

  const STORAGE_KEY_SRS = 'blunder_dojo_srs_v1';
  const STORAGE_KEY_SETTINGS = 'blunder_dojo_settings_v1';
  const AUTO_STEP_DELAY_MS = 950;

  const FILTERS = [
    { id: 'due', label: '🔥 Priority Queue' },
    { id: 'all', label: 'All Puzzles' },
    { id: 'fast_reflex', label: '⏱️ Fast Reflex (<5s)' },
    { id: 'missed_gift', label: '🎁 Missed Gift' },
    { id: 'king_danger', label: '👑 King & Mate' },
    { id: 'tactics_hangs', label: '⚔️ Hangs & Tactics' },
    { id: 'opening_leak', label: '📖 Opening Leaks' },
    { id: 'rapid', label: '⚡ Rapid Only' },
  ];

  let appData = null;
  let srsState = loadJson(STORAGE_KEY_SRS, { cards: {}, streak: 0 });
  let userSettings = loadJson(STORAGE_KEY_SETTINGS, { thinkGateOn: true });

  let activeFilter = 'due';
  let filteredPuzzles = [];
  let currentIndex = 0;
  let board = null;

  // Per-puzzle session state
  let puzzlePhase = 'thinking'; // 'thinking' | 'refuted' | 'solved'
  let wrongAttempts = 0;
  let hintLevel = 0; // 0 = none, 1 = threat/concept focus, 2 = piece nudge
  let solvedWithUci = null;
  let wasRevealed = false;
  let setupAnimPending = false;
  let gateTimerId = null;
  let animTimerId = null;
  let activePreviewUci = null;

  // Multi-move Animated Line Player state
  let linePlayer = {
    steps: [], // [{ u, s, c, a }, ...]
    isGood: false,
    stepIdx: 0, // -1 = puzzle root position, 0..N-1 = after steps[0..stepIdx]
    playing: false,
    timerId: null,
  };

  function loadJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function saveSrs() {
    try {
      localStorage.setItem(STORAGE_KEY_SRS, JSON.stringify(srsState));
    } catch (_) {}
  }

  function saveSettings() {
    try {
      localStorage.setItem(STORAGE_KEY_SETTINGS, JSON.stringify(userSettings));
    } catch (_) {}
  }

  function formatSeconds(sec) {
    if (sec === null || sec === undefined) return '—';
    const total = Math.max(0, Math.round(sec));
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${m}:${String(s).padStart(2, '0')}`;
  }

  function isCardDue(puzzleId) {
    const rec = srsState.cards[puzzleId];
    if (!rec) return true;
    return Date.now() >= (rec.dueAt || 0);
  }

  function isCardMastered(puzzleId) {
    const rec = srsState.cards[puzzleId];
    return Boolean(rec && rec.box >= 2);
  }

  function recordPuzzleOutcome(puzzleId, solvedCleanFirstTry, revealed) {
    const now = Date.now();
    const prev = srsState.cards[puzzleId] || { box: 0, attempts: 0 };
    let nextBox = prev.box;
    let intervalHours = 4;

    if (revealed) {
      nextBox = 0;
      intervalHours = 2;
      srsState.streak = 0;
    } else if (solvedCleanFirstTry) {
      nextBox = Math.min(4, prev.box + 2);
      const intervals = [4, 18, 72, 168, 336];
      intervalHours = intervals[nextBox];
      srsState.streak = (srsState.streak || 0) + 1;
    } else {
      nextBox = Math.max(1, prev.box);
      intervalHours = 12;
      srsState.streak = (srsState.streak || 0) + 1;
    }

    srsState.cards[puzzleId] = {
      box: nextBox,
      attempts: (prev.attempts || 0) + 1,
      lastAt: now,
      dueAt: now + intervalHours * 3600 * 1000,
    };
    saveSrs();
    updateMasteryHeader();
  }

  function matchesFilter(pz, filterId) {
    if (filterId === 'all') return true;
    if (filterId === 'due') return isCardDue(pz.id);
    return Array.isArray(pz.tags) && pz.tags.includes(filterId);
  }

  function rebuildFilteredList(preserveCurrentId) {
    if (!appData) return;
    const all = appData.puzzles || [];
    let list = all.filter((p) => matchesFilter(p, activeFilter));
    if (activeFilter === 'due' && list.length === 0) {
      list = all.slice();
    }
    filteredPuzzles = list;

    if (preserveCurrentId) {
      const idx = filteredPuzzles.findIndex((p) => p.id === preserveCurrentId);
      currentIndex = idx >= 0 ? idx : 0;
    } else {
      currentIndex = 0;
    }
    renderFilterChips();
  }

  function updateMasteryHeader() {
    if (!appData) return;
    const all = appData.puzzles || [];
    const dueCount = all.filter((p) => isCardDue(p.id)).length;
    const masteredCount = all.filter((p) => isCardMastered(p.id)).length;
    document.getElementById('stat-due-count').textContent = String(dueCount);
    document.getElementById('stat-mastered-count').textContent = `${masteredCount}/${all.length}`;
    document.getElementById('stat-streak-count').textContent = `${srsState.streak || 0} 🔥`;
    renderFilterChips();
  }

  function renderFilterChips() {
    const bar = document.getElementById('filter-bar');
    if (!appData || !bar) return;
    const all = appData.puzzles || [];
    bar.innerHTML = '';

    for (const f of FILTERS) {
      const count = all.filter((p) => matchesFilter(p, f.id)).length;
      if (count === 0 && f.id !== 'due' && f.id !== 'all') continue;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `filter-chip ${activeFilter === f.id ? 'active' : ''}`;
      btn.innerHTML = `<span>${f.label}</span><span class="chip-count">${count}</span>`;
      btn.addEventListener('click', () => {
        activeFilter = f.id;
        rebuildFilteredList(null);
        loadCurrentPuzzle(true);
      });
      bar.appendChild(btn);
    }
  }

  function clearGateTimer() {
    if (gateTimerId) {
      clearInterval(gateTimerId);
      gateTimerId = null;
    }
  }

  function clearAnimTimer() {
    if (animTimerId) {
      clearTimeout(animTimerId);
      animTimerId = null;
    }
    setupAnimPending = false;
  }

  function stopLinePlayer() {
    if (linePlayer.timerId) {
      clearTimeout(linePlayer.timerId);
      linePlayer.timerId = null;
    }
    linePlayer.playing = false;
    syncLineAnimatorDom();
  }

  function clearTimers() {
    clearGateTimer();
    clearAnimTimer();
    stopLinePlayer();
  }

  function snapBoardToPuzzleTarget(pz, interactiveFlag) {
    clearAnimTimer();
    stopLinePlayer();
    linePlayer.stepIdx = -1;
    const targetState = ChessRules.parseFen(pz.fen);
    const checkSq = pz.in_check ? ChessRules.findKingSquare(targetState, pz.user_color[0]) : null;
    const lastMv = pz.setup_move_uci ? [pz.setup_move_uci.slice(0, 2), pz.setup_move_uci.slice(2, 4)] : null;
    board.setPosition({
      state: targetState,
      orientation: board.orientation || pz.user_color,
      candidates: pz.candidates,
      interactive: interactiveFlag,
      lastMove: lastMv,
      checkSq: checkSq,
      arrows: [],
    });
    syncLineAnimatorDom();
  }

  // --- Multi-Move Animated Line Player ---

  function buildFallbackSteps(pz, uci, cand) {
    if (cand && Array.isArray(cand.steps) && cand.steps.length > 0) {
      return cand.steps;
    }
    const steps = [{ u: uci, s: cand ? cand.s : uci, c: cand ? cand.why : '', a: (cand && cand.arr) || [] }];
    if (cand && cand.ru) {
      steps.push({
        u: cand.ru,
        s: cand.rs || cand.ru,
        c: cand.why || '',
        a: cand.arr || [],
      });
    }
    return steps;
  }

  function applyLineStepToBoard(pz, targetIdx, animateSlide) {
    const prevIdx = linePlayer.stepIdx;
    linePlayer.stepIdx = targetIdx;
    let st = ChessRules.parseFen(pz.fen);

    if (targetIdx < 0) {
      const checkSq = pz.in_check ? ChessRules.findKingSquare(st, pz.user_color[0]) : null;
      const lastMv = pz.setup_move_uci ? [pz.setup_move_uci.slice(0, 2), pz.setup_move_uci.slice(2, 4)] : null;
      board.setPosition({
        state: st,
        orientation: board.orientation || pz.user_color,
        candidates: pz.candidates,
        interactive: false,
        lastMove: lastMv,
        checkSq: checkSq,
        arrows: [],
      });
      syncLineAnimatorDom();
      return;
    }

    for (let i = 0; i <= targetIdx && i < linePlayer.steps.length; i++) {
      st = ChessRules.applyUciMove(st, linePlayer.steps[i].u);
    }
    const curStep = linePlayer.steps[targetIdx];
    const mvUci = curStep.u;
    const fromTo = [mvUci.slice(0, 2), mvUci.slice(2, 4)];
    const shouldGlide = animateSlide && targetIdx === prevIdx + 1;
    const givesCheck = Boolean(curStep.s && (curStep.s.endsWith('+') || curStep.s.endsWith('#')));
    const stepCheckSq = givesCheck ? ChessRules.findKingSquare(st, st.turn) : null;

    board.setPosition({
      state: st,
      orientation: board.orientation || pz.user_color,
      candidates: pz.candidates,
      interactive: false,
      lastMove: fromTo,
      checkSq: stepCheckSq,
      arrows: curStep.a || [],
      animateFromTo: shouldGlide ? fromTo : null,
    });
    syncLineAnimatorDom();
  }

  function startLineAutoPlay(pz, steps, isGood, startFromZero) {
    stopLinePlayer();
    linePlayer.steps = steps || [];
    linePlayer.isGood = Boolean(isGood);
    if (!linePlayer.steps.length) return;

    if (startFromZero) {
      linePlayer.stepIdx = -1;
      applyLineStepToBoard(pz, 0, true);
    }

    if (linePlayer.stepIdx >= linePlayer.steps.length - 1) {
      syncLineAnimatorDom();
      return;
    }

    linePlayer.playing = true;
    syncLineAnimatorDom();

    const tick = () => {
      if (!linePlayer.playing) return;
      const nextIdx = linePlayer.stepIdx + 1;
      if (nextIdx < linePlayer.steps.length) {
        applyLineStepToBoard(pz, nextIdx, true);
        if (nextIdx < linePlayer.steps.length - 1) {
          linePlayer.timerId = setTimeout(tick, AUTO_STEP_DELAY_MS);
        } else {
          linePlayer.playing = false;
          linePlayer.timerId = null;
          syncLineAnimatorDom();
        }
      } else {
        linePlayer.playing = false;
        linePlayer.timerId = null;
        syncLineAnimatorDom();
      }
    };

    linePlayer.timerId = setTimeout(tick, AUTO_STEP_DELAY_MS);
  }

  function renderLineAnimatorHtml() {
    if (!linePlayer.steps || !linePlayer.steps.length) return '';
    const toneCls = linePlayer.isGood ? 'good-step' : 'bad-step';
    const capToneCls = linePlayer.isGood ? 'good-caption' : 'bad-caption';

    let pills = `<button type="button" class="anim-step-pill ${linePlayer.stepIdx === -1 ? 'active-step' : ''}" data-step="-1">Start</button>`;
    linePlayer.steps.forEach((st, idx) => {
      const act = linePlayer.stepIdx === idx ? `active-step ${toneCls}` : '';
      pills += `<button type="button" class="anim-step-pill ${act}" data-step="${idx}">${escapeHtml(st.s)}</button>`;
    });

    const curCaption =
      linePlayer.stepIdx >= 0 && linePlayer.steps[linePlayer.stepIdx]
        ? linePlayer.steps[linePlayer.stepIdx].c
        : 'Starting puzzle position before your move.';

    return `
      <div class="animator-box" id="line-animator-box">
        <div class="animator-top">
          <span class="animator-label">🎬 Animated Move-by-Move Breakdown</span>
          <div class="animator-controls">
            <button type="button" class="anim-ctrl-btn" id="anim-btn-start" title="Reset to position before move">⏮</button>
            <button type="button" class="anim-ctrl-btn" id="anim-btn-prev" title="Previous move">◀</button>
            <button type="button" class="anim-ctrl-btn anim-play-btn" id="anim-btn-play">${linePlayer.playing ? '⏸ Pause' : '▶ Replay'}</button>
            <button type="button" class="anim-ctrl-btn" id="anim-btn-next" title="Next move">▶</button>
          </div>
        </div>
        <div class="anim-steps-pills" id="anim-steps-pills">${pills}</div>
        <div class="anim-caption-box ${capToneCls}" id="anim-caption-text">${escapeHtml(curCaption)}</div>
      </div>
    `;
  }

  function syncLineAnimatorDom() {
    const box = document.getElementById('line-animator-box');
    if (!box) return;
    const toneCls = linePlayer.isGood ? 'good-step' : 'bad-step';

    box.querySelectorAll('[data-step]').forEach((btn) => {
      const idx = parseInt(btn.getAttribute('data-step'), 10);
      btn.className = 'anim-step-pill';
      if (idx === linePlayer.stepIdx) {
        btn.classList.add('active-step');
        if (idx >= 0) btn.classList.add(toneCls);
      }
    });

    const capEl = document.getElementById('anim-caption-text');
    if (capEl) {
      capEl.textContent =
        linePlayer.stepIdx >= 0 && linePlayer.steps[linePlayer.stepIdx]
          ? linePlayer.steps[linePlayer.stepIdx].c
          : 'Starting puzzle position before your move.';
    }

    const playBtn = document.getElementById('anim-btn-play');
    if (playBtn) {
      playBtn.textContent = linePlayer.playing ? '⏸ Pause' : '▶ Replay';
    }
    const prevBtn = document.getElementById('anim-btn-prev');
    if (prevBtn) prevBtn.disabled = linePlayer.stepIdx <= -1;
    const nextBtn = document.getElementById('anim-btn-next');
    if (nextBtn) nextBtn.disabled = linePlayer.stepIdx >= linePlayer.steps.length - 1;
  }

  function wireLineAnimatorEvents(pz) {
    const box = document.getElementById('line-animator-box');
    if (!box) return;

    box.querySelectorAll('[data-step]').forEach((btn) => {
      btn.addEventListener('click', () => {
        stopLinePlayer();
        const idx = parseInt(btn.getAttribute('data-step'), 10);
        applyLineStepToBoard(pz, idx, true);
      });
    });

    const btnStart = document.getElementById('anim-btn-start');
    if (btnStart) {
      btnStart.addEventListener('click', () => {
        stopLinePlayer();
        applyLineStepToBoard(pz, -1, false);
      });
    }

    const btnPrev = document.getElementById('anim-btn-prev');
    if (btnPrev) {
      btnPrev.addEventListener('click', () => {
        stopLinePlayer();
        if (linePlayer.stepIdx > -1) {
          applyLineStepToBoard(pz, linePlayer.stepIdx - 1, false);
        }
      });
    }

    const btnNext = document.getElementById('anim-btn-next');
    if (btnNext) {
      btnNext.addEventListener('click', () => {
        stopLinePlayer();
        if (linePlayer.stepIdx < linePlayer.steps.length - 1) {
          applyLineStepToBoard(pz, linePlayer.stepIdx + 1, true);
        }
      });
    }

    const btnPlay = document.getElementById('anim-btn-play');
    if (btnPlay) {
      btnPlay.addEventListener('click', () => {
        if (linePlayer.playing) {
          stopLinePlayer();
        } else {
          const fromStart = linePlayer.stepIdx >= linePlayer.steps.length - 1 || linePlayer.stepIdx < 0;
          if (fromStart) {
            startLineAutoPlay(pz, linePlayer.steps, linePlayer.isGood, true);
          } else {
            startLineAutoPlay(pz, linePlayer.steps, linePlayer.isGood, false);
          }
        }
      });
    }

    syncLineAnimatorDom();
  }

  // --- Puzzle Lifecycle ---

  function loadCurrentPuzzle(withThinkGate) {
    clearTimers();
    if (!filteredPuzzles.length) return;
    const pz = filteredPuzzles[currentIndex];
    puzzlePhase = 'thinking';
    wrongAttempts = 0;
    hintLevel = 0;
    solvedWithUci = null;
    wasRevealed = false;
    activePreviewUci = null;
    linePlayer.steps = [];
    linePlayer.stepIdx = -1;

    const modeBadge = document.getElementById('pz-mode-badge');
    modeBadge.textContent = `${pz.time_class.toUpperCase()} ${pz.time_control === '600' ? '10+0' : pz.time_control}`;
    modeBadge.className = `mode-badge ${pz.time_class === 'blitz' ? 'blitz' : ''}`;
    document.getElementById('pz-opening').textContent = pz.opening;

    const clkEl = document.getElementById('pz-clock-context');
    if (pz.clock_left_sec !== null && pz.spent_sec !== null) {
      clkEl.textContent = `🕒 ${formatSeconds(pz.clock_left_sec)} left • ${pz.spent_sec}s spent`;
      clkEl.className = `clock-badge ${pz.fast_blunder ? 'fast-warn' : ''}`;
    } else {
      clkEl.textContent = pz.phase;
      clkEl.className = 'clock-badge';
    }

    const sideLabel = pz.user_color === 'white' ? 'White' : 'Black';
    document.getElementById('pz-turn-label').textContent = `Move ${pz.fullmove} • ${sideLabel} to move`;
    document.getElementById('pz-opponent-date').textContent = `vs. ${pz.opp_username} (${pz.opp_rating}) • ${pz.date}`;
    document.getElementById('pz-counter').textContent = `${currentIndex + 1} / ${filteredPuzzles.length}`;
    document.getElementById('pz-game-link').href = pz.game_url;

    const targetState = ChessRules.parseFen(pz.fen);
    const checkSq = pz.in_check ? ChessRules.findKingSquare(targetState, pz.user_color[0]) : null;
    const lastMv = pz.setup_move_uci ? [pz.setup_move_uci.slice(0, 2), pz.setup_move_uci.slice(2, 4)] : null;
    const shouldGate = Boolean(withThinkGate && userSettings.thinkGateOn);

    // Smoothly animate opponent's preceding move onto the board
    if (pz.fen_setup && pz.setup_move_uci && pz.fen_setup !== pz.fen) {
      const setupState = ChessRules.parseFen(pz.fen_setup);
      setupAnimPending = true;
      board.setPosition({
        state: setupState,
        orientation: pz.user_color,
        candidates: pz.candidates,
        interactive: false,
        lastMove: null,
        checkSq: null,
        arrows: [],
      });
      animTimerId = setTimeout(() => {
        setupAnimPending = false;
        animTimerId = null;
        board.setPosition({
          state: targetState,
          orientation: pz.user_color,
          candidates: pz.candidates,
          interactive: puzzlePhase === 'thinking' && !gateTimerId,
          lastMove: lastMv,
          checkSq: checkSq,
          arrows: [],
          animateFromTo: lastMv,
        });
      }, 320);
    } else {
      board.setPosition({
        state: targetState,
        orientation: pz.user_color,
        candidates: pz.candidates,
        interactive: !shouldGate,
        lastMove: lastMv,
        checkSq: checkSq,
        arrows: [],
      });
    }

    if (shouldGate) {
      startThinkGate(pz);
    } else {
      hideThinkGate();
    }

    renderThinkingCoachPanel(pz, null);
  }

  function startThinkGate(pz) {
    const gateSecs = (appData && appData.settings && appData.settings.think_gate_seconds) || 5;
    const banner = document.getElementById('think-gate-banner');
    const countEl = document.getElementById('gate-countdown');
    const fillEl = document.getElementById('gate-progress-fill');
    const stageEl = document.getElementById('board-stage');
    const scan1 = document.getElementById('scan-item-1');

    scan1.textContent = pz.setup_move_san
      ? `1. Opponent played ${pz.setup_move_san} — what changed or hung?`
      : '1. What threat or undefended piece is on the board?';

    banner.classList.remove('hidden');
    stageEl.classList.add('gate-locked');
    fillEl.style.width = '100%';

    const startMs = Date.now();
    const totalMs = gateSecs * 1000;

    gateTimerId = setInterval(() => {
      const elapsed = Date.now() - startMs;
      const rem = Math.max(0, totalMs - elapsed);
      countEl.textContent = `${(rem / 1000).toFixed(1)}s`;
      fillEl.style.width = `${(rem / totalMs) * 100}%`;
      if (rem <= 0) {
        clearInterval(gateTimerId);
        gateTimerId = null;
        hideThinkGate();
        if (puzzlePhase === 'thinking') {
          board.setInteractive(true);
        }
      }
    }, 80);
  }

  function hideThinkGate() {
    document.getElementById('think-gate-banner').classList.add('hidden');
    document.getElementById('board-stage').classList.remove('gate-locked');
  }

  function getPuzzleHints(pz) {
    if (pz.solution && Array.isArray(pz.solution.hints) && pz.solution.hints.length >= 2) {
      return pz.solution.hints;
    }
    const h1 = (pz.solution && pz.solution.hint) || 'Check what your opponent threatens next move before committing.';
    return [h1, h1];
  }

  function renderThinkingCoachPanel(pz, wrongMoveUci) {
    const container = document.getElementById('coach-body');
    const sideLabel = pz.user_color === 'white' ? 'White' : 'Black';
    const hints = getPuzzleHints(pz);

    let contextPills = '';
    if (pz.missed_opp_blunder) {
      contextPills += '<span class="ctx-tag tag-gift">🎁 Opponent just blundered</span>';
    }
    if (pz.fast_blunder && pz.spent_sec !== null) {
      contextPills += `<span class="ctx-tag tag-fast">⚡ Moved in ${pz.spent_sec}s in game</span>`;
    }
    if (pz.in_check) {
      contextPills += '<span class="ctx-tag tag-king">👑 King in check</span>';
    } else if (pz.uncastled) {
      contextPills += '<span class="ctx-tag tag-king">🏰 Uncastled King</span>';
    }

    let html = `
      <div class="prompt-box">
        <div class="prompt-headline">Find the best move for ${sideLabel}</div>
        <p class="prompt-sub">${
          pz.setup_move_san
            ? `After <strong>${escapeHtml(pz.setup_move_san)}</strong>, you had a ${pz.wp_before}% win probability position.`
            : 'Evaluate your checks, captures, and defensive needs before moving.'
        }</p>
        ${contextPills ? `<div class="context-tags">${contextPills}</div>` : ''}
      </div>
    `;

    if (wrongMoveUci) {
      const cand = pz.candidates[wrongMoveUci];
      if (cand) {
        const headerLabel = cand.game
          ? `⚠ ${escapeHtml(cand.s)} was your actual game move!`
          : `✗ Why ${escapeHtml(cand.s)} fails`;
        html += `
          <div class="feedback-box feedback-bad">
            <div class="fb-title">
              <span>${headerLabel}</span>
              <span>${pz.wp_before}% → ${cand.wp}%</span>
            </div>
            <p class="fb-text">${escapeHtml(cand.why)}</p>
          </div>
          ${renderLineAnimatorHtml()}
        `;
      }
    }

    if (hintLevel >= 1) {
      html += `
        <div class="feedback-box feedback-hint">
          <div class="hint-list">
            <div>
              <div class="hint-stage-badge">🔍 Hint 1 • Board &amp; Threat Focus</div>
              <p class="fb-text">${escapeHtml(hints[0])}</p>
            </div>
            ${
              hintLevel >= 2
                ? `<div style="border-top: 1px solid rgba(146,64,14,0.18); padding-top: 6px;">
                     <div class="hint-stage-badge">💡 Hint 2 • Piece Nudge</div>
                     <p class="fb-text">${escapeHtml(hints[1])}</p>
                   </div>`
                : ''
            }
          </div>
        </div>
      `;
    }

    html += '<div class="btn-row">';
    if (wrongMoveUci) {
      html += '<button type="button" id="btn-rewind-try" class="btn-primary">↩ Rewind &amp; Try Again</button>';
    }
    if (hintLevel === 0) {
      html += '<button type="button" id="btn-show-hint" class="btn-secondary">🔍 Hint 1: What\'s the Threat?</button>';
    } else if (hintLevel === 1) {
      html += '<button type="button" id="btn-show-hint-2" class="btn-secondary">💡 Hint 2: Which Piece?</button>';
    }
    html += '<button type="button" id="btn-reveal-sol" class="btn-secondary">👁 Reveal Best Move</button>';
    html += '</div>';

    container.innerHTML = html;

    if (wrongMoveUci) {
      wireLineAnimatorEvents(pz);
    }

    const btnRewind = document.getElementById('btn-rewind-try');
    if (btnRewind) {
      btnRewind.addEventListener('click', () => rewindToPuzzleStart(pz));
    }
    const btnHint1 = document.getElementById('btn-show-hint');
    if (btnHint1) {
      btnHint1.addEventListener('click', () => {
        hintLevel = 1;
        renderThinkingCoachPanel(pz, wrongMoveUci);
      });
    }
    const btnHint2 = document.getElementById('btn-show-hint-2');
    if (btnHint2) {
      btnHint2.addEventListener('click', () => {
        hintLevel = 2;
        renderThinkingCoachPanel(pz, wrongMoveUci);
      });
    }
    const btnReveal = document.getElementById('btn-reveal-sol');
    if (btnReveal) {
      btnReveal.addEventListener('click', () => revealSolution(pz));
    }
  }

  function rewindToPuzzleStart(pz) {
    clearTimers();
    hideThinkGate();
    puzzlePhase = 'thinking';
    linePlayer.steps = [];
    linePlayer.stepIdx = -1;
    snapBoardToPuzzleTarget(pz, true);
    renderThinkingCoachPanel(pz, null);
  }

  function handleUserMove(uci) {
    const pz = filteredPuzzles[currentIndex];
    if (!pz) return;
    const cand = pz.candidates[uci];
    if (!cand) return;

    clearTimers();
    hideThinkGate();

    // If already solved, user is exploring "What-If" moves interactively!
    if (puzzlePhase === 'solved') {
      animateCandidateLine(pz, uci);
      renderSolvedCoachPanel(pz, solvedWithUci || pz.best_uci, wasRevealed, uci);
      wireLineAnimatorEvents(pz);
      return;
    }

    if (cand.ok) {
      const cleanFirstTry = wrongAttempts === 0 && hintLevel === 0;
      puzzlePhase = 'solved';
      solvedWithUci = uci;
      wasRevealed = false;
      activePreviewUci = uci;
      recordPuzzleOutcome(pz.id, cleanFirstTry, false);

      const steps = buildFallbackSteps(pz, uci, cand);
      linePlayer.steps = steps;
      linePlayer.isGood = true;
      renderSolvedCoachPanel(pz, uci, false, uci);
      wireLineAnimatorEvents(pz);
      startLineAutoPlay(pz, steps, true, true);
    } else {
      wrongAttempts += 1;
      puzzlePhase = 'refuted';
      const steps = buildFallbackSteps(pz, uci, cand);
      linePlayer.steps = steps;
      linePlayer.isGood = false;
      renderThinkingCoachPanel(pz, uci);
      startLineAutoPlay(pz, steps, false, true);
    }
  }

  function revealSolution(pz) {
    clearTimers();
    hideThinkGate();
    puzzlePhase = 'solved';
    solvedWithUci = pz.best_uci;
    wasRevealed = true;
    activePreviewUci = pz.best_uci;
    recordPuzzleOutcome(pz.id, false, true);

    const bestCand = pz.candidates[pz.best_uci];
    const steps = buildFallbackSteps(pz, pz.best_uci, bestCand);
    linePlayer.steps = steps;
    linePlayer.isGood = true;
    renderSolvedCoachPanel(pz, pz.best_uci, true, pz.best_uci);
    wireLineAnimatorEvents(pz);
    startLineAutoPlay(pz, steps, true, true);
  }

  function animateCandidateLine(pz, uci) {
    clearTimers();
    activePreviewUci = uci;
    const cand = pz.candidates[uci];
    if (!cand) return;
    const steps = buildFallbackSteps(pz, uci, cand);
    startLineAutoPlay(pz, steps, Boolean(cand.ok), true);
  }

  function renderSolvedCoachPanel(pz, solvedUci, revealedFlag, previewUci) {
    const container = document.getElementById('coach-body');
    const gameCand = pz.candidates[pz.played_uci];
    const solvedCand = pz.candidates[solvedUci] || pz.candidates[pz.best_uci];
    const previewCand = pz.candidates[previewUci];

    let bannerTitle = '✅ Solved on 1st Try!';
    if (revealedFlag) {
      bannerTitle = '👁 Solution Revealed — Queued for Review';
    } else if (wrongAttempts > 0 || hintLevel > 0) {
      bannerTitle = '✅ Found It! Queued for Reinforcement';
    }

    const altNote =
      solvedUci !== pz.best_uci && solvedCand
        ? `<p class="fb-text"><strong>${escapeHtml(solvedCand.s)}</strong> (${solvedCand.wp}% win prob) also works! Stockfish's top choice was <strong>${escapeHtml(pz.best_san)}</strong> (${pz.wp_before}%).</p>`
        : '';

    const wrongEntries = Object.entries(pz.candidates)
      .filter(([u, c]) => !c.ok && u !== pz.played_uci)
      .sort((a, b) => b[1].cp - a[1].cp)
      .slice(0, 4);

    let chipsHtml = `<button type="button" class="cand-chip chip-best ${previewUci === pz.best_uci ? 'active-preview' : ''}" data-uci="${pz.best_uci}">▶ ${escapeHtml(pz.best_san)} (Best)</button>`;
    if (gameCand) {
      chipsHtml += `<button type="button" class="cand-chip chip-game ${previewUci === pz.played_uci ? 'active-preview' : ''}" data-uci="${pz.played_uci}">▶ ${escapeHtml(pz.played_san)} (Your move)</button>`;
    }
    for (const [u, c] of wrongEntries) {
      chipsHtml += `<button type="button" class="cand-chip ${previewUci === u ? 'active-preview' : ''}" data-uci="${u}">▶ ${escapeHtml(c.s)}</button>`;
    }
    chipsHtml += `<button type="button" class="cand-chip" id="btn-sandbox-drag">✋ Drag Any Move</button>`;

    let previewDetailHtml = '';
    if (previewCand && previewUci !== pz.best_uci && previewUci !== pz.played_uci) {
      const sideCls = previewCand.ok ? 'good-side' : 'bad-side';
      const statusTag = previewCand.ok ? '✅ Also Playable' : '✗ Refuted';
      previewDetailHtml = `
        <div class="compare-card ${sideCls}">
          <div class="compare-header">
            <span>What-If: ${escapeHtml(previewCand.s)} (${statusTag})</span>
            <span>${previewCand.wp}% Win Prob</span>
          </div>
          <p class="compare-body">${escapeHtml(previewCand.why)}</p>
        </div>
      `;
    }

    const spentNote = pz.spent_sec !== null ? ` in ${pz.spent_sec}s` : '';

    container.innerHTML = `
      <div class="feedback-box ${revealedFlag ? 'feedback-hint' : 'feedback-good'}">
        <div class="fb-title">
          <span>${bannerTitle}</span>
          <span>${escapeHtml(pz.solution.title || '')}</span>
        </div>
        ${altNote}
      </div>

      ${renderLineAnimatorHtml()}

      <div class="compare-stack">
        <div class="compare-card good-side">
          <div class="compare-header">
            <span>✅ Why ${escapeHtml(pz.best_san)} Helps</span>
            <span>${pz.wp_before}% Win Prob</span>
          </div>
          <p class="compare-body">${escapeHtml(pz.solution.text)}</p>
          <button type="button" class="inline-watch-btn" data-watch-uci="${pz.best_uci}">▶ Animate ${escapeHtml(pz.best_san)} on Board</button>
        </div>

        ${
          gameCand
            ? `
        <div class="compare-card bad-side">
          <div class="compare-header">
            <span>❌ Why Your Move (${escapeHtml(pz.played_san)}${spentNote}) Failed</span>
            <span>Dropped to ${pz.wp_played}%</span>
          </div>
          <p class="compare-body">${escapeHtml(gameCand.why)}</p>
          <button type="button" class="inline-watch-btn" data-watch-uci="${pz.played_uci}">▶ Animate ${escapeHtml(pz.played_san)} Refutation</button>
        </div>`
            : ''
        }

        ${previewDetailHtml}
      </div>

      <div class="explorer-box">
        <div class="explorer-title">🔬 Watch Any Candidate Move Unfold on the Board</div>
        <div class="candidate-chips" id="explorer-chips">${chipsHtml}</div>
      </div>

      <div class="btn-row">
        <button type="button" id="btn-next-main" class="btn-primary">Next Puzzle →</button>
      </div>
    `;

    container.querySelectorAll('[data-watch-uci], #explorer-chips [data-uci]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const u = btn.getAttribute('data-watch-uci') || btn.getAttribute('data-uci');
        const cand = pz.candidates[u];
        if (!cand) return;
        const steps = buildFallbackSteps(pz, u, cand);
        linePlayer.steps = steps;
        linePlayer.isGood = Boolean(cand.ok);
        activePreviewUci = u;
        renderSolvedCoachPanel(pz, solvedUci, revealedFlag, u);
        wireLineAnimatorEvents(pz);
        startLineAutoPlay(pz, steps, Boolean(cand.ok), true);
      });
    });

    const btnDrag = document.getElementById('btn-sandbox-drag');
    if (btnDrag) {
      btnDrag.addEventListener('click', () => {
        snapBoardToPuzzleTarget(pz, true);
      });
    }

    document.getElementById('btn-next-main').addEventListener('click', () => stepPuzzle(1));
  }

  function stepPuzzle(delta) {
    if (!filteredPuzzles.length) return;
    currentIndex = (currentIndex + delta + filteredPuzzles.length) % filteredPuzzles.length;
    loadCurrentPuzzle(true);
  }

  function renderKpisView() {
    if (!appData || !appData.kpis) return;
    const { ratings, habits, color_split: cs, time_controls: tc, openings } = appData.kpis;

    if (appData.player && appData.player.url) {
      document.getElementById('profile-link').href = appData.player.url;
    }

    const rg = document.getElementById('ratings-grid');
    const modes = [
      { key: 'rapid', label: 'Rapid (10+0)' },
      { key: 'blitz', label: 'Blitz' },
      { key: 'bullet', label: 'Bullet' },
    ];
    let rgHtml = '';
    for (const m of modes) {
      const r = ratings[m.key] || {};
      rgHtml += `
        <div class="rating-tile">
          <div class="rt-mode">${m.label}</div>
          <div class="rt-num">${r.current || '—'}</div>
          <div class="rt-sub">Peak ${r.best || '—'} • ${r.win || 0}W-${r.loss || 0}L (${r.win_pct || 0}%)</div>
        </div>
      `;
    }
    rgHtml += `
      <div class="rating-tile">
        <div class="rt-mode">Tactics Peak</div>
        <div class="rt-num">${ratings.puzzles_best || '—'}</div>
        <div class="rt-sub">${appData.kpis.total_games} total Chess.com games</div>
      </div>
    `;
    rg.innerHTML = rgHtml;

    const hg = document.getElementById('habits-grid');
    let hgHtml = '';
    for (const h of habits || []) {
      const fmtVal = (v) => (h.unit === 'sec' ? formatSeconds(v) : `${v}%`);
      const statusMap = {
        good: { cls: 'status-good', text: 'On Target' },
        improving: { cls: 'status-improving', text: 'Improving' },
        attention: { cls: 'status-attention', text: 'Focus Area' },
      };
      const st = statusMap[h.status] || statusMap.attention;
      const goalPrefix = h.direction === 'below' ? '< ' : '> ';
      hgHtml += `
        <div class="habit-card">
          <div class="habit-top">
            <span class="habit-name">${escapeHtml(h.label)}</span>
            <span class="status-pill ${st.cls}">${st.text}</span>
          </div>
          <div class="habit-numbers">
            <span class="habit-rolling">${fmtVal(h.rolling)}</span>
            <span class="habit-meta">${escapeHtml(h.window_label)}</span>
          </div>
          <div class="habit-meta">Baseline: <strong>${fmtVal(h.baseline)}</strong> • Goal: <strong>${goalPrefix}${fmtVal(h.target)}</strong></div>
          <p class="habit-tip">${escapeHtml(h.tip)}</p>
        </div>
      `;
    }
    hg.innerHTML = hgHtml;

    const dg = document.getElementById('diagnostics-grid');
    const diagTiles = [
      { title: 'Rapid as White', d: cs.rapid_white },
      { title: 'Rapid as Black', d: cs.rapid_black },
      { title: 'Blitz 5+0 (Recommended)', d: tc.blitz_5_0 },
      { title: 'Blitz 3+2', d: tc.blitz_3_2 },
    ];
    dg.innerHTML = diagTiles
      .map(
        (t) => `
        <div class="rating-tile">
          <div class="rt-mode">${t.title}</div>
          <div class="rt-num">${t.d ? t.d.win_pct : 0}% W</div>
          <div class="rt-sub">${t.d ? `${t.d.games} games (${t.d.win}W-${t.d.draw}D-${t.d.loss}L)` : ''}</div>
        </div>`
      )
      .join('');

    renderOpeningsList('openings-white-list', (openings && openings.white) || []);
    renderOpeningsList('openings-black-list', (openings && openings.black) || []);
  }

  function renderOpeningsList(elId, rows) {
    const el = document.getElementById(elId);
    if (!el) return;
    el.innerHTML = rows
      .map((r) => {
        const color = r.win_pct >= 51 ? '#10b981' : r.win_pct >= 44 ? '#f59e0b' : '#ef4444';
        return `
          <div class="op-row">
            <div class="op-row-top">
              <span>${escapeHtml(r.opening)}</span>
              <span>${r.win_pct}% W (${r.win}-${r.loss}, ${r.games}g)</span>
            </div>
            <div class="op-bar-track">
              <div class="op-bar-fill" style="width:${Math.min(100, r.win_pct)}%; background:${color};"></div>
            </div>
          </div>
        `;
      })
      .join('');
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function syncThinkGateButton() {
    const btn = document.getElementById('think-gate-toggle');
    const lbl = document.getElementById('think-gate-label');
    if (userSettings.thinkGateOn) {
      btn.classList.add('active');
      btn.setAttribute('aria-pressed', 'true');
      lbl.textContent = '5s Think Gate: ON';
    } else {
      btn.classList.remove('active');
      btn.setAttribute('aria-pressed', 'false');
      lbl.textContent = '5s Think Gate: OFF';
    }
  }

  function wireUiEvents() {
    document.querySelectorAll('.tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        document.querySelectorAll('.tab-btn').forEach((b) => {
          b.classList.toggle('active', b === btn);
          b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
        });
        document.getElementById('view-dojo').classList.toggle('hidden', tab !== 'dojo');
        document.getElementById('view-kpis').classList.toggle('hidden', tab !== 'kpis');
      });
    });

    document.getElementById('think-gate-toggle').addEventListener('click', () => {
      userSettings.thinkGateOn = !userSettings.thinkGateOn;
      saveSettings();
      syncThinkGateButton();
      if (!userSettings.thinkGateOn && gateTimerId) {
        clearGateTimer();
        hideThinkGate();
        const pz = filteredPuzzles[currentIndex];
        if (puzzlePhase === 'thinking') {
          if (setupAnimPending && pz) {
            snapBoardToPuzzleTarget(pz, true);
          } else {
            board.setInteractive(true);
          }
        }
      }
    });

    document.getElementById('btn-prev-puzzle').addEventListener('click', () => stepPuzzle(-1));
    document.getElementById('btn-next-puzzle-sm').addEventListener('click', () => stepPuzzle(1));
    document.getElementById('btn-flip-board').addEventListener('click', () => board.flip());

    window.addEventListener('keydown', (e) => {
      if (document.getElementById('view-dojo').classList.contains('hidden')) return;
      const pz = filteredPuzzles[currentIndex];
      if (linePlayer.steps && linePlayer.steps.length > 0 && pz && !e.shiftKey) {
        if (e.key === 'ArrowRight') {
          e.preventDefault();
          stopLinePlayer();
          if (linePlayer.stepIdx < linePlayer.steps.length - 1) {
            applyLineStepToBoard(pz, linePlayer.stepIdx + 1, true);
          }
          return;
        }
        if (e.key === 'ArrowLeft') {
          e.preventDefault();
          stopLinePlayer();
          if (linePlayer.stepIdx > -1) {
            applyLineStepToBoard(pz, linePlayer.stepIdx - 1, false);
          }
          return;
        }
      }
      if (e.key === 'ArrowRight') stepPuzzle(1);
      if (e.key === 'ArrowLeft') stepPuzzle(-1);
      if (e.key === 'f' || e.key === 'F') board.flip();
    });

    document.getElementById('btn-reset-progress').addEventListener('click', () => {
      if (window.confirm('Reset local spaced-repetition mastery and streak?')) {
        srsState = { cards: {}, streak: 0 };
        saveSrs();
        updateMasteryHeader();
        rebuildFilteredList(null);
        loadCurrentPuzzle(false);
      }
    });
  }

  async function init() {
    board = new InteractiveBoard(document.getElementById('board-stage'), handleUserMove);
    syncThinkGateButton();
    wireUiEvents();

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    }

    try {
      const resp = await fetch('./data.json', { cache: 'no-cache' });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      appData = await resp.json();

      const uname = (appData.player && appData.player.username) || 'apilaskowski';
      document.getElementById('sync-subtitle').textContent = `${uname} • Synced ${appData.generated_display || ''}`;

      updateMasteryHeader();
      rebuildFilteredList(null);
      loadCurrentPuzzle(true);
      renderKpisView();
    } catch (err) {
      document.getElementById('sync-subtitle').textContent = 'Offline or failed to load data.json';
      document.getElementById('coach-body').innerHTML = `<div class="feedback-box feedback-bad"><p class="fb-text">Could not load puzzle data (${escapeHtml(err.message)}).</p></div>`;
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();

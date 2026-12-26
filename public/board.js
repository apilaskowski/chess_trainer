/**
 * High-DPI Interactive SVG Chessboard with Staunton vector pieces,
 * mobile touch drag-and-drop + tap-to-move, legal move dots, and tactical arrows.
 */
(function (global) {
  'use strict';

  // Crisp Staunton SVG piece definitions (45x45 viewBox)
  const PIECE_SVGS = {
    wp: '<path d="M22.5 9c-2.21 0-4 1.79-4 4 0 .89.29 1.71.78 2.38C17.33 16.5 16 18.59 16 21c0 2.03.94 3.84 2.41 5.03-3 1.06-7.41 5.55-7.41 13.47h23c0-7.92-4.41-12.41-7.41-13.47 1.47-1.19 2.41-3 2.41-5.03 0-2.41-1.33-4.5-3.28-5.62.49-.67.78-1.49.78-2.38 0-2.21-1.79-4-4-4z" fill="#fff" stroke="#1e293b" stroke-width="1.6" stroke-linecap="round"/>',
    wn: '<g fill="none" fill-rule="evenodd" stroke="#1e293b" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21" fill="#fff"/><path d="M24 18c.38 2.91-5.55 7.37-8 9-3 2-2.82 4.34-5 4-1.042-.94 1.41-3.04 0-3-1 0 .19 1.23-1 2-1 0-4.003 1-4-4 0-2 6-12 6-12s1.89-1.9 2-3.5c-.73-.994-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.78-1.992 2.5-3c1 0 1 3 1 3" fill="#fff"/><circle cx="15.5" cy="15.5" r="1" fill="#1e293b"/></g>',
    wb: '<g fill="none" fill-rule="evenodd" stroke="#1e293b" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><g fill="#fff"><path d="M9 36c3.39-.97 10.11.43 13.5-2 3.39 2.43 10.11 1.03 13.5 2 0 0 1.65.54 3 2-.68.97-1.65.99-3 .5-3.39-.97-10.11.46-13.5-1-3.39 1.46-10.11.03-13.5 1-1.354.49-2.323.47-3-.5 1.354-1.94 3-2 3-2z"/><path d="M15 32c2.5 2.5 12.5 2.5 15 0 .5-1.5 0-2 0-2 0-2.5-2.5-4-2.5-4 5.5-1.5 6-11.5-5-15.5-11 4-10.5 14-5 15.5 0 0-2.5 1.5-2.5 4 0 0-.5.5 0 2z"/><circle cx="22.5" cy="8" r="2.5"/></g><path d="M17.5 26h10M15 30h15m-7.5-14.5v5M20 18h5"/></g>',
    wr: '<g fill="#fff" fill-rule="evenodd" stroke="#1e293b" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 39h27v-3H9v3zM12 36v-4h21v4H12zM11 14V9h4v2h5V9h5v2h5V9h4v5"/><path d="M34 14l-3 3H14l-3-3"/><path d="M31 17v12.5H14V17"/><path d="M31 29.5l1.5 2.5h-20l1.5-2.5"/><path d="M11 14h23" fill="none"/></g>',
    wq: '<g fill="#fff" fill-rule="evenodd" stroke="#1e293b" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M8 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0zM24.5 7.5a2 2 0 1 1-4 0 2 2 0 1 1 4 0zM41 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0zM16 8.5a2 2 0 1 1-4 0 2 2 0 1 1 4 0zM33 9a2 2 0 1 1-4 0 2 2 0 1 1 4 0z"/><path d="M9 26c8.5-1.5 21-1.5 27 0l2-12-7 11V11l-5.5 13.5-3-15-3 15-5.5-14V25L7 14l2 12z"/><path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5-1.5-18.5-1.5-27 0z"/><path d="M11.5 30c3.5-1 18.5-1 22 0M12 33.5c6-1 15-1 21 0" fill="none"/></g>',
    wk: '<g fill="none" fill-rule="evenodd" stroke="#1e293b" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M22.5 11.63V6M20 8h5"/><path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5" fill="#fff"/><path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V27v-3.5c-3.5-7.5-13-10.5-16-4-3 6 5 10 5 10V37z" fill="#fff"/><path d="M11.5 30c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0"/></g>',
    bp: '<path d="M22.5 9c-2.21 0-4 1.79-4 4 0 .89.29 1.71.78 2.38C17.33 16.5 16 18.59 16 21c0 2.03.94 3.84 2.41 5.03-3 1.06-7.41 5.55-7.41 13.47h23c0-7.92-4.41-12.41-7.41-13.47 1.47-1.19 2.41-3 2.41-5.03 0-2.41-1.33-4.5-3.28-5.62.49-.67.78-1.49.78-2.38 0-2.21-1.79-4-4-4z" fill="#1e293b" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round"/>',
    bn: '<g fill="none" fill-rule="evenodd" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21" fill="#1e293b"/><path d="M24 18c.38 2.91-5.55 7.37-8 9-3 2-2.82 4.34-5 4-1.042-.94 1.41-3.04 0-3-1 0 .19 1.23-1 2-1 0-4.003 1-4-4 0-2 6-12 6-12s1.89-1.9 2-3.5c-.73-.994-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.78-1.992 2.5-3c1 0 1 3 1 3" fill="#1e293b"/><circle cx="15.5" cy="15.5" r="1" fill="#f8fafc" stroke="none"/><path d="M24.55 10.4l-.45 1.45.5.15c3.15 1 5.65 2.49 7.9 6.75S35.75 29.06 35.25 39l-.05.5h2.25l.05-.5c.5-10.06-.88-16.85-3.25-21.34-2.37-4.49-5.79-6.64-9.19-7.16l-.51-.1z" fill="#f8fafc" stroke="none"/></g>',
    bb: '<g fill="none" fill-rule="evenodd" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><g fill="#1e293b"><path d="M9 36c3.39-.97 10.11.43 13.5-2 3.39 2.43 10.11 1.03 13.5 2 0 0 1.65.54 3 2-.68.97-1.65.99-3 .5-3.39-.97-10.11.46-13.5-1-3.39 1.46-10.11.03-13.5 1-1.354.49-2.323.47-3-.5 1.354-1.94 3-2 3-2z"/><path d="M15 32c2.5 2.5 12.5 2.5 15 0 .5-1.5 0-2 0-2 0-2.5-2.5-4-2.5-4 5.5-1.5 6-11.5-5-15.5-11 4-10.5 14-5 15.5 0 0-2.5 1.5-2.5 4 0 0-.5.5 0 2z"/><circle cx="22.5" cy="8" r="2.5"/></g><path d="M17.5 26h10M15 30h15m-7.5-14.5v5M20 18h5" stroke="#f8fafc"/></g>',
    br: '<g fill="#1e293b" fill-rule="evenodd" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 39h27v-3H9v3zM12.5 32l1.5-2.5h17l1.5 2.5h-20zM12 36v-4h21v4H12z"/><path d="M14 29.5v-13h17v13H14z"/><path d="M14 16.5L11 14h23l-3 2.5H14zM11 14V9h4v2h5V9h5v2h5V9h4v5H11z"/><path d="M12 35.5h21M13 31.5h19M14 29.5h17M14 16.5h17M11 14h23" fill="none" stroke="#f8fafc" stroke-width="1"/></g>',
    bq: '<g fill="#1e293b" fill-rule="evenodd" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="12" r="2.5"/><circle cx="14" cy="9" r="2.5"/><circle cx="22.5" cy="8" r="2.5"/><circle cx="31" cy="9" r="2.5"/><circle cx="39" cy="12" r="2.5"/><path d="M9 26c8.5-1.5 21-1.5 27 0l2.5-12.5L31 25l-.3-14.1-5.2 13.6-3-14.5-3 14.5-5.2-13.6L14 25 6.5 13.5 9 26z"/><path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5-1.5-18.5-1.5-27 0z"/><path d="M11.5 30c3.5-1 18.5-1 22 0M12 33.5c6-1 15-1 21 0" fill="none" stroke="#f8fafc"/></g>',
    bk: '<g fill="none" fill-rule="evenodd" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22.5 11.63V6M20 8h5" stroke="#1e293b" stroke-width="1.8"/><path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5" fill="#1e293b"/><path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V27v-3.5c-3.5-7.5-13-10.5-16-4-3 6 5 10 5 10V37z" fill="#1e293b"/><path d="M11.5 30c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0" stroke="#f8fafc"/></g>',
  };

  const ARROW_COLORS = {
    red: 'rgba(220, 38, 38, 0.85)',
    green: 'rgba(16, 185, 129, 0.88)',
    amber: 'rgba(245, 158, 11, 0.86)',
    blue: 'rgba(37, 99, 235, 0.85)',
  };

  class InteractiveBoard {
    constructor(containerEl, onMoveCallback) {
      this.container = containerEl;
      this.onMove = onMoveCallback;
      this.orientation = 'white'; // 'white' | 'black'
      this.state = ChessRules.parseFen('8/8/8/8/8/8/8/8 w - - 0 1');
      this.candidates = {}; // uci -> candidate object
      this.interactive = false;
      this.selectedSq = null;
      this.lastMove = null; // [fromSq, toSq]
      this.checkSq = null;
      this.arrows = []; // [[fromSq, toSq, colorName], ...]
      this.dragging = null; // { fromSq, ghostEl }

      this._initDom();
    }

    _initDom() {
      this.container.innerHTML = '';
      this.boardEl = document.createElement('div');
      this.boardEl.className = 'chessboard';

      this.squaresLayer = document.createElement('div');
      this.squaresLayer.className = 'squares-layer';

      this.svgOverlay = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      this.svgOverlay.setAttribute('viewBox', '0 0 800 800');
      this.svgOverlay.setAttribute('class', 'arrow-overlay');

      this.promoModal = document.createElement('div');
      this.promoModal.className = 'promo-modal hidden';

      this.boardEl.appendChild(this.squaresLayer);
      this.boardEl.appendChild(this.svgOverlay);
      this.boardEl.appendChild(this.promoModal);
      this.container.appendChild(this.boardEl);

      this.promoModal.addEventListener('click', (e) => {
        if (e.target === this.promoModal) {
          e.stopPropagation();
          this.promoModal.classList.add('hidden');
          this.render();
        }
      });

      this.boardEl.addEventListener('pointerdown', (e) => this._onPointerDown(e));
      window.addEventListener('pointermove', (e) => this._onPointerMove(e));
      window.addEventListener('pointerup', (e) => this._onPointerUp(e));
      window.addEventListener('pointercancel', (e) => this._onPointerCancel(e));
      window.addEventListener('blur', () => this._clearDragGhost());
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !this.promoModal.classList.contains('hidden')) {
          this.promoModal.classList.add('hidden');
          this.render();
        }
      });
    }

    _clearDragGhost() {
      if (this.dragging) {
        if (this.dragging.ghostEl) {
          this.dragging.ghostEl.remove();
        }
        this.dragging = null;
      }
    }

    setPosition({ state, orientation, candidates, interactive, lastMove, checkSq, arrows, animateFromTo }) {
      this._clearDragGhost();
      if (state) this.state = state;
      if (orientation) this.orientation = orientation;
      if (candidates !== undefined) this.candidates = candidates || {};
      if (interactive !== undefined) this.interactive = interactive;
      if (lastMove !== undefined) this.lastMove = lastMove;
      if (checkSq !== undefined) this.checkSq = checkSq;
      if (arrows !== undefined) this.arrows = arrows || [];
      this.selectedSq = null;
      this.promoModal.classList.add('hidden');
      this.render(animateFromTo || null);
    }

    setInteractive(flag) {
      this.interactive = flag;
      if (!flag) {
        this._clearDragGhost();
        this.selectedSq = null;
        this.promoModal.classList.add('hidden');
      }
      this.render();
    }

    flip() {
      this.orientation = this.orientation === 'white' ? 'black' : 'white';
      this.render();
    }

    _legalTargetsFrom(fromSq) {
      const map = {}; // toSq -> [uci, ...]
      for (const uci of Object.keys(this.candidates)) {
        if (uci.slice(0, 2) === fromSq) {
          const toSq = uci.slice(2, 4);
          if (!map[toSq]) map[toSq] = [];
          map[toSq].push(uci);
        }
      }
      return map;
    }

    _sqCenterPx(sq) {
      const { file, rank } = ChessRules.sqToCoords(sq);
      const col = this.orientation === 'white' ? file : 7 - file;
      const row = this.orientation === 'white' ? 7 - rank : rank;
      return {
        x: col * 100 + 50,
        y: row * 100 + 50,
      };
    }

    _eventToSquare(e) {
      const rect = this.boardEl.getBoundingClientRect();
      const relX = (e.clientX - rect.left) / rect.width;
      const relY = (e.clientY - rect.top) / rect.height;
      if (relX < 0 || relX >= 1 || relY < 0 || relY >= 1) return null;
      const col = Math.floor(relX * 8);
      const row = Math.floor(relY * 8);
      const file = this.orientation === 'white' ? col : 7 - col;
      const rank = this.orientation === 'white' ? 7 - row : row;
      return ChessRules.coordsToSq(file, rank);
    }

    _onPointerDown(e) {
      if (!e.isPrimary) return;
      if (!this.interactive || !this.promoModal.classList.contains('hidden')) return;
      this._clearDragGhost();
      const sq = this._eventToSquare(e);
      if (!sq) return;

      // If a piece is already selected and user tapped a valid destination square
      if (this.selectedSq) {
        const targets = this._legalTargetsFrom(this.selectedSq);
        if (targets[sq]) {
          e.preventDefault();
          this._commitMoveSelection(this.selectedSq, sq, targets[sq]);
          return;
        }
      }

      const targetsFromTapped = this._legalTargetsFrom(sq);
      if (Object.keys(targetsFromTapped).length > 0) {
        e.preventDefault();
        this.selectedSq = sq;
        this.render();

        // Start drag ghost
        const piece = this.state.pieces[sq];
        if (piece) {
          const ghost = document.createElement('div');
          ghost.className = 'drag-ghost';
          ghost.innerHTML = `<svg viewBox="0 0 45 45">${PIECE_SVGS[piece.color + piece.type]}</svg>`;
          document.body.appendChild(ghost);
          this.dragging = { fromSq: sq, ghostEl: ghost, pointerId: e.pointerId };
          this._moveGhost(e);
        }
      } else {
        this.selectedSq = null;
        this.render();
      }
    }

    _moveGhost(e) {
      if (!this.dragging) return;
      const rect = this.boardEl.getBoundingClientRect();
      const sz = rect.width / 8;
      this.dragging.ghostEl.style.width = `${sz * 1.08}px`;
      this.dragging.ghostEl.style.height = `${sz * 1.08}px`;
      this.dragging.ghostEl.style.left = `${e.clientX}px`;
      this.dragging.ghostEl.style.top = `${e.clientY}px`;
    }

    _onPointerMove(e) {
      if (!this.dragging || e.pointerId !== this.dragging.pointerId) return;
      this._moveGhost(e);
    }

    _onPointerUp(e) {
      if (!this.dragging || e.pointerId !== this.dragging.pointerId) return;
      const { fromSq } = this.dragging;
      this._clearDragGhost();

      const dropSq = this._eventToSquare(e);
      if (dropSq && dropSq !== fromSq) {
        const targets = this._legalTargetsFrom(fromSq);
        if (targets[dropSq]) {
          this._commitMoveSelection(fromSq, dropSq, targets[dropSq]);
          return;
        }
      }
      this.render();
    }

    _onPointerCancel(e) {
      if (!this.dragging || (e && e.pointerId !== undefined && e.pointerId !== this.dragging.pointerId)) return;
      this._clearDragGhost();
      this.render();
    }

    _commitMoveSelection(fromSq, toSq, matchingUcis) {
      this.selectedSq = null;
      if (matchingUcis.length === 1) {
        this.render();
        this.onMove(matchingUcis[0]);
        return;
      }
      // Promotion choice needed
      const piece = this.state.pieces[fromSq];
      const colorChar = piece ? piece.color : 'w';
      this.promoModal.innerHTML = '';
      for (const pType of ['q', 'r', 'b', 'n']) {
        const match = matchingUcis.find((u) => u[4] === pType);
        if (!match) continue;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'promo-choice-btn';
        btn.innerHTML = `<svg viewBox="0 0 45 45">${PIECE_SVGS[colorChar + pType]}</svg>`;
        btn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          this.promoModal.classList.add('hidden');
          this.onMove(match);
        });
        this.promoModal.appendChild(btn);
      }
      this.promoModal.classList.remove('hidden');
    }

    render(animateFromTo) {
      this.squaresLayer.innerHTML = '';
      const legalTargets = this.selectedSq ? this._legalTargetsFrom(this.selectedSq) : {};

      for (let row = 0; row < 8; row++) {
        for (let col = 0; col < 8; col++) {
          const file = this.orientation === 'white' ? col : 7 - col;
          const rank = this.orientation === 'white' ? 7 - row : row;
          const sq = ChessRules.coordsToSq(file, rank);
          const isLight = (file + rank) % 2 === 1;

          const sqEl = document.createElement('div');
          let cls = `sq ${isLight ? 'sq-light' : 'sq-dark'}`;
          if (this.selectedSq === sq) cls += ' sq-selected';
          if (this.lastMove && (this.lastMove[0] === sq || this.lastMove[1] === sq)) {
            cls += ' sq-last-move';
          }
          if (this.checkSq === sq) cls += ' sq-in-check';
          sqEl.className = cls;
          sqEl.dataset.sq = sq;

          // Edge coordinate labels
          if (col === 0) {
            const rankLbl = document.createElement('span');
            rankLbl.className = 'coord-rank';
            rankLbl.textContent = String(rank + 1);
            sqEl.appendChild(rankLbl);
          }
          if (row === 7) {
            const fileLbl = document.createElement('span');
            fileLbl.className = 'coord-file';
            fileLbl.textContent = ChessRules.FILES[file];
            sqEl.appendChild(fileLbl);
          }

          const piece = this.state.pieces[sq];
          if (piece) {
            const pWrap = document.createElement('div');
            pWrap.className = 'piece-svg-wrap';
            pWrap.innerHTML = `<svg viewBox="0 0 45 45">${PIECE_SVGS[piece.color + piece.type]}</svg>`;
            sqEl.appendChild(pWrap);
          }

          if (legalTargets[sq]) {
            const hintDot = document.createElement('div');
            hintDot.className = piece ? 'legal-capture-ring' : 'legal-move-dot';
            sqEl.appendChild(hintDot);
          }

          this.squaresLayer.appendChild(sqEl);
        }
      }

      if (animateFromTo && animateFromTo.length === 2 && animateFromTo[0] !== animateFromTo[1]) {
        const [fromSq, toSq] = animateFromTo;
        const toEl = this.squaresLayer.querySelector(`[data-sq="${toSq}"]`);
        const pWrap = toEl ? toEl.querySelector('.piece-svg-wrap') : null;
        if (pWrap) {
          const fc = ChessRules.sqToCoords(fromSq);
          const tc = ChessRules.sqToCoords(toSq);
          const fromCol = this.orientation === 'white' ? fc.file : 7 - fc.file;
          const fromRow = this.orientation === 'white' ? 7 - fc.rank : fc.rank;
          const toCol = this.orientation === 'white' ? tc.file : 7 - tc.file;
          const toRow = this.orientation === 'white' ? 7 - tc.rank : tc.rank;
          const dxPct = ((fromCol - toCol) * 100) / 0.88;
          const dyPct = ((fromRow - toRow) * 100) / 0.88;
          pWrap.style.transition = 'none';
          pWrap.style.zIndex = '9';
          pWrap.style.transform = `translate(${dxPct}%, ${dyPct}%)`;
          // Force reflow so browser starts transition cleanly
          void pWrap.getBoundingClientRect();
          pWrap.style.transition = 'transform 240ms cubic-bezier(0.22, 1, 0.36, 1)';
          pWrap.style.transform = 'translate(0, 0)';
        }
      }

      this._renderArrows();
    }

    _renderArrows() {
      let defs = '<defs>';
      for (const [name, col] of Object.entries(ARROW_COLORS)) {
        defs += `
          <marker id="arrowhead-${name}" markerWidth="4.2" markerHeight="4.2" refX="2.7" refY="2.1" orient="auto">
            <polygon points="0 0, 4.2 2.1, 0 4.2" fill="${col}"/>
          </marker>`;
      }
      defs += '</defs>';

      let paths = '';
      for (const arr of this.arrows) {
        if (!arr || arr.length < 2) continue;
        const [fromSq, toSq, rawColor] = arr;
        if (!fromSq || !toSq || fromSq === toSq) continue;
        const colorKey = ARROW_COLORS[rawColor] ? rawColor : 'red';
        const stroke = ARROW_COLORS[colorKey];
        const p1 = this._sqCenterPx(fromSq);
        const p2 = this._sqCenterPx(toSq);
        const dx = p2.x - p1.x;
        const dy = p2.y - p1.y;
        const len = Math.hypot(dx, dy) || 1;
        // Shorten endpoints slightly so arrow sits cleanly between square centers
        const startX = p1.x + (dx / len) * 18;
        const startY = p1.y + (dy / len) * 18;
        const endX = p2.x - (dx / len) * 24;
        const endY = p2.y - (dy / len) * 24;
        paths += `<line x1="${startX}" y1="${startY}" x2="${endX}" y2="${endY}" stroke="${stroke}" stroke-width="15" stroke-linecap="round" marker-end="url(#arrowhead-${colorKey})" />`;
      }
      this.svgOverlay.innerHTML = defs + paths;
    }
  }

  global.InteractiveBoard = InteractiveBoard;
})(window);

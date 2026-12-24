/**
 * Lightweight, zero-dependency FEN parser and UCI move state applicator.
 * Legal puzzle candidates come directly from Python-Chess in data.json,
 * guaranteeing 100% FIDE-accurate legality while keeping state transitions instant.
 */
(function (global) {
  'use strict';

  const FILES = 'abcdefgh';

  function sqToCoords(sq) {
    const file = FILES.indexOf(sq[0]);
    const rank = parseInt(sq[1], 10) - 1; // 0 = rank 1, 7 = rank 8
    return { file, rank };
  }

  function coordsToSq(file, rank) {
    if (file < 0 || file > 7 || rank < 0 || rank > 7) return null;
    return FILES[file] + String(rank + 1);
  }

  function parseFen(fen) {
    const parts = fen.trim().split(/\s+/);
    const rows = parts[0].split('/');
    const pieces = {}; // sq -> { color: 'w'|'b', type: 'p'|'n'|'b'|'r'|'q'|'k' }
    for (let r = 0; r < 8; r++) {
      const rank = 7 - r;
      let file = 0;
      for (const ch of rows[r]) {
        if (ch >= '1' && ch <= '8') {
          file += parseInt(ch, 10);
        } else {
          const color = ch === ch.toUpperCase() ? 'w' : 'b';
          const type = ch.toLowerCase();
          pieces[coordsToSq(file, rank)] = { color, type };
          file += 1;
        }
      }
    }
    return {
      pieces,
      turn: parts[1] || 'w',
      castling: parts[2] || '-',
      ep: parts[3] && parts[3] !== '-' ? parts[3] : null,
    };
  }

  function cloneState(state) {
    const pieces = {};
    for (const [k, v] of Object.entries(state.pieces)) {
      pieces[k] = { color: v.color, type: v.type };
    }
    return {
      pieces,
      turn: state.turn,
      castling: state.castling,
      ep: state.ep,
    };
  }

  function applyUciMove(state, uci) {
    if (!uci || uci.length < 4) return cloneState(state);
    const next = cloneState(state);
    const fromSq = uci.slice(0, 2);
    const toSq = uci.slice(2, 4);
    const promo = uci.length >= 5 ? uci[4].toLowerCase() : null;

    const moving = next.pieces[fromSq];
    if (!moving) return next;

    const fromC = sqToCoords(fromSq);
    const toC = sqToCoords(toSq);

    // En-passant capture: pawn moves diagonally onto empty square
    if (moving.type === 'p' && fromC.file !== toC.file && !next.pieces[toSq]) {
      const capSq = coordsToSq(toC.file, fromC.rank);
      if (capSq) delete next.pieces[capSq];
    }

    // Castling rook movement
    if (moving.type === 'k' && Math.abs(toC.file - fromC.file) === 2) {
      if (toC.file === 6) {
        // Kingside
        const rFrom = coordsToSq(7, fromC.rank);
        const rTo = coordsToSq(5, fromC.rank);
        if (next.pieces[rFrom]) {
          next.pieces[rTo] = next.pieces[rFrom];
          delete next.pieces[rFrom];
        }
      } else if (toC.file === 2) {
        // Queenside
        const rFrom = coordsToSq(0, fromC.rank);
        const rTo = coordsToSq(3, fromC.rank);
        if (next.pieces[rFrom]) {
          next.pieces[rTo] = next.pieces[rFrom];
          delete next.pieces[rFrom];
        }
      }
    }

    delete next.pieces[fromSq];
    next.pieces[toSq] = {
      color: moving.color,
      type: promo || moving.type,
    };
    next.turn = moving.color === 'w' ? 'b' : 'w';
    next.ep = null;
    return next;
  }

  function findKingSquare(state, colorChar) {
    for (const [sq, p] of Object.entries(state.pieces)) {
      if (p.color === colorChar && p.type === 'k') return sq;
    }
    return null;
  }

  global.ChessRules = {
    FILES,
    sqToCoords,
    coordsToSq,
    parseFen,
    cloneState,
    applyUciMove,
    findKingSquare,
  };
})(window);

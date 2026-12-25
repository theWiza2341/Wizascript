// Boss Mode (1.10.0): small movements for cards that otherwise just appear or vanish. The game redraws the whole board or
// hand at once, so a summoned or drawn card pops into place and a dead one is gone in the same frame. A card that wasn't
// on the page before grows in, one that left the board fades out. Only looks: nothing waits for it, and nothing is moved
// (the individual `scale` property is used, so the game's own transforms stay).
const CSS = `
@keyframes wz-card-in { from { scale: .82; opacity: .15; } to { scale: 1; opacity: 1; } }
@keyframes wz-card-out { to { scale: .86; opacity: 0; } }
.wz-card-in { animation: wz-card-in .22s ease-out; }
.wz-card-ghost { position: fixed !important; margin: 0 !important; pointer-events: none !important; z-index: 40; animation: wz-card-out .36s ease-in forwards; }`;

export function startCardMotion(doc = document) {
  const W = doc.defaultView; if (!W || !W.MutationObserver || (W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches)) return false;
  const areas = [doc.getElementById('board'), doc.getElementById('handCards')].filter(Boolean); if (!areas.length) return false;
  const st = doc.createElement('style'); st.textContent = CSS; (doc.head || doc.documentElement).append(st);
  const known = new Map();   // card id -> { board, rect }
  const cardsIn = (root) => [...root.querySelectorAll('.card')].filter((c) => /^\d+$/.test(c.id) && !c.classList.contains('wz-card-ghost'));
  let first = true;
  function look(list) {
    const now = new Map();
    for (const area of areas) for (const c of cardsIn(area)) now.set(c.id, { c, board: area.id === 'board' });
    if (!first) {
      for (const [id, x] of now) if (!known.has(id)) { x.c.classList.add('wz-card-in'); x.c.addEventListener('animationend', () => x.c.classList.remove('wz-card-in'), { once: true }); }
      const gone = new Map(); for (const m of list) for (const n of m.removedNodes) if (n.nodeType === 1 && n.classList.contains('card')) gone.set(n.id, n); else if (n.nodeType === 1) for (const c of n.querySelectorAll('.card')) gone.set(c.id, c);
      for (const [id, was] of known) {
        if (now.has(id) || !was.board || !was.rect || !was.rect.width || !gone.has(id) || doc.getElementById(id)) continue;
        const g = gone.get(id).cloneNode(true); g.removeAttribute('id'); g.removeAttribute('onclick'); g.classList.remove('wz-card-in', 'fight', 'doingEffect', 'affected'); g.classList.add('wz-card-ghost');
        g.style.left = `${was.rect.left}px`; g.style.top = `${was.rect.top}px`; g.style.opacity = ''; g.style.display = '';
        doc.body.append(g); setTimeout(() => g.remove(), 400);
      }
    }
    first = false; known.clear();
    for (const [id, x] of now) { const r = x.board ? x.c.getBoundingClientRect() : null; known.set(id, { board: x.board, rect: r && { left: r.left, top: r.top, width: r.width } }); }
  }
  const ob = new W.MutationObserver((list) => { try { look(list); } catch (e) { ob.disconnect(); } });
  for (const a of areas) ob.observe(a, { childList: true, subtree: true });
  look([]);
  return true;
}

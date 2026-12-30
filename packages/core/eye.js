// packages/core/eye.js (1.10.0)
//
// "Dynamic Spectators in your Matches" (Miscellaneous): an eye and a number while Wizascript players watch your match, never who.
// This is what's on the page; the number comes from misc/viewers.js (the game's own matches), boss-mode/watch-host.js (boss matches)
// or deltacards/duel/watch.js (matches between two players).
//
// It sits right above the turn timer and stays there: the game takes the timer away during the other player's turn. So the spot is
// read once, from the timer's own style (that also works while it's hidden), after UnderScript had its say: its battle log on the
// left side moves the timer down and ends right above it, so the log makes room while the eye is there.
// A match without a timer (Story, some bosses): right above your avatar, the last thing on that side.
import { storedOn } from './stored.js';

const GAP = 2; const HEIGHT = 28;
const RED = '#ff4b4b';
const ICON = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M1.5 12S5.5 5 12 5s10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"/><circle cx="12" cy="12" r="3.2" fill="currentColor" stroke="none"/></svg>';
export const eyeOn = () => storedOn('misc.viewers.enabled');
let eye = null; let shown = 0;

function place() {
  const px = (v, or) => (Number.isFinite(parseFloat(v)) ? parseFloat(v) : or); const timer = document.querySelector('.timer'); const by = timer || document.getElementById('yourAvatar'); if (!by || !by.parentElement) return false;
  const st = getComputedStyle(by); let top = px(st.top, timer ? 280 : by.offsetTop); if (!timer) top -= Math.max(0, 64 - by.offsetHeight);   // (its picture isn't there yet)
  top -= HEIGHT + GAP; const left = px(st.left, -64); const width = px(st.width, 64);
  Object.assign(eye.style, { position: 'absolute', left: `${timer || width >= 40 ? left : -64}px`, top: `${top}px`, width: `${width >= 40 ? width : 64}px` });
  by.parentElement.append(eye); const log = document.querySelector('#game-history.left');
  if (log) { const at = getComputedStyle(log); const from = px(at.top, 70); if (from < top && from + px(at.height, 0) > top) eye.dataset.log = `${top - GAP - from}px`; }
  return true;
}
export function showEye(n) {
  shown = Math.max(0, Number(n) || 0); if (!eye && (!shown || !eyeOn())) return;
  if (!eye) {
    eye = document.createElement('div'); eye.id = 'wz-eye'; eye.innerHTML = `${ICON}<span></span>`;
    // (z-index: over UnderScript's battle log, under every window)
    eye.style.cssText = `box-sizing:border-box;height:${HEIGHT}px;z-index:2;display:none;align-items:center;justify-content:center;gap:5px;background:rgba(0,0,0,.65);color:${RED};font-size:16px;font-weight:bold;line-height:1;cursor:default`;
    if (!place()) { Object.assign(eye.style, { position: 'fixed', left: '8px', top: '8px', padding: '0 8px' }); document.body.append(eye); }   // (no timer on this page)
  }
  eye.lastChild.textContent = shown > 99 ? '99+' : String(shown); eye.title = shown === 1 ? 'A Wizascript player is watching this match' : 'Wizascript players watching this match';
  eye.style.display = shown ? 'flex' : 'none';
  const log = document.querySelector('#game-history'); if (log && eye.dataset.log) log.style.height = shown && log.classList.contains('left') ? eye.dataset.log : '';
}

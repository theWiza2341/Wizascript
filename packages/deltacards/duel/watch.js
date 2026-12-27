// packages/deltacards/duel/watch.js (1.10.0)
//
// Spectating a match between two players, the players' end: each player's own browser passes on its side of the match to the
// room (Worker src/duel.js), which hands it to whoever watches that side (boss-mode/watch-view.js). As on Undercards, spectators
// see no hand, unless they're a friend of the player they watch. This browser decides that, from its own friends list
// (Undercards gives it to the page; noted in the game room, kept in this browser only). Nothing is sent while nobody watches.
//   'p': the match without your hand (the engine makes that view itself, py/duel.py)    'h': what your page gets, for friends
import { VIEWER_DROP } from '../../boss-mode/watch-host.js';

const KEY = 'wzDuel.friends'; const GAP = 250; const MAX = 200_000;
export function noteFriends(W) { try { localStorage.setItem(KEY, JSON.stringify((Array.isArray(W.selfFriends) ? W.selfFriends : []).flatMap((f) => (f ? [f.username, f.name] : [])).filter(Boolean).map((x) => String(x).toLowerCase()))); } catch (e) { /* then nobody counts as a friend */ } }
function isFriend(W, name) {
  const low = String(name).toLowerCase(); if (Array.isArray(W.selfFriends) && W.selfFriends.some((f) => f && [f.username, f.name].some((x) => String(x || '').toLowerCase() === low))) return true;
  try { return JSON.parse(localStorage.getItem(KEY) || '[]').includes(low); } catch (e) { return false; }
}
const actionOf = (t) => (/"action"\s*:\s*"([^"]+)"/.exec(String(t).slice(0, 80)) || [])[1];

// send(message) -> false while there's no connection; snapshot(k) -> the match as it stands (a list of messages); content() -> its own cards
export function createDuelWatch({ W, send, snapshot, content, note }) {
  let begun = false; const asked = new Set();   // full views asked for while the match is still loading here
  const on = { p: 0, h: 0 }; const buf = { p: [], h: [] }; let timer = null; let last = 0; let badge = null;
  function flush() {
    clearTimeout(timer); timer = null;
    while (buf.p.length || buf.h.length) {
      const m = { t: 'f' }; let size = 0;
      for (const k of ['p', 'h']) { const out = []; while (buf[k].length && (!size || size + buf[k][0].length < MAX)) { size += buf[k][0].length; out.push(buf[k].shift()); } if (out.length) m[k] = out; }
      if (!send(m)) { buf.p.length = buf.h.length = 0; return; }   // (they load it anew once we're back)
      last = Date.now();
    }
  }
  function push(k, text) { if (!on[k] || VIEWER_DROP.has(actionOf(text)) || actionOf(text) === 'connect') return; buf[k].push(text); if (!timer) timer = setTimeout(flush, Math.max(0, GAP - (Date.now() - last))); }
  function show() {
    const n = on.p + on.h; if (!badge) { if (!n) return; badge = document.createElement('div'); badge.id = 'wzb-watching'; badge.style.cssText = 'position:fixed;left:8px;top:8px;z-index:1000;padding:2px 8px;background:rgba(0,0,0,.65);color:#fff;border:1px solid #fff;border-radius:10px;font:12px/1.5 sans-serif;pointer-events:none'; document.body.append(badge); }
    badge.textContent = `\u{1F441} ${n} watching you`; badge.style.display = n ? '' : 'none';
  }
  function full(k) {
    if (!begun) { asked.add(k); return; }
    try { const list = snapshot(k); flush(); send({ t: 'snap', k, c: content(), m: list.map((x) => JSON.stringify(x)) }); } catch (e) { note('watch: no full view', String(e)); }
  }
  return {
    flush,
    start() { begun = true; for (const k of asked) full(k); asked.clear(); },
    // your page's own messages, and the engine's view without your hand
    own(text) { push('h', text); if (/^(getEmote|getVictory|getDefeat|getResult)$/.test(actionOf(text))) push('p', text); },
    pub(list) { for (const e of list) push('p', JSON.stringify(e)); },
    // the room's messages about spectators. -> true when it was one
    on(m) {
      if (m.t === 'v') { on.p = Number(m.p) || 0; on.h = Number(m.h) || 0; for (const k of ['p', 'h']) if (!on[k]) buf[k].length = 0; show(); return true; }
      if (m.t === 'look') { send({ t: 'let', id: m.id, on: isFriend(W, m.name) }); return true; }
      if (m.t === 'snap?') { full(m.k === 'h' ? 'h' : 'p'); return true; }
      return false;
    },
    hide() { if (badge) badge.style.display = 'none'; }, counts: () => ({ ...on }),
  };
}

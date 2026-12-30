// packages/misc/viewers.js (1.10.0)
//
// How many Wizascript players watch your match, for the game's own matches (Worker 1.34, /v1/watch/eye). Shown by core/eye.js.
//   - Watching a match: this page counts as one. Only the match's number goes to the server, no name and no account, and only
//     while the page is open. (After a few seconds: UC TV passes through many matches.)
//   - Your own match: only with the setting on, the page is told the number.
// Boss and Deltacards matches know their own viewers.
import { server } from '../core/account.js';
import { eyeOn, showEye } from '../core/eye.js';
import { matchesPage } from '../core/page-match.js';
import { getPageWindow } from '../core/page-window.js';

const WAITS = [3000, 10000, 30000, 60000];
function join(game, as, onNumber) {
  let ws = null; let over = false; let tries = 0; let ping = null;
  async function connect() {
    let base = ''; try { base = (await server()).replace(/\/+$/, '').replace(/^http/, 'ws'); } catch (e) { /* no server */ } if (over || !base) return;
    const it = new WebSocket(`${base}/v1/watch/eye?game=${game}&as=${as}`); ws = it;
    it.onopen = () => { ping = setInterval(() => { if (it.readyState === 1) it.send('ping'); }, 45000); };
    it.onmessage = (ev) => { if (ev.data === 'pong' || over) return; try { const m = JSON.parse(ev.data); if (m.t === 'n') { tries = 0; onNumber(m.n); } else if (m.t === 'stop') end(); } catch (e) { /* not for us */ } };
    it.onclose = (ev) => { clearInterval(ping); if (over) return; onNumber(0); if (ev.code < 4000 && tries < WAITS.length) setTimeout(connect, WAITS[tries++]); };
  }
  function end() { if (over) return; over = true; clearInterval(ping); try { if (ws) ws.close(1000); } catch (e) { /* gone */ } onNumber(0); }
  connect(); window.addEventListener('pagehide', end); return end;
}
export function initViewers(plugin) {
  const q = new URLSearchParams(location.search); const playing = matchesPage('/Game'); const watching = matchesPage('/Spectate') && /^\d+$/.test(q.get('gameId') || '');
  if ((!playing && !watching) || (playing && !eyeOn()) || !plugin.events) return;
  let end = null; const stop = () => { if (end) end(); };
  plugin.events.on('connect', (m) => {
    const game = String((m && m.gameId) || q.get('gameId') || ''); if (end || !/^\d{1,12}$/.test(game)) return;
    if (playing) { end = join(game, 'p', showEye); return; }
    const W = getPageWindow(); const mine = ['you', 'enemy'].some((k) => { try { const p = typeof m[k] === 'string' ? JSON.parse(m[k]) : m[k]; return p && String(p.id) === String(W.selfId); } catch (e) { return false; } });
    if (!mine) { let off = false; const wait = setTimeout(() => { if (!off) end = join(game, 'v', () => {}); }, 4000); end = () => { off = true; clearTimeout(wait); }; }   // (your own match in a second tab doesn't count)
  });
  for (const e of ['getVictory', 'getDefeat', 'getResult']) plugin.events.on(e, stop);
}

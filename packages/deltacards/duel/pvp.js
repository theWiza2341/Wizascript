// packages/deltacards/duel/pvp.js (1.10.0)
//
// Deltacards PvP: a match against somebody who's looking for one too (Worker src/queue.js). The search goes on in the background, on
// every Undercards page. This is the search itself; what players see and hear of it is in pvp-view.js.
//
//   - One search per player. Its ticket, when it began and which deck it's with are in localStorage, so the next page goes on with it.
//     The deck went to the server when the search began: changing it later doesn't change the search.
//   - One page of this browser has the connection (Web Locks); the others hear from it and can tell it things (BroadcastChannel). When
//     that page closes, another one takes over. Between two pages the server waits half a minute.
//   - Paused during matches against other players (the game's own and ours, not CPU, Story or a boss) and while you wait in the
//     game's own queue (its match would be lost to whoever enters ours), and over after 30 minutes without anybody touching a page of the game, so nobody is paired with an empty chair.
import { matchesPage } from '../../core/page-match.js';
import { authed, server } from '../../core/account.js';
import { deckMark, matchRules, myLook, rememberDeck, searchBundle, takeSeat, watchable } from './net.js';

const KEY = 'wizascript.pvp.';     // localStorage: this search only, so not under the settings' prefix (Back up)
const AWAY = 30 * 60e3;
const LOOK = 3 * 60e3;             // how often it looks whether the gallery's cards or the engine changed
const FORGOTTEN = 90e3;            // without any page for this long, the server has ended the search
const WAITS = [500, 1500, 3000, 5000, 8000, 10000];
const get = (k) => { try { return JSON.parse(localStorage.getItem(KEY + k) || 'null'); } catch (e) { return null; } };
const put = (k, v) => { try { if (v === null) localStorage.removeItem(KEY + k); else localStorage.setItem(KEY + k, JSON.stringify(v)); } catch (e) { /* no storage: only this page knows */ } };
const ALLOW = 'underscript.plugin.Wizascript.deltacards.pvp.allow';   // how many blacklisted cards they may have, as picked last
export const ALLOWED = [0, 1, 2, 3, 5, 99];
export const lastAllow = () => { let n = 0; try { n = Number(localStorage.getItem(ALLOW)); } catch (e) { /* none */ } return ALLOWED.includes(n) ? n : 0; };
const socketServer = async () => { try { return (await server()).replace(/\/+$/, '').replace(/^http/, 'ws'); } catch (e) { return ''; } };

// The search, as this page knows it:
//   state()    null, or { phase, queued, since, n, near, old, back, found, deck, ref, allow }
//              phase: 'search' · 'busy' (paused, you're in a match, or in the game's queue: queued) · 'offline' · 'found' · 'wait' (you've entered, they haven't)
//              since: when it began · n: players searching · near: somebody would fit if you allowed this many blacklisted cards
//              old: somebody is searching with a newer Wizascript · back: who didn't enter just now
//              found: { id, name, until, them (they've entered) }
//   on(fn)     fn(state, end) on every change; end: { why }, once, when it's over: stopped, late (you didn't enter), away, gone,
//              replaced (you're searching on another device), paused (the kill switch), or null
//   start(ref, allow) · again() · stop() · allow(n) · enter() · leave() · changed() (is the deck another one by now?)
let one = null;
export function pvpSearch(W) { return one || (one = create(W)); }

function create(W) {
  const me = Math.random().toString(36).slice(2); const fns = []; const locks = navigator.locks && navigator.locks.request ? navigator.locks : null;
  let state = null; let holding = false; let channel = null;
  let session = null;   // on the page with the connection: { send(m, from), refresh(), look(from, seen), gone() }
  const say = (end = null) => { for (const f of fns) try { f(state, end); } catch (e) { console.warn('[Wizascript] Deltacards PvP', e); } };
  const tell = (m) => { try { if (channel) channel.postMessage({ from: me, ...m }); } catch (e) { /* closing */ } };
  const share = () => { tell({ state }); say(); };
  const order = (m) => { if (session) session.send(m, me); else tell({ order: m }); };

  // ---- between this browser's pages ----
  function listen() {
    if (channel || typeof BroadcastChannel !== 'function') return; channel = new BroadcastChannel('wizascript.pvp');
    channel.onmessage = ({ data: m }) => {
      if (!m || m.from === me) return;
      if (m.ask) { if (session) session.look(m.from, m.seen); }
      else if (m.order) { if (session) session.send(m.order, m.from); }
      else if (m.match) { if (session) session.refresh(); }
      else if (m.gone) { if (session) session.gone(); }
      else if (m.go) { if (m.go.page === me) { tell({ gone: 1 }); go(m.go); } else { state = null; say(); } }
      else if ('end' in m) { state = null; say(m.end); }
      else if ('state' in m && !session) { state = m.state; say(); }
    };
  }
  function go({ room, token, blocked, allow }) { state = null; say(); takeSeat(room, token, { blocked, allow }); location.href = `${location.origin}/Spectate?wzDuel=${room}`; }

  // ---- the page with the connection ----
  // A page that's gone lets go of the lock, and the next one in line gets it. (A browser without locks: whoever connects last has it.)
  function hold() {
    if (holding || !get('search')) return; listen(); holding = true; let taken = false;
    const run = async () => { while (!taken && get('search')) taken = (await connection(get('search'))) === 'moved' && !locks; };
    const done = () => { holding = false; if (!taken && get('search')) setTimeout(hold, 1000); };
    (locks ? locks.request('wizascript.pvp', run) : run()).then(done, done);
  }
  // One search from here to its end, or until a new one took its place.
  function connection(rec) {
    if (Date.now() - Math.max(get('alive') || 0, rec.at) > FORGOTTEN) { put('search', null); return Promise.resolve(); }   // (the browser was closed)
    return new Promise((over) => {
      let ws = null; let ping = null; let tick = null; let lost = null; let acked = null; let tries = 0; let closed = false; let stopping = false; let busy = inMatch(); let who = me; const unsent = [];
      state = { phase: busy ? 'busy' : 'search', queued: recent('queue'), since: rec.at, n: 0, near: 0, old: false, back: null, found: null, deck: rec.deck, ref: rec.ref, allow: rec.allow };
      const mine = () => { const s = get('search'); return !!s && s.ticket === rec.ticket; }; const keep = () => { if (mine()) put('search', rec); };
      const searching = () => { state.phase = busy ? 'busy' : 'search'; state.queued = recent('queue'); };
      function close() { closed = true; clearInterval(ping); clearInterval(tick); clearTimeout(lost); clearTimeout(acked); session = null; try { if (ws) ws.close(1000); } catch (e) { /* gone */ } }
      function finish(end) {
        if (closed) return; close(); if (mine()) put('search', null); state = null;
        const quiet = !end || end.why === 'match' || (end.why === 'replaced' && Date.now() - (get('starting') || 0) < 15000);   // (by a new one from here)
        if (!get('search')) { if (!quiet) tell({ end }); say(quiet ? null : end); } over();
      }
      const open = () => !!ws && ws.readyState === 1; const send = (m) => { if (open()) ws.send(JSON.stringify(m)); else unsent.push(m); };
      session = {
        send(m, from) {
          if (m.t === 'enter') { if (!state.found || state.found.until < Date.now()) return; who = from; state.phase = 'wait'; share(); }
          if (m.t === 'allow') { rec.allow = Math.max(rec.allow, m.n); keep(); state.near = 0; state.allow = rec.allow; share(); }
          send(m); if (m.t === 'stop') stopping = true; if (m.t === 'stop' || m.t === 'leave') setTimeout(() => finish({ why: 'stopped' }), open() ? 1500 : 0);   // (the server says so itself, when it can)
        },
        refresh() {
          const now = inMatch(); if (now === busy) { if (busy && state.queued !== recent('queue')) { searching(); share(); } return; } busy = now; send({ t: 'busy', on: busy }); if (busy) state.found = null;
          if (busy || state.phase === 'busy') { searching(); share(); }
        },
        look(from, seen) { if (seen && state.phase === 'wait') who = from; tell({ state }); },   // (a page the player went to after pressing Enter)
        gone() { clearTimeout(acked); finish({ why: 'match' }); },
      };
      function hear(m) {
        const at = (t) => t + (m.now ? Date.now() - m.now : 0);   // (this computer's clock may be wrong)
        if (m.t === 'search') { Object.assign(state, { since: at(m.since), n: m.n, allow: m.allow, found: null }); searching(); share(); }
        else if (m.t === 'n') { state.n = m.n; share(); }
        else if (m.t === 'near') { state.near = m.n; share(); }
        else if (m.t === 'old') { state.old = true; share(); }
        else if (m.t === 'found') { if (busy) return; Object.assign(state, { phase: m.me ? 'wait' : 'found', near: 0, back: null, found: { id: m.until, name: String(m.name), until: at(m.until), them: !!m.them } }); share(); }
        else if (m.t === 'back') { Object.assign(state, { found: null, back: String(m.name) }); searching(); share(); }
        else if (m.t === 'moved') { close(); over('moved'); }
        else if (m.t === 'stop') finish({ why: m.why });
        else if (m.t === 'match') {
          const x = { room: m.room, token: m.token, blocked: rec.blocked, allow: state.allow }; if (mine()) put('search', null);
          if (busy) { finish({ why: 'match' }); return; }   // (one of the game's own matches began this very moment: that one counts)
          if (who === me) { tell({ go: { room: m.room } }); finish({ why: 'match' }); go(x); return; }
          tell({ go: { ...x, page: who } }); acked = setTimeout(() => { finish({ why: 'match' }); go(x); }, 1500);   // (the page where Enter was pressed is gone)
        }
      }
      async function connect() {
        if (closed) return; const base = await socketServer(); if (closed) return; if (!base) { again(); return; }
        const was = busy; const it = new WebSocket(`${base}/v1/duel/search?ticket=${rec.ticket}&busy=${was ? 1 : 0}`); ws = it;
        it.onopen = () => {
          tries = 0; clearTimeout(lost); lost = null; clearInterval(ping); ping = setInterval(() => { if (open()) ws.send('ping'); }, 30000);
          const wait = unsent.splice(0).filter((m) => m.t !== 'busy'); if (busy !== was) send({ t: 'busy', on: busy }); wait.forEach(send);
        };
        it.onmessage = (ev) => { if (ev.data === 'pong' || ws !== it || closed) return; let m; try { m = JSON.parse(ev.data); } catch (e) { return; } hear(m); };
        it.onclose = (ev) => { if (closed || ws !== it) return; clearInterval(ping); if (ev.code === 4404) finish({ why: stopping ? 'stopped' : 'gone' }); else if (ev.code === 4503) finish({ why: 'paused' }); else again(); };
      }
      function again() {
        if (!lost) lost = setTimeout(() => { if (!closed && !open()) { state.phase = 'offline'; state.found = null; share(); } }, 3000);
        if (tries >= 40) finish({ why: 'gone' }); else setTimeout(connect, WAITS[Math.min(tries++, WAITS.length - 1)]);
      }
      // The gallery's cards or the engine changed, or Wizascript was updated: whoever has the newer ones wouldn't fit any more.
      async function lookAgain() {
        if (Date.now() - rec.looked < LOOK && rec.code === __WZ_MATCH_ID__) return; rec.looked = Date.now(); rec.code = __WZ_MATCH_ID__; keep();
        try { const rules = await matchRules(W, true); if (closed || rules === rec.rules) return; rec.rules = rules; keep(); state.old = false; share(); send({ t: 'rules', rules, version: __WIZASCRIPT_VERSION__ }); } catch (e) { /* next time */ }
      }
      let count = 0;
      tick = setInterval(() => {
        if (!mine()) { finish(null); return; } session.refresh(); lookAgain();
        if (count++ % 5 === 0) { put('alive', Date.now()); if (busy) put('seen', Date.now()); }
        if (!busy && Date.now() - Math.max(get('seen') || 0, rec.at) > AWAY) { send({ t: 'stop' }); finish({ why: 'away' }); }
      }, 1000);
      put('alive', Date.now()); share(); connect();
    });
  }

  // ---- what every page does ----
  // Is a match against another player going on in this browser? (A page in the background only gets to say so once a minute.)
  const recent = (k) => { const t = get(k); return !!t && Date.now() - t < 75000; }; const inMatch = () => recent('match') || recent('queue');
  // The Play page's own queue. Leaving the page leaves it; a match found there goes on as "match" above.
  function watchQueue(plugin) {
    if (!matchesPage('/Play') || !plugin || !plugin.events) return; let timer = null; const said = () => { tell({ match: 1 }); if (session) session.refresh(); };
    const out = () => { if (!timer) return; clearInterval(timer); timer = null; put('queue', null); said(); }; const mark = () => { put('queue', Date.now()); said(); };
    plugin.events.on('getJoinedQueue', () => { if (!timer) { timer = setInterval(mark, 4000); mark(); } }); plugin.events.on('getLeaveQueue', out); window.addEventListener('pagehide', out);
  }
  function watchMatch(plugin) {
    if (!matchesPage('/Game') && !new URLSearchParams(location.search).has('wzDuel')) return; let over = false; const said = () => { tell({ match: 1 }); if (session) session.refresh(); };
    const mark = () => { if (!over) { put('match', Date.now()); said(); } }; const free = () => { if (!over) { over = true; put('match', null); said(); } };
    mark(); setInterval(mark, 4000); window.addEventListener('pagehide', free); if (!plugin || !plugin.events) return;
    for (const e of ['getVictory', 'getDefeat']) plugin.events.on(e, free); plugin.events.on('connect', (m) => { if (m && /^(CPU|BOT|BOSS|STORY|TUTORIAL)/i.test(String(m.gameType || ''))) free(); });
  }
  let touched = 0; const touch = (e) => { if (e.isTrusted && Date.now() - touched > 20000) { touched = Date.now(); put('seen', touched); } };
  function begin(plugin) {
    listen(); watchMatch(plugin); watchQueue(plugin); for (const t of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart']) window.addEventListener(t, touch, { capture: true, passive: true });
    window.addEventListener('storage', (e) => { if (e.key === `${KEY}search` && e.newValue) hold(); }); window.addEventListener('pagehide', () => { if (session) put('alive', Date.now()); });
    if (!get('search')) return; if (matchesPage('/Decks')) put('decks', 1); tell({ ask: 1, seen: !document.hidden }); hold();
  }

  const api = {
    begin, get, put, state: () => state, on: (fn) => { fns.push(fn); }, running: () => !!get('search'),
    // -> resolves when the server has it; throws in plain words (and a search that's already going on goes on)
    async start(ref, allow) {
      const [{ bundle, keys, blocked, name }, rules, mark] = await Promise.all([searchBundle(W, ref), matchRules(W), deckMark(W, ref)]); put('starting', Date.now());
      const r = await authed('POST', '/v1/duel/search', { bundle, keys, blocked, allow, watch: watchable(), look: myLook(W), rules, version: __WIZASCRIPT_VERSION__ });
      rememberDeck(ref); try { localStorage.setItem(ALLOW, String(allow)); } catch (e) { /* not remembered */ }
      const at = Date.now(); put('last', { ref, allow }); put('seen', at); put('alive', at); for (const k of ['decks', 'changed', 'small', 'waited']) put(k, null);
      put('search', { ticket: r.ticket, at, ref, allow, blocked, deck: name, mark, rules, looked: at, code: __WZ_MATCH_ID__ }); hold();
    },
    again() { const l = get('last'); return l ? api.start(l.ref, l.allow) : Promise.reject(new Error('Pick a deck first.')); },   // (as last time)
    // Has the deck been changed since the search began? The game's own decks have to be asked for, so only after the Decks page.
    async changed() {
      const s = get('search'); if (!s) return false; const dc = /^dc:/.test(s.ref); if (!dc && (!get('decks') || matchesPage('/Decks'))) return !!get('changed');
      try { const now = (await deckMark(W, s.ref)) !== s.mark; if (!dc) put('decks', null); put('changed', now || null); return now; } catch (e) { return false; }   // (not finished right now)
    },
    stop() { if (!get('search')) return; order({ t: 'stop' }); if (!session) setTimeout(() => { if (state) { put('search', null); state = null; say({ why: 'stopped' }); } }, 2500); },   // (the page with the connection doesn't answer)
    allow: (n) => order({ t: 'allow', n }), enter: () => order({ t: 'enter' }), leave: () => order({ t: 'leave' }),
  };
  return api;
}

// How many players are searching, for the Play page: on(n) on every change (null: nobody knows right now). -> a function that ends it
export function searchCount(on) {
  let ws = null; let tries = 0; let over = false; let ping = null; let timer = null;
  async function connect() {
    const base = await socketServer(); if (over) return; const again = (wait) => { on(null); if (!over) timer = setTimeout(connect, wait); }; if (!base) { again(30000); return; }
    const it = new WebSocket(`${base}/v1/duel/lobby?only=n`); ws = it; ping = setInterval(() => { if (it.readyState === 1) it.send('ping'); }, 30000);
    it.onopen = () => { tries = 0; }; it.onmessage = (ev) => { if (ev.data === 'pong' || over) return; try { const m = JSON.parse(ev.data); if (m.t === 'n') on(Number(m.n) || 0); } catch (e) { /* not for us */ } };
    it.onclose = (ev) => { clearInterval(ping); if (!over) again(ev.code === 4503 ? 300000 : [2000, 5000, 15000, 30000, 60000][Math.min(tries++, 4)]); };
  }
  connect(); return () => { over = true; clearInterval(ping); clearTimeout(timer); try { if (ws) ws.close(1000); } catch (e) { /* gone */ } };
}

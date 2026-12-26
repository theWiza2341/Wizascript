// packages/deltacards/duel/net.js (1.10.0)
//
// A Deltacards match between two players: the way to the room (Worker src/duel.js) and what the two browsers send.
// The match itself runs in both browsers (boss-mode/runtime.js, py/duel.py). The room puts the moves in one order and
// adds the dice; nothing here goes to Undercards.
import { authed, server } from '../../core/account.js';
import { cleanDef, isPoolId, isPoolSoul, isReady, isSoul, neededRecords, readDb, soulId, soulKey } from '../content.js';
import { openDeck, parseRef, realDecks } from '../decks/store.js';

export const duelUrl = (room = 'new') => `${location.origin}/Spectate?wzDuel=${room}`;
export const isRoom = (x) => /^[0-9a-f]{64}$/.test(String(x || ''));

// ---- decks ---------------------------------------------------------------------------------------
// Pictures aren't sent (nobody has reviewed them), themes neither.
const noPictures = (d) => ({ ...d, ...(d.wzCustomTribes ? { wzCustomTribes: d.wzCustomTribes.map((t) => ({ ...t, icon: null })) } : {}), ...(d.wzKeywords ? { wzKeywords: d.wzKeywords.map((k) => ({ ...k, icon: null })) } : {}) });
// What the room gets for a deck: { deck: { soul, cards, artifacts }, entities: [the player's own cards in it, and those they mention] }.
export async function bundleFor(W, refText) {
  const ref = parseRef(refText); if (!ref) throw new Error('Pick a deck first.');
  if (!ref.dc) {
    const d = (await realDecks(W))[ref.soul]; if (!d) throw new Error(`No finished ${ref.soul} deck. Pick another one.`);
    return { deck: { soul: ref.soul, cards: d.cards, artifacts: d.artifacts }, entities: [] };
  }
  const saved = openDeck(W, ref); let entities = [];
  if (saved.custom.length) {
    const records = ((await readDb(W)) || {}).entities || []; const name = (id) => { const r = records.find((x) => x.contentId === id); return r ? r.definition.name : 'A card that isn\'t there any more'; };
    const bad = saved.custom.filter((id) => !isReady(records.find((r) => r.contentId === id)));
    if (bad.length) throw new Error(`Not finished in the Deltacards Editor: ${bad.map(name).join(', ')}.`);
    entities = neededRecords(records, saved.custom).filter(isReady).map((r) => ({ contentId: r.contentId, kind: r.kind, definition: noPictures(cleanDef(r.definition)), implementation: r.implementation }));
  }
  return { deck: { soul: saved.soul, cards: saved.cards, artifacts: saved.artifacts }, entities };
}

const undash = (id) => id.replace(/-/g, '');
const otherId = (id) => (parseInt(id.slice(0, 8), 16) ^ 0xffffffff) >>> 0;
// Both decks' own cards in one pack, the same in both browsers. A card both players have goes in once; if they have
// different versions of one, the second player's cards all get new ids. Everything is cleaned again: it came from outside.
// -> { decks, entities, mine: Map(entity id -> its id in your own cards) }
export function mergeBundles(bundles, seat) {
  const [a, b] = bundles; const first = new Map(a.entities.map((e) => [e.contentId, JSON.stringify(e)]));
  const clash = b.entities.some((e) => first.has(e.contentId) && first.get(e.contentId) !== JSON.stringify(e)); let second = b; const was = new Map(b.entities.map((e) => [e.contentId, e.contentId]));
  if (clash) {
    let text = JSON.stringify(b); was.clear();
    for (const { contentId: id } of b.entities) { const to = otherId(id).toString(16).padStart(8, '0') + id.slice(8); was.set(to, id); text = text.split(id).join(to).split(undash(id)).join(undash(to)).split(undash(id).toUpperCase()).join(undash(to).toUpperCase()); }
    second = JSON.parse(text);
  }
  const all = new Map([...a.entities, ...second.entities].map((e) => [e.contentId, { ...e, definition: noPictures(cleanDef(e.definition)) }]));
  return { decks: [a.deck, second.deck], entities: [...all.values()].sort((x, y) => (x.contentId < y.contentId ? -1 : 1)), mine: seat === 0 ? new Map(a.entities.map((e) => [e.contentId, e.contentId])) : was };
}
export const usesPool = (decks) => decks.some((d) => [...d.cards, ...d.artifacts].some(isPoolId) || isPoolSoul(d.soul));
// A deck with the engine's own numbers (ids: contentId -> number, from match.py). Throws the names of cards that didn't load.
export function engineDeck(deck, ids, entities, skipped = []) {
  const lost = new Set(); const num = (id) => { if (typeof id !== 'string') return id; if (ids[id] == null) lost.add((entities.find((e) => e.contentId === id) || { definition: { name: 'A card' } }).definition.name + ((skipped.find((x) => x.id === id) || {}).why ? ` (${skipped.find((x) => x.id === id).why})` : '')); return ids[id]; };
  const out = { soul: deck.soul, cardIds: deck.cards.map(num), artifactIds: deck.artifacts.map(num) }; const own = soulId(deck.soul);
  if (own && !isPoolSoul(deck.soul) && !entities.some((e) => isSoul(e) && soulKey(e.contentId) === deck.soul)) lost.add('The deck\'s soul');
  if (lost.size) throw new Error(`These cards didn't load: ${[...lost].join(', ').replace(/[\u200b-\u200d]/g, '')}.`);
  return out;
}

// ---- moves ------------------------------------------------------------------------------------------
// Both pages see their own player as number 1. The room keeps moves as the first player's page numbers them, so the second
// player's page turns them round (players -1 and -2, enchantment slots 100000-100007), on the way out and on the way in.
export function flip(c) {
  const turn = (v) => { const n = Number(v); const to = n === -1 ? -2 : n === -2 ? -1 : n >= 100000 && n <= 100003 ? n + 4 : n >= 100004 && n <= 100007 ? n - 4 : null; return to === null ? v : typeof v === 'string' ? String(to) : to; };
  return c && 'idTarget' in c ? { ...c, idTarget: turn(c.idTarget) } : c;
}

const KEY = (room) => `wzDuel.${room}`;   // sessionStorage: your seat in this match, for a refresh of this page
export const seatToken = (room) => { try { return sessionStorage.getItem(KEY(room)); } catch (e) { return null; } };
async function take(path, body) {
  const r = await authed('POST', path, body);
  try { sessionStorage.setItem(KEY(r.room), r.token); } catch (e) { /* a refresh won't come back to the match */ }
  return r;
}
export const openMatch = (bundle, look, altgen) => take('/v1/duel/open', { bundle, look, altgen });
export const joinMatch = (room, bundle, look) => take('/v1/duel/join', { room, bundle, look });

const WAITS = [500, 1500, 3000, 5000, 8000, 10000, 15000];
// The socket to the room. `on(message)` gets its messages, plus { t: "line", up } when the connection drops or is back, and
// { t: "stop", why: "gone" } when there's no such match (any more). Moves come once each, in order, whatever happens in between.
export function connectRoom({ WebSocket, room, token, on }) {
  let ws = null; let tries = 0; let closed = false; let last = 0; let ping = null; const unsent = [];
  const open = () => ws && ws.readyState === 1;
  const send = (m) => { if (open()) ws.send(JSON.stringify(m)); else if (m.t !== 'c') unsent.push(m); return open(); };
  const move = (m) => { if (m.n === last + 1) { last = m.n; on(m); return true; } return m.n <= last; };
  function stop() { closed = true; clearInterval(ping); try { if (ws) ws.close(1000); } catch (e) { /* gone */ } }
  async function connect() {
    if (closed) return;
    const base = (await server()).replace(/\/+$/, '').replace(/^http/, 'ws'); const mine = new WebSocket(`${base}/v1/duel/room/${room}?token=${token}`); ws = mine;
    mine.onopen = () => { tries = 0; clearInterval(ping); ping = setInterval(() => { if (open()) ws.send('ping'); }, 30000); };
    mine.onmessage = (ev) => {
      if (ev.data === 'pong' || ws !== mine) return; let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (m.t === 'hi') { on({ t: 'line', up: true }); on({ ...m, moves: undefined }); for (const x of m.moves || []) move(x); for (const x of unsent.splice(0)) send(x); return; }
      if (m.t === 'm') { if (!move(m)) mine.close(4000); return; }   // one was missed: connect again and get them all
      if (m.t === 'stop') { on(m); stop(); return; }
      on(m);
    };
    mine.onclose = (ev) => {
      if (closed || ws !== mine) return; clearInterval(ping);
      if (ev.code === 4404 || ev.code === 4503) { stop(); on({ t: 'stop', why: ev.code === 4503 ? 'paused' : 'gone' }); return; }
      if (tries >= WAITS.length || ev.code === 4008) { stop(); on({ t: 'stop', why: 'offline' }); return; }
      on({ t: 'line', up: false }); setTimeout(connect, WAITS[tries++]);
    };
  }
  connect();
  return { send, stop, up: open };
}

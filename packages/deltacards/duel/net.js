// packages/deltacards/duel/net.js (1.10.0)
//
// A Deltacards match between two players: the way to the room (Worker src/duel.js) and what the two browsers send.
// The match itself runs in both browsers (boss-mode/runtime.js, py/duel.py). The room puts the moves in one order and
// adds the dice; nothing here goes to Undercards.
import { authed, server } from '../../core/account.js';
import { storedOn } from '../../core/stored.js';
import { UUID, cleanDef, eachNamed, half, isPoolId, isPoolSoul, isReady, isSoul, neededRecords, readPool, soulId, soulKey } from '../content.js';
import { asPosted, deckCheck, galleryCards, galleryIndex, poolEdits, randomList, readAll, settleNames, usedIn } from '../collection.js';
import { findEngine } from '../engine.js';
import { listDecks, openDeck, parseRef, readMine, realDecks } from '../decks/store.js';
import { readSelfLook } from '../../core/self-look.js';
import { BASE_WORD_COLORS } from '../../patch-maker/formatting.js';
import { dressSoulSelect } from '../soul-select.js';
import { sendPictures } from './pictures.js';
import { bossOf } from './bosses.js';

export const duelUrl = (room = 'new') => `${location.origin}/Spectate?wzDuel=${room}`;
export const isRoom = (x) => /^[0-9a-f]{64}$/.test(String(x || ''));

// ---- decks ---------------------------------------------------------------------------------------
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); const LAST = 'underscript.plugin.Wizascript.deltacards.duel.deck';
// Fills a <select> with the decks you can play, Deltacards decks first, in their soul's colours, your last one picked. -> how many
// (Unfinished ones aren't listed; one with a card on your Blacklist is, greyed out, so it doesn't just seem to be gone.)
// bosses: the ones you can play as instead ([value, name, colour], duel/bosses.js)
// reviewed: for Deltacards PvP, where nobody plays cards they made themselves (greyed out too)
export async function fillDecks(W, sel, bosses = [], reviewed = false) {
  for (let i = 0; i < 100 && !(W.underscript && W.underscript.user && W.underscript.user.getDecks); i++) await sleep(100);
  let dc = []; let uc = {}; try { dc = (await listDecks(W)).filter((d) => !d.problem || /blacklisted/.test(d.problem)); } catch (e) { console.warn('[Wizascript] Deltacards decks not read', e); }
  try { uc = await realDecks(W); } catch (e) { console.warn('[Wizascript] decks not read', e); }
  // (the page's own styles colour every <option> and <select>, so each soul's colour is set on the element itself)
  const color = (node, c) => { if (c) node.style.setProperty('color', c, 'important'); }; const colors = new Map();
  const group = (label, items) => { if (!items.length) return; const g = document.createElement('optgroup'); g.label = label; color(g, '#fff'); for (const [v, t, soul, own, off] of items) { const o = document.createElement('option'); o.value = v; o.className = soul; o.textContent = off ? `${t} (${off})` : t; o.disabled = !!off; const c = off ? ['#777'] : [(own || {}).color || BASE_WORD_COLORS[soul] || '#fff', (own || {}).color2]; colors.set(v, c); color(o, c[0]); g.append(o); } sel.append(g); };
  const soulName = (s) => { try { const t = W.jQuery.i18n(`soul-${s.toLowerCase()}`); return t && !/^soul-/.test(t) ? t : s; } catch (e) { return s; } };
  sel.replaceChildren(); const name = (d) => `${d.custom ? d.custom.name : soulName(d.soul)}${d.slot ? ` ${d.slot}` : ''}${d.name ? `: ${d.name}` : ''}`;
  group('Deltacards decks', dc.map((d) => [d.ref, name(d), d.soul, d.custom, d.problem || (reviewed && d.own ? 'has cards you made' : null)])); group('Undercards decks', Object.keys(uc).map((s) => [s, soulName(s), s]));
  if (bosses.length) group('Play as a boss', bosses.map(([v, name, color]) => [v, name, '', { color }]));
  let last = null; try { last = localStorage.getItem(LAST); } catch (e) { /* no storage */ }
  const can = [...sel.options].filter((o) => !o.disabled); if (can.some((o) => o.value === last)) sel.value = last;
  const paint = () => color(sel, (colors.get(sel.value) || [])[0]); sel.addEventListener('change', paint); paint();
  dressSoulSelect(sel, (o) => { const c = colors.get(o.value); return c && c[1] ? c : null; });   // (a soul of two colours, Switch, needs its own list)
  sel.wzColors = colors;
  return can.length;
}
// The picked deck's name in its soul's colour(s), for the waiting room.
export function deckLabel(sel) {
  const n = document.createElement('span'); const o = sel.selectedOptions[0]; if (!o) return n; n.textContent = o.textContent; const c = (sel.wzColors && sel.wzColors.get(o.value)) || ['#fff'];
  if (c[1]) n.style.cssText = `background:${half(c[0], c[1])};-webkit-background-clip:text;background-clip:text;color:transparent !important`; else n.style.setProperty('color', c[0], 'important');
  return n;
}
export function rememberDeck(ref) { try { localStorage.setItem(LAST, ref); } catch (e) { /* no storage */ } }
export function myLook(W) { const me = readSelfLook(W); return { level: me.level, avatar: me.avatar && me.avatar.image, rarity: me.avatar && me.avatar.rarity, banner: me.banner && me.banner.image }; }
export const NOT_LINKED = 'Link your Undercards account first (Wizascript settings, General tab).';
export const errorText = (e) => ((e && e.code === 'not_linked') || /link your undercards account/i.test(String(e && e.message)) ? NOT_LINKED : String(e && e.message || e));
// Card pictures go to the room by themselves (pictures.js: nobody has reviewed them); the small ones and themes aren't sent.
const noPictures = (d) => ({ ...d, ...(d.wzCustomTribes ? { wzCustomTribes: d.wzCustomTribes.map((t) => ({ ...t, icon: null })) } : {}), ...(d.wzKeywords ? { wzKeywords: d.wzKeywords.map((k) => ({ ...k, icon: null })) } : {}) });
// What the room gets for a deck: { deck: { soul, cards, artifacts }, entities: [the player's own cards in it, and those they mention] }.
// random: the gallery cards random effects may make, all but your Blacklist (collection.js).
export async function bundleFor(W, refText) { const [b, random] = await Promise.all([bundleOf(W, refText), randomList().catch(() => [])]); return random.length ? { ...b, random } : b; }
async function bundleOf(W, refText) {
  const boss = bossOf(refText); if (boss) return { boss, entities: [] };   // (the room and both browsers know what a boss brings)
  const ref = parseRef(refText); if (!ref) throw new Error('Pick a deck first.');
  if (!ref.dc) {
    const d = (await realDecks(W))[ref.soul]; if (!d) throw new Error(`No finished ${ref.soul} deck. Pick another one.`);
    return { deck: { soul: ref.soul, cards: d.cards, artifacts: d.artifacts }, entities: [] };
  }
  const saved = openDeck(W, ref); let entities = [];
  const all = saved.custom.length || saved.pool.length || saved.poolSoul ? await readMine(W) : null; const may = all && deckCheck(all); const off = all ? [...new Set([...saved.cards, ...saved.artifacts, saved.poolSoul ? saved.soul : null])].filter((id) => id && !may(id)) : [];
  const black = off.filter((id) => may.black(id)).length; if (black) throw new Error(`${black === 1 ? 'A card in this deck is' : `${black} cards in this deck are`} on your Blacklist. Swap ${black === 1 ? 'it' : 'them'} on the Decks page, or change your Blacklist in the Card Gallery.`);
  if (off.length) throw new Error(`${off.length === 1 ? 'A gallery card' : `${off.length} gallery cards`} in this deck can't be used any more. Open it on the Decks page to see what's left out.`);
  if (saved.custom.length) {
    const { records } = all; const name = (id) => { const r = records.find((x) => x.contentId === id); return r ? r.definition.name : 'A card that isn\'t there any more'; };
    const bad = saved.custom.filter((id) => !isReady(records.find((r) => r.contentId === id)));
    if (bad.length) throw new Error(`Not finished in the Deltacards Editor: ${bad.map(name).join(', ')}.`);
    entities = settleNames(neededRecords(records, saved.custom).filter(isReady)).map((r) => ({ contentId: r.contentId, kind: r.kind, definition: noPictures(cleanDef(r.definition)), implementation: r.implementation }));
  }
  return { deck: { soul: saved.soul, cards: saved.cards, artifacts: saved.artifacts }, entities };
}

// ---- Deltacards PvP (pvp.js) ----
// The server only gets card numbers: both browsers take the gallery's cards from the gallery. keys: which of those are in the deck.
const OWN = 'This deck has cards you made yourself, and nobody has reviewed those. Pick another one, or play it in a game room on the Custom page.';
export async function searchBundle(W, refText) {
  if (!parseRef(refText)) throw new Error('Pick a deck first.'); const { deck, entities, random } = await bundleFor(W, refText); const all = await readMine(W); const shared = new Set(all.records.filter((r) => r.wzPost).map((r) => r.contentId));
  if (entities.some((e) => !shared.has(e.contentId))) throw new Error(OWN);
  const d = (await listDecks(W)).find((x) => x.ref === refText); const ref = parseRef(refText); const soul = (d && d.custom && d.custom.name) || ref.soul;
  return { bundle: { deck, entities: [], ...(random ? { random } : {}) }, keys: [...usedIn([deck], galleryCards(all.view, all.index)).keys()], blocked: [...all.black], name: (d && d.name) || `${soul}${ref.slot ? ` ${ref.slot}` : ''}` };
}
// What this browser would play a match with: the match's own code (build.js), the engine, and the gallery's cards as they are now.
// fresh: ask again, not what this page already has.
export async function matchRules(W, fresh = false) {
  const [engine, view, index] = await Promise.all([findEngine(W), readPool(fresh), galleryIndex(fresh)]); if (!view || !index) throw new Error('The Card Gallery couldn\'t be read. Try again in a moment.');
  const edits = JSON.stringify(poolEdits(view, asPosted(view, index))); let h = 0; for (const c of edits === '{}' ? '' : edits) h = (Math.imul(h, 31) + c.charCodeAt(0)) >>> 0;
  return [__WZ_MATCH_ID__, engine.id, view.built || 0, h].join('.');
}
// A deck as it is now, to tell whether it was changed. Throws when it isn't there or isn't finished.
export async function deckMark(W, refText) {
  const ref = parseRef(refText); const d = ref.dc ? openDeck(W, ref) : (await realDecks(W))[ref.soul]; if (!d) throw new Error('not there'); return JSON.stringify([d.cards, d.artifacts]);
}
// The decks of such a match, with the gallery's cards that have blocks (the same in both browsers).
export async function withGalleryCards(W, bundles) {
  const wants = bundles.map((b) => [...new Set([...b.deck.cards, ...b.deck.artifacts, isPoolSoul(b.deck.soul) ? null : soulId(b.deck.soul)].filter((id) => UUID.test(id)))]); if (!wants.some((l) => l.length)) return bundles;
  const records = (await readAll(W)).records.filter((r) => r.wzPost);
  return bundles.map((b, i) => ({ ...b, entities: settleNames(neededRecords(records, wants[i]).filter(isReady)).map((r) => ({ contentId: r.contentId, kind: r.kind, definition: noPictures(cleanDef(r.definition)), implementation: r.implementation })) }));
}
// Did they come with more blacklisted cards than their browser said? (The server believes what it's told, so this looks itself.)
export async function brokePromise(room, deck) {
  let t = null; try { t = JSON.parse(sessionStorage.getItem(`${KEY(room)}.pvp`) || 'null'); } catch (e) { /* nothing to compare with */ } if (!t || !Array.isArray(t.blocked) || t.allow >= 99) return false;
  const [view, index] = await Promise.all([readPool(), galleryIndex()]); const black = new Set(t.blocked); return [...usedIn([deck], galleryCards(view || { cards: [], artifacts: [] }, index)).keys()].filter((k) => black.has(k)).length > t.allow;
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
  // Blocks find other cards by name. Two different cards with one name (both players' "Token"): the second player's gets the
  // invisible mark match.py uses for twins (never shown), and that player's blocks look for the marked one.
  const key = (n) => String(n || '').trim().toLowerCase(); const taken = new Map(a.entities.map((e) => [key(e.definition.name), e.contentId])); const marked = new Map();
  for (const e of second.entities) { const n = String(e.definition.name || ''); if (taken.has(key(n)) && taken.get(key(n)) !== e.contentId) marked.set(key(n), `${n.trim()}\u200b`); }
  if (marked.size) { second = JSON.parse(JSON.stringify(second)); for (const e of second.entities) { const to = marked.get(key(e.definition.name)); if (to && taken.get(key(e.definition.name)) !== e.contentId) e.definition.name = to; eachNamed(e.implementation, (node, n) => marked.get(key(n))); } }
  const all = new Map([...a.entities, ...second.entities].map((e) => [e.contentId, { ...e, definition: noPictures(cleanDef(e.definition)) }]));
  return { decks: [a.deck, second.deck], random: (a.random || []).filter((x) => (b.random || []).includes(x)).sort(), bosses: bundles.map((x) => (x.boss && bossOf(`boss:${x.boss.id}:${x.boss.bad ? 'badtime' : 'normal'}`)) || null), entities: [...all.values()].sort((x, y) => (x.contentId < y.contentId ? -1 : 1)), mine: seat === 0 ? new Map(a.entities.map((e) => [e.contentId, e.contentId])) : was };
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
export const seatToken = (room) => { try { const m = runningMatch(); return sessionStorage.getItem(KEY(room)) || (m && m.room === room ? m.token : null); } catch (e) { return null; } };
// The match you're in, for "Return to your match" after its tab was closed (localStorage, this browser only; duel/back.js).
const MATCH = 'underscript.plugin.Wizascript.deltacards.duel.match';
export function runningMatch() { try { const m = JSON.parse(localStorage.getItem(MATCH) || 'null'); if (m && isRoom(m.room) && Date.now() - m.at < 3 * 3600e3) return m; if (m) localStorage.removeItem(MATCH); } catch (e) { /* no storage */ } return null; }
export function keepMatch(m) { try { localStorage.setItem(MATCH, JSON.stringify({ ...m, at: Date.now() })); } catch (e) { /* no storage */ } }
export function dropMatch(room) { try { const m = runningMatch(); if (m && m.room === room) localStorage.removeItem(MATCH); } catch (e) { /* no storage */ } }
async function take(W, path, body) {
  const r = await authed('POST', path, body);
  sendPictures(W, r.room, r.token, body.bundle.entities);   // (in the background)
  try { sessionStorage.setItem(KEY(r.room), r.token); } catch (e) { /* a refresh won't come back to the match */ }
  return r;
}
// "Let Others Watch My Deltacards Matches" (Deltacards tab). A match can be watched when both players have it on (Worker 1.32.2).
export const watchable = () => storedOn('deltacards.duel.watch', true);
// room (and password): a game room in everyone's list, which the server calls after its host. Without: a match for whoever has the link.
export const openMatch = (W, bundle, look, altgen, room, password) => take(W, '/v1/duel/open', { bundle, look, altgen, watch: watchable(), title: room ? 'room' : undefined, password: password || undefined });
export const joinMatch = (W, room, bundle, look, password) => take(W, '/v1/duel/join', { room, bundle, look, watch: watchable(), password: password || undefined });
// pvp: { blocked, allow }, what you searched with (brokePromise)
export const takeSeat = (room, token, pvp) => { try { sessionStorage.setItem(KEY(room), token); if (pvp) sessionStorage.setItem(`${KEY(room)}.pvp`, JSON.stringify(pvp)); } catch (e) { /* asked for a deck instead */ } };
export const forgetSeat = (room) => { try { sessionStorage.removeItem(KEY(room)); } catch (e) { /* nothing kept */ } };

const ENDS = ['owner', 'paused', 'left', 'long', 'versions', 'desync', 'crash', 'cards', 'noshow'];   // how a match that's no longer there ended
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
      const why = { 4404: 'gone', 4403: 'banned', 4503: 'paused' }[ev.code]; if (why) { stop(); on({ t: 'stop', why: why === 'gone' && ENDS.includes(ev.reason) ? ev.reason : why }); return; }
      if (tries >= WAITS.length || ev.code === 4008) { stop(); on({ t: 'stop', why: 'offline' }); return; }
      on({ t: 'line', up: false }); setTimeout(connect, WAITS[tries++]);
    };
  }
  connect();
  return { send, stop, up: open };
}

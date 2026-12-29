// packages/deltacards/decks/store.js
//
// Saved Deltacards decks, and the one place that finds them: the Decks page writes them (page.js); Boss Mode's
// deck list, the Play page button and the match page read them (and later multiplayer).
//
// localStorage, under Wizascript's settings prefix so Back up carries them:
//   { <player id>: { working: { SOUL: deck }, slots: { SOUL: { 0..n: deck } } } }
//   SOUL: PATIENCE…, or a custom soul's key (content.js, soulKey)
//   deck = { cards: [{ id, shiny? }], artifacts: [id], full, name? }   id: a number (UC's, or 7,100,001… for the shared gallery cards), or a custom card's contentId
//
// A deck is named by a ref, which is what the match page's address carries, so a match never guesses:
//   "PATIENCE" = the real UC deck · "dc:PATIENCE" = the current Deltacards deck · "dc:PATIENCE:3" = its save slot 3
import { SOUL_KEY, STANDARD_SOULS, UUID, isPoolId, isPoolSoul, isReady, poolSouls, readDb, readPool, readSouls, soulId } from '../content.js';
import { deckCheck, hasAdded, postsIn, readAll, setAdded } from '../collection.js';

const PREFIX = 'underscript.plugin.Wizascript.deltacards.decks.';
const KEY = PREFIX + 'saved';
const ME = PREFIX + 'me';          // the last player id seen (the game's selfId arrives late, or not at all, on some pages)
const OLD_KEY = 'wzDcDecks.v1';    // the test script's
export const DECK_SIZE = 25;
export const SOULS = STANDARD_SOULS;
export const isSoulName = (s) => SOULS.includes(s) || SOUL_KEY.test(s);

function user(W) {
  const id = Number(W.selfId);
  if (Number.isInteger(id) && id > 0) { if (localStorage.getItem(ME) !== String(id)) localStorage.setItem(ME, String(id)); return String(id); }
  return localStorage.getItem(ME) || 'any';
}
export function readStore() {
  try { return JSON.parse(localStorage.getItem(KEY) || localStorage.getItem(OLD_KEY)) || {}; } catch (e) { return {}; }
}
export function writeStore(s) { localStorage.setItem(KEY, JSON.stringify(s)); localStorage.removeItem(OLD_KEY); }
// This player's part. Decks saved before the page knew who was playing ("any") become theirs.
export function mine(W, s) {
  const id = user(W);
  if (id !== 'any' && s.any && !s[id]) { s[id] = s.any; delete s.any; }
  const u = (s[id] = s[id] || {}); u.working = u.working || {}; u.slots = u.slots || {}; return u;
}

export function parseRef(text) {
  const m = /^(dc:)?([a-z]+|wzs[0-9a-f]{32})(?::(\d+))?$/i.exec(String(text || '')); const soul = m && m[2].toUpperCase();
  if (!m || !isSoulName(soul) || (!m[1] && (m[3] || SOUL_KEY.test(soul)))) return null;
  return { dc: !!m[1], soul, slot: m[3] ? Number(m[3]) : null };
}
export const makeRef = (soul, slot) => `dc:${soul}${slot ? `:${slot}` : ''}`;

// Why a saved deck can't be played (null = it can).
function problem(d, ready, may) {
  const gone = [...d.cards.map((c) => c.id), ...d.artifacts].filter((id) => (UUID.test(id) && !ready.has(id)) || !may(id)).length;
  if (gone) return `${gone} missing`;
  if (d.cards.length !== DECK_SIZE) return `${d.cards.length}/${DECK_SIZE}`;
  if (!d.artifacts.length || d.full === false) return 'needs artifacts';
  return null;
}
// All of this player's saved Deltacards decks, with their soul
export function savedDecks(W) {
  const u = mine(W, readStore()); const out = [];
  for (const [soul, d] of [...Object.entries(u.working), ...Object.entries(u.slots).flatMap(([s, x]) => Object.values(x || {}).map((d) => [s, d]))]) if (isDeck(d)) out.push({ ...d, soul });
  return out;
}
// Does one of these decks have gallery cards, or ones that aren't there any more? own: the ids of your own cards
const hasOthers = (decks, own) => decks.some((d) => [...d.cards.map((c) => c.id), ...d.artifacts, d.soul, soulId(d.soul)].some((id) => isPoolId(id) || isPoolSoul(id) || (UUID.test(id) && !own.has(id))));
// Everything this player can use (collection.js readAll). Gallery cards that are in one of their decks count as added.
// The gallery itself is only read when they have any of its cards.
export async function readMine(W) {
  if (!hasAdded()) { const own = await readAll(W, false); if (!hasOthers(savedDecks(W), new Set(own.records.map((r) => r.contentId)))) return own; }
  const all = await readAll(W); const used = [...postsIn(savedDecks(W), all.pool, all.index)].filter((id) => !all.added(id)); if (!used.length) return all;
  setAdded(used, true); return readAll(W);
}
const isDeck = (d) => !!(d && Array.isArray(d.cards) && Array.isArray(d.artifacts) && (d.cards.length || d.artifacts.length));

// Every Deltacards deck: [{ ref, soul, slot, name, problem, custom? }], per soul: the current one, then the save slots.
// custom = { name, color } for a custom soul's deck (one whose soul was deleted isn't listed).
export async function listDecks(W) {
  const u = mine(W, readStore()); const out = []; const saved = savedDecks(W);
  if (!saved.length) return out;
  // (the gallery is only asked when a deck might need it: a card that isn't one of yours)
  let records = ((await readDb(W)) || {}).entities || []; let may = () => true; const own = new Set(records.map((r) => r.contentId));
  if (hasOthers(saved, own)) { const all = await readMine(W); records = all.records; may = deckCheck(all); }
  const ready = new Set(records.filter(isReady).map((r) => r.contentId));
  const all = [...Object.keys(u.working), ...Object.keys(u.slots)];
  const shared = all.some(isPoolSoul) ? poolSouls(await readPool(), null) : [];
  const souls = [...shared, ...readSouls(records, () => null)];
  for (const soul of [...SOULS, ...souls.map((s) => s.key)]) {
    const s = souls.find((x) => x.key === soul); const more = s ? { custom: { name: s.name, color: s.color, color2: s.color2 || null } } : {}; const bad = s && !s.ready ? 'soul not finished' : s && !may(s.id || s.key) ? 'soul not available' : null;
    if (isDeck(u.working[soul])) out.push({ ref: makeRef(soul), soul, slot: null, name: '', problem: bad || problem(u.working[soul], ready, may), ...more });
    for (const i of Object.keys(u.slots[soul] || {}).map(Number).sort((a, b) => a - b)) {
      const d = u.slots[soul][i]; if (isDeck(d)) out.push({ ref: makeRef(soul, i + 1), soul, slot: i + 1, name: d.name || '', problem: bad || problem(d, ready, may), ...more });
    }
  }
  return out;
}

// The deck a ref names, for a match: { soul, name, cards: [id], artifacts: [id], custom: [contentId] (its soul too, when it's a custom one), pool: [id] (the shared gallery cards), poolSoul (its soul comes with them) }. Throws in plain words.
export function openDeck(W, ref) {
  const r = typeof ref === 'string' ? parseRef(ref) : ref; const u = mine(W, readStore());
  const d = r && r.dc && (r.slot ? (u.slots[r.soul] || {})[r.slot - 1] : u.working[r.soul]);
  if (!isDeck(d)) throw new Error("That Deltacards deck isn't there any more. Pick another one.");
  if (d.cards.length !== DECK_SIZE || !d.artifacts.length || d.full === false) throw new Error(`Your Deltacards deck isn't complete (${d.cards.length}/${DECK_SIZE} cards, ${d.artifacts.length} artifact${d.artifacts.length === 1 ? '' : 's'}).`);
  const cards = d.cards.map((c) => c.id); const artifacts = d.artifacts.slice();
  return { soul: r.soul, slot: r.slot, name: d.name || '', cards, artifacts, custom: [...new Set([...cards, ...artifacts, isPoolSoul(r.soul) ? null : soulId(r.soul)].filter((id) => UUID.test(id)))], pool: [...new Set([...cards, ...artifacts].filter(isPoolId))], poolSoul: isPoolSoul(r.soul) };
}

// The player's finished UC decks (UnderScript, read-only): { SOUL: { cards: [id], artifacts: [id] } }, in the game's order.
export async function realDecks(W) {
  const us = W.underscript; const list = (v) => (Array.isArray(v) ? v : JSON.parse(v || '[]')).map((x) => Number(x && typeof x === 'object' ? x.id : x));
  if (!us || !us.user || typeof us.user.getDecks !== 'function') throw new Error('Boss Mode needs UnderScript 0.65 or newer to read your decks.');
  const decks = await us.user.getDecks(); const out = {};
  for (const soul of SOULS) { const d = decks && decks[soul]; if (!d) continue; const cards = list(d.cards); const artifacts = list(d.artifacts); if (cards.length === DECK_SIZE && artifacts.length) out[soul] = { cards, artifacts }; }
  return out;
}

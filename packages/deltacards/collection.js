// packages/deltacards/collection.js
//
// The Card Gallery's cards for Deltacards decks and random effects (1.10.0). Everyone has all of them, except the ones on their
// own Blacklist. The cards themselves are read from the gallery each time, so an accepted edit reaches everyone, and a post the
// gallery team takes down, or a card it no longer allows, stops working. A post its author deletes stays (index.json "kept").
//
// The Blacklist is per card, artifact or soul ("post-n": part n of a post). One that's on it isn't on this player's Decks page,
// and random effects don't make it in their matches (two players: neither player's). localStorage, under Wizascript's settings
// prefix so Back up carries it: { "<post>-<n>": when }
//
// Two kinds of gallery cards can be played:
//   - "pool": made by hand for the Wiza fight (content.js readPool; ids 7,100,001…; engine code on the boss branch);
//   - "blocks": sent from the Deltacards Editor (post.blocks). They become records like your own cards, with new ids made from
//     the post and the card (galleryId): the same for everyone, and never the ones their author's own copy has.
// The owner's marks (part.dc) say what a card may be used for. A pool card without marks: by its rarity (marksOf).
import { GALLERY_RAW as RAW, UUID, cleanDef, dropSoulNames, eachNamed, isPoolId, isPoolSoul, numericId, readDb, readFile, readPool, soulId, soulKey, soulSprite } from './content.js';
import { pictureBlob } from './pictures.js';
import { postPack } from './submit.js';
import { nameKey, plainName } from './text-pieces.js';

const KEY = 'underscript.plugin.Wizascript.deltacards.blacklist';
const OLD_KEY = 'underscript.plugin.Wizascript.deltacards.collection';   // the first 1.10.0 test builds: the posts a player had added
const POST = /^[0-9a-z]{3,8}$/; const REF = /^[0-9a-z]{3,8}-\d{1,2}$/;

// ---- the Blacklist ----
function stored() { try { return Object.fromEntries(Object.entries(JSON.parse(localStorage.getItem(KEY)) || {}).filter(([ref]) => REF.test(ref))); } catch (e) { return {}; } }
export const readBlacklist = () => new Set(Object.keys(stored()));   // Set("post-n")
export function setBlacklisted(refs, on) {
  const b = stored(); for (const ref of [].concat(refs)) if (!on) delete b[ref]; else if (REF.test(ref)) b[ref] = b[ref] || Date.now();
  localStorage.setItem(KEY, JSON.stringify(b)); localStorage.removeItem(OLD_KEY);
}

// ---- the gallery as it is now ----
const store = async () => { try { return await caches.open('wizascript-gallery'); } catch (e) { return null; } };
let got = null; let at = 0;
// { posts: Map(id -> post), gone: Set(ids that were taken down) }, or null when it can't be read and never was. At most once a minute.
export function galleryIndex(force) {
  if (!got || force || Date.now() - at > 60000) {
    at = Date.now(); const mine = (got = readFile(`${RAW}index.json`, readIndex).catch(() => { if (got === mine) got = null; return null; }));
  }
  return got;
}
function readIndex(text) {
  const x = JSON.parse(text); if (!x || !Array.isArray(x.posts)) throw new Error('unknown format');
  const ok = (p) => p && POST.test(p.id) && Array.isArray(p.parts); const posts = new Map([...(Array.isArray(x.kept) ? x.kept : []), ...x.posts].filter(ok).map((p) => [p.id, p]));
  return { posts, gone: new Set((Array.isArray(x.gone) ? x.gone : []).filter((id) => POST.test(id) && !posts.has(id))) };
}

// ---- the cards made for the Wiza fight ----
const level = (r) => String(r || '').replace(/^[A-Z]+_/, '');
const splitKey = (art) => { const m = /^([0-9a-z]{3,8})-(\d{1,2})(?:-|$)/.exec(art || ''); return m ? [m[1], Number(m[2])] : null; };
// Where a pool card's picture is ("post-n"): the one its post has now, or null when it has none (some enchantments). Where there's no
// single file of it (the post is gone, or only has a picture of the whole card), the usual name: pictures.js finds it elsewhere.
export function poolPicture(index, art) {
  const k = splitKey(art); if (!k) return null; const p = index && index.posts.get(k[0]); const x = p && p.parts[k[1]];
  return x && (x.art || !x.picture || x.type === 'Enchantment') ? artUrl(x.art) : `${RAW}art/${k[0]}-${k[1]}.png`;
}
// ---- those cards as their posts are now ----
// view.json says what they were when they were made for the engine. The post counts: its name, text, numbers and rarity, so a change
// the gallery team accepts shows on the card at once, everywhere. (What the card does only changes when it's made again.) A card
// without a post stays as it was.
// typed: { text, names, was }: its text as it's written in the post, and what the names in it are, for card-text.js.
const RARE = /^(?:(BASE|DELTARUNE|UTY)_)?(BASE|COMMON|RARE|EPIC|LEGENDARY|DETERMINATION|TOKEN)$/;
const named = (p) => p.type === 'Artifact' || p.type === 'Enchantment';   // (the game underlines these, a card's name is blue)
export function asPosted(view, index) {
  if (!view || !index || view.posted) return view;
  const ids = new Map([...view.cards, ...view.artifacts].map((c) => [splitKey(c.art), c.id]).filter(([k]) => k).map(([k, id]) => [k.join('-'), id])); const of = (art) => { const k = splitKey(art); const post = k && index.posts.get(k[0]); const part = post && post.parts[k[1]]; return part && part.desc !== undefined && !part.picture ? { post, part, n: k[1] } : null; };
  const codes = new Map(Object.entries(view.text || {}).filter(([k]) => /^enchant-/.test(k) && !/-desc$/.test(k)).map(([k, n]) => [nameKey(n), k.slice(8).toUpperCase().replace(/-/g, '_')]));
  const names = (post, part) => post.parts.flatMap((x, n) => (x === part || !x.name ? [] : [{ name: plainName(x.name), underline: named(x), id: ids.get(`${post.id}-${n}`) || null, code: (x.type === 'Enchantment' && codes.get(nameKey(x.name))) || null }]));
  const typed = (x, was) => ({ text: String(x.part.desc || ''), names: names(x.post, x.part), was: was || '' }); const num = (v, was, min = 0) => (Number.isInteger(v) && v >= min && v <= 99 ? v : was);
  const cards = view.cards.map((c) => {
    const x = of(c.art); if (!x || (x.part.type === 'Spell') !== (c.typeCard === 1)) return c; const { part } = x; const o = { ...c, name: plainName(part.name) || c.name, typed: typed(x, c.text), cost: num(part.cost, c.cost) };
    if (o.souls && o.souls.length > 1) o.typed.text = dropSoulNames(o.typed.text); if (c.attack != null) { o.attack = num(part.atk, c.attack); o.hp = num(part.hp, c.hp, 1); }
    const [, set, tier] = RARE.exec(part.rarity || '') || []; if (tier && (tier === 'TOKEN') === (c.rarity === 'TOKEN')) { o.rarity = tier; if (set) o.extension = set; } return o;
  });
  const artifacts = view.artifacts.map((a) => { const x = of(a.art); return x && x.part.type === 'Artifact' ? { ...a, name: plainName(x.part.name) || a.name, typed: typed(x, a.text) } : a; });
  const souls = (view.souls || []).map((s) => { const x = s && of(s.art); return x ? { ...s, typed: typed(x, s.text) } : s; });
  // the enchantments have no number of their own: by name, in the posts these cards are from
  const notes = {}; for (const id of new Set([...ids.keys()].map((k) => k.replace(/-\d+$/, '')))) { const post = index.posts.get(id); for (const part of post ? post.parts : []) { const code = part.type === 'Enchantment' && !part.picture && codes.get(nameKey(part.name)); if (code && !notes[code]) notes[code] = typed({ post, part }); } }
  return { ...view, cards, artifacts, souls, notes, posted: true };
}
// What of that the engine has to know (match.py wz_pool_edits): { card number: { cost, attack, hp, rarity, extension } }, only what's different
export function poolEdits(view, posted) {
  const out = {}; const was = new Map(view.cards.map((c) => [c.id, c]));
  for (const c of posted.cards) { const d = {}; for (const k of ['cost', 'attack', 'hp', 'rarity', 'extension']) if (c[k] !== undefined && c[k] !== was.get(c.id)[k]) d[k] = c[k]; if (Object.keys(d).length) out[c.id] = d; }
  return out;
}
// The souls that come with these cards (Switch): Map("post-n" -> its picture at a soul's size), for poolSouls. want(key): only these.
export async function poolSoulPictures(view, index, want = () => true) {
  const out = new Map(); await Promise.all(((view && view.souls) || []).filter((s) => s && want(s.key)).map(async (s) => { try { const u = s.art && poolPicture(index, s.art); const b = u && await pictureBlob(u); const small = b && await soulSprite(b); if (small) out.set(s.art, small); } catch (e) { /* its heart */ } })); return out;
}
// What a card may be used for: { add, random, queue }. rarity: without its set.
export function marksOf(part, { rarity, kind }) {
  const dc = part && part.dc; if (dc && (dc.pool || dc.id)) return { add: !!dc.add, random: !!dc.random, queue: !!dc.queue };
  const deck = kind === 'soul' || rarity !== 'TOKEN'; return { add: deck && kind !== 'quest', random: kind === 'card' && !['TOKEN', 'LEGENDARY', 'DETERMINATION'].includes(rarity), queue: false };
}
// [{ id (a soul: its key), ref: "post-n", post, n, kind: 'card' | 'artifact' | 'quest' | 'soul', add, random }] ("add" also says it isn't taken down)
export function poolItems(view, index) {
  const out = []; if (!view) return out;
  const put = (id, art, kind, rarity) => { const k = splitKey(art); if (!k) return; const [post, n] = k; const p = index && index.posts.get(post); const gone = !!(index && index.gone.has(post)); const m = marksOf(p && p.parts[n], { rarity: level(rarity), kind }); out.push({ id, ref: `${post}-${n}`, post, n, kind, add: m.add && !gone, random: m.random && !gone && kind === 'card' }); };
  for (const c of view.cards) put(c.id, c.art, 'card', c.rarity); for (const a of view.artifacts) put(a.id, a.art, a.quest ? 'quest' : 'artifact', a.rarity);
  for (const s of view.souls || []) if (s && isPoolSoul(s.key)) put(s.key, s.art, 'soul', 'SOUL');
  return out;
}

// ---- cards with blocks ----
function hash(text) {   // four 32-bit numbers from a text
  const h = [0x9e3779b9, 0x243f6a88, 0xb7e15162, 0xdeadbeef];
  for (let i = 0; i < text.length; i++) { const c = text.charCodeAt(i); for (let k = 0; k < 4; k++) h[k] = Math.imul(h[k] ^ (c + k * 131), [0x85ebca6b, 0xc2b2ae35, 0x27d4eb2f, 0x165667b1][k]) ^ (h[(k + 1) % 4] >>> 13); }
  for (let k = 0; k < 8; k++) h[k % 4] = Math.imul(h[k % 4] ^ (h[(k + 1) % 4] >>> 15), 0x2c1b3c6d) >>> 0;
  return h.map((x) => (x >>> 0).toString(16).padStart(8, '0')).join('');
}
export const galleryId = (post, id) => hash(`${post}/${id}`).replace(/^(.{8})(.{4}).(.{3}).(.{3})(.{12})$/, '$1-$2-4$3-8$4-$5');
const readBlocks = new Map();
async function blocksOf(post) {
  const path = post.blocks; if (typeof path !== 'string' || !path.startsWith(`blocks/${post.id}-`) || !/^blocks\/[0-9a-z]+-[0-9a-f]+\.json$/.test(path)) return null;
  if (!readBlocks.has(path)) readBlocks.set(path, (async () => {   // (a file never changes: new blocks get a new name)
    const url = RAW + path; const box = await store(); try { const had = box && await box.match(url); if (had) return await had.json(); } catch (e) { /* again from the gallery */ }
    for (let i = 0; ; i++) {
      try { const r = await fetch(url); if (!r.ok) throw new Error(String(r.status)); const t = await r.text(); const x = JSON.parse(t); if (box) box.put(url, new Response(t)).catch(() => {}); return x; } catch (e) { if (i >= 2) { readBlocks.delete(path); console.warn('[Wizascript] A gallery card was not read.', path, e); return null; } await new Promise((ok) => setTimeout(ok, 700 * 3 ** i)); }
    }
  })());
  return readBlocks.get(path);
}
const artUrl = (p) => (typeof p === 'string' && /^art\/[a-z0-9-]{1,40}\.png$/.test(p) ? RAW + p : null);
const withArt = (post) => ({ ...post, parts: post.parts.map((p) => ({ ...p, art: artUrl(p.art), picture: artUrl(p.picture) })) });
// "post-n" -> { part, parts }: the card as its post shows it, with whole addresses (for the gallery's tiles). Without part when it isn't there.
export function partsOf(index, ref) { const [id, n] = ref.split('-'); const post = index && index.posts.get(id); if (!post) return {}; const { parts } = withArt(post); return { part: parts[Number(n)], parts }; }
// A post's cards as records like your own. wzPost, wzGallery ("post-n", for a card the post shows), wzAdd / wzRandom (its marks).
export async function postRecords(post) {
  const blocks = await blocksOf(post); if (!blocks || !Array.isArray(blocks.cards) || !Array.isArray(blocks.entities)) return null;
  const pack = postPack(withArt(post), blocks); const ids = [...new Set([...pack.entities.map((e) => e.contentId), ...Object.keys(pack.pictures)])].filter((id) => UUID.test(id));
  let text = JSON.stringify(pack.entities); const flat = (id) => id.replace(/-/g, '');
  for (const id of ids) { const to = galleryId(post.id, id); text = text.split(id).join(to).split(flat(id)).join(flat(to)).split(soulKey(id)).join(soulKey(to)).replace(new RegExp(`(\\{\\{(?:CARD|ARTIFACT):)${numericId(id)}(?!\\d)`, 'g'), `$1${numericId(to)}`); }
  const pictures = new Map(Object.entries(pack.pictures).filter(([, u]) => typeof u === 'string' && (u.startsWith(RAW) || /^data:image\/(png|jpeg|gif|webp);base64,/.test(u))).map(([id, u]) => [galleryId(post.id, id), u]));
  const place = new Map(blocks.cards.map((id, n) => [id && galleryId(post.id, id), n]).filter(([id]) => id));
  return { pictures, records: JSON.parse(text).map((e) => { const n = place.get(e.contentId); const dc = (n !== undefined && post.parts[n].dc) || {}; const definition = cleanDef(e.definition); if (n !== undefined) definition.wzGallery = `${post.id}-${n}`; return { ...e, definition, wzPost: post.id, wzAuthor: post.author || null, wzAdd: !!dc.add, wzRandom: !!dc.random }; }) };
}
export const hasBlocks = (post) => !!post && typeof post.blocks === 'string' && post.parts.some((p) => p.dc && p.dc.id && p.dc.add);

// Every gallery card a player can use or meet, of both kinds, like poolItems. (Tokens and quests come with their cards.)
export function galleryCards(view, index) {
  const out = poolItems(view, index).filter((i) => (i.add || i.random) && i.kind !== 'quest');
  for (const p of index ? index.posts.values() : []) if (hasBlocks(p)) p.parts.forEach((x, n) => { const dc = x.dc; const kind = /(^|_)SOUL$/.test(x.rarity || '') ? 'soul' : x.type === 'Artifact' ? 'artifact' : 'card'; if (dc && dc.id && (dc.add || dc.random || kind === 'soul')) out.push({ id: galleryId(p.id, dc.id), ref: `${p.id}-${n}`, post: p.id, n, kind, add: !!dc.add, random: !!dc.random && (x.type === 'Monster' || x.type === 'Spell') }); });
  return out;
}

// ---- everything together ----
// pictures are addresses, so they're only loaded where they're shown.
// -> { records: your own cards + the gallery's with blocks, assets: your own pictures, pics: Map(picture id -> address) of the gallery's,
//      pool: poolItems, black: your Blacklist, index, view: as their posts are now }
// gallery false: only your own (index and view are null), so nothing is downloaded.
export async function readAll(W, gallery = true) {
  const [db, view, index] = await Promise.all([readDb(W), gallery ? readPool() : null, gallery ? galleryIndex() : null]);
  const mine = (db && db.entities) || []; const pics = new Map(); const records = [];
  const posts = index ? [...index.posts.values()].filter(hasBlocks).sort((a, b) => (a.id < b.id ? -1 : 1)) : [];
  let i = 0; const read = new Map(); await Promise.all(Array.from({ length: 6 }, async () => { while (i < posts.length) { const p = posts[i++]; try { read.set(p.id, await postRecords(p)); } catch (e) { console.warn('[Wizascript] A gallery post could not be used.', p.id, e); } } }));
  for (const p of posts) { const x = read.get(p.id); if (x) { records.push(...x.records); for (const [id, u] of x.pictures) pics.set(id, u); } }
  return { records: [...mine, ...records], assets: (db && db.assets) || [], pics, pool: poolItems(view, index), black: readBlacklist(), index, view: asPosted(view, index) };
}
// Can this card go in a deck? (your own: yes; a gallery card: when it may be, and isn't on your Blacklist)
// -> a function; its .black(id) says whether the Blacklist is why
export function deckCheck(all) {
  const pool = new Map(all.pool.map((i) => [i.id, i])); const gallery = new Map(all.records.filter((r) => r.wzPost).map((r) => [r.contentId, r]));
  const black = (id) => { const ref = pool.has(id) ? pool.get(id).ref : gallery.has(id) ? (gallery.get(id).definition || {}).wzGallery : null; return !!ref && all.black.has(ref); };
  const may = (id) => !black(id) && (isPoolId(id) || isPoolSoul(id) ? (!all.view ? true : !!(pool.get(id) && pool.get(id).add)) : gallery.has(id) ? gallery.get(id).wzAdd || !!(gallery.get(id).definition || {}).wzSoul : true);
  may.black = black; return may;
}
// How many of these decks have each gallery card: Map("post-n" -> decks). decks: [{ cards: [{ id }], artifacts: [id], soul }]; cards: galleryCards
export function usedIn(decks, cards) {
  const out = new Map(); const ref = new Map(cards.map((c) => [c.id, c.ref]));
  for (const d of decks) for (const r of new Set([...(d.cards || []).map((c) => (c && typeof c === 'object' ? c.id : c)), ...(d.artifacts || []), d.soul, soulId(d.soul)].map((id) => ref.get(id)).filter(Boolean))) out.set(r, (out.get(r) || 0) + 1);
  return out;
}

// ---- random effects ----
// The gallery cards random effects may make for this player, as "post-n": all of those the owner allows, except the Blacklist.
// (Two players: only what's in both lists, duel/net.js.)
export async function randomList() {
  const [view, index] = await Promise.all([readPool(), galleryIndex()]); if (!index) return []; const black = readBlacklist();
  return [...new Set(galleryCards(view, index).filter((i) => i.random && !black.has(i.ref)).map((i) => i.ref))].sort();
}
// Such a list -> { pool: [ids], records, pics }. A card that isn't allowed any more is left out.
export async function readRandom(list) {
  const want = new Set(list || []); if (!want.size) return { pool: [], records: [], pics: new Map() };
  const [view, index] = await Promise.all([readPool(), galleryIndex()]); const pool = poolItems(view, index).filter((i) => i.random && want.has(`${i.post}-${i.n}`)).map((i) => i.id); const records = []; const pics = new Map();
  const posts = [...new Set([...want].map((k) => k.replace(/-\d+$/, '')))].sort().map((id) => index && index.posts.get(id)).filter((p) => p && typeof p.blocks === 'string');
  for (const x of await Promise.all(posts.map((p) => postRecords(p).catch(() => null)))) if (x) { records.push(...x.records.map((r) => ({ ...r, wzRandom: r.wzRandom && want.has(r.definition.wzGallery) }))); for (const [id, u] of x.pictures) pics.set(id, u); }
  return { pool, records, pics };
}

// Blocks find other cards by name. Cards of different posts (and your own) can share one ("Token"): all but the first get the
// invisible mark match.py uses for twins, and their own post's blocks look for the marked one.
export function settleNames(records) {
  const key = (n) => String(n || '').trim().toLowerCase(); const taken = new Map(); const groups = new Map(); const out = [];
  for (const r of records) { const g = r.wzPost || ''; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(r); }
  for (const g of [...groups.keys()].sort()) {
    const to = new Map(); for (const r of groups.get(g)) { const n = String(r.definition.name || '').trim(); let name = n; while (taken.has(key(name)) && taken.get(key(name)) !== g) name += '\u200b'; taken.set(key(name), g); if (name !== n) to.set(key(n), name); }
    for (const r of groups.get(g)) { if (!to.size) { out.push(r); continue; } const c = { ...r, definition: { ...r.definition }, implementation: JSON.parse(JSON.stringify(r.implementation)) }; const n = to.get(key(r.definition.name)); if (n) c.definition.name = n; eachNamed(c.implementation, (node, x) => to.get(key(x))); out.push(c); }
  }
  return out;
}
// A gallery card's picture in someone else's match: from the gallery itself (reviewed), by its "post-n".
export async function galleryPictures(entities) {
  const index = await galleryIndex(); const out = new Map(); if (!index) return out;
  for (const e of entities) { const m = /^([0-9a-z]+)-(\d+)$/.exec((e.definition || {}).wzGallery || ''); const p = m && index.posts.get(m[1]); const x = p && p.parts[Number(m[2])]; const u = x && (artUrl(x.art) || artUrl(x.picture)); const im = e.definition.image; if (u && im && im.source === 'client' && im.assetId) out.set(im.assetId, u); }
  return out;
}

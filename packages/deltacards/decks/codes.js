// packages/deltacards/decks/codes.js
//
// Deck codes. A deck of real cards gives UC's own code (base64 JSON { soul, cardIds, artifactIds }), so it works
// anywhere. With custom pieces (a custom soul comes with all of its own spells) it's "WZD1." + deflated JSON that also carries those cards (blocks and pictures,
// never Python), because they only exist in the browser of whoever made them.
import { SOUL_KEY, UUID, cleanDef, isIcon, isPoolSoul, isSoul, neededRecords, soulId } from '../content.js';
import { DECK_SIZE, SOULS, isSoulName } from './store.js';

const b64 = (buf) => { let t = ''; const a = new Uint8Array(buf); for (let i = 0; i < a.length; i += 1) t += String.fromCharCode(a[i]); return btoa(t).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
const unb64 = (t) => { const x = atob(t.replace(/-/g, '+').replace(/_/g, '/')); const a = new Uint8Array(x.length); for (let i = 0; i < x.length; i += 1) a[i] = x.charCodeAt(i); return a; };
const dataOf = (W, blob) => new Promise((ok) => { const r = new W.FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => ok(null); r.readAsDataURL(blob); });
async function inflate(W, bytes, max) {
  const reader = new W.Blob([bytes]).stream().pipeThrough(new W.DecompressionStream('deflate-raw')).getReader(); const parts = []; let size = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; size += value.length; if (size > max) { reader.cancel(); throw new Error('That code is too big.'); } parts.push(value); }
  return new W.Blob(parts).text();
}
// Card art shows at about 160x90, so big pictures travel at 2x that size.
async function lighter(W, blob) {
  if (blob.size <= 40000) return blob;
  try {
    const bmp = await W.createImageBitmap(blob); const k = Math.min(1, 330 / bmp.width, 330 / bmp.height);
    const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k));
    c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
    const out = await new Promise((ok) => c.toBlob(ok, 'image/webp', 0.86)); return out && out.size < blob.size ? out : blob;
  } catch (e) { return blob; }
}
// d: { soul, deck, artifacts, saved, records, blobs } (page.js)
export async function deckCode(W, d) {
  const { soul, deck, artifacts: arts } = d; const custom = [...deck, ...arts].filter((x) => x.wzCustom);
  // (the shared gallery cards are only a number, but one Undercards' own code window doesn't know)
  const pool = [...deck, ...arts].some((x) => x.wzPool) || isPoolSoul(soul);
  const own = isPoolSoul(soul) ? null : soulId(soul);
  if (!custom.length && !pool && !own) return { code: btoa(JSON.stringify({ soul, cardIds: deck.map((c) => c.id), artifactIds: arts.map((a) => a.id) })), custom: 0 };
  const needed = neededRecords(d.records, [...new Set([...custom.map((c) => c.wzCustom), own].filter(Boolean))]); const pics = {}; const entities = [];
  // (added gallery cards stay linked: the code only says which posts)
  const recs = needed.filter((r) => !r.wzPost); const gal = [...new Set(needed.map((r) => r.wzPost).filter(Boolean))];
  for (const r of recs) {
    const img = r.definition.image;
    if (img && img.source === 'client' && !pics[img.assetId] && d.blobs.has(img.assetId)) pics[img.assetId] = await dataOf(W, await lighter(W, d.blobs.get(img.assetId)));
    const e = { id: r.contentId, kind: r.kind, d: r.definition, impl: r.implementation };
    if (r.wzOwnImplementation) e.own = r.wzOwnImplementation; if (r.workspace) e.ws = r.workspace; if (r.wzHelperOf) e.of = r.wzHelperOf;
    entities.push(e);
  }
  const p = d.saved; const json = JSON.stringify({ v: 1, t: 'deck', soul, cards: p.cards.map((c) => (c.shiny ? [c.id, 1] : c.id)), artifacts: p.artifacts, entities, pics, ...(gal.length ? { gal } : {}) });
  const packed = await new W.Response(new W.Blob([json]).stream().pipeThrough(new W.CompressionStream('deflate-raw'))).arrayBuffer();
  return { code: 'WZD1.' + b64(packed), custom: recs.filter((r) => !r.wzHelperOf).length, pool: pool || gal.length > 0 };
}
const NOT_A_CODE = 'That isn\'t a deck code.';
// What a code holds; its cards that aren't in `mine` (your records) yet come back ready to add.
export async function readCode(W, text, mine) {
  const t = String(text || '').trim(); let o;
  if (!t) throw new Error('Paste a deck code first.');
  if (t.length > 16000000) throw new Error('That code is too big.');
  if (!t.startsWith('WZD1.')) {
    try { o = JSON.parse(atob(t)); } catch (e) { throw new Error(NOT_A_CODE); }
    if (!o || !Array.isArray(o.cardIds) || !SOULS.includes(o.soul)) throw new Error(NOT_A_CODE);
    return { soul: o.soul, cards: o.cardIds.slice(0, DECK_SIZE).map((id) => ({ id: Number(id) })), artifacts: (Array.isArray(o.artifactIds) ? o.artifactIds : []).slice(0, 2).map(Number), records: [], assets: [], posts: [] };
  }
  try { o = JSON.parse(await inflate(W, unb64(t.slice(5).replace(/\s+/g, '')), 24000000)); } catch (e) { throw new Error(/too big/.test(e.message) ? e.message : 'That deck code is damaged. Copy the whole code, or use the file.'); }
  if (!o || o.v !== 1 || o.t !== 'deck' || !isSoulName(o.soul) || !Array.isArray(o.cards) || !Array.isArray(o.entities)) throw new Error('That deck code is damaged, or from a newer version.');
  const idOf = (x) => (Number.isInteger(x) || (typeof x === 'string' && UUID.test(x)) ? x : null);
  const have = new Set(mine.map((r) => r.contentId)); const names = new Set(mine.filter((r) => r.definition).map((r) => String(r.definition.name).toLowerCase()));
  const records = []; const assets = [];
  for (const e of o.entities.slice(0, 80)) {
    if (!e || !UUID.test(e.id || '') || !['monster', 'spell', 'artifact', 'enchantment'].includes(e.kind) || !e.d || typeof e.d !== 'object' || !e.impl || typeof e.impl !== 'object') continue;
    if (have.has(e.id)) continue;   // your own copy of a card always wins
    have.add(e.id);
    const d = cleanDef(e.d); const img = d.image; d.image = img && img.source === 'existing' ? { source: 'existing', name: img.name } : null;
    const pic = img && img.source === 'client' && o.pics && isIcon(o.pics[img.assetId]) ? o.pics[img.assetId] : null;
    if (pic) { const mimeType = pic.slice(5, pic.indexOf(';')); const assetId = W.crypto.randomUUID(); assets.push({ assetId, blob: new W.Blob([unb64(pic.slice(pic.indexOf(',') + 1))], { type: mimeType }), mimeType }); d.image = { source: 'client', assetId }; }
    // the engine refuses two cards with the same name
    const base = d.name; for (let n = 2; names.has(d.name.toLowerCase()); n++) d.name = `${base} (${n})`; names.add(d.name.toLowerCase());
    const rec = { contentId: e.id, importKey: `wizascript:${e.id}`, kind: e.kind, definition: d, implementation: e.impl, workspace: e.ws || null, workspaceValid: true };
    if (e.own && typeof e.own === 'object') rec.wzOwnImplementation = e.own; if (UUID.test(e.of || '')) rec.wzHelperOf = e.of;
    records.push(rec);
  }
  const posts = (Array.isArray(o.gal) ? o.gal : []).filter((id) => /^[0-9a-z]{3,8}$/.test(id)).slice(0, 60);
  if (SOUL_KEY.test(o.soul) && !isPoolSoul(o.soul) && !posts.length && ![...mine, ...records].some((r) => isSoul(r) && r.contentId === soulId(o.soul))) throw new Error('That deck code is damaged: its soul is missing.');
  return { soul: o.soul, cards: o.cards.slice(0, DECK_SIZE).map((c) => (Array.isArray(c) ? { id: idOf(c[0]), shiny: true } : { id: idOf(c) })).filter((c) => c.id != null), artifacts: (Array.isArray(o.artifacts) ? o.artifacts : []).slice(0, 2).map(idOf).filter((x) => x != null), records, assets, posts };
}

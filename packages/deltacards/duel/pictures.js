// packages/deltacards/duel/pictures.js (1.10.0)
//
// The pictures of a player's own cards in a match against another player. Nobody has reviewed them, so they aren't part of
// the deck: each browser hands its own to the room in one pack, and the other one gets them only after its player pressed
// "Show pictures" (kept per match, in this tab). Until then, and for anything missing, a "?" is shown.
// The pack: 4 bytes (how long the head is), the head { room, token, list: [{ id, type, size }] }, the pictures (Worker src/duel.js).
import { server } from '../../core/account.js';
import { UUID, readDb } from '../content.js';

// (an added gallery card's picture has been reviewed: it comes from the gallery, collection.js galleryPictures)

export const HIDDEN_ART = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90" viewBox="0 0 160 90"><rect width="160" height="90" fill="#1c1c22"/><text x="80" y="60" font-family="monospace" font-size="44" font-weight="bold" fill="#666" text-anchor="middle">?</text></svg>')}`;
const MAX = 1_400_000; const TYPES = ['image/png', 'image/jpeg', 'image/gif', 'image/webp'];
export const pictureOf = (d) => (d && !d.wzGallery && d.image && d.image.source === 'client' && UUID.test(d.image.assetId) ? d.image.assetId : null);

const CHOICE = (room) => `wzDuel.pics.${room}`;
export const picturesShown = (room) => { try { return sessionStorage.getItem(CHOICE(room)) === '1'; } catch (e) { return false; } };
export function showPictures(room, on) { try { if (on) sessionStorage.setItem(CHOICE(room), '1'); else sessionStorage.removeItem(CHOICE(room)); } catch (e) { /* asked again next time */ } }

// Card art shows at about 160x90, so a big picture travels smaller.
async function lighter(blob) {
  if (blob.size <= 60000 && TYPES.includes(blob.type)) return blob;
  const bmp = await createImageBitmap(blob); const k = Math.min(1, 330 / bmp.width, 330 / bmp.height); const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k)); c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
  const out = await new Promise((ok) => c.toBlob(ok, 'image/webp', 0.86)); return out && TYPES.includes(out.type) && (out.size < blob.size || !TYPES.includes(blob.type)) ? out : TYPES.includes(blob.type) ? blob : null;
}
const post = async (path, body) => fetch(`${(await server()).replace(/\/+$/, '')}${path}`, { method: 'POST', body });

// Hands the room your own cards' pictures. A match never waits for it, and goes on without them if it fails.
export async function sendPictures(W, room, token, entities) {
  const ids = [...new Set(entities.map((e) => pictureOf(e.definition)).filter(Boolean))]; if (!ids.length) return;
  try {
    const assets = ((await readDb(W)) || {}).assets || []; const got = []; let total = 0;
    for (const id of ids) { const a = assets.find((x) => x && x.assetId === id && x.blob); if (!a) continue; let b = null; try { b = await lighter(a.blob); } catch (e) { /* not a picture */ } if (b && b.size >= 12) got.push({ id, type: b.type, blob: b, size: b.size }); }
    got.sort((a, b) => a.size - b.size); const list = got.filter((x) => (total += x.size) <= MAX).slice(0, 100); if (!list.length) return;
    const head = new TextEncoder().encode(JSON.stringify({ room, token, list: list.map(({ id, type, size }) => ({ id, type, size })) })); const n = new Uint8Array(4); new DataView(n.buffer).setUint32(0, head.length);
    const r = await post('/v1/duel/pictures', new Blob([n, head, ...list.map((x) => x.blob)])); if (!r.ok && r.status !== 409) console.warn('[Wizascript] card pictures not sent', r.status);
  } catch (e) { console.warn('[Wizascript] card pictures not sent', e); }
}
// The other player's: Map(picture id -> address). Only called once the player has asked to see them.
export const getPictures = (room, token) => fetchPictures({ room, token });
// For a spectator who asked: one player's.
export const watchPictures = (room, seat) => fetchPictures({ room, watch: true, seat });
async function fetchPictures(body) {
  const r = await post('/v1/duel/pictures/get', JSON.stringify(body)); const out = new Map();
  if (!r.ok || /json/.test(r.headers.get('content-type') || '')) return out;
  const buf = await r.arrayBuffer(); const n = new DataView(buf).getUint32(0); let at = 4 + n;
  for (const x of JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))).list) { if (TYPES.includes(x.type) && UUID.test(x.id)) out.set(x.id, URL.createObjectURL(new Blob([new Uint8Array(buf, at, x.size)], { type: x.type }))); at += x.size; }
  return out;
}

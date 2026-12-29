// packages/deltacards/pictures.js (1.10.0)
//
// The Card Gallery's pictures, one by one and only when something shows them: the Decks, Crafting and Artifacts pages, matches,
// and whoever watches one. Each is a file of its own on the gallery branch, and a replaced picture gets a new name, so a
// downloaded one is kept in this browser for good.
// Only a few are downloaded at once (the last one asked for first), and one that fails is asked for again, also from
// jsDelivr's copy of the branch: GitHub doesn't always answer dozens at once, and a picture that failed used to stay blank.
import { GALLERY_RAW, POOL_SRC, readPool } from './content.js';

const AT_ONCE = 6;
const WAITS = [600, 1800, 5000];   // between tries
const KEEP = 2000;                 // pictures kept in this browser: above that, the oldest go
const MIRROR = 'https://cdn.jsdelivr.net/gh/theWiza2341/Wizascript@gallery/';

const here = new Map();    // address -> its blob: address (null: there is no such picture)
const asked = new Map();   // address -> promise
const todo = []; let busy = 0;

export const isGalleryPicture = (u) => typeof u === 'string' && u.startsWith(GALLERY_RAW);
// What to show for an address right now; null while a gallery picture isn't here yet.
export const pictureNow = (u) => (isGalleryPicture(u) ? here.get(u) || null : u || null);
// -> an address that can be shown at once, or null when there's no picture. One that couldn't be downloaded is asked for again next time.
export function loadPicture(u) {
  if (!isGalleryPicture(u)) return Promise.resolve(u || null);
  if (!asked.has(u)) asked.set(u, new Promise((ok) => { todo.push([u, ok]); next(); }));
  return asked.get(u);
}
export async function pictureBlob(u) { const at = await loadPicture(u); return at ? (await fetch(at)).blob() : null; }

function next() {
  while (busy < AT_ONCE && todo.length) {
    const [u, ok] = todo.pop(); busy++;
    picture(u).then((blob) => { here.set(u, blob ? URL.createObjectURL(blob) : null); }, (e) => { asked.delete(u); console.warn('[Wizascript] A card\'s picture was not read.', u, String((e && e.message) || e)); })
      .then(() => { busy--; ok(here.get(u) || null); next(); });
  }
}

let box = null;
const store = () => (box = box || (async () => {
  try { caches.delete('wizascript-pictures').catch(() => {}); return await caches.open('wizascript-art'); } catch (e) { return null; }   // (the first: all of them in one file, before)
})());
async function picture(u) {
  const kept = await store();
  try { const had = kept && await kept.match(u); if (had) return await had.blob(); } catch (e) { /* download it */ }
  const blob = await download(u) || await spare(u);
  if (blob && kept) { kept.put(u, new Response(blob, { headers: { 'content-type': 'image/png' } })).catch(() => { /* no space: next time again */ }); tidy(kept); }
  return blob;
}
const isPng = async (blob) => { const b = new Uint8Array(await blob.slice(0, 4).arrayBuffer()); return b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47; };
// -> the picture, or null when the gallery doesn't have it (any more)
async function download(u) {
  for (let i = 0; ; i++) {
    let why;
    for (const from of [u, MIRROR + u.slice(GALLERY_RAW.length)]) {
      const stop = new AbortController(); const timer = setTimeout(() => stop.abort(), 15000);
      try {
        const r = await fetch(from, { signal: stop.signal });
        if (r.status === 404 && from === u) return null;   // (the mirror can be hours behind, so only GitHub's word counts)
        if (!r.ok) throw new Error(String(r.status));
        const blob = await r.blob(); if (!(await isPng(blob))) throw new Error('not a picture');
        return blob;
      } catch (e) { why = why || e; } finally { clearTimeout(timer); }
    }
    if (i >= WAITS.length) throw why;
    await new Promise((ok) => setTimeout(ok, WAITS[i]));
  }
}
let tidied = false;
function tidy(kept) {
  if (tidied) return; tidied = true;
  setTimeout(async () => { try { const keys = await kept.keys(); for (const k of keys.slice(0, Math.max(0, keys.length - KEEP))) await kept.delete(k); } catch (e) { /* next time */ } }, 10000);
}

// A picture that left the gallery because its post was deleted, while its card is still in the Wiza fight: the boss branch's
// art.json has all of that fight's pictures ({ art: { '<post>-<n>': base64 PNG } }, 1.8 MB). Only read when one is missing.
let packed = null;
function spareFile() {
  if (!packed) packed = (async () => {
    const view = await readPool(); if (!view || !/^[0-9a-f]+$/.test(view.art || '')) return {};
    const r = await fetch(`${POOL_SRC}art.json?v=${view.art}`, { cache: 'force-cache' }); if (!r.ok) throw new Error(String(r.status));   // (its address changes with it)
    const v = await r.json(); return (v && v.format === 1 && v.art) || {};
  })().catch((e) => { packed = null; throw e; });
  return packed;
}
async function spare(u) {
  const key = (/^art\/([0-9a-z]{3,8}-\d{1,2})(?:-[0-9a-f]+)?\.png$/.exec(u.slice(GALLERY_RAW.length)) || [])[1]; if (!key) return null;
  const art = await spareFile(); if (!Object.prototype.hasOwnProperty.call(art, key)) return null;
  return new Blob([Uint8Array.from(atob(art[key]), (c) => c.charCodeAt(0))], { type: 'image/png' });
}

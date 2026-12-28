// packages/deltacards/content.js
//
// The player's own cards: the Deltacards Editor keeps them in this browser's IndexedDB
// "deltacards-browser-content" (rashidsh's editor format). Shared by the Decks / Crafting / Artifacts pages
// (decks/page.js), deck codes (decks/codes.js) and matches (boss-mode/runtime.js).
// (editor/dc-editor.txt runs as its own page script, so it has its own copy of cleanDef: keep them the same.)

import { THEMES_RAW, readThemes } from './theme.js';

export const DB = 'deltacards-browser-content';
export const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// { entities, assets }, or null when this browser has none. Never creates the database.
export function readDb(W) {
  return new Promise((resolve) => {
    let req; try { req = W.indexedDB.open(DB); } catch (e) { resolve(null); return; }
    req.onupgradeneeded = () => { try { req.transaction.abort(); } catch (e) { /* gone */ } };
    req.onerror = req.onblocked = () => resolve(null);
    req.onsuccess = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains('entities') || !db.objectStoreNames.contains('assets')) { db.close(); resolve(null); return; }
      const out = {}; const tx = db.transaction(['entities', 'assets'], 'readonly');
      tx.objectStore('entities').getAll().onsuccess = (e) => { out.entities = (e.target.result || []).filter((r) => !isBlank(r)); };
      tx.objectStore('assets').getAll().onsuccess = (e) => { out.assets = e.target.result || []; };
      tx.oncomplete = () => { db.close(); resolve(out); };
      tx.onerror = tx.onabort = () => { db.close(); resolve(null); };
    };
  });
}

// A card the editor made and nobody touched ("My Monster": no text, picture or powers). Editors before 0.32.0 stored one as
// soon as the list was empty. It never counts as a card: not in decks, crafting, deck codes or matches.
export function isBlank(r) {
  const d = r && r.definition; const im = (r && r.implementation) || {}; if (!d || r.wzHelperOf || r.wzKeyword) return false;
  const some = (x) => (Array.isArray(x) ? x.length > 0 : !!x && (typeof x !== 'object' || Object.keys(x).length > 0));
  return /^My (Monster|Spell|Artifact|Enchantment|Quest|Soul)( \d+)?$/.test(String(d.name || '').trim()) && !String(d.description || '').trim() && !d.image
    && (r.kind !== 'monster' || (d.cost === 2 && d.attack === 2 && d.hp === 2))
    && ![d.tribes, d.keywords, d.statuses, d.wzCustomTribes, d.wzKeywords, d.wzSoul && d.wzSoul.spells].some(some)
    && !['abilities', 'reactions', 'auras', 'insteadOf', 'variables', 'wzRules', 'blocksSlot'].some((k) => some(im[k]));
}

// Adds records (a deck code's cards). Makes the database the way the editor does if this browser never opened it.
export function addRecords(W, records, assets) {
  return new Promise((ok, no) => {
    const q = W.indexedDB.open(DB, 1);
    q.onupgradeneeded = () => {
      const db = q.result;
      db.createObjectStore('entities', { keyPath: 'contentId' }).createIndex('importKey', 'importKey', { unique: true });
      db.createObjectStore('assets', { keyPath: 'assetId' }); db.createObjectStore('settings', { keyPath: 'key' });
    };
    q.onerror = () => no(q.error);
    q.onsuccess = () => {
      const db = q.result; const tx = db.transaction(['entities', 'assets'], 'readwrite');
      for (const a of assets) tx.objectStore('assets').add(a);
      for (const r of records) tx.objectStore('entities').add(r);
      tx.oncomplete = () => { db.close(); ok(); }; tx.onerror = tx.onabort = () => { db.close(); no(tx.error); };
    };
  });
}

// A card the engine can be given: finished in the editor (its blocks compiled).
export const isReady = (r) => !!(r && r.contentId && r.definition && r.implementation && r.workspaceValid !== false);

// ------------------------------------------------------------------ custom souls
// A soul made in the editor is saved as an artifact with definition.wzSoul = { color, spells: [soul] } (wz_ir_ext 26). A spell's
// souls are definition.wzSouls (several) or soulId (one); a custom soul is named there by its contentId. In the game, in
// addresses and in saved decks it goes by its key: WZS + that id without dashes, which is also a safe class and file name.
export const STANDARD_SOULS = ['DETERMINATION', 'BRAVERY', 'JUSTICE', 'KINDNESS', 'PATIENCE', 'INTEGRITY', 'PERSEVERANCE'];
export const SOUL_KEY = /^WZS[0-9A-F]{32}$/;
export const soulKey = (s) => (UUID.test(s) ? 'WZS' + String(s).replace(/-/g, '').toUpperCase() : s);
export const soulId = (key) => (SOUL_KEY.test(key) ? key.slice(3).toLowerCase().replace(/^(.{8})(.{4})(.{4})(.{4})/, '$1-$2-$3-$4-') : null);
// (soul names are in capitals wherever one is shown, like the game's)
export const isSoul = (r) => !!(r && r.kind === 'artifact' && r.definition && r.definition.wzSoul);
export const soulsOf = (d) => ((d.wzSouls && d.wzSouls.length ? d.wzSouls : d.soulId ? [d.soulId] : []).map(soulKey));
const hex = (c) => (/^#[0-9a-f]{6}$/i.test(String(c)) ? String(c).toLowerCase() : '#ffffff');
// The heart UC's souls have, in the soul's colour, for one without a sprite.
export const heart = (color) => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" shape-rendering="crispEdges" fill="${hex(color)}"><path d="M2 1h4v1h1v1h2V2h1V1h4v1h1v1h1v6h-1v1h-1v1h-1v1h-1v1h-1v1h-1v1H9v1H7v-1H6v-1H5v-1H4v-1H3v-1H2v-1H1V9H0V3h1V2h1z"/></svg>`)}`;
const SOUL_COLORS = { DETERMINATION: '#ff0000', BRAVERY: '#fca600', JUSTICE: '#ffff00', KINDNESS: '#00c000', PATIENCE: '#41fcff', INTEGRITY: '#0064ff', PERSEVERANCE: '#d535d9' };
// Soul sprites are 16x16 on Undercards, and it shows them at their own size. Makes that from a bigger picture (a sprite
// that was only scaled up comes back exactly). Gives an address, or null when the picture can't be read.
export async function soulSprite(blob) {
  try {
    const bmp = await createImageBitmap(blob); if (bmp.width === 16 && bmp.height === 16) return URL.createObjectURL(blob);
    const draw = (from, w, h, smooth) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }); g.imageSmoothingEnabled = smooth; g.imageSmoothingQuality = 'high'; const k = Math.min(w / from.width, h / from.height); g.drawImage(from, (w - from.width * k) / 2, (h - from.height * k) / 2, from.width * k, from.height * k); return c; };
    const data = (c) => c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    let small = draw(bmp, 16, 16, false); const was = data(draw(bmp, bmp.width, bmp.height, false)); const again = data(draw(small, bmp.width, bmp.height, false));
    if (bmp.width !== bmp.height || was.some((v, i) => v !== again[i])) small = draw(bmp, 16, 16, true);
    return small.toDataURL('image/png');
  } catch (e) { return null; }
}
// the same for your own souls' pictures: assetId -> address
export async function soulSprites(records, blobOf) {
  const out = new Map();
  for (const r of records.filter(isSoul)) { const im = r.definition.image; const b = im && im.source === 'client' && blobOf(im.assetId); if (b && !out.has(im.assetId)) { const u = await soulSprite(b); if (u) out.set(im.assetId, u); } }
  return out;
}
const rgb = (c) => [1, 3, 5].map((i) => parseInt(hex(c).slice(i, i + 2), 16));
export const nearestSoul = (color) => Object.entries(SOUL_COLORS).map(([s, c]) => [s, rgb(c).reduce((n, v, i) => n + (v - rgb(color)[i]) ** 2, 0)]).sort((a, b) => a[1] - b[1])[0][0];
// your souls: [{ key, id, name, color, text, picture (a blob: address), spells: [soul keys its decks may also use], ready }]
export function readSouls(records, pictureOf) {
  return records.filter(isSoul).map((r) => {
    const d = cleanDef(r.definition); const pic = d.image && d.image.source === 'client' ? pictureOf(d.image.assetId) : null;
    return { key: soulKey(r.contentId), id: r.contentId, name: String(d.name).toUpperCase(), color: d.wzSoul.color, text: d.description || '', picture: pic || heart(d.wzSoul.color), spells: d.wzSoul.spells.map(soulKey), ready: isReady(r) };
  }).sort((a, b) => a.name.localeCompare(b.name));
}
// (Undercards draws a black outline around card names; on letters that show a background it would cover them. The colours go on the
// text inside .cardName, so the box keeps its width and long names still shrink to fit.)
export const soulCss = (souls) => souls.map((s) => `.${s.key}, option.${s.key} { color: ${s.color} !important; }${s.color2 ? `\nspan.${s.key}, a.${s.key}, .cardName.${s.key} > div { background: ${half(s.color, s.color2)}; width: fit-content; -webkit-background-clip: text; background-clip: text; color: transparent !important; text-shadow: none !important; }\n.cardName.${s.key} > div { filter: drop-shadow(1px 1px 0 #000); }` : ''}`).join('\n');
// A spell of several souls has its name in all their colours, so its text doesn't start with their names too.
const SOUL_NAMES = new RegExp(`^\\s*(?:(?:\\{\\{SOUL:\\w+\\}\\}|${STANDARD_SOULS.join('|')})(?:\\s+|$)){2,}`);
export const dropSoulNames = (t) => String(t ?? '').replace(SOUL_NAMES, '');
export function blendName(nm, colors) { const x = nm.querySelector('div') || nm; x.style.cssText += `;background:linear-gradient(90deg, ${colors.join(', ')});-webkit-background-clip:text;background-clip:text;width:fit-content;text-shadow:none;filter:drop-shadow(1px 1px 0 #000);color:transparent !important`; }
// the same in a match, where the page draws the cards: names = Map(card name -> its colours)
export function blendNames(names) {
  if (!names.size) return;
  const look = (root) => { const l = root.matches('.cardName') ? [root] : [...root.querySelectorAll('.cardName')]; const up = !l.length && root.closest('.cardName'); if (up) l.push(up); for (const nm of l) { const c = names.get(nm.textContent.replace(/^[ \n\t]+|[ \n\t]+$/g, '')); const x = nm.querySelector('div') || nm; if (c && !/gradient/.test(x.style.background + x.style.backgroundImage)) blendName(nm, c); } };
  const go = () => { look(document.body); new MutationObserver((list) => { for (const m of list) for (const n of m.addedNodes) if (n.nodeType === 1) look(n); }).observe(document.body, { childList: true, subtree: true }); };
  if (document.body) go(); else document.addEventListener('DOMContentLoaded', go, { once: true });
}
export const soulColor = (s) => SOUL_COLORS[s] || null;
// a soul of two colours (Switch): its name is half one, half the other
export const half = (a, b) => `linear-gradient(90deg, ${hex(a)} 50%, ${hex(b)} 50%)`;

// Blocks point at other cards, artifacts and enchantments by their name. Calls f(node, name) for each; what f returns (a
// text) becomes the name there.
const BY_NAME = /_by_name$|card_name|has_artifact$|artifact_of_player$|slot_has_enchantment$/;
export function eachNamed(x, f) {
  if (Array.isArray(x)) { for (const v of x) eachNamed(v, f); return; }
  if (!x || typeof x !== 'object') return;
  if (BY_NAME.test(x.node || '')) for (const o of [x, x.name]) { const k = o === x ? 'name' : 'value'; if (o && typeof o === 'object' && typeof o[k] === 'string') { const to = f(x, o[k]); if (typeof to === 'string') o[k] = to; } }
  for (const v of Object.values(x)) eachNamed(v, f);
}

// These cards, plus any of your cards they mention (cards they add or summon, "choose one" options). For a soul also its
// own spells, which "add a random spell of your soul" can give.
export function neededRecords(records, ids) {
  const all = new Map(records.filter((r) => r && r.contentId && r.definition).map((r) => [r.contentId, r])); const out = new Map(); const todo = [...ids];
  for (const id of ids) if (isSoul(all.get(id))) for (const r of all.values()) if (r.kind === 'spell' && isReady(r) && soulsOf(r.definition).includes(soulKey(id))) todo.push(r.contentId);
  // (a gallery post's cards mean the post's own cards: collection.js, wzPost)
  const key = (r, n) => `${r.wzPost || ''}|${String(n || '').trim().toLowerCase()}`; const byName = new Map([...all.values()].map((r) => [key(r, r.definition.name), r.contentId])), byNumber = new Map([...all.keys()].map((id) => [String(numericId(id)), id]));
  while (todo.length) {
    const id = todo.pop(); const r = all.get(id); if (!r || out.has(id)) continue; out.set(id, r);
    const text = JSON.stringify([r.definition, r.implementation]);
    eachNamed(r.implementation, (node, n) => { const o = byName.get(key(r, n)); if (o) todo.push(o); });
    for (const [, n] of text.matchAll(/\{\{(?:CARD|ARTIFACT):(\d+)/g)) if (byNumber.has(n)) todo.push(byNumber.get(n));
    for (const [other, o] of all) if (!out.has(other) && (o.wzHelperOf === id || text.includes(other) || (isSoul(o) && text.includes(soulKey(other))))) todo.push(other);
  }
  return [...out.values()];
}

// The number Deltacards gives a card: 1,000,000,000 + its UUID mod 1,000,000,000.
export const numericId = (uuid) => 1e9 + [...String(uuid).replace(/-/g, '')].reduce((n, d) => (n * 16 + parseInt(d, 16)) % 1e9, 0);

// Cards can come from other players (share codes), and UC puts names, tribes and texts into its page as HTML.
export const isIcon = (u) => /^data:image\/(png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+$/.test(String(u || ''));
const CODE = /^[A-Z][A-Z0-9_]*$/;
// inside a text code like {{CARD:12|1}}: nothing that could end a quote or call something ({{SWITCH…}} holds plain text)
export const cleanText = (t) => String(t ?? '').slice(0, 2000).replace(/{{([^{}]*)}}/g, (m, c) => (/^SWITCH_/.test(c) ? m.replace(/["`\\]/g, '') : `{{${c.replace(/['"`\\()=;&<>]/g, '')}}}`));
export const cleanName = (t, max = 60) => String(t ?? '').replace(/[<>"{}]/g, '').trim().slice(0, max);
const whole = (n, lo, hi, other) => (Number.isInteger(n) ? Math.max(lo, Math.min(hi, n)) : other);
export function cleanDef(d) {
  const o = Object.assign({}, d); const list = (a) => (Array.isArray(a) ? a.filter((x) => typeof x === 'string' && CODE.test(x)) : []);
  o.name = cleanName(d.name) || 'Unnamed'; if ('description' in d) o.description = cleanText(d.description).replace(/[<>]/g, '');
  if ('rarity' in d) o.rarity = ['BASE', 'COMMON', 'RARE', 'EPIC', 'LEGENDARY', 'DETERMINATION', 'TOKEN'].includes(d.rarity) ? d.rarity : 'COMMON';
  if ('tribes' in d) o.tribes = list(d.tribes); if ('keywords' in d) o.keywords = list(d.keywords);
  if ('statuses' in d) o.statuses = Object.fromEntries(Object.entries(d.statuses || {}).filter(([k, n]) => CODE.test(k) && Number.isInteger(n)));
  for (const [k, max] of [['cost', 99], ['attack', 999], ['hp', 999]]) if (k in d) o[k] = whole(d[k], 0, max, 0);
  const souls = (a) => [...new Set((Array.isArray(a) ? a : []).filter((x) => STANDARD_SOULS.includes(x) || UUID.test(x)))].slice(0, 40);
  if (d.soulId != null) o.soulId = souls([d.soulId])[0] || null;
  if ('wzSouls' in d) { const l = souls(d.wzSouls); if (l.length > 1) { o.wzSouls = l; o.soulId = l[0]; if (o.description) o.description = dropSoulNames(o.description); } else { delete o.wzSouls; o.soulId = l[0] || o.soulId || null; } }
  if ('wzSoul' in d) { if (d.wzSoul && typeof d.wzSoul === 'object') o.wzSoul = { color: hex(d.wzSoul.color), spells: souls(d.wzSoul.spells) }; else delete o.wzSoul; }
  if ('wzGallery' in d && !/^[0-9a-z]{3,8}-\d{1,2}$/.test(String(d.wzGallery))) delete o.wzGallery;   // which gallery card it is (collection.js)
  if (d.wzExtension != null) { if (CODE.test(d.wzExtension)) o.wzExtension = d.wzExtension; else delete o.wzExtension; }
  if ('wzCustomTribes' in d) o.wzCustomTribes = (Array.isArray(d.wzCustomTribes) ? d.wzCustomTribes : []).slice(0, 8).filter(Boolean).map((t) => ({ name: cleanName(t.name, 24), icon: isIcon(t.icon) ? t.icon : null }));
  if ('wzKeywords' in d) o.wzKeywords = (Array.isArray(d.wzKeywords) ? d.wzKeywords : []).slice(0, 8).filter(Boolean).map((k) => Object.assign({}, k, { name: cleanName(k.name, 40), text: cleanText(k.text).replace(/[<>]/g, ''), icon: isIcon(k.icon) ? k.icon : null, x: Number.isInteger(k.x) ? whole(k.x, 0, 99) : null }));
  if (d.image && d.image.source === 'existing' && !/^[\w .,'!&()-]+$/.test(String(d.image.name || ''))) o.image = null;
  return o;
}

// ------------------------------------------------------------------ gallery cards made for the Wiza fight
// The boss branch's gallery-boss/ folder: pool.json + cards.py are what matches load (boss-mode/runtime.js), view.json
// is what those cards look like, made by its view.py from the same files. Whatever is in that pool can be used in
// Deltacards decks by everyone; a card that isn't in it (never tagged, or taken out again) shows up nowhere.
export const isPoolId = (id) => Number.isInteger(id) && id > 7100000 && id < 7100900;   // 7,100,900+ are the boss's own
export const POOL_ART = 'https://raw.githubusercontent.com/theWiza2341/Wizascript/gallery/art/';
const POOL_SRC = 'https://raw.githubusercontent.com/theWiza2341/Wizascript/boss/gallery-boss/';
const POOL_VIEW = POOL_SRC + 'view.json';
const POOL_COPY = 'underscript.plugin.Wizascript.deltacards.decks.pool';   // the last one read, for when GitHub can't be reached (not in Back up)
let poolGot = null;
const usable = (v) => !!(v && v.format === 1 && Array.isArray(v.cards) && Array.isArray(v.artifacts));
// { cards, artifacts, text } or null. Read once per page.
const tidy = (v) => { for (const c of v.cards || []) if (c.souls && c.souls.length > 1) c.text = dropSoulNames(c.text); return v; };
export function readPool() {
  if (!poolGot) poolGot = (async () => {
    try {
      const stop = new AbortController(); setTimeout(() => stop.abort(), 6000);   // the page's buttons wait for this
      const r = await fetch(`${POOL_VIEW}?t=${Math.floor(Date.now() / 60000)}`, { signal: stop.signal }); if (!r.ok) throw new Error(String(r.status));
      const t = await r.text(); const v = JSON.parse(t); if (!usable(v)) throw new Error('unknown format');
      try { localStorage.setItem(POOL_COPY, t); } catch (e) { /* no space: no copy */ }
      return tidy(v);
    } catch (e) {
      console.warn('[Wizascript] The gallery cards for Deltacards decks were not read.', e); poolGot = null;
      try { const v = JSON.parse(localStorage.getItem(POOL_COPY)); return usable(v) ? tidy(v) : null; } catch (x) { return null; }
    }
  })();
  return poolGot;
}
// Their pictures: art.json, one file with all of them ({ art: { '<post>-<n>': base64 PNG } }), kept by the browser until
// view.json's stamp for it changes. (One download per picture, on every page and in every match, is what left some of them
// blank: GitHub doesn't answer dozens of requests at once reliably, and a picture that failed was never asked for again.)
// Returns { bytes(key), url(key) } with null for a picture there isn't, or null when the file can't be had. Read once per page.
let artGot = null;
export function poolArt() {
  if (!artGot) artGot = (async () => {
    const view = await readPool(); if (!view || !/^[0-9a-f]+$/.test(view.art || '')) return null;
    const url = `${POOL_SRC}art.json?v=${view.art}`; const read = (t) => { const v = JSON.parse(t); if (!v || v.format !== 1 || !v.art) throw new Error('unknown format'); return v.art; };
    let box = null; let art = null;
    try { box = await caches.open('wizascript-pictures'); const had = await box.match(url); if (had) art = read(await had.text()); } catch (e) { /* no cache here, or a damaged copy: download */ }
    for (let i = 0; !art && i < 4; i++) {
      const stop = new AbortController(); const timer = setTimeout(() => stop.abort(), 20000);
      try {
        if (i) await new Promise((r) => setTimeout(r, 1000 * 2 ** i));
        const r = await fetch(url, { signal: stop.signal }); if (r.status === 404) break; if (!r.ok) throw new Error(String(r.status));
        const t = await r.text(); art = read(t);
        if (box) try { for (const k of await box.keys()) await box.delete(k); await box.put(url, new Response(t)); } catch (e) { /* no space: no copy */ }
      } catch (e) { if (i === 3) console.warn('[Wizascript] The gallery cards\' pictures were not read.', e); } finally { clearTimeout(timer); }
    }
    if (!art) { artGot = null; return null; }
    const urls = new Map(); const has = (k) => Object.prototype.hasOwnProperty.call(art, k);
    const bytes = (k) => (has(k) ? Uint8Array.from(atob(art[k]), (c) => c.charCodeAt(0)) : null);
    for (const s of view.souls || []) if (s && s.art && has(s.art)) { const u = await soulSprite(new Blob([bytes(s.art)], { type: 'image/png' })); if (u) urls.set(s.art, u); }
    return { bytes, url: (k) => { if (!has(k)) return null; if (!urls.has(k)) urls.set(k, URL.createObjectURL(new Blob([bytes(k)], { type: 'image/png' }))); return urls.get(k); } };
  })();
  return artGot;
}
// The gallery cards' themes: card id -> { url, seconds } (theme.js playHosted). Empty when there are none or GitHub can't be reached.
// post-n -> theme, for any gallery card
export async function galleryThemes() { try { const r = await fetch(`${THEMES_RAW}index.json?t=${Math.floor(Date.now() / 60000)}`); return r.ok ? readThemes(await r.json()) : {}; } catch (e) { return {}; } }
export async function poolThemes() {
  try {
    const [view, themes] = await Promise.all([readPool(), galleryThemes()]); if (!view) return new Map(); const key = (c) => (/^[0-9a-z]{3,8}-\d{1,2}/.exec(c.art || '') || [])[0];
    return new Map(view.cards.filter((c) => themes[key(c)]).map((c) => [c.id, themes[key(c)]]));
  } catch (e) { return new Map(); }
}
// Souls that come with the gallery cards (view.json "souls"): in everyone's Deltacards soul list, like a custom soul of your own, but
// nothing of them is in your browser. Their keys start with WZS7100000000.
export const isPoolSoul = (key) => /^WZS7100000000/.test(String(key || ''));
export function poolSouls(view, art) {
  return ((view && view.souls) || []).filter((s) => s && isPoolSoul(s.key) && SOUL_KEY.test(s.key)).map((s) => {
    const [color, color2] = [].concat(s.colors || []).map(hex);
    return { key: s.key, id: null, name: (cleanName(s.name) || 'Soul').toUpperCase(), color: color || '#ffffff', color2: color2 || null, text: cleanText(s.text), picture: (art && s.art && art.url(s.art)) || heart(color), art: s.art || null, spells: [], ready: true, pool: true };
  });
}
// name -> code for the enchantments these cards come with
export const poolEnchants = (v) => Object.fromEntries(Object.entries((v && v.text) || {}).filter(([k]) => !k.endsWith('-desc')).map(([k, n]) => [noDollar(n), k.replace(/^enchant-/, '').toUpperCase().replace(/-/g, '_')]));
// UC's text parser reads "$" as a placeholder and throws on others
export const noDollar = (t) => String(t ?? '').replace(/\$/g, '\uff04');

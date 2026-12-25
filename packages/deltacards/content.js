// packages/deltacards/content.js
//
// The player's own cards: the Deltacards Editor keeps them in this browser's IndexedDB
// "deltacards-browser-content" (rashidsh's editor format). Shared by the Decks / Crafting / Artifacts pages
// (decks/page.js), deck codes (decks/codes.js) and matches (boss-mode/runtime.js).
// (editor/dc-editor.txt runs as its own page script, so it has its own copy of cleanDef: keep them the same.)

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
      tx.objectStore('entities').getAll().onsuccess = (e) => { out.entities = e.target.result || []; };
      tx.objectStore('assets').getAll().onsuccess = (e) => { out.assets = e.target.result || []; };
      tx.oncomplete = () => { db.close(); resolve(out); };
      tx.onerror = tx.onabort = () => { db.close(); resolve(null); };
    };
  });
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

// These cards, plus any of your cards they mention (cards they add or summon, "choose one" options).
export function neededRecords(records, ids) {
  const all = new Map(records.filter((r) => r && r.contentId && r.definition).map((r) => [r.contentId, r])); const out = new Map(); const todo = [...ids];
  while (todo.length) {
    const id = todo.pop(); const r = all.get(id); if (!r || out.has(id)) continue; out.set(id, r);
    const text = JSON.stringify([r.definition, r.implementation]);
    for (const [other, o] of all) if (!out.has(other) && (o.wzHelperOf === id || text.includes(other))) todo.push(other);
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
  if (d.soulId != null) o.soulId = CODE.test(d.soulId) ? d.soulId : null;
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
const POOL_VIEW = 'https://raw.githubusercontent.com/theWiza2341/Wizascript/boss/gallery-boss/view.json';
const POOL_COPY = 'underscript.plugin.Wizascript.deltacards.decks.pool';   // the last one read, for when GitHub can't be reached (not in Back up)
let poolGot = null;
const usable = (v) => !!(v && v.format === 1 && Array.isArray(v.cards) && Array.isArray(v.artifacts));
// { cards, artifacts, text } or null. Read once per page.
export function readPool() {
  if (!poolGot) poolGot = (async () => {
    try {
      const stop = new AbortController(); setTimeout(() => stop.abort(), 6000);   // the page's buttons wait for this
      const r = await fetch(`${POOL_VIEW}?t=${Math.floor(Date.now() / 60000)}`, { signal: stop.signal }); if (!r.ok) throw new Error(String(r.status));
      const t = await r.text(); const v = JSON.parse(t); if (!usable(v)) throw new Error('unknown format');
      try { localStorage.setItem(POOL_COPY, t); } catch (e) { /* no space: no copy */ }
      return v;
    } catch (e) {
      console.warn('[Wizascript] The gallery cards for Deltacards decks were not read.', e); poolGot = null;
      try { const v = JSON.parse(localStorage.getItem(POOL_COPY)); return usable(v) ? v : null; } catch (x) { return null; }
    }
  })();
  return poolGot;
}
// name -> code for the enchantments these cards come with
export const poolEnchants = (v) => Object.fromEntries(Object.entries((v && v.text) || {}).filter(([k]) => !k.endsWith('-desc')).map(([k, n]) => [noDollar(n), k.replace(/^enchant-/, '').toUpperCase().replace(/-/g, '_')]));
// UC's text parser reads "$" as a placeholder and throws on others
export const noDollar = (t) => String(t ?? '').replace(/\$/g, '\uff04');

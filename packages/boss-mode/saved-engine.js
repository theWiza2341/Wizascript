// packages/boss-mode/saved-engine.js (1.10.0)
//
// A started engine, kept in the browser. Starting Python, loading Deltacards and building the game's cards takes about 3
// seconds and gives the same thing every time. So it's done once, its whole memory is saved (Pyodide calls that a memory
// snapshot), and later matches begin from there. Players with gallery cards have those built into it too.
//
// - Made in a worker, so the page never waits for it: after a match has started from zero, or ahead of one, while the boss list
//   or a game room is open (prepareAhead, called through ahead.js; that also downloads everything a first match needs).
// - Kept zipped in Cache Storage, about 9 to 13 MB, only the newest. It holds nothing of the player's: public files, started.
// - Used only while everything it was made from is still the same: `core` stands for the engine, Wizascript's Python files,
//   Pyodide and the game's card data, `pool` for the gallery's cards. Otherwise, and after any error, a match starts from zero.
// - Two browsers may play the same match, one from zero and one from here: the games are the same
//   (tested move by move, claude/lighter-loading.md in the project).
import AI_PY from './py/ai.py';
import MATCH_PY from './py/match.py';
import SETUP_PY from './py/setup.py';
import WZ_IR_EXT_PY from './py/wz_ir_ext.py';
import { engineFiles, findEngine } from '../deltacards/engine.js';

// Pyodide from cdnjs (Cloudflare) first: the Undercards app only allows some hosts, and cdnjs is one
// (feildmaster, 2026-12). cdnjs doesn't carry the standard library zip or the lock file, so those come
// from jsDelivr's copy of the same version. If cdnjs can't be reached, everything comes from jsDelivr.
const PYODIDE = '314.0.8';
const CDNJS = `https://cdnjs.cloudflare.com/ajax/libs/pyodide/${PYODIDE}/`;
const JSDELIVR = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE}/full/`;
export const PYTHON = [
  { script: `${CDNJS}pyodide.js`, opts: { indexURL: CDNJS, stdLibURL: `${JSDELIVR}python_stdlib.zip`, lockFileURL: `${JSDELIVR}pyodide-lock.json` } },
  { script: `${JSDELIVR}pyodide.js`, opts: { indexURL: JSDELIVR } },
];

const FORMAT = 1;
const STORE = 'wizascript-started'; const AT = 'https://wz-engine.invalid/started/';
const LS = 'underscript.plugin.Wizascript.deltacards.savedEngine.'; const stored = (k) => { try { return localStorage.getItem(LS + k); } catch (e) { return null; } };
export const switchedOff = () => stored('off') === '1';   // (only from the console, to look for the cause of a problem)

// ---- what it was made from ----
const sha = async (text) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text)))].slice(0, 12).map((b) => b.toString(16).padStart(2, '0')).join('');
// The game's cards as far as the engine reads them (another script may add things of its own to the page's list).
const cardData = (cards) => JSON.stringify(cards.map((c) => [c.fixedId, c.typeCard, c.name, c.image, c.rarity, c.cost, c.attack, c.hp, c.extension, c.tribes, (c.soul || {}).name, (c.statuses || []).map((s) => [s.name, s.counter])]).sort((a, b) => a[0] - b[0]));
export const coreOf = (engineId, cards) => sha([FORMAT, PYODIDE, engineId, SETUP_PY, MATCH_PY, AI_PY, WZ_IR_EXT_PY, cardData(cards)].join('\n'));
export const poolOf = ([cardsPy, poolText]) => sha(`${cardsPy}\n${poolText}`);

// What every engine starts with, besides Deltacards' own files.
export function ourFiles(cardsJson) { return [['/dc/AllCards.json', cardsJson], ['/dc/wz_ai.py', AI_PY], ['/dc/wz_ir_ext.py', WZ_IR_EXT_PY]]; }
export const START = [SETUP_PY, MATCH_PY];

// The gallery's cards for the engine: gallery_cards.py and a tiny picture file for each card. The real pictures stay out of it,
// it only has to know that a card has one: each gets a file of its own, no two the same, and the page downloads the real
// one when the card is shown (art-swap.js). A card without a picture gets the blank file itself. has(key 'post-n') -> bool
export const BLANK_PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=';
export function galleryFolder([cardsPy], has = () => true) {
  const blank = Uint8Array.from(atob(BLANK_PNG), (c) => c.charCodeAt(0)); const out = [['/dc/wz_gallery/gallery_cards.py', cardsPy]]; const cards = new Map();
  for (const m of cardsPy.matchAll(/"([0-9a-z]+):(\d+)":\s/g)) {
    const key = `${m[1]}-${m[2]}`; if (cards.has(key)) continue;
    const file = has(key) ? new Uint8Array([...blank, ...new TextEncoder().encode(key)]) : blank; cards.set(key, file); out.push([`/dc/wz_gallery/art/${key}.png`, file]);
  }
  return { files: out, cards };
}

// ---- what's kept ----
// A page that dies while it works with one (too little memory, say) would do the same on every visit. So it's written down
// before and wiped after, also when the page is just closed: found again twice = not for this core any more.
const tries = (what, core) => {
  const write = (n) => { try { if (n) localStorage.setItem(LS + what, `${core}:${n}`); else localStorage.removeItem(LS + what); } catch (e) { /* no storage */ } };
  const [c, n] = (stored(what) || '').split(':'); const was = c === core ? Number(n) || 0 : 0; const closed = () => write(was);
  // (a download that didn't arrive says nothing about the engine)
  return { tooMany: was >= 2, begin() { write(was + 1); window.addEventListener('pagehide', closed); }, end(ok, why = '') { window.removeEventListener('pagehide', closed); write(ok ? 0 : /fetch|network|dynamically imported|module script/i.test(why) ? was : was + 1); } };
};

// -> { core, pool (null: without the gallery's cards), url }, or null
export async function peekSaved() {
  try {
    if (!(await caches.has(STORE))) return null;
    const list = (await (await caches.open(STORE)).keys()).map((k) => /\/started\/([0-9a-f]{24})\/([0-9a-f]{24}|none)$/.exec(k.url)).filter(Boolean); const m = list[list.length - 1];
    return m ? { core: m[1], pool: m[2] === 'none' ? null : m[2], url: m.input } : null;
  } catch (e) { return null; }
}
export async function readSaved(kept) {
  const r = await (await caches.open(STORE)).match(kept.url); if (!r) throw new Error('not there any more');
  return new Response(r.headers.get('x-wz-zip') === 'gzip' ? r.body.pipeThrough(new DecompressionStream('gzip')) : r.body).arrayBuffer();
}
export async function forgetSaved() { try { await caches.delete(STORE); } catch (e) { /* nothing there */ } }

// Python and the engine as they were when it was saved. (Its files aren't part of the memory: write them again.)
export async function startSaved(W, kept, bytes, { opts }) {
  const t = tries('start', kept.core); if (t.tooMany) throw new Error('it stopped the page before'); t.begin();
  try {
    const grown = async (settings) => {
      const { default: make } = await W.Function('u', 'return import(u)')(`${opts.indexURL}pyodide.asm.mjs`); const m = await make(settings);
      if (bytes.byteLength > m.HEAP8.length) m.growMemory(bytes.byteLength + 65536);   // (Pyodide doesn't make room by itself)
      return m;
    };
    const py = await W.loadPyodide({ ...opts, _loadSnapshot: bytes, createPyodideModule: grown });
    if (String(py.globals.get('WZ_SAVED')) !== kept.core) throw new Error('not the one it says it is');
    try { const c = py._api.config; c._loadSnapshot = c.createPyodideModule = null; } catch (e) { /* only so the page doesn't keep a second copy of it */ }
    py.runPython('import random\nrandom.seed()');   // (its dice were saved too: without this every match would roll the same)
    t.end(true); return py;
  } catch (e) { t.end(false, String(e)); throw e; }
}

// ---- making one ----
// (a module worker: Pyodide doesn't start in the older kind)
const WORKER = `onmessage = async ({ data: d }) => {
  const t0 = performance.now(); let step = 'Python';
  try {
    const { loadPyodide } = await import(d.opts.indexURL + 'pyodide.mjs');
    const py = await loadPyodide(Object.assign({}, d.opts, { _makeSnapshot: true }));
    step = 'engine';
    for (const [p, x] of d.files) { py.FS.mkdirTree(p.slice(0, p.lastIndexOf('/'))); py.FS.writeFile(p, x); }
    for (const code of d.run) await py.runPythonAsync(code);
    step = 'saving';
    const bytes = py.makeMemorySnapshot(); const zip = typeof CompressionStream === 'function' ? 'gzip' : 'none';
    let body = new Blob([bytes]).stream(); if (zip === 'gzip') body = body.pipeThrough(new CompressionStream('gzip'));
    const box = await caches.open(d.store); await box.put(d.at, new Response(body, { headers: { 'x-wz-zip': zip } }));
    for (const k of await box.keys()) if (k.url !== d.at) await box.delete(k);
    postMessage({ ok: true, ms: Math.round(performance.now() - t0), mb: Math.round(bytes.length / 1e5) / 10 });
  } catch (e) { postMessage({ ok: false, why: step + ': ' + String((e && e.message) || e).slice(0, 300) }); }
};`;
const fits = (kept, core, pool) => !!kept && kept.core === core && (!pool || kept.pool === pool);
let making = null;
// files: Map of the engine's own (engineFiles), cards: the game's list, as JSON, core: coreOf them, gallery: [cards.py, pool.json]
// when the player uses its cards, python: which of PYTHON answers here. -> true once there's one that fits (now or before)
export function makeSaved(W, o) { return (making = making || make(W, o).finally(() => { making = null; })); }
async function make(W, { files, cards, core, gallery = null, python = PYTHON[0], note = () => {} }) {
  if (typeof W.Worker !== 'function' || (navigator.deviceMemory || 8) < 3) return false;
  const pool = gallery ? await poolOf(gallery) : null; if (fits(await peekSaved(), core, pool)) return true;
  const t = tries('make', core); if (t.tooMany || tries('start', core).tooMany) return false; t.begin();
  const url = URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' })); let worker = null;
  try {
    const all = [...[...files].map(([p, x]) => [`/dc/${p}`, x]), ...ourFiles(cards), ['/dc/custom_content/.keep', ''], ...(gallery ? galleryFolder(gallery).files : [])];
    const run = [...START, gallery ? 'wz_use_pool(True)\nwz_use_pool(False)' : '', `WZ_SAVED = '${core}'\nimport gc\ngc.collect()`].filter(Boolean);
    const said = await new Promise((ok, no) => {
      worker = new W.Worker(url, { type: 'module' }); worker.onmessage = (e) => ok(e.data); worker.onerror = (e) => no(new Error(e.message || 'the worker stopped'));
      worker.postMessage({ opts: python.opts, files: all, run, store: STORE, at: `${AT}${core}/${pool || 'none'}` });
    });
    note(said.ok ? 'started engine saved' : 'started engine not saved', said.ok ? { ms: said.ms, mb: said.mb, gallery: !!pool } : said.why);
    t.end(said.ok, said.why); return said.ok;
  } catch (e) { note('started engine not saved', String((e && e.message) || e)); t.end(false, String(e)); return false; } finally { if (worker) worker.terminate(); URL.revokeObjectURL(url); }
}

// Before a match: the boss list or a game room is open. Has one made if there's none that fits, which also downloads what a first
// match needs. gallery(): its files, or null when this player doesn't use them.
let ahead = null;
export function prepareAhead(W, gallery = async () => null) {
  if (!ahead) ahead = getAhead(W, gallery).catch((e) => { console.warn('[Wizascript] Nothing was prepared for the next match.', e); ahead = null; return false; });
  return ahead;
}
async function getAhead(W, gallery) {
  const line = navigator.connection; if (switchedOff() || (line && line.saveData)) return false;
  // the game's own cards, as a match page gets them
  let cards = null; try { cards = JSON.parse(localStorage.getItem('allCards') || 'null'); } catch (e) { /* not there */ }
  if (!Array.isArray(cards) || !cards.length) cards = Array.isArray(W.allCards) ? W.allCards : [];
  cards = cards.filter((c) => c && c.fixedId < 1500000);
  const engine = await findEngine(W); const get = async (urls) => { let why; for (const u of urls) try { const r = await fetch(u, { cache: 'force-cache' }); if (r.ok) return await r.text(); why = r.status; } catch (e) { why = e; } throw new Error(String(why)); };
  if (!cards.length) {   // (a new player, on a page without the card list: only the downloads)
    const { opts, script } = PYTHON[0]; const all = [script, `${opts.indexURL}pyodide.asm.mjs`, `${opts.indexURL}pyodide.asm.wasm`, opts.stdLibURL, opts.lockFileURL];
    await Promise.all([engineFiles(engine, get), ...all.map(async (u) => (await fetch(u)).arrayBuffer())]); return false;
  }
  const [core, files] = await Promise.all([coreOf(engine.id, cards), gallery()]); const pool = files && await poolOf(files); if (fits(await peekSaved(), core, pool)) return true;
  fetch(PYTHON[0].script).catch(() => { /* the match asks itself */ });   // (the worker has its own version of this one)
  // If the one made here was replaced by a match's, that match saw other cards than this page does: don't go back and forth.
  const mark = `${core}/${pool || 'none'}`; if (stored('ahead') === mark) return false; try { localStorage.setItem(LS + 'ahead', mark); } catch (e) { /* no storage */ }
  return makeSaved(W, { files: await engineFiles(engine, get), cards: JSON.stringify(cards), core, gallery: files });
}

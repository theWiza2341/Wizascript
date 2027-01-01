// packages/deltacards/engine.js
//
// Which Deltacards engine to run (1.10.0): rashidsh's repo at one commit, with our newer files over it when there are any.
// The `dc-update` branch of the Wizascript repo holds updates rashidsh hasn't merged yet, one folder each
// (dc-update/updates/<date and name>/deltacards/...). Its Action stacks them, oldest first, so every file is there in its
// newest version, checks that the result loads, and writes one file, dc-update/engine.json:
//   { format: 1, id, base: <commit of rashidsh/deltacards>, list: [every engine file], files: { path: text }, updates: [names] }
// with every file of the engine in it, so that's the only download (rashidsh's own files one by one were 117 of them).
// bundle.json next to it has only ours: for a branch without the other. Boss Mode, Deltacards matches and the Deltacards
// Editor all ask here. No branch: BUILT_IN, straight from rashidsh's repo.

import DC_FILES from "../boss-mode/py/dc-files.json";

export const BUILT_IN = "44cfbf6a506891b536fb5f5665850ee006b59428"; // rashidsh/deltacards, 2026-12-09
const BRANCH = "https://raw.githubusercontent.com/theWiza2341/Wizascript/dc-update/dc-update/", FILES = ["engine.json", "bundle.json"];
const SOURCES = [(p, sha) => `https://raw.githubusercontent.com/rashidsh/deltacards/${sha}/${p}`, (p, sha) => `https://cdn.jsdelivr.net/gh/rashidsh/deltacards@${sha}/${p}`];
const STORE = "wizascript-engine", KEEP = 2, KEY = (id) => `https://wz-engine.invalid/${encodeURIComponent(id)}`;
const FILE = /^deltacards\/(?:[\w-]+\/)*[\w-]+\.py$/;

const builtIn = () => ({ id: BUILT_IN.slice(0, 7), base: BUILT_IN, list: DC_FILES, files: {}, updates: [] });
export function readBundle(b) {
  if (!b || b.format !== 1 || typeof b.id !== "string" || !b.id || !/^[0-9a-f]{40}$/.test(b.base) || !Array.isArray(b.list) || b.list.length < 50 || !b.list.every((p) => FILE.test(p))) return null;
  const files = b.files && typeof b.files === "object" ? b.files : {};
  if (!Object.entries(files).every(([p, t]) => FILE.test(p) && typeof t === "string" && b.list.includes(p))) return null;
  return { id: b.id, base: b.base, list: b.list, files, updates: Array.isArray(b.updates) ? b.updates.map(String) : [] };
}

async function saved(W, id) {
  try {
    const c = await W.caches.open(STORE), hit = await c.match(KEY(id)); if (!hit) return null;
    const v = await hit.json(); return v && typeof v.last === "string" ? saved(W, v.last) : readBundle(v);
  } catch (e) { return null; }
}
// (kept by id, and which one was the newest)
async function save(W, text, e) {
  try {
    const c = await W.caches.open(STORE), n = String(Object.keys(e.files).length), had = await c.match(KEY(e.id)), last = await c.match(KEY("last"));
    if (!had || had.headers.get("x-wz-files") !== n) { await c.delete(KEY(e.id)); await c.put(KEY(e.id), new Response(text, { headers: { "x-wz-files": n } })); }
    if (!last || ((await last.json()) || {}).last !== e.id) await c.put(KEY("last"), new Response(JSON.stringify({ last: e.id })));
    const old = (await c.keys()).filter((k) => k.url !== KEY("last")); for (const k of old.slice(0, Math.max(0, old.length - KEEP))) await c.delete(k);
  } catch (err) { /* no storage: asked again next time */ }
}

// -> { id, base, list, files, updates }. want: the id of the engine a match already runs with (coming back to it), so an
// update that arrived in between doesn't change a running game.
export async function findEngine(W, { want = null, note = () => {} } = {}) {
  if (want) { const e = want === builtIn().id ? builtIn() : await saved(W, want); if (e) return e; note("the engine this match began with isn't here any more", want); }
  let none = 0;
  for (let i = 0; i < 3; i++) {
    if (i) await new Promise((ok) => setTimeout(ok, 600 * i));
    try {
      const r = await W.fetch(BRANCH + FILES[none], { cache: "no-cache" });
      if (r.status === 404) {
        if (++none < FILES.length) { i--; continue; }
        note("engine: no dc-update branch"); try { await (await W.caches.open(STORE)).delete(KEY("last")); } catch (e) { /* nothing kept */ } return builtIn();
      }
      if (!r.ok) continue;
      const text = await r.text(), e = readBundle(JSON.parse(text));
      if (!e) { note(`engine: dc-update/${FILES[none]} can't be used`); return builtIn(); }
      save(W, text, e); note("engine", e.id, e.updates); return e;
    } catch (e) { note("engine: dc-update not reached", String(e)); }
  }
  const last = await saved(W, "last"); note("engine: the last one that was here", last && last.id); return last || builtIn();
}

// Every file of it: Map(path -> text). get(addresses): downloads one that isn't in the bundle, from the first that answers.
export async function engineFiles({ list, files, base }, get, onProgress = () => {}) {
  const out = new Map(list.map((p) => [p, files[p]])), missing = list.filter((p) => files[p] === undefined); let i = 0, done = 0;
  const some = async () => { while (i < missing.length) { const p = missing[i++]; out.set(p, await get(SOURCES.map((at) => at(p, base)))); onProgress(++done / missing.length); } };
  await Promise.all(Array.from({ length: 12 }, some));
  return out;
}

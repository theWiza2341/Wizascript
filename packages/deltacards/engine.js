// packages/deltacards/engine.js
//
// Which Deltacards engine to run (1.10.0): rashidsh's repo at one commit, with our newer files over it when there are any.
// The `dc-update` branch of the Wizascript repo holds updates rashidsh hasn't merged yet, one folder each
// (dc-update/updates/<date and name>/deltacards/...). Its Action stacks them, oldest first, so every file is there in its
// newest version, checks that the result loads, and writes one file, dc-update/bundle.json:
//   { format: 1, id, base: <commit of rashidsh/deltacards>, list: [every engine file], files: { path: text }, updates: [names] }
// Boss Mode, Deltacards matches and the Deltacards Editor all ask here. No branch: BUILT_IN, straight from rashidsh's repo.

import DC_FILES from "../boss-mode/py/dc-files.json";

export const BUILT_IN = "44cfbf6a506891b536fb5f5665850ee006b59428"; // rashidsh/deltacards, 2026-12-09
const BUNDLE = "https://raw.githubusercontent.com/theWiza2341/Wizascript/dc-update/dc-update/bundle.json";
const STORE = "wizascript-engine", KEEP = 3, KEY = (id) => `https://wz-engine.invalid/${encodeURIComponent(id)}`;
const FILE = /^deltacards\/(?:[\w-]+\/)*[\w-]+\.py$/;

const builtIn = () => ({ id: BUILT_IN.slice(0, 7), base: BUILT_IN, list: DC_FILES, files: {}, updates: [] });
export function readBundle(b) {
  if (!b || b.format !== 1 || typeof b.id !== "string" || !b.id || !/^[0-9a-f]{40}$/.test(b.base) || !Array.isArray(b.list) || b.list.length < 50 || !b.list.every((p) => FILE.test(p))) return null;
  const files = b.files && typeof b.files === "object" ? b.files : {};
  if (!Object.entries(files).every(([p, t]) => FILE.test(p) && typeof t === "string" && b.list.includes(p))) return null;
  return { id: b.id, base: b.base, list: b.list, files, updates: Array.isArray(b.updates) ? b.updates.map(String) : [] };
}

async function saved(W, id) {
  try { const c = await W.caches.open(STORE); const hit = await c.match(KEY(id)); return hit ? readBundle(await hit.json()) : null; } catch (e) { return null; }
}
async function save(W, text, id) {
  try {
    const c = await W.caches.open(STORE);
    await c.delete(KEY(id)); await c.put(KEY(id), new Response(text)); await c.put(KEY("last"), new Response(text));
    const old = (await c.keys()).filter((k) => k.url !== KEY("last")); for (const k of old.slice(0, Math.max(0, old.length - KEEP))) await c.delete(k);
  } catch (e) { /* no storage: asked again next time */ }
}

// -> { id, base, list, files, updates }. want: the id of the engine a match already runs with (coming back to it), so an
// update that arrived in between doesn't change a running game.
export async function findEngine(W, { want = null, note = () => {} } = {}) {
  if (want) { const e = want === builtIn().id ? builtIn() : await saved(W, want); if (e) return e; note("the engine this match began with isn't here any more", want); }
  for (let i = 0; i < 3; i++) {
    if (i) await new Promise((ok) => setTimeout(ok, 600 * i));
    try {
      const r = await W.fetch(BUNDLE, { cache: "no-cache" });
      if (r.status === 404) { note("engine: no dc-update branch"); try { await (await W.caches.open(STORE)).delete(KEY("last")); } catch (e) { /* nothing kept */ } return builtIn(); }
      if (!r.ok) continue;
      const text = await r.text(), e = readBundle(JSON.parse(text));
      if (!e) { note("engine: dc-update/bundle.json can't be used"); return builtIn(); }
      await save(W, text, e.id); note("engine", e.id, e.updates); return e;
    } catch (e) { note("engine: dc-update not reached", String(e)); }
  }
  const last = await saved(W, "last"); note("engine: the last one that was here", last && last.id); return last || builtIn();
}

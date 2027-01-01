// packages/deltacards/submit.js
//
// From the Deltacards Editor to the Card Gallery and back (1.10.0, Worker 1.31 src/blocks.js).
//   gather(W, contentId): one of your cards, and what it needs, as parts for the gallery's Submit. Each part is an
//     ordinary gallery card (its text the way the gallery writes it) plus blocks: { id, text, at, entities, pictures }.
//   mergeBlocks(parts): the blocks of a whole entry, for the upload.
//   postPack(post, blocks): the cards of a post for the engine. What the post shows counts: its names, texts, stats, rarity and
//     art go over what the blocks came with, so a card looks the same in the game as in the gallery, also after an edit.

import { cleanDef, eachNamed, isIcon, isReady, isSoul, neededRecords, numericId, readDb, STANDARD_SOULS, heart, UUID } from "./content.js";
import { plainCodes } from "./duel/cards.js";
import { canHaveTheme, isTheme } from "./theme.js";
import { nameKey, plainName, readText, singulars, typedText } from "./text-pieces.js";
import { ART, loadImg, partFromRaw } from "../card-maker/gallery/parts.js";

const TYPE = { monster: "Monster", spell: "Spell", artifact: "Artifact", enchantment: "Enchantment" };
const words = (c) => c.toLowerCase().replace(/_/g, " ").replace(/^./, (x) => x.toUpperCase());
const say = (names) => names.map((n) => `"${n}"`).join(", ");
export const SET_MAX = 15;

async function png(src, w, h) {
  const i = await loadImg(src), k = Math.min(1, w / i.naturalWidth, h / i.naturalHeight), c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(i.naturalWidth * k)); c.height = Math.max(1, Math.round(i.naturalHeight * k));
  const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(i, 0, 0, c.width, c.height); return c.toDataURL("image/png");
}
const dataOf = (blob) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = no; r.readAsDataURL(blob); });

// The ids of the cards that go to the engine together with this one.
export async function needs(W, contentId) { const db = await readDb(W); return db ? neededRecords(db.entities, [contentId]).map((r) => r.contentId) : []; }

// -> { title, parts }. Throws a text for the player.
export async function gather(W, contentId) {
  const db = await readDb(W), all = (db && db.entities) || []; const main = all.find((r) => r.contentId === contentId);
  if (!main) throw new Error("Save the card first.");
  const need = neededRecords(all, [contentId]);
  const bad = need.filter((r) => !isReady(r)); if (bad.length) throw new Error(`Some blocks aren't finished: ${say(bad.map((r) => r.definition.name))}.`);
  // Cards you made that this one makes or names are cards of the post too. "Choose one" options and souls only come along;
  // a soul sent by itself brings its spells.
  const seen = [main, ...need.filter((r) => r !== main && !r.wzHelperOf && !isSoul(r))];
  if (seen.length > SET_MAX) throw new Error(`That's ${seen.length} cards together, and a set can have ${SET_MAX}.`);
  const names = new Map(need.map((r) => [numericId(r.contentId), r.definition.name]));
  const name = (id, as) => names.get(id) || (as === "thing" ? {} : (Array.isArray(W.allCards) ? W.allCards : []).find((c) => (c.fixedId || c.id) === id) || {}).name || null;
  const blobOf = (id) => ((db.assets || []).find((a) => a && a.assetId === id) || {}).blob || null;
  const picture = (r) => { const im = r.definition.image; if (!im) return null; if (im.source === "client") { const b = blobOf(im.assetId); return b ? URL.createObjectURL(b) : null; } return im.source === "existing" ? `/images/${r.kind === "artifact" ? "artifacts" : "cards"}/${encodeURIComponent(im.name)}.png` : null; };
  const colorOf = (s) => { if (STANDARD_SOULS.includes(s)) return s; const r = all.find((x) => x.contentId === s && isSoul(x)); return r ? cleanDef(r.definition).wzSoul.color : null; };
  const parts = [];
  for (const r of seen) {
    const d = cleanDef(r.definition), type = TYPE[r.kind], soul = isSoul(r); if (!type) throw new Error(`"${d.name}" can't be in the gallery.`);
    const src = picture(r) || (soul ? heart(d.wzSoul.color) : null);
    if (!src && type !== "Enchantment") throw new Error(`"${d.name}" needs a picture first. Click its art to add one.`);
    const tribes = [];
    for (const t of d.tribes || []) try { tribes.push({ name: words(t), icon: await png(`/images/tribes/${t}.png`, 32, 32) }); } catch (e) { /* no icon */ }
    for (const t of d.wzCustomTribes || []) if (isIcon(t.icon)) try { tribes.push({ name: t.name, icon: await png(t.icon, 32, 32) }); } catch (e) { /* no icon */ }
    const souls = r.kind === "spell" ? (d.wzSouls || [d.soulId]).filter(Boolean).map(colorOf).filter(Boolean) : [];
    const plain = souls.length === 1 && STANDARD_SOULS.includes(souls[0]); const own = { keywords: (d.wzKeywords || []).map((k) => k.name), tribes: (d.wzCustomTribes || []).map((t) => t.name) }; const desc = plainCodes(d.description, name, own).trim().slice(0, 600);
    const part = await partFromRaw({ type, name: d.name, desc, cost: d.cost, atk: d.attack, hp: d.hp, soul: plain ? souls[0] : null, tribes, image: src,
      rarity: soul ? "SOUL" : type === "Enchantment" ? null : type === "Artifact" ? d.rarity : `${d.wzExtension || "BASE"}_${d.rarity}` }, { source: "deltacards", from: "Deltacards Editor", editorGroup: "Your cards" });
    if (/^blob:/.test(src || "")) URL.revokeObjectURL(src);
    if (!part.art && type !== "Enchantment") throw new Error(`The picture of "${d.name}" can't be read. Pick another one.`);
    if (souls.length && !plain) part.souls = souls;
    if (canHaveTheme(type, part.rarity) && isTheme(r.wzTheme)) part.theme = r.wzTheme;
    const with_ = neededRecords(all, [r.contentId]), pictures = {};
    for (const x of with_) { const im = x.definition.image, b = im && im.source === "client" && UUID.test(im.assetId) && blobOf(im.assetId); if (b && x !== r) { const u = URL.createObjectURL(b); try { pictures[im.assetId] = await png(u, ...(ART[TYPE[x.kind]] || ART.Monster)); } catch (e) { /* without it */ } URL.revokeObjectURL(u); } }
    part.blocks = { id: r.contentId, text: desc, at: Date.now(), pictures, entities: with_.map((x) => ({ contentId: x.contentId, kind: x.kind, definition: cleanDef(x.definition), implementation: x.implementation })) };
    parts.push(part);
  }
  return { title: main.definition.name, parts };
}

export function mergeBlocks(parts) {
  if (!parts.some((p) => p.blocks)) return null;
  const all = new Map(), pictures = {};   // (a card that's in twice: as it was sent last)
  for (const p of parts.filter((x) => x.blocks).sort((a, b) => a.blocks.at - b.blocks.at)) { for (const e of p.blocks.entities) all.set(e.contentId, e); Object.assign(pictures, p.blocks.pictures); }
  // Its pictures: only for cards the post doesn't show, which have their art there.
  const cards = parts.map((p) => (p.blocks ? p.blocks.id : null)), used = new Set([...all.values()].filter((e) => !cards.includes(e.contentId)).map((e) => ((e.definition || {}).image || {}).assetId));
  return { cards, texts: parts.map((p) => (p.blocks ? p.blocks.text : null)), entities: [...all.values()], pictures: Object.fromEntries(Object.entries(pictures).filter(([id]) => used.has(id))) };
}

// A post's text for the game (card-text.js reads its marks there too): the names of the post's other cards become codes with
// their numbers, as two posts can have a card of the same name. ids: the post's parts' card ids.
function postText(post, i, ids, kinds) {
  const others = post.parts.map((p, n) => ({ name: plainName(p.name), underline: p.type === "Artifact" || p.type === "Enchantment", n })).filter((o) => o.n !== i && o.name);
  const code = (p) => { if (p.code) return null; const forms = singulars(p.s), o = others.find((x) => forms.includes(nameKey(x.name)) && ids[x.n] && x.underline === (p.as === "thing")); if (!o || kinds.get(ids[o.n]) === "enchantment") return null; return `{{${o.underline ? "ARTIFACT" : "CARD"}:${numericId(ids[o.n])}|1|override=${p.s}}}`; };
  return typedText(readText(post.parts[i].desc, { names: others }), code);
}
// -> { entities (cleaned: they came from someone else), pictures: { asset id: address }, cards: [ids the post shows] }
export function postPack(post, blocks) {
  const ids = blocks.cards || [], pictures = { ...blocks.pictures }; const num = (v, was) => (Number.isInteger(v) ? v : was);
  // A card that was renamed since is still the one the others mean.
  const renamed = new Map(ids.map((id, i) => { const e = (blocks.entities || []).find((x) => x.contentId === id); return e && post.parts[i] && e.definition.name !== post.parts[i].name ? [String(e.definition.name).trim().toLowerCase(), post.parts[i].name] : null; }).filter(Boolean));
  const program = (impl) => { if (!renamed.size) return impl; const c = JSON.parse(JSON.stringify(impl)); eachNamed(c, (node, n) => renamed.get(n.trim().toLowerCase())); return c; };
  const kinds = new Map((blocks.entities || []).map((e) => [e.contentId, e.kind]));
  const entities = (blocks.entities || []).map((e) => {
    const d = { ...e.definition }, i = ids.indexOf(e.contentId), p = i >= 0 ? post.parts[i] : null;
    if (p) {
      d.name = p.name; d.description = postText(post, i, ids, kinds);
      if ("cost" in d) d.cost = num(p.cost, d.cost); if ("attack" in d) d.attack = num(p.atk, d.attack); if ("hp" in d) d.hp = num(p.hp, d.hp);
      const [, set, level] = /^(?:([A-Z]+)_)?([A-Z]+)$/.exec(p.rarity || "") || []; if (level && level !== "SOUL" && "rarity" in d) { d.rarity = level; if (set && e.kind !== "artifact") d.wzExtension = set; }
      if (e.kind === "spell" && !(p.souls || []).length && STANDARD_SOULS.includes(p.soul)) { d.soulId = p.soul; delete d.wzSouls; }
      const art = p.art || p.picture; if (art) { d.image = { source: "client", assetId: e.contentId }; pictures[e.contentId] = art; }
    }
    return { contentId: e.contentId, kind: e.kind, definition: cleanDef(d), implementation: program(e.implementation), workspaceValid: true };
  });
  return { entities, pictures, cards: ids.filter(Boolean) };
}

// ---- Try it: a post's cards in Boss Mode's card test, in a new tab. Nothing is added to your own cards. ----
const TRY = "https://wz-try.invalid/post", RESULTS = "wizascript.tryResults";
export async function putTry(W, id, pack) { const c = await W.caches.open("wizascript-try"); await c.put(TRY, new Response(JSON.stringify({ id, ...pack }))); }
export async function takeTry(W) {
  const r = await (await W.caches.open("wizascript-try")).match(TRY); if (!r) return null; const t = await r.json(), assets = [];
  await Promise.all(Object.entries(t.pictures).map(async ([assetId, url]) => { try { const x = await fetch(url); if (x.ok) assets.push({ assetId, blob: await x.blob() }); } catch (e) { /* shown without it */ } }));
  return { ...t, assets };
}
export const tryResults = () => { try { return JSON.parse(localStorage.getItem(RESULTS) || "{}") || {}; } catch (e) { return {}; } };
export function noteTry(id, r) { const all = tryResults(); delete all[id]; all[id] = { ...r, at: Date.now() }; for (const k of Object.keys(all).slice(0, -60)) delete all[k]; try { localStorage.setItem(RESULTS, JSON.stringify(all)); } catch (e) { /* full */ } }

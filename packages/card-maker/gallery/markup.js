// packages/card-maker/gallery/markup.js
//
// The marks in a card's text (1.10.0), for changing a card (card-editor.js). They're the ones format.js reads
// (Patch Maker's, plus {colour;text}): {Name} a card, _text_ underlined, [[text]] Switch, {red;text} a colour, \word left alone.
// possibleNames: names in a text that look like cards or artifacts but aren't marked. Names of several words and the
// post's own parts are found by themselves (format.js), one-word names ("Mine") aren't, as they may be plain words.

import { KEYWORDS, TRIBES, gameCardNames } from "./format.js";
import { BASE_WORD_COLORS, escapeRegExp } from "../../patch-maker/formatting.js";

const clean = (n) => String(n || "").replace(/[​-‍⁠﻿]/g, "").trim();
const page = (k) => { try { const l = (typeof unsafeWindow !== "undefined" ? unsafeWindow : globalThis)[k]; return Array.isArray(l) ? l.map((c) => clean(c && c.name)) : []; } catch (e) { return []; } };
const SKIP = new Set([...KEYWORDS, ...TRIBES, ...TRIBES.map((t) => t + "s"), ...Object.keys(BASE_WORD_COLORS), "SWITCH", "Artifact", "Spell", "Monster", "Enchantment", "Card", "Deck", "Hand", "Turn", "Soul", "Gold"].map((x) => x.toLowerCase()));

// Names in the text that could be marked: [{ text, at, underline }], each name once, in the order they show up.
// known: [{ name, underline }]; auto: names that are found by themselves.
export function possibleNames(text, known, auto = []) {
  const skip = new Set(auto.map((n) => clean(n).toLowerCase()));
  const byName = new Map();
  for (const n of known) { const k = clean(n.name); if (k.length > 1 && !/[<>{}[\]_\\]/.test(k) && /\p{Lu}/u.test(k) && !SKIP.has(k.toLowerCase()) && !skip.has(k.toLowerCase()) && !byName.has(k)) byName.set(k, !!n.underline); }
  if (!byName.size || !text) return [];
  const blank = (m) => " ".repeat(m.length);
  // What's marked already is out (Switch marks can hold a name, so only the brackets go).
  let t = String(text).replace(/\\[A-Za-z0-9-]+/g, blank).replace(/\{\{[^}]*\}\}|\{[^{}]*\}/g, blank).replace(/_[^\n]+?_/g, blank);
  for (const n of [...skip].sort((a, b) => b.length - a.length)) if (n) t = t.replace(new RegExp(escapeRegExp(n), "gi"), blank);
  const re = new RegExp(`(?<![\\p{L}\\p{N}_])(${[...byName.keys()].sort((a, b) => b.length - a.length).map(escapeRegExp).join("|")})s?(?![\\p{L}\\p{N}_])`, "gu");
  const out = []; const seen = new Set();
  for (const m of t.matchAll(re)) if (!seen.has(m[1])) { seen.add(m[1]); out.push({ text: text.slice(m.index, m.index + m[0].length), at: m.index, underline: byName.get(m[1]) }); }
  return out;
}
// names: the gallery's [{ name, underline }]; auto: names the post marks by itself
export const unmarkedNames = (text, names, auto) => possibleNames(text,
  [...page("allCards").filter((n) => !/\s/.test(n)).map((name) => ({ name })), ...page("allArtifacts").map((name) => ({ name, underline: true })), ...names], [...gameCardNames(), ...auto]);

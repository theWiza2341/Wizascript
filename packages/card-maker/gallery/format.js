// packages/card-maker/gallery/format.js
//
// Card text in the gallery (1.9.0), built on Patch Maker's formatter
// (patch-maker/formatting.js) so both read the same way:
//   - keywords and tribes underlined; souls, rarities, cost/ATK/HP/DMG/KR/G coloured
//   - stats like +1/+1 or 2/3/4 coloured (ATK red, HP green, cost blue)
//   - {name}: a card reference (PATIENCE blue); _text_: underlined
//   - [[text]]: Switch text, alternating blue / red highlight (as in Patch Maker)
//   - names of the post's other parts (an enchantment its cards use, etc.) and the
//     game's multi-word card names are highlighted like {name}, without braces
// feildmaster's editor markup still works: {colour;text}, {{stats:a|b|c}}, \ escapes.
// The website has no game data: there it uses the built-in keyword/tribe lists and
// only the post's own names.

import {
  BASE_WORD_COLORS, escapeHtml, escapeRegExp, applyColorWords, applyStatFormatting
} from "../../patch-maker/formatting.js";

export const KEYWORDS = ["Flowery Power", "Turn start", "Turn end", "Magic", "Dust", "Charge", "Haste", "Armor", "Disarmed", "Candy", "Fatigue", "Turbo", "Support", "Paralyze", "Silence", "Transparency", "Invulnerable", "Taunt", "Dodge", "Burn", "Synergy", "Shock", "Delay", "Generated", "Need", "Loop", "Program", "Switch", "Catch", "Bullseye", "Wanted", "Erase", "Darkspawn", "Goal", "Reward", "Quest", "Cycle", "Kill", "Overflow"];
const TRIBES = ["Tem", "Dog", "Amalgamate", "G Follower", "Lost Soul", "Frog", "Mold", "Snail", "Bomb", "Plant", "Royal Guard", "Chaos Weapon", "Piece", "Arachnid", "Royal Invention", "Plug", "Thrashing Part", "Bargain", "Dance", "Giga Attack", "Round", "Pack"];
const TRIBE_WORDS = TRIBES.concat(TRIBES.map((t) => t + "s"));
const UNDERLINE = [...new Set(KEYWORDS.concat(TRIBE_WORDS))].sort((a, b) => b.length - a.length);
const UNDERLINE_RE = new RegExp(`(^|[^\\p{L}\\p{N}_])(${UNDERLINE.map((w) => escapeRegExp(w).replace(/ /g, "\\s")).join("|")})(?=[^\\p{L}\\p{N}_]|$)`, "gu");
const COLORS = { ...BASE_WORD_COLORS };
const REF = COLORS.PATIENCE || "#41fcff";
const SWITCH_BG = ["rgba(0, 255, 255, 0.4)", "rgba(255, 0, 0, 0.4)"];
const U = (s) => `<span style="text-decoration:underline;">${s}</span>`;

// The game's multi-word card names, when the page has its card list (one-word names
// like "Mine" or "Ed" would match ordinary words, so they need {braces}).
let gameNames = null, gameNamesFrom = null;
function gameCardNames() {
  let list = null;
  try { list = (typeof unsafeWindow !== "undefined" ? unsafeWindow : globalThis).allCards; } catch (e) { list = null; }
  if (!Array.isArray(list) || !list.length) return [];
  if (gameNamesFrom === list) return gameNames;
  gameNamesFrom = list;
  gameNames = [...new Set(list.map((c) => String((c && c.name) || "").replace(/[​-‍⁠﻿]/g, "").trim())
    .filter((n) => /\S\s+\S/.test(n) && n.length >= 5 && !/[<>{}[\]_\\]/.test(n)))];
  return gameNames;
}

// Wrap names (whole words, not already in a reference) in a reference span.
function highlightNames(seg, names) {
  if (!names.length) return seg;
  const sorted = [...new Set(names)].sort((a, b) => b.length - a.length);
  const re = new RegExp(`(^|[^\\p{L}\\p{N}_])(${sorted.map((n) => escapeRegExp(escapeHtml(n))).join("|")})(s?)(?=[^\\p{L}\\p{N}_]|$)`, "gu");
  return seg.replace(re, (m, pre, name, plural) => `${pre}<span class="uc-card-ref" style="color:${REF};">${name}${plural}</span>`);
}

// Plain text (no markup left) → HTML: names, keywords/tribes, colour words, stats.
function plain(text, names) {
  let seg = escapeHtml(text);
  // Done piece by piece on the text between tags, so nothing lands inside a span's attributes.
  const steps = [
    (s) => highlightNames(s, names),
    (s) => s.replace(UNDERLINE_RE, (m, pre, w) => pre + U(w)),
    (s) => applyColorWords(s, COLORS),
    (s) => applyStatFormatting(s, COLORS)
  ];
  for (const step of steps) seg = seg.split(/(<[^>]+>)/).map((part, i) => (i % 2 ? part : step(part))).join("");
  return seg;
}

// Text that may hold {refs} and _underlines_ → HTML.
function inline(text, names) {
  const out = [];
  const re = /\{([^{}]+?)\}|_(.+?)_/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(plain(text.slice(last, m.index), names));
    if (m[1] !== undefined) out.push(`<span class="uc-card-ref" style="color:${REF};">${escapeHtml(m[1].trim())}</span>`);
    else out.push(U(plain(m[2], names)));
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(plain(text.slice(last), names));
  return out.join("");
}

// desc: the part's text. names: other parts' names in the same post (highlighted as references).
export function formatText(desc, names = []) {
  if (!desc) return "";
  const hold = [];
  const put = (html) => `\u0000${hold.push(html) - 1}\u0001`;
  let t = String(desc)
    // \x: x as plain text (feildmaster's escape; Patch Maker's \word too)
    .replace(/\\([A-Za-z0-9-]+|[^\sA-Za-z0-9])/g, (m, w) => put(escapeHtml(w)))
    // feildmaster: {{stats:a|b|c}} → a/b/c (coloured below); other {{…}} codes are dropped
    .replace(/\{\{stats:([^}]*)\}\}/gi, (m, a) => a.split("|").join("/"))
    .replace(/\{\{[^}]*\}\}/g, "");
  const refs = names.filter(Boolean).concat(gameCardNames());
  // feildmaster: {colour;text}
  t = t.replace(/\{(#?[A-Za-z0-9]+)[;|]([^{}]*)\}/g, (m, c, inner) => put(`<span style="color:${/^#?[A-Za-z0-9]+$/.test(c) ? c : "inherit"}">${inline(inner, refs)}</span>`));
  // [[Switch]] text: alternating blue / red
  let sw = 0;
  t = t.replace(/\[\[([^\]]+)\]\]/g, (m, inner) => put(`<span style="background-color:${SWITCH_BG[sw++ % 2]};">${inline(inner, refs)}</span>`));
  // The rest, line by line, then the held pieces back in.
  const html = t.split("\n").map((line) => {
    const parts = line.split(/(\u0000\d+\u0001)/);
    return parts.map((p, i) => (i % 2 ? p : inline(p, refs))).join("");
  }).join("<br>");
  return html.replace(/\u0000(\d+)\u0001/g, (m, i) => hold[Number(i)] || "");
}

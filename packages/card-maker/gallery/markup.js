// packages/card-maker/gallery/markup.js
//
// A card's text box with formatting buttons (1.10.0), for changing a card in Submit, in your own posts and in Review.
// The marks are the ones format.js reads (Patch Maker's, plus {colour;text}):
//   {Name} a card, _text_ underlined, [[text]] Switch, {red;text} a colour, \word left as it is.
// Under the box: names in the text that look like cards or artifacts but aren't marked. Names of several words and
// the post's own parts are found by themselves (format.js), one-word names ("Mine") aren't, as they may be plain words.

import { h } from "./dom.js";
import { KEYWORDS, TRIBES, gameCardNames } from "./format.js";
import { BASE_WORD_COLORS, escapeRegExp } from "../../patch-maker/formatting.js";

export const MARKUP_CSS = `
.wz-gl-mk { display: flex; flex-direction: column; gap: 3px; }
.wz-gl-mk textarea { width: 100%; box-sizing: border-box; font: 13px/1.4 monospace; }
.wz-gl-mkbar { display: flex; flex-wrap: wrap; gap: 3px; align-items: center; }
.wz-gl-mkbar button { background: #1a1a1a; color: #ddd; border: 1px solid #666; border-radius: 0; font: 12px Arial, sans-serif; height: 22px; min-width: 24px; padding: 0 7px; cursor: pointer; }
.wz-gl-mkbar button:hover { border-color: #fff; color: #fff; }
.wz-gl-mkbar button.sw { min-width: 18px; width: 18px; padding: 0; }
.wz-gl-mkbar .gap { width: 6px; }
.wz-gl-mkhint { font-size: 12px; color: #aaa; }
.wz-gl-mkhint button { height: 20px; color: #41fcff; }
.wz-gl-mkhint button.ul { color: #fff; text-decoration: underline; }
`;
export const MARK_COLORS = [["red", "Red"], ["orange", "Orange"], ["yellow", "Yellow"], ["lime", "Green"], ["aqua", "Aqua"], ["#0064ff", "Blue"], ["#d535d9", "Purple"], ["pink", "Pink"], ["gray", "Gray"]];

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

// Marks what's selected (or takes the marks off again): { text, from, to } = the new text and selection.
export function mark(text, from, to, open, close, empty = "text") {
  let s = text.slice(from, to);
  const lead = s.length - s.trimStart().length, tail = s.trim() ? s.length - s.trimEnd().length : 0;
  from += lead; to -= tail; s = text.slice(from, to);
  if (s && s.length >= open.length + close.length && s.startsWith(open) && s.endsWith(close)) { const inner = s.slice(open.length, s.length - close.length); return { text: text.slice(0, from) + inner + text.slice(to), from, to: from + inner.length }; }
  if (s && text.slice(0, from).endsWith(open) && text.startsWith(close, to)) return { text: text.slice(0, from - open.length) + s + text.slice(to + close.length), from: from - open.length, to: to - open.length };
  const inner = s || empty;
  return { text: text.slice(0, from) + open + inner + close + text.slice(to), from: from + open.length, to: from + open.length + inner.length };
}
export function leavePlain(text, from, to) {
  if (from === to) { while (from > 0 && /[\p{L}\p{N}]/u.test(text[from - 1])) from--; while (to < text.length && /[\p{L}\p{N}]/u.test(text[to])) to++; }
  const s = text.slice(from, to).replace(/\\?([A-Za-z0-9-]+)/g, "\\$1");
  return { text: text.slice(0, from) + s + text.slice(to), from, to: from + s.length };
}

// opts: value, maxLength, rows, names(): [{ name, underline }] of the gallery, auto(): names the post marks by itself, onInput(text)
export function markupBox({ value, maxLength = 600, rows = 3, names = () => [], auto = () => [], onInput }) {
  const area = h("textarea", { rows, maxLength, text: value || "", oninput: () => { onInput(area.value); hints(); } });
  const hint = h("div", { class: "wz-gl-mkbar wz-gl-mkhint" });
  const put = (r) => { if (r.text.length > maxLength) return; area.value = r.text; area.focus(); area.setSelectionRange(r.from, r.to); onInput(r.text); hints(); };
  // (the box keeps its selection: the button never takes the focus)
  const b = (label, title, run, props = {}) => h("button", { type: "button", title, onmousedown: (e) => e.preventDefault(), onclick: (e) => { e.preventDefault(); run(); }, ...props }, label);
  const wrap = (open, close, empty) => () => put(mark(area.value, area.selectionStart, area.selectionEnd, open, close, empty));
  function hints() {
    const known = [...page("allCards").filter((n) => !/\s/.test(n)).map((name) => ({ name })), ...page("allArtifacts").map((name) => ({ name, underline: true })), ...names()];
    const found = possibleNames(area.value, known, [...gameCardNames(), ...auto()]).slice(0, 8);
    hint.replaceChildren(...(found.length ? ["Mark as a name:", ...found.map((f) => b(f.text, f.underline ? "Underline this name" : "Make this a card reference", () => put(f.underline ? mark(area.value, f.at, f.at + f.text.length, "_", "_") : mark(area.value, f.at, f.at + f.text.length, "{", "}")), { class: f.underline ? "ul" : "" }))] : []));
  }
  hints();
  // (opened straight on Submit, the gallery's names are still on their way)
  let tries = 0; const wait = () => { if (names().length || ++tries > 8) return hints(); setTimeout(wait, 700); };
  if (!names().length) setTimeout(wait, 700);
  return h("div", { class: "wz-gl-mk" },
    h("div", { class: "wz-gl-mkbar" },
      b(h("span", { style: { color: "#41fcff" }, text: "Card" }), "Card reference: {Name}", wrap("{", "}", "Card name")),
      b(h("u", { text: "Underline" }), "Artifact, quest or keyword: _text_", wrap("_", "_")),
      b(h("span", { style: { background: "linear-gradient(90deg, rgba(0,255,255,.4) 50%, rgba(255,0,0,.4) 50%)" }, text: "Switch" }), "Switch text, blue then red: [[text]]", wrap("[[", "]]")),
      b("Plain", "No colour or underline on this word: \\word", () => put(leavePlain(area.value, area.selectionStart, area.selectionEnd))),
      h("span", { class: "gap" }),
      MARK_COLORS.map(([c, name]) => b("", `${name}: {${c};text}`, wrap(`{${c};`, "}"), { class: "sw", style: { background: c }, "aria-label": `${name} text` }))),
    area, hint);
}

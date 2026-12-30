// packages/card-maker/gallery/format.js
//
// Card text in the gallery (1.9.0), as HTML. What's in a text (keywords, names, Switch text, colours: see there) is read by
// deltacards/text-pieces.js, which the game's own cards use as well (1.10.0): a card looks the same here and in a match.
// The looks are Undercards' own: keywords, tribes and artifacts underlined, card names in blue, Switch text in its two boxes.
// The website has no game data: names of the game's cards come from its own list there (WZ_CARD_NAMES).

import { BASE_WORD_COLORS as COLORS, escapeHtml } from "../../patch-maker/formatting.js";
import { KEYWORDS, TRIBES as TRIBE_CODES, plainName, readText, singulars } from "../../deltacards/text-pieces.js";
import { gameNames } from "../../deltacards/card-text.js";
import { UC_ARTIFACTS } from "../../deltacards/uc-artifacts.js";

export { KEYWORDS };
export const TRIBES = Object.keys(TRIBE_CODES);
// The Switch soul's name in a card's text (capitals, like the other souls): half PATIENCE, half DETERMINATION.
const SWITCH_NAME = `<span style="color:transparent;text-shadow:none;background:linear-gradient(90deg,${COLORS.PATIENCE} 50%,${COLORS.DETERMINATION} 50%);-webkit-background-clip:text;background-clip:text;">SWITCH</span>`;
const SWITCH_BOX = "padding:0 .2em;border-radius:.3em;-webkit-box-decoration-break:clone;box-decoration-break:clone;"; // (Undercards' SwitchHighlight)
const SWITCH_BG = ["rgba(0, 255, 255, 0.4)", "rgba(255, 0, 0, 0.4)"];
const CLASS_LOOK = { underlined: "text-decoration:underline;", yellow: `color:${COLORS.G};`, "atk-color": `color:${COLORS.ATK};`, "hp-color": `color:${COLORS.HP};`, "dmg-color": `color:${COLORS.DMG};`, "cost-color": `color:${COLORS.cost};` };

// The game's multi-word card names, when the page has its card list.
export function gameCardNames() {
  if (typeof globalThis !== "undefined" && Array.isArray(globalThis.WZ_CARD_NAMES)) return globalThis.WZ_CARD_NAMES;
  return gameNames(typeof unsafeWindow !== "undefined" ? unsafeWindow : globalThis);
}

const span = (style, html, cls) => `<span${cls ? ` class="${cls}"` : ""} style="${style}">${html}</span>`;
const under = (html, cls) => span("text-decoration:underline;", html, cls);
const colored = (c, html) => (c ? span(`color:${c};`, html) : html);
// +1/+1 or 2/3/4: cost, ATK, HP from the end; the signs stay white
function stats(v) {
  const c = ["cost", "ATK", "HP"].slice(3 - v.length);
  return v.map((x, i) => String(x).replace(/^([+-]?)(.*)$/s, (m, sign, n) => `${sign}${colored(COLORS[c[i]], escapeHtml(n))}`)).join("/");
}
function piece(p) {
  switch (p.t) {
    case "text": return escapeHtml(p.s);
    case "br": return "<br>";
    case "name": return p.lost ? escapeHtml(p.s) : p.as === "thing" ? under(escapeHtml(p.s), "uc-card-ref") : span(`color:${COLORS.PATIENCE};`, escapeHtml(p.s), "uc-card-ref");
    case "under": return under(html(p.in));
    case "word": return under(escapeHtml(p.s));
    case "soul": return p.key === "SWITCH" ? SWITCH_NAME : colored(COLORS[p.key], escapeHtml(p.s));
    case "rarity": return colored(COLORS[p.key], escapeHtml(p.s));
    case "stat": return `${p.n ? `${escapeHtml(p.n)} ` : ""}${colored(COLORS[p.key], escapeHtml(p.s))}`;
    case "stats": return stats(p.v);
    case "switch": return span(`${SWITCH_BOX}background-color:${SWITCH_BG[p.side ? 1 : 0]};`, html(p.in));
    case "color": return span(`color:${/^#?[A-Za-z0-9]+$/.test(p.color) ? p.color : "inherit"}`, html(p.in));
    case "style": { const look = CLASS_LOOK[p.style] || (COLORS[p.style] ? `color:${COLORS[p.style]};` : ""); return look ? span(look, html(p.in)) : html(p.in); }
    default: return ""; // (a code of the game's that isn't about the words, like a picture)
  }
}
const html = (pieces) => pieces.map(piece).join("");

// desc: the part's text. names: the other parts of the same post (they're found without marks): strings, or { name, underline }
// for artifacts, quests and enchantments.
export function formatText(desc, names = []) {
  return desc ? html(readText(desc, { names, game: gameCardNames() })) : "";
}
export { plainName, singulars, UC_ARTIFACTS };

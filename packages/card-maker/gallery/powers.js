// packages/card-maker/gallery/powers.js
//
// Power icons (Haste, Taunt, KR...) for monsters in the gallery (1.9.0). The editors'
// cards reach the gallery without them (feildmaster's editor has none, and UC Editor's
// are often left off), so they're read from the card's text, the way Card History does:
//   - a power counts only when it's listed before any keyworded effect (a colon):
//     "Haste. Magic: ..." has Haste, "Magic: Gain Haste." doesn't;
//   - each sentence before that must be powers only ("Taunt." / "Dodge (2)." / "Can't attack.");
//   - Support, Shock and Bullseye show when the card has that keyword as an effect ("Shock: ...");
//   - they're in the order a match shows them (the engine's, not the text's).
// Pictures (PNG posts) already show whatever their editor drew, so they're left alone.

// icon: UC Editor's file name (images/powers/<icon>.png); game: the game's own name.
const POWERS = [
  { word: "Charge", icon: "charge" },
  { word: "Haste", icon: "haste" },
  { word: "Armor", icon: "armor" },
  { word: "Disarmed", icon: "disarmed", game: "Disarmed" },
  { word: "Candy", icon: "candy" },
  { word: "Transparency", icon: "transparency" },
  { word: "Invulnerable", icon: "invulnerable" },
  { word: "Taunt", icon: "taunt" },
  { word: "Dodge", icon: "dodge", counter: true },
  { word: "Loop", icon: "loop", counter: true },
  { word: "Program", icon: "program", counter: true },
  { word: "Fade", icon: "fade", counter: true },
  { word: "Wanted", icon: "wanted" },
  { word: "Darkspawn", icon: "darkspawn" },
  { word: "KR", icon: "kr", game: "KR" }
];
const TRIGGERS = [
  { word: "Support", icon: "support" },
  { word: "Shock", icon: "shock" },
  { word: "Bullseye", icon: "bullseye" }
];
const ORDER = ["charge", "haste", "taunt", "kr", "candy", "armor", "transparency", "disarmed", "invulnerable", "wanted", "darkspawn", "dodge", "loop", "bullseye", "program", "fade", "shock", "support"];
const BY_WORD = new Map(POWERS.map((p) => [p.word.toLowerCase(), p]));

// The card's text without editor markup: {ref}, _u_, [[switch]], {colour;text}, \ escapes.
function plainText(desc) {
  return String(desc || "")
    .replace(/\{\{stats:([^}]*)\}\}/gi, (m, a) => a.split("|").join("/"))
    .replace(/\{\{[^}]*\}\}/g, "")
    .replace(/\{#?[A-Za-z0-9]+[;|]([^{}]*)\}/g, "$1")
    .replace(/\{([^{}]+)\}/g, "$1")
    .replace(/\[\[([^\]]+)\]\]/g, "$1")
    .replace(/_(.+?)_/g, "$1")
    .replace(/\\(.)/g, "$1");
}

// One sentence → its powers, or null if it isn't a powers-only sentence.
// "Haste" / "Dodge (2)" / "Haste, Taunt" / "Haste and Taunt" / "Can't attack".
function sentencePowers(sentence) {
  const s = sentence.trim();
  if (!s) return [];
  if (/^can[’']?t attack$/i.test(s)) return [{ ...BY_WORD.get("disarmed") }];
  const out = [];
  for (const piece of s.split(/\s*(?:,|\band\b)\s*/)) {
    if (!piece) continue;
    const m = /^([A-Z][A-Za-z]*)(?:\s*\((\d+)\))?$/.exec(piece.trim());
    const p = m && BY_WORD.get(m[1].toLowerCase());
    // Plain words need their capital (KR is all capitals anyway).
    if (!p || m[1][0] !== p.word[0]) return null;
    out.push({ ...p, count: p.counter && m[2] ? Number(m[2]) : null });
  }
  return out;
}

// part → [{ icon, game, count }], in the order the game shows them.
export function powersFor(part) {
  if (!part || part.type !== "Monster" || part.picture) return [];
  const text = plainText(part.desc);
  const found = [];
  const seen = new Set();
  const add = (p) => { if (!seen.has(p.icon)) { seen.add(p.icon); found.push(p); } };
  // Everything before the first keyworded effect, sentence by sentence.
  const head = text.split(":")[0];
  const hasColon = text.includes(":");
  const sentences = head.split(/[.\n]/);
  // With a colon, the last piece is the effect's keyword ("Magic"), not a sentence.
  if (hasColon) sentences.pop();
  for (const s of sentences) {
    const ps = sentencePowers(s);
    if (ps === null) break;
    ps.forEach(add);
  }
  // An effect's keywords: "Shock: ...", also several at once ("Turn Start, Shock, Support and Magic: ...").
  const heads = [...text.matchAll(/(?:^|[.\n:]\s*)([A-Z][^.:\n]{0,80}):/g)].map((m) => m[1].split(/\s*(?:,|\band\b)\s*/).map((w) => w.trim()));
  for (const t of TRIGGERS) if (heads.some((ws) => ws.includes(t.word))) add({ ...t });
  // "Transparency, Support: ..." has both.
  for (const ws of heads) if (ws.length > 1) for (const w of ws) { const p = BY_WORD.get(w.toLowerCase()); if (p && !p.counter && p.word === w) add({ ...p }); }
  // "Program (2): ..." is a power with its number, like "Loop (1)."
  const program = heads.flat().map((w) => /^Program \((\d+)\)$/.exec(w)).find(Boolean);
  if (program) add({ ...BY_WORD.get("program"), count: Number(program[1]) });
  // "Magic: Fade (3): ..." (1.10.2): always inside an effect, and shown with its number
  const fade = /\bFade \((\d+)\):/.exec(text);
  if (fade) add({ ...BY_WORD.get("fade"), count: Number(fade[1]) });
  return found.sort((a, b) => ORDER.indexOf(a.icon) - ORDER.indexOf(b.icon));
}

// Where the icons come from: UC Editor's copies (lower case) first, then the game's.
export function powerSources(p, { uce, uc }) {
  const game = p.game || p.icon.charAt(0).toUpperCase() + p.icon.slice(1);
  return [`${uce}images/powers/${p.icon}.png`, `${uc}/images/powers/${game}.png`];
}

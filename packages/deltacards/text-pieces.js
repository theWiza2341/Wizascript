// packages/deltacards/text-pieces.js (1.10.0)
//
// How a card's text is read, in one place for everything: what in it is a keyword, a tribe, a soul, a stat, a card's name.
// The Card Gallery draws these pieces as HTML (card-maker/gallery/format.js) and the game gets them as its own codes
// (card-text.js), so a card looks the same in both, also after somebody changes its text.
//
// Marks (Patch Maker's, feildmaster's editor and the game's own):
//   {Card name} · _underlined_ · [[Switch text]] · {red;coloured} · \word: leave this word alone · {{KW:TAUNT}}: a code of the game
// Found without marks: keywords, tribes, souls, rarities, cost / ATK / HP / DMG / KR / G, stats like +1/+1, the names of the post's
// other cards, and the game's card names of several words (a name of one word, like "Mine", may be a plain word).

import { UC_ARTIFACTS, UC_ARTIFACT_NAMES } from './uc-artifacts.js';

const list = (s) => s.split(', ');
// what the game explains when you click it (its translation keys kw-…), and three words players use as one
export const KEYWORDS = list('Turn start, Turn end, Magic, Dust, Charge, Haste, Armor, Disarmed, Candy, Fatigue, Turbo, Support, Paralyze, Silence, Transparency, Invulnerable, Taunt, Dodge, Burn, Synergy, Shock, Delay, Generated, Need, Loop, Program, Switch, Catch, Bullseye, Wanted, Erase, Darkspawn, Flowery Power, Mold Spore, Fade, Prophecy Murals, Quest, Goal, Reward, Cycle, Kill, Overflow');
export const TRIBES = { Tem: 'TEMMIE', Temmie: 'TEMMIE', Dog: 'DOG', Amalgamate: 'AMALGAMATE', 'G Follower': 'G_FOLLOWER', 'Lost Soul': 'LOST_SOUL', Frog: 'FROGGIT', Mold: 'MOLD', Snail: 'SNAIL', Bomb: 'BOMB', Plant: 'PLANT', 'Royal Guard': 'ROYAL_GUARD', 'Chaos Weapon': 'CHAOS_WEAPON',
  Piece: 'PIECE', Arachnid: 'ARACHNID', 'Royal Invention': 'ROYAL_INVENTION', Plug: 'PLUG', 'Thrashing Part': 'THRASHING_PART', Bargain: 'BARGAIN', Dance: 'DANCE', 'Giga Attack': 'GIGA_ATTACK', Round: 'ROUND', Pack: 'PACK' };
export const SOULS = list('DETERMINATION, PATIENCE, BRAVERY, INTEGRITY, PERSEVERANCE, KINDNESS, JUSTICE');
export const RARITIES = list('BASE, COMMON, RARE, EPIC, LEGENDARY, TOKEN');
const CODES = { Goal: 'QUEST_GOAL', Reward: 'QUEST_REWARD', Paralyzed: 'PARALYZE', Silenced: 'SILENCE' };
const codeOf = (w) => CODES[w] || w.toUpperCase().replace(/[ -]/g, '_');
const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// ---- names ----
export const plainName = (s) => String(s ?? '').replace(/[\u200b-\u200d\u2060\ufeff]/g, '').replace(/^[\s_{]+|[\s_}]+$/g, '');
export const nameKey = (s) => plainName(s).toLowerCase();
// what a name is when it's written for several: Cheering Dummies -> cheering dummy (and what else it could be), nearest first
export function singulars(name) {
  const k = nameKey(name); const out = [k]; const cut = (end, to) => { if (k.length > end.length + 1 && k.endsWith(end)) out.push(k.slice(0, -end.length) + to); };
  cut('ies', 'y'); cut('ves', 'f'); cut('ves', 'fe'); cut('men', 'man'); cut('es', ''); cut('s', ''); return out;
}
// how a name is written for several, as a part of a regular expression
const MANY = (n) => (/[^aeiou]y$/i.test(n) ? `${escRe(n.slice(0, -1))}(?:y|ys|ies)` : /[^f]fe?$/i.test(n) ? `${escRe(n.replace(/fe?$/i, ''))}(?:fe?s?|ves)` : /(?:s|x|z|ch|sh)$/i.test(n) ? `${escRe(n)}(?:e?s)?` : /man$/.test(n) ? `${escRe(n.slice(0, -2))}(?:ans?|en)` : `${escRe(n)}s?`);
export const manyOf = (n) => (/[^aeiou]y$/i.test(n) ? `${n.slice(0, -1)}ies` : /(?:s|x|z|ch|sh)$/i.test(n) ? `${n}es` : `${n}s`);

// ---- reading ----
// Splits the plain pieces of a list with `re`; make(match) gives the piece for a match (null: it stays plain). re's first group
// is what comes before (kept), so a word is only found where one starts.
function split(pieces, re, make) {
  const out = [];
  for (const p of pieces) {
    if (p.t !== 'text' || p.left) { out.push(p); continue; }
    let last = 0; re.lastIndex = 0;
    for (const m of p.s.matchAll(re)) { const x = make(m); if (!x) continue; const at = m.index + m[1].length; if (at > last) out.push({ t: 'text', s: p.s.slice(last, at) }); out.push(x); last = m.index + m[0].length; }
    if (last < p.s.length) out.push({ t: 'text', s: p.s.slice(last) });
  }
  return out;
}
const START = '(^|[^\\p{L}\\p{N}_])'; const END = '(?![\\p{L}\\p{N}_])';
const any = (words) => [...words].sort((a, b) => b.length - a.length).map((w) => escRe(w).replace(/ /g, '\\s')).join('|');

// Keywords and tribes, as they're written ("Turn Start" too). own: { keywords, tribes } made in the Deltacards Editor.
const words = new Map(); let wordsRe = null;
const addWord = (map, w, x) => { if (!map.has(w)) map.set(w, x); };
for (const k of [...KEYWORDS, 'Paralyzed', 'Silenced']) { addWord(words, k, { kind: 'kw', key: codeOf(k) }); addWord(words, k.replace(/ [a-z]/g, (x) => x.toUpperCase()), { kind: 'kw', key: codeOf(k) }); }
for (const [n, key] of Object.entries(TRIBES)) { addWord(words, n, { kind: 'tribe', key }); addWord(words, `${n}s`, { kind: 'tribe', key, many: true }); }
function wordsOf(own) {
  if (!own || !((own.keywords || []).length + (own.tribes || []).length)) { wordsRe = wordsRe || new RegExp(`${START}(${any(words.keys())})${END}`, 'gu'); return [words, wordsRe]; }
  const all = new Map(); for (const n of own.keywords || []) if (n) addWord(all, plainName(n), { kind: 'kw', own: plainName(n) }); for (const n of own.tribes || []) if (n) { addWord(all, plainName(n), { kind: 'tribe', own: plainName(n) }); addWord(all, `${plainName(n)}s`, { kind: 'tribe', own: plainName(n) }); }
  for (const [w, x] of words) addWord(all, w, x); return [all, new RegExp(`${START}(${any(all.keys())})${END}`, 'gu')];
}
// Souls and stats in any case, rarities only in capitals (a "base" cost is no BASE card). "3HP" counts as well.
const STAT = { atk: 'ATK', hp: 'HP', dmg: 'DMG', kr: 'KR', g: 'G', cost: 'cost' };
const EXACT = new Set(['SWITCH', ...RARITIES]); const COLOR_RE = new RegExp(`${START}(${[...EXACT, ...SOULS, 'DT', 'COST'].join('|')})${END}`, 'giu');
const STAT_RE = /(^|[^\p{L}_])(ATK|HP|DMG|KR|G(?!['’]\p{L}|\.? ?Blaster))(?![\p{L}\p{N}_])/giu;
const STATS_RE = /(^|[^\d/])([+-]?\d+\/[+-]?\d+(?:\/[+-]?\d+)?)(?![\d/])/g;

function namesRe(names) {   // Map(as written -> 'card' | 'thing') -> [the map, its regular expression]
  if (!names.size) return null; const by = new Map(); for (const [n, as] of names) if (!by.has(nameKey(n))) by.set(nameKey(n), as);
  return [by, new RegExp(`${START}(${[...names.keys()].sort((a, b) => b.length - a.length).map(MANY).join('|')})${END}`, 'gu')];
}

// ctx: { names: the post's other parts [name | { name, underline }], game: the game's card names of several words,
//        own: { keywords, tribes } made in the editor, nameOf(id, 'card' | 'thing'): for codes like {{CARD:12}} }
// -> [piece]; { t, … }:
//   text { s, left: a \word } · br · name { s, as: 'card' (blue) | 'thing' (an artifact, quest or enchantment: underlined) } · under { in }
//   word { s, kind: 'kw' | 'tribe', key, many, own } · soul, rarity, stat { s, key } · stats { v: ['+1', '1'] } · switch { side, in }
//   color { color, in } · style { style, in } (a class of the game's) · code { code } (one this doesn't know). A piece made from a code also has it as `code`.
export function readText(text, ctx = {}) {
  const held = []; const hold = (x) => `\u0001${held.push(x) - 1}\u0002`;
  const names = new Map(); for (const n of ctx.names || []) { const o = typeof n === 'string' ? { name: n } : n; const s = plainName(o && o.name); if (s && !names.has(s)) names.set(s, o.underline ? 'thing' : 'card'); }
  const cards = new Set([...names].filter(([, as]) => as === 'card').map(([n]) => nameKey(n))); const things = new Set([...names].filter(([, as]) => as === 'thing').map(([n]) => nameKey(n))); const all = String(text ?? ''); for (const n of ctx.game || []) if (all.includes(n.slice(0, -2)) && !names.has(n)) names.set(n, 'card');   // (their last letters change: Dummy, Dummies)
  const byName = namesRe(names); const [allWords, wordRe] = wordsOf(ctx.own);

  function plain(s, marked) {   // marked: inside _…_, which is already what it is
    let l = [{ t: 'text', s }];
    if (!marked) {
      if (byName) l = split(l, byName[1], (m) => ({ t: 'name', s: m[2], as: singulars(m[2]).map((k) => byName[0].get(k)).find(Boolean) || 'card' }));
      l = split(l, wordRe, (m) => ({ t: 'word', s: m[2], ...allWords.get(m[2].replace(/\s/g, ' ')) }));
    }
    l = split(l, COLOR_RE, (m) => { const w = m[2]; const up = w.toUpperCase(); if (EXACT.has(up)) return w === up ? { t: up === 'SWITCH' ? 'soul' : 'rarity', s: w, key: up } : null; return up === 'DT' ? { t: 'rarity', s: w, key: 'DETERMINATION' } : up === 'COST' ? { t: 'stat', s: w, key: 'cost' } : { t: 'soul', s: w, key: up }; });
    l = split(l, STAT_RE, (m) => ({ t: 'stat', s: m[2], key: STAT[m[2].toLowerCase()] }));
    return split(l, STATS_RE, (m) => ({ t: 'stats', v: m[2].split('/') }));
  }
  function inline(s) {   // {names} and _underlines_; what's held stays where it is
    const out = []; let last = 0; const add = (x, marked) => { for (const [i, p] of x.split(/(\u0001\d+\u0002|\n)/).entries()) if (i % 2) out.push(p === '\n' ? { t: 'br' } : held[Number(p.slice(1, -1))]); else if (p) out.push(...plain(p, marked)); };
    for (const m of s.matchAll(/\{([^{}\u0001\u0002\n]+?)\}|_([^\n]+?)_/g)) {
      if (m.index > last) add(s.slice(last, m.index));
      if (m[1] !== undefined) { const n = plainName(m[1]); out.push({ t: 'name', s: m[1].trim(), as: singulars(n).some((k) => things.has(k) || (UC_ARTIFACTS.has(k) && !cards.has(k))) ? 'thing' : 'card' }); }
      else { const word = allWords.get(m[2].trim()); const at = out.length; if (word) out.push({ t: 'word', s: m[2], ...word }); else { add(m[2], true); out.push({ t: 'under', in: out.splice(at) }); } }   // (_Dodge_ is the keyword)
      last = m.index + m[0].length;
    }
    if (last < s.length) add(s.slice(last));
    return out;
  }
  let side = 0;
  const read = (s, asIs) => {   // asIs: only the codes in it (the words of a {{STYLE:…}} have their look already)
    let t = holdCodes(s, (c) => hold(readCode(c, ctx, read)));
    if (asIs) return t.split(/(\u0001\d+\u0002)/).filter(Boolean).map((p) => (p[0] === '\u0001' ? held[Number(p.slice(1, -1))] : { t: 'text', s: p }));
    t = t.replace(/\\([A-Za-z0-9-]+|[^\sA-Za-z0-9\u0001\u0002])/g, (m, w) => hold({ t: 'text', s: w, left: true }));
    t = t.replace(/\{(#?[A-Za-z0-9]+)[;|]([^{}]*)\}/g, (m, color, x) => hold({ t: 'color', color, in: inline(x) }));
    t = t.replace(/\[\[([^\]]+)\]\]/g, (m, x) => hold({ t: 'switch', side: side++ % 2, in: inline(x) }));
    return inline(t);
  };
  return join(read(all.replace(/\r\n?|<br ?\/?>/gi, '\n').replace(/[\u0001\u0002]/g, '')));
}
// plain pieces next to each other are one
function join(l) { const out = []; for (const p of l) { const b = out[out.length - 1]; if (p.t === 'text' && b && b.t === 'text' && !p.left && !b.left) b.s += p.s; else out.push(p.in ? { ...p, in: join(p.in) } : p); } return out; }

// ---- the game's codes ----
const said = (c) => c.toLowerCase().replace(/_/g, ' ').replace(/^./, (x) => x.toUpperCase());
const TRIBE_WORD = Object.fromEntries(Object.entries(TRIBES).reverse().map(([n, c]) => [c, n]));   // (TEMMIE is written Tem)
function readCode(raw, ctx, read) {
  const m = /^\{\{([A-Za-z_]+)(?::([\s\S]*))?\}\}$/.exec(raw); if (!m) return { t: 'code', code: raw };
  const key = m[1].toUpperCase(); if (key === 'STATS') return { t: 'stats', v: String(m[2] || '').split('|'), code: raw };
  if (key === 'SWITCH_LEFT' || key === 'SWITCH_RIGHT') return { t: 'switch', side: key === 'SWITCH_LEFT' ? 0 : 1, in: read(String(m[2] || '').replace(/^[^|]*\|/, '')) };
  const args = String(m[2] || '').split('|'); const over = args.find((x) => x.startsWith('override=')); const s = over && (over.split('=')[1] || ''); const [a, b] = args.filter((x) => !x.startsWith('override=')); const many = Number(b) > 1; const x = { code: raw };
  const known = (as, id) => { const n = s || (ctx.nameOf && ctx.nameOf(Number(id), as)) || (as === 'thing' && UC_ARTIFACT_NAMES.get(Number(id))); return { t: 'name', as, s: n ? (many && !s ? manyOf(n) : n) : as === 'card' ? 'a card' : 'an artifact', lost: !n, ...x }; };
  if (key === 'KW') { const own = /^WZ_/.test(a || ''); return { t: 'word', kind: 'kw', key: a, s: s || said((a || '').replace(/^WZ_|^QUEST_(?=.)/, '')), ...(own ? { own: said(a.slice(3)) } : {}), ...x }; }
  if (key === 'TRIBE') return { t: 'word', kind: 'tribe', key: a, many, s: s || (TRIBE_WORD[a] || said(a || '')) + (many ? 's' : ''), ...x };
  if (key === 'CARD') return known('card', a); if (key === 'ARTIFACT' || key === 'QUEST') return known('thing', a);
  if (key === 'ENCHANT') return { t: 'name', as: 'thing', s: s || said((a || '').replace(/^GALLERY_/, '')), ...x };
  if (key === 'SOUL') return { t: 'soul', key: a, s: s || a || '', ...x }; if (key === 'RARITY') return { t: 'rarity', key: a, s: s || a || '', ...x };
  const stat = { ATK: 'ATK', HP: 'HP', DMG: 'DMG', KR: 'KR', GOLD: 'G', COST: 'cost' }[key]; if (stat) return { t: 'stat', key: stat, s: s || stat, n: a || '', ...x };
  if (key === 'STYLE') return { t: 'style', style: a, in: read(args.slice(1).join('|'), true), ...x };
  return { t: 'code', code: raw };
}
// Calls fn with each {{code}}, codes inside codes included in the outer one. Braces without a partner are left alone.
function holdCodes(text, fn) {
  let out = ''; let from = 0; let i;
  while ((i = text.indexOf('{{', from)) >= 0) {
    let depth = 1; let j = i + 2;
    while (j < text.length && depth) { if (text.startsWith('{{', j)) { depth++; j += 2; } else if (text.startsWith('}}', j)) { depth--; j += 2; } else j++; }
    if (depth) break;
    out += text.slice(from, i) + fn(text.slice(i, j)); from = j;
  }
  return out + text.slice(from);
}

// ---- back to a text a player could have typed ----
// From the Deltacards Editor to the gallery: what only the editor knows (its own keywords and tribes, names of one word) gets marks,
// so the gallery shows the text as the game does.
// nameCode(piece): a code to write for a name instead, or null
export function typedText(pieces, nameCode = () => null) {
  const one = (p) => {
    switch (p.t) {
      case 'text': return p.left ? `\\${p.s}` : p.s; case 'br': return '\n'; case 'name': return nameCode(p) || (p.lost ? p.s : p.as === 'thing' ? `_${p.s}_` : `{${p.s}}`);
      case 'under': { const inside = typedText(p.in, nameCode); return nameCode({ t: 'name', as: 'thing', s: inside }) || `_${inside}_`; } case 'word': return p.own || !words.has(p.s) ? `_${p.s}_` : p.s; case 'stats': return p.v.join('/');
      case 'stat': return `${p.n ? `${p.n} ` : ''}${p.s}`; case 'switch': return `[[${typedText(p.in, nameCode)}]]`; case 'color': return `{${p.color};${typedText(p.in, nameCode)}}`; case 'style': return typedText(p.in, nameCode); case 'code': return '';
      default: return p.s;
    }
  };
  return pieces.map(one).join('');
}

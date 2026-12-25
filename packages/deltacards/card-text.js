// packages/deltacards/card-text.js
//
// Card text as players type it ("Gain 1 G. Deal 2 DMG.") -> the game's own codes ("Gain 1 {{GOLD}}. Deal 2 {{DMG}}."),
// so $.i18n draws it like any Undercards card: coloured G / cost / ATK / HP / DMG, underlined keywords and tribes,
// souls and rarities in their colour, card names you can hover. The rules are Patch Maker's (patch-maker/formatting.js):
//   words by themselves · 1/2 and +1/+1/+1 · {Card name} · _underlined_ · [[Switch]] text · \word = leave this word alone
// Codes that are already there stay as they are, so running it twice changes nothing (but a \word is only left alone the first time).
// Used by the Decks / Crafting / Artifacts pages, matches (boss-mode/runtime.js) and the Deltacards Editor's preview.

const KEYWORDS = ['Magic', 'Dust', 'Charge', 'Haste', 'Armor', 'Disarmed', 'Candy', 'Support', 'Transparency', 'Invulnerable', 'Taunt', 'Dodge', 'Shock', 'Loop', 'Bullseye', 'Wanted',
  'Darkspawn', 'Turn start', 'Turn end', 'Fatigue', 'Turbo', 'Paralyze', 'Silence', 'Synergy', 'Delay', 'Generated', 'Need', 'Program', 'Erase', 'Switch', 'Catch', 'Mold Spore', 'Flowery Power', 'Prophecy Murals', 'Quest'];
const TRIBES = { Temmie: 'TEMMIE', Tem: 'TEMMIE', Dog: 'DOG', Amalgamate: 'AMALGAMATE', 'G Follower': 'G_FOLLOWER', 'Lost Soul': 'LOST_SOUL', Froggit: 'FROGGIT', Frog: 'FROGGIT', Mold: 'MOLD', Snail: 'SNAIL', Bomb: 'BOMB',
  Plant: 'PLANT', 'Royal Guard': 'ROYAL_GUARD', 'Chaos Weapon': 'CHAOS_WEAPON', Piece: 'PIECE', Arachnid: 'ARACHNID', 'Royal Invention': 'ROYAL_INVENTION', Plug: 'PLUG', 'Thrashing Part': 'THRASHING_PART',
  Bargain: 'BARGAIN', Dance: 'DANCE', 'Giga Attack': 'GIGA_ATTACK', Round: 'ROUND', Pack: 'PACK' };
const SOULS = ['PATIENCE', 'BRAVERY', 'INTEGRITY', 'PERSEVERANCE', 'KINDNESS', 'JUSTICE'];
const RARITIES = ['BASE', 'COMMON', 'RARE', 'EPIC', 'LEGENDARY', 'DETERMINATION', 'TOKEN'];

const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const code = (s) => s.toUpperCase().replace(/[ -]/g, '_');
const plainName = (s) => String(s || '').replace(/[\u200b-\u200d\u2060\ufeff]/g, '').trim();
const keyOf = (s) => plainName(s).toLowerCase();
// {{STYLE:class|text}} is the game's own "this text in that style"; text that could break the code stays plain
const style = (cls, text) => (/^[\p{L}\p{N} .,'!?&+-]+$/u.test(text) ? `{{STYLE:${cls}|${text}}}` : text);
export const keywordCode = (name) => 'WZ_' + code(String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''));

// A message key the page has a text for. (The game's $.i18n prints the key itself when it has none.)
function hasKey(W, key) { try { const t = W.jQuery.i18n(key, 1); return !!t && t !== key; } catch (e) { return true; } }

// names: { cards: [{ id, name }] (custom ones; the game's own are found by themselves), artifacts: [{ id, name }],
//          keywords: [name] (made in the editor), tribes: [name], enchants: { name: CODE } }
// Returns text -> text.
export function cardTextFormatter(W, names = {}) {
  const cards = new Map(); const arts = new Map(); const words = new Map(); const seen = new Map();
  const loaded = hasKey(W, 'kw-magic');   // the game's texts can still be on their way: then trust the lists above
  const known = (key) => { if (!seen.has(key)) seen.set(key, !loaded || hasKey(W, key)); return seen.get(key); };
  for (const c of names.cards || []) if (!cards.has(keyOf(c.name))) cards.set(keyOf(c.name), c.id);
  for (const c of Array.isArray(W.allCards) ? W.allCards : []) if (c && c.name && !cards.has(keyOf(c.name))) cards.set(keyOf(c.name), c.fixedId || c.id);
  for (const a of [...(names.artifacts || []), ...(Array.isArray(W.allArtifacts) ? W.allArtifacts : [])]) if (a && a.name && !arts.has(keyOf(a.name))) arts.set(keyOf(a.name), a.id);

  // word (first letter as written, the rest in any case) -> code
  const add = (word, to) => { const k = word.toLowerCase(); if (word && !words.has(k)) words.set(k, { word, to }); };
  for (const n of names.keywords || []) if (n) add(plainName(n), `{{KW:${keywordCode(n)}}}`);
  for (const n of names.tribes || []) if (n) { add(plainName(n), (w) => style('underlined', w)); add(plainName(n) + 's', (w) => style('underlined', w)); }
  for (const [n, c] of Object.entries(names.enchants || {})) add(plainName(n), `{{ENCHANT:${c}|1}}`);
  for (const k of KEYWORDS) add(k, known('kw-' + k.toLowerCase().replace(/ /g, '-')) ? `{{KW:${code(k)}}}` : (w) => style('underlined', w));
  for (const [n, c] of Object.entries(TRIBES)) {
    const ok = known('tribe-' + c.toLowerCase().replace(/_/g, '-'));
    add(n, ok ? `{{TRIBE:${c}|1}}` : (w) => style('underlined', w)); add(n + 's', ok ? `{{TRIBE:${c}|2}}` : (w) => style('underlined', w));
  }
  // a quest's words (the game's own codes are longer than what they show)
  for (const n of ['Goal', 'Reward']) add(n, known('kw-quest-' + n.toLowerCase()) ? `{{KW:QUEST_${n.toUpperCase()}}}` : (w) => style('underlined', w));
  for (const [n, c] of [['Silenced', 'SILENCE'], ['Paralyzed', 'PARALYZE']]) add(n, known('kw-' + c.toLowerCase()) ? `{{KW:${c}}}d` : (w) => style('underlined', w));
  const anyCase = (w) => [...w].map((ch, i) => { const lo = ch.toLowerCase(); const up = ch.toUpperCase(); return i && lo !== up ? `[${escRe(lo)}${escRe(up)}]` : escRe(ch); }).join('');
  const wordRe = new RegExp(`(^|[^\\p{L}\\p{N}_])(${[...words.values()].map((x) => x.word).sort((a, b) => b.length - a.length).map(anyCase).join('|')})(?![\\p{L}\\p{N}_])`, 'gu');

  function cardRef(raw) {
    const name = plainName(raw); const k = keyOf(name);
    if (cards.has(k)) return `{{CARD:${cards.get(k)}|1}}`;
    if (arts.has(k)) return `{{ARTIFACT:${arts.get(k)}}}`;
    if (/s$/.test(k) && cards.has(k.slice(0, -1))) return `{{CARD:${cards.get(k.slice(0, -1))}|2}}`;
    return style('PATIENCE', name);
  }
  function format(text, inside) {
    const held = []; const hold = (s) => `\u0001${held.push(s) - 1}\u0002`;
    const back = (s) => { let x = s; while (/\u0001\d+\u0002/.test(x)) x = x.replace(/\u0001(\d+)\u0002/g, (m, i) => held[Number(i)]); return x; };
    let t = holdCodes(String(text), (c) => hold(checkCode(c)));
    if (/\{\{|\}\}/.test(t)) return String(text);   // a code that isn't closed: leave the whole text as it was typed
    t = t.replace(/\\([A-Za-z0-9-]+)/g, (m, w) => hold(w));
    if (!inside) { let n = 0; t = t.replace(/\[\[([^[\]]+)\]\]/g, (m, x) => hold(`{{SWITCH_${n++ % 2 ? 'RIGHT' : 'LEFT'}:1|${format(back(x), true)}}}`)); }
    t = t.replace(/\{([^{}\u0001\u0002]+)\}/g, (m, x) => hold(cardRef(x)));
    t = t.replace(/(^|[^\p{L}\p{N}_])_([^_\u0001\u0002]+)_(?![\p{L}\p{N}_])/gu, (m, pre, x) => pre + hold(arts.has(keyOf(x)) ? `{{ARTIFACT:${arts.get(keyOf(x))}}}` : style('underlined', x.trim())));
    t = t.replace(/(^|[^\d/])([+-]?\d+)\/([+-]?\d+)(?:\/([+-]?\d+))?(?![\d/])/g, (m, pre, a, b, c) => pre + hold(`{{STATS:${a}|${b}${c !== undefined ? '|' + c : ''}}}`));
    t = t.replace(wordRe, (m, pre, w) => { const { to } = words.get(w.toLowerCase()); return pre + hold(typeof to === 'function' ? to(w) : to); });
    t = t.replace(/(^|[^\p{L}_])(ATK|HP|DMG|KR|G)(?![\p{L}\p{N}_'])(?!\.? ?Blaster)/gu, (m, pre, w) => pre + hold(`{{${w === 'G' ? 'GOLD' : w}}}`));
    t = t.replace(/(^|[^\p{L}\p{N}_])(cost|Cost|COST)(?![\p{L}\p{N}_])(?! \d)/gu, (m, pre, w) => pre + hold(w === 'cost' ? '{{COST}}' : style('cost-color', w)));
    t = t.replace(new RegExp(`(^|[^\\p{L}\\p{N}_])(${[...RARITIES, ...SOULS, 'DT'].join('|')})(?![\\p{L}\\p{N}_])`, 'gu'), (m, pre, w) => pre + hold(w === 'DT' ? '{{RARITY:DETERMINATION|override=DT}}' : RARITIES.includes(w) ? `{{RARITY:${w}}}` : `{{SOUL:${w}}}`));
    t = t.replace(/(^|[^\p{L}\p{N}_])(Determination|Patience|Bravery|Integrity|Perseverance|Kindness|Justice)(?![\p{L}\p{N}_])/gu, (m, pre, w) => pre + hold(style(w.toUpperCase(), w)));
    return back(t);
  }
  // a keyword the game has no text for would show its key ("kw-release"): underline the word instead
  function checkCode(c) {
    const kw = /^\{\{KW:([A-Z0-9_]+)\}\}$/.exec(c);
    if (kw && !/^WZ_/.test(kw[1]) && !known('kw-' + kw[1].toLowerCase().replace(/_/g, '-'))) return style('underlined', kw[1].charAt(0) + kw[1].slice(1).toLowerCase().replace(/_/g, ' '));
    const sw = /^(\{\{SWITCH_(?:LEFT|RIGHT):\d+\|)([\s\S]*)\}\}$/.exec(c);
    return sw ? `${sw[1]}${format(sw[2], true)}}}` : c;
  }
  return (text) => (text ? format(text, false) : text);
}

// Calls fn with each {{code}}, codes inside codes included in the outer one. Unbalanced braces are left alone.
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

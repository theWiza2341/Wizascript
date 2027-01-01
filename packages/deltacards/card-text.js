// packages/deltacards/card-text.js
//
// A card's text for the game: what text-pieces.js reads in it, written in the game's own codes, so $.i18n draws it like any
// Undercards card: keywords and artifacts you can click, card names you can hover. The words stay as they were typed (override=, as
// the game's own texts do for "Paralyzed"), so a card says and looks the same here as in the Card Gallery.
// Used by the Decks / Crafting / Artifacts pages, matches (boss-mode/runtime.js) and the Deltacards Editor's preview.

import { nameKey, plainName, readText, singulars } from './text-pieces.js';
import { UC_ARTIFACTS } from './uc-artifacts.js';

export const keywordCode = (name) => 'WZ_' + String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').toUpperCase().replace(/[ -]/g, '_');
// The game puts a text into its page as HTML, and its text codes stop at these signs ("=" ends an override).
const enc = (s, inCode) => String(s).replace(/&(?!(?:#\d{1,6}|amp|lt|gt|quot);)|[<>"{}[\]$\\]/g, (c) => `&#${c.charCodeAt(0)};`).replace(/[|=]/g, (c) => (inCode ? `&#${c.charCodeAt(0)};` : c));
const STAT = { ATK: 'atk-color', HP: 'hp-color', DMG: 'dmg-color', G: 'yellow', cost: 'cost-color' };   // the game's classes for them
const fuzzy = (k) => k.replace(/0/g, 'o');   // (PR0TOC0L and PR0TOCOL are the same artifact)
const realNames = (l) => (Array.isArray(l) ? l : []).filter((c) => c && c.name && c.custom !== true);   // (ours are in allCards too: decks/page.js tellOthers)

// The game's card names of several words, which count without {braces}. Read again when the page has another list.
let from = null; let several = [];
export function gameNames(W) {
  let l = null; try { l = W.allCards; } catch (e) { /* none */ } if (!Array.isArray(l) || !l.length) return [];
  if (from !== l || several.of !== l.length) { from = l; several = [...new Set(l.filter((c) => !((c && (c.fixedId || c.id)) >= 1500000)).map((c) => plainName(c && c.name)).filter((n) => /\S\s+\S/.test(n) && n.length >= 5 && !/[<>{}[\]_\\]/.test(n)))]; several.of = l.length; }
  return several;
}

// {red;text}: a colour the game has no class for gets one of ours
const NAMED = /^[a-z]{3,20}$/i;
function colorClass(W, color) {
  const c = /^#?[0-9a-f]{6}$|^#?[0-9a-f]{3}$/i.test(color) ? `#${color.replace('#', '')}` : NAMED.test(color) ? color.toLowerCase() : null; if (!c) return null;
  const cls = `wz-c-${c.replace('#', 'x')}`.toLowerCase(); const doc = W.document; if (!doc) return cls;
  let st = doc.getElementById('wz-text-colors'); if (!st) { st = doc.createElement('style'); st.id = 'wz-text-colors'; (doc.head || doc.documentElement).append(st); }
  if (!st.textContent.includes(`.${cls} `)) st.textContent += `.${cls} { color: ${c}; }\n`; return cls;
}

// all: { cards: [{ id, name }] (custom ones; the game's own are found by themselves), artifacts: [{ id, name }],
//        keywords: [name] (made in the editor), tribes: [name], tribeCodes: Map(name -> code) (tribes.js), switchSoul: the Switch soul's key }
// -> (text, post) -> text. post: only for a card of a gallery post, { names: [{ name, underline, id, code }] of its other parts,
//    was: the text it was made for the engine with (its codes say which cards its names mean) }; both can be left out
export function cardTextFormatter(W, all = {}) {
  const seen = new Map();
  // A message key the page has a text for. (The game's $.i18n prints the key itself when it has none.)
  const hasKey = (key) => { try { const t = W.jQuery.i18n(key, 1); return !!t && t !== key; } catch (e) { return true; } };
  const loaded = hasKey('kw-magic');   // the game's texts can still be on their way: then all it should have counts as there
  const known = (key) => { if (!seen.has(key)) seen.set(key, !loaded || hasKey(key)); return seen.get(key); };
  const index = (l) => { const m = new Map(); for (const c of l) { const k = nameKey(c.name); if (k && !m.has(k)) m.set(k, c.fixedId || c.id); if (k && !m.has(fuzzy(k))) m.set(fuzzy(k), c.fixedId || c.id); } return m; };
  const mine = index(realNames(all.cards)); const arts = index(realNames(all.artifacts)); const game = index(realNames(W.allCards)); const ucArts = index(realNames(W.allArtifacts)); const nameOf = new Map([...realNames(W.allCards), ...realNames(all.cards)].map((c) => [c.fixedId || c.id, c.name])); const artName = new Map(realNames(all.artifacts).map((a) => [a.id, a.name]));
  for (const [n, id] of UC_ARTIFACTS) if (!ucArts.has(n)) ucArts.set(n, id);
  let enchants = null;   // name -> code, the game's and the gallery's, from the page's own texts
  const enchant = (k) => {
    if (!enchants) { enchants = new Map(); try { const m = (W.jQuery.i18n.messageStore || W.jQuery.i18n().messageStore).messages.en || {}; for (const [key, v] of Object.entries(m)) if (/^enchant-/.test(key) && !/-desc$/.test(key)) { const n = nameKey(String(v).replace(/\{\{PLURAL:[^|{}]*\|([^|{}]*)\|[^{}]*\}\}/g, '$1')); if (n && !enchants.has(n)) enchants.set(n, key.slice(8).toUpperCase().replace(/-/g, '_')); } } catch (e) { /* none */ } }
    return enchants.get(k);
  };
  const own = (all.keywords || []).length + (all.tribes || []).length ? { keywords: all.keywords, tribes: all.tribes } : null; const ownKeyword = new Set((all.keywords || []).map(nameKey));

  const forms = (name) => { const k = nameKey(name); const bare = k.replace(/[.,:;!?]+$/, ''); return [...new Set([...singulars(k), ...(bare !== k ? singulars(bare) : [])].flatMap((x) => [x, fuzzy(x)]))]; };   // ({Arcane Codes.} too)
  const find = (name, tables) => { for (const x of forms(name)) for (const t of tables) if (t.has(x)) return t.get(x); return null; };
  return (text, post) => {
    if (!text) return text;
    const ids = index(((post && post.names) || []).filter((n) => n && !n.underline && n.id)); const things = new Map(((post && post.names) || []).filter((n) => n && n.underline && (n.id || n.code)).flatMap((n) => { const c = n.code ? `ENCHANT:${n.code}|1` : `ARTIFACT:${n.id}`; return [[nameKey(n.name), c], [fuzzy(nameKey(n.name)), c]]; }));
    const made = [...String((post && post.was) || '').matchAll(/\{\{CARD:(\d+)/g)].map((m) => ({ id: Number(m[1]), name: nameOf.get(Number(m[1])) })).filter((c) => c.name); const was = index(made);
    const tables = post ? [was, ids, game, mine] : [mine, game];   // (your own cards mean yours first)
    const first = (n) => nameKey(n).split(' ')[0]; const like = (n) => (first(n).length > 3 && made.find((c) => first(c.name) === first(n))) || {};   // (Thrashing Machine: the game's own card is "Thrashing M")
    const say = (code, s) => `{{${code}|override=${enc(s, true)}}}`; const style = (cls, s) => `{{STYLE:${cls}|${s}}}`; const line = (s, inside) => style('underlined', enc(s, true));
    const thing = (s) => { for (const x of forms(s)) { if (things.has(x)) return things.get(x); const id = arts.get(x) || ucArts.get(x); if (id) return `ARTIFACT:${id}`; const e = enchant(x); if (e) return `ENCHANT:${e}|1`; } return null; };
    const tribe = (s) => { if (all.tribeCodes) for (const x of forms(s)) if (all.tribeCodes.has(x)) return `TRIBE:${all.tribeCodes.get(x)}|1`; return null; };   // (one the game doesn't have)
    const one = (p, inside) => {
      switch (p.t) {
        case 'text': return enc(p.s, inside); case 'br': return '<br>'; case 'stats': return `{{STATS:${p.v.map((x) => enc(x, true)).join('|')}}}`; case 'code': return p.code;
        case 'name': { if (p.code) return p.code; if (p.as === 'thing') { const c = thing(p.s); return c ? say(c, p.s) : line(p.s); } const id = find(p.s, tables) || like(p.s).id; return id ? say(`CARD:${id}|1`, p.s) : style('PATIENCE', enc(p.s, true)); }
        case 'under': { const plain = p.in.map((x) => x.s || '').join(''); const c = ownKeyword.has(nameKey(plain)) ? `KW:${keywordCode(plain)}` : thing(plain) || tribe(plain); return c ? say(c, plain) : style('underlined', write(p.in, true)); }
        case 'word': {
          if (p.kind === 'tribe') return p.key && known(`tribe-${p.key.toLowerCase().replace(/_/g, '-')}`) ? say(`TRIBE:${p.key}|${p.many ? 2 : 1}`, p.s) : tribe(p.s) ? say(tribe(p.s), p.s) : line(p.s);
          if (p.own || /^WZ_/.test(p.key || '')) { if (ownKeyword.has(nameKey(p.own))) return say(`KW:${keywordCode(p.own)}`, p.s); if (p.code) return p.code; }
          return p.key && known(`kw-${p.key.toLowerCase().replace(/_/g, '-')}`) ? say(`KW:${p.key}`, p.s) : line(p.s);
        }
        case 'soul': return p.key === 'SWITCH' ? (all.switchSoul ? say(`SOUL:${all.switchSoul}`, p.s) : enc(p.s, inside)) : p.code || say(`SOUL:${p.key}`, p.s);
        case 'rarity': return p.code || say(`RARITY:${p.key}`, p.s);
        case 'stat': return p.code || (p.key === 'KR' ? say('KR', p.s) : style(STAT[p.key], enc(p.s, true)));
        case 'switch': return `{{SWITCH_${p.side ? 'RIGHT' : 'LEFT'}:1|${write(p.in, true)}}}`;
        case 'color': { const c = colorClass(W, p.color); return c ? style(c, write(p.in, true)) : write(p.in, inside); }
        case 'style': return /^[\w-]+$/.test(p.style || '') ? style(p.style, write(p.in, true)) : write(p.in, inside);
        default: return enc(p.s || '', inside);
      }
    };
    const write = (l, inside) => l.map((p) => one(p, inside)).join('');
    return write(readText(text, { names: (post && post.names) || [], game: gameNames(W), own: post ? null : own, nameOf: (id, as) => (as === 'card' ? nameOf : artName).get(id) }), false);
  };
}

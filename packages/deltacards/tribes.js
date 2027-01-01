// packages/deltacards/tribes.js (1.10.1)
//
// Tribes the game doesn't have: made in the Deltacards Editor (definition.wzCustomTribes) or by a gallery card's author (view.json
// ownTribes). They work like the game's: an icon on the card, and a right-click on it or on the tribe's name in a card text opens
// the list of its cards. That list is Undercards' own window (showTribeCards in its helper.js), which shows every card of allCards
// with the tribe: ours are only in there while it opens. The game's own tribes list our cards the same way.
// A tribe's code stands for its name (same name = same tribe, as for the engine; no name: its icon), so nothing of it is readable
// in an address. Used by the Decks / Crafting pages, matches and viewers.
import { cleanName, isIcon } from './content.js';
import { nameKey } from './text-pieces.js';

export const TRIBE = /^WZT[0-9A-F]{8}$/;
const label = (name) => cleanName(name, 24).replace(/[|$[\]\\]/g, '').trim();
function hash(s) { let h = 0x811c9dc5; for (const c of s) { h ^= c.codePointAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16).toUpperCase().padStart(8, '0'); }
// [{ name, icon }] as they're saved -> [{ code, name, icon }]
export function readTribes(list) {
  const out = new Map();
  for (const t of (Array.isArray(list) ? list : []).slice(0, 8)) { if (!t) continue; const name = label(t.name); const icon = isIcon(t.icon) ? t.icon : null; if (!name && !icon) continue; const code = `WZT${hash(name ? nameKey(name) : icon)}`; if (!out.has(code)) out.set(code, { code, name, icon }); }
  return [...out.values()];
}
// The names as the game keeps its own ("tribe-dog": "{{PLURAL:$1|Dog|Dogs}}"). Loaded by itself: everywhere else "$" is taken out of texts.
export function loadTribeTexts(W, tribes) {
  const $ = W.jQuery; if (!$ || !$.i18n || !tribes.length) return;
  const texts = Object.fromEntries(tribes.map((t) => [`tribe-${t.code.toLowerCase()}`, t.name ? `{{PLURAL:$1|${t.name}|${/s$/i.test(t.name) ? t.name : `${t.name}s`}}}` : 'Custom tribe']));
  $.i18n().load(Object.fromEntries([...new Set(['en', $.i18n().locale].filter(Boolean))].map((l) => [l, texts])));
}
// for card-text.js: name -> code
export const tribeCodes = (tribes) => new Map(tribes.filter((t) => t.name).map((t) => [nameKey(t.name), t.code]));

// The icons, next to the game's (20px each, from the right) and with its markup, so they also work in a card that's made into text.
export function addTribeIcons(box, tribes) {
  if (!box || box.querySelector('.wz-tribe')) return;
  let at = box.querySelectorAll('.tribe').length;
  for (const t of tribes) {
    if (!t.icon) continue;
    const img = box.ownerDocument.createElement('img'); img.className = 'tribe helpPointer wz-tribe'; img.style.right = `${20 * at++}px`; if (t.name) { img.alt = t.name; img.title = t.name; }
    img.setAttribute('oncontextmenu', `showTribeCards('${t.code}'); return false;`); img.src = t.icon; box.append(img);
  }
}
// of(card) -> its own tribes, as readTribes gives them. more() -> cards of ours that aren't in allCards.
export function hookTribes(W, { of, more = () => [] }) {
  const hook = () => {
    const power = W.setInfoPowers; const show = W.showTribeCards;
    if (typeof show !== 'function' || !Array.isArray(W.allCards)) return false; if (show.__wz) return true;
    if (typeof power === 'function') W.setInfoPowers = function (box, card, ...a) { const plain = card && (card.tribes || []).some((t) => TRIBE.test(t)) ? { ...card, tribes: card.tribes.filter((t) => !TRIBE.test(t)) } : card;   // (the game has no picture for ours)
      const out = power.call(this, box, plain, ...a); try { const own = card ? of(card) : []; if (own.length) addTribeIcons((box.jquery ? box[0] : box).querySelector('.cardTribes'), own); } catch (e) { /* the card without them */ } return out; };
    W.showTribeCards = function (tribe, ...a) {
      const all = W.allCards; if (!Array.isArray(all) || !all.length) return show.call(this, tribe, ...a);
      const has = (c) => !!c && ((c.tribes || []).includes(tribe) || (TRIBE.test(tribe) && of(c).some((t) => t.code === tribe))); const id = (c) => c.fixedId || c.id;
      const there = new Set(all.map((c) => c && id(c))); const ours = more().filter((c) => has(c) && !there.has(id(c)));
      if (!ours.length && !TRIBE.test(tribe) && !all.some((c) => has(c) && id(c) >= 1500000)) return show.call(this, tribe, ...a);
      // (cheapest first, as the game's list is)
      const list = [...all.filter(has), ...ours].map((c) => ((c.tribes || []).includes(tribe) ? c : { ...c, tribes: [...(c.tribes || []), tribe] })).sort((x, y) => x.cost - y.cost);
      W.allCards = list; try { return show.call(this, tribe, ...a); } finally { W.allCards = all; }
    };
    W.showTribeCards.__wz = true; return true;
  };
  if (!hook()) { const t = setInterval(() => { if (hook()) clearInterval(t); }, 200); setTimeout(() => clearInterval(t), 60000); }
}

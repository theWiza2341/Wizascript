// packages/deltacards/duel/faced-view.js (1.10.0)
//
// "Gallery cards you faced": under the links of the game's end screen, the Card Gallery's cards the other player played, drawn as the
// gallery draws them, each with a Blacklist button. Which ones: faced.js, during the match. Closed until the button is pressed;
// then at most five in a line and about two lines high, the rest scrolls (also with 100 of them). Pointing at one shows it in full size.
import { h } from '../../card-maker/gallery/dom.js';
import { TILE_CSS, checkFrameImages, fitText, tile, whenFontsReady } from '../../card-maker/gallery/render.js';
import { partsOf, poolPicture, readBlacklist, setBlacklisted } from '../collection.js';
import { loadPicture } from '../pictures.js';
import { plainCodes } from './cards.js';

const CSS = `${TILE_CSS}
#wz-faced { position: relative; left: 50%; transform: translateX(-50%); width: max-content; max-width: 94vw; margin-top: 26px; color: #fff; font-size: 16px; line-height: 1.4; text-align: center; }
#wz-faced.float { position: fixed; bottom: 10px; margin: 0; z-index: 1060; padding: 8px 12px; background: rgba(0, 0, 0, .92); border: 2px solid #fff; }
#wz-faced .title { color: #ffd84a; font-size: 16px; line-height: 26px; padding: 0 12px; } #wz-faced .title::before { content: "\\25B8"; display: inline-block; width: 1.2em; text-align: left; } #wz-faced .title[aria-expanded=true]::before { content: "\\25BE"; }
#wz-faced .row_ { display: grid; justify-content: center; gap: 12px; margin-top: 10px; padding: 0 4px; overflow-y: auto; overscroll-behavior: contain; scrollbar-width: thin; scrollbar-color: #888 #000; } #wz-faced .row_[hidden] { display: none; } #wz-faced .one { flex: none; display: flex; flex-direction: column; align-items: center; gap: 6px; }
#wz-faced .pic { position: relative; zoom: .62; } #wz-faced .black .pic > :first-child { opacity: .5; }
#wz-faced .black .pic::after { content: ""; position: absolute; left: 50%; top: 129px; margin-left: -39px; width: 78px; height: 78px; background: url(/images/cardAssets/silence.png) no-repeat; } #wz-faced .black .pic.mid::after { top: 84px; }
#wz-faced-big { position: fixed; z-index: 1070; pointer-events: none; zoom: 1.25; }
#wz-faced button { background: #000; border: 1px solid #aaa; color: #fff; font-family: inherit; font-size: 13px; line-height: 20px; padding: 0 8px; cursor: pointer; white-space: nowrap; } #wz-faced button:hover { border-color: #fff; }
#wz-faced .black button { border-color: #ff5b5b; color: #ff8585; }`;

// The match page's own part of the script has no gallery code: it asks this one (WZ_SHARED, build.js).
// Messages for it, too: UnderScript's toasts come through the plugin, which only this part has.
export function shareFaced(plugin) { if (typeof WZ_SHARED === 'object') { WZ_SHARED.showFaced = showFaced; if (plugin) WZ_SHARED.toast = (o) => plugin.toast(o); } }

// A few of the cards made for the Wiza fight have no post any more: drawn from what the match knows about them.
async function withoutPost({ view, index }, id) {
  const c = view.cards.find((x) => x.id === id) || view.artifacts.find((x) => x.id === id); if (!c) return null; const name = (n) => (view.cards.find((x) => x.id === n) || view.artifacts.find((x) => x.id === n) || {}).name;
  const at = c.art && poolPicture(index, c.art); return { type: c.typeCard === 1 ? 'Spell' : 'typeCard' in c ? 'Monster' : 'Artifact', name: c.name, desc: plainCodes(c.text, name), rarity: c.extension ? `${c.extension}_${c.rarity}` : c.rarity, cost: c.cost, atk: c.attack, hp: c.hp, soul: c.soul, art: (at && await loadPicture(at)) || '' };
}
// cards: from galleryCards. gallery: { view, index }, as it is now. action: the message that ended the match.
async function showFaced(cards, gallery, action) {
  const list = (await Promise.all(cards.map(async (c) => { const x = { ref: c.ref, ...partsOf(gallery.index, c.ref) }; if (!x.part) { x.part = await withoutPost(gallery, c.id); x.parts = [x.part]; } return x; }))).filter((x) => x.part); if (!list.length) return;
  if (!document.getElementById('wz-faced-css')) document.head.append(h('style', { id: 'wz-faced-css', text: CSS }));
  const row = h('div', { class: 'row_', hidden: '' }); const label = h('button', { type: 'button', class: 'title', 'aria-expanded': 'false', text: `Gallery cards you faced (${list.length})` }); const box = h('div', { id: 'wz-faced' }, label, row);
  const draw = () => { row.replaceChildren(...list.map(one)); fitText(row); fit(); }; let drawn = false;
  // up to five in a line, and two lines if the window has the room (one at the least)
  const fit = () => {
    const card = row.firstChild; if (row.hidden || !card) return; row.style.gridTemplateColumns = ''; row.style.maxHeight = '';
    const wide = Math.max(...[...row.children].map((x) => Math.max(...[...x.children].map((y) => y.getBoundingClientRect().width))), 80); const n = Math.max(1, Math.min(5, list.length, Math.floor((innerWidth * 0.94 - 30) / (wide + 12)))); row.style.gridTemplateColumns = `repeat(${n}, max-content)`;
    const line = card.offsetHeight; const room = box.classList.contains('float') ? innerHeight * 0.6 : innerHeight - row.getBoundingClientRect().top - 12;
    row.style.maxHeight = `${Math.max(line, Math.min(line * 2 + 12, room))}px`; if (row.scrollHeight > row.clientHeight) row.style.paddingRight = '14px';
    // a small window: the page scrolls, or else they go to the bottom of the window
    if (box.classList.contains('float') || box.getBoundingClientRect().bottom <= innerHeight) return;
    for (const n of [document.documentElement, document.body]) n.style.overflowY = 'auto';
    const s = document.scrollingElement; if (s.scrollHeight <= s.clientHeight) float();
  };
  label.addEventListener('click', () => { row.hidden = !row.hidden; label.setAttribute('aria-expanded', String(!row.hidden)); if (row.hidden) return; if (drawn) { fit(); return; } drawn = true; draw(); Promise.all([checkFrameImages(), whenFontsReady()]).then(draw); });
  row.addEventListener('scroll', hideBig, { passive: true }); window.addEventListener('resize', fit); const float = () => { box.classList.add('float'); document.body.append(box); fit(); };
  const at = action !== 'getResult' && (document.querySelector(`${action === 'getVictory' ? '#messageVictory' : '#messageDefeat'} .wzReturnHome`) || document.querySelector('.wzReturnHome'));
  if (!at) { float(); return; } at.after(box);
  // the end screen comes about 3 seconds after the message; if it doesn't, another script draws its own instead
  for (let i = 0; i < 30 && !box.getClientRects().length; i++) await new Promise((ok) => setTimeout(ok, 200));
  if (!box.getClientRects().length) float();
}
// The card in full size next to the pointer, like the Decks page does for the cards of a deck.
let big = null;
function hideBig() { if (big) { big.remove(); big = null; } }
function showBig(from, part, parts) {
  hideBig(); big = h('div', { id: 'wz-faced-big' }, tile(part, parts)); document.body.append(big); fitText(big);
  const a = from.getBoundingClientRect(); const b = big.getBoundingClientRect(); const left = a.right + 10 + b.width <= innerWidth ? a.right + 10 : Math.max(4, a.left - 10 - b.width); const top = Math.max(4, Math.min(a.top + a.height / 2 - b.height / 2, innerHeight - b.height - 4));
  big.style.left = `${left}px`; big.style.top = `${top}px`; const at = big.getBoundingClientRect(); if (Math.abs(at.left - left) > 2) { const z = at.left / left; big.style.left = `${left / z}px`; big.style.top = `${top / z}px`; }   // (older browsers count a zoomed element's place in its own pixels)
}
function one({ ref, part, parts }) {
  const pic = h('div', { class: `pic${part.type === 'Artifact' || part.picture ? ' mid' : ''}`, onmouseenter: () => showBig(pic, part, parts), onmouseleave: hideBig }, tile(part, parts)); const n = h('div', { class: 'one' }, pic);
  const mark = () => { const on = readBlacklist().has(ref); n.classList.toggle('black', on); b.textContent = on ? 'Blacklisted' : 'Blacklist'; b.title = on ? 'Take it off your Blacklist' : 'Not in your decks, and random effects won\'t make it'; b.setAttribute('aria-pressed', on); };
  const b = h('button', { type: 'button', onclick: () => { setBlacklisted([ref], !readBlacklist().has(ref)); mark(); } }); mark(); n.append(b); return n;
}

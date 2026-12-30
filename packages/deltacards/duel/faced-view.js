// packages/deltacards/duel/faced-view.js (1.10.0)
//
// "Gallery cards you faced": under the links of the game's end screen, the Card Gallery's cards the other player played, drawn as the
// gallery draws them, each with a Blacklist button. Which ones: faced.js, during the match.
import { h } from '../../card-maker/gallery/dom.js';
import { TILE_CSS, checkFrameImages, fitText, tile, whenFontsReady } from '../../card-maker/gallery/render.js';
import { partsOf, poolPicture, readBlacklist, setBlacklisted } from '../collection.js';
import { loadPicture } from '../pictures.js';
import { plainCodes } from './cards.js';

const CSS = `${TILE_CSS}
#wz-faced { position: relative; left: 50%; transform: translateX(-50%); width: max-content; max-width: 94vw; margin-top: 26px; color: #fff; font-size: 16px; line-height: 1.4; text-align: center; }
#wz-faced.float { position: fixed; bottom: 10px; margin: 0; z-index: 1060; padding: 8px 12px; background: rgba(0, 0, 0, .92); border: 2px solid #fff; }
#wz-faced .title { margin-bottom: 8px; color: #ffd84a; }
#wz-faced .row_ { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px; padding: 0 4px; overflow-y: auto; overscroll-behavior: contain; scrollbar-width: thin; scrollbar-color: #888 #000; } #wz-faced.float .row_ { max-height: 44vh !important; } #wz-faced .one { flex: none; display: flex; flex-direction: column; align-items: center; gap: 6px; }
#wz-faced .pic { position: relative; zoom: .62; } #wz-faced .black .pic > :first-child { opacity: .5; }
#wz-faced .black .pic::after { content: ""; position: absolute; left: 50%; top: 129px; margin-left: -39px; width: 78px; height: 78px; background: url(/images/cardAssets/silence.png) no-repeat; } #wz-faced .black .pic.mid::after { top: 84px; }
#wz-faced button { background: #000; border: 1px solid #aaa; color: #fff; font-family: inherit; font-size: 13px; line-height: 20px; padding: 0 8px; cursor: pointer; white-space: nowrap; } #wz-faced button:hover { border-color: #fff; }
#wz-faced .black button { border-color: #ff5b5b; color: #ff8585; }`;

// The match page's own part of the script has no gallery code: it asks this one (WZ_SHARED, build.js).
export function shareFaced() { if (typeof WZ_SHARED === 'object') WZ_SHARED.showFaced = showFaced; }

// A few of the cards made for the Wiza fight have no post any more: drawn from what the match knows about them.
async function withoutPost({ view, index }, id) {
  const c = view.cards.find((x) => x.id === id) || view.artifacts.find((x) => x.id === id); if (!c) return null; const name = (n) => (view.cards.find((x) => x.id === n) || view.artifacts.find((x) => x.id === n) || {}).name;
  const at = c.art && poolPicture(index, c.art); return { type: c.typeCard === 1 ? 'Spell' : 'typeCard' in c ? 'Monster' : 'Artifact', name: c.name, desc: plainCodes(c.text, name), rarity: c.extension ? `${c.extension}_${c.rarity}` : c.rarity, cost: c.cost, atk: c.attack, hp: c.hp, soul: c.soul, art: (at && await loadPicture(at)) || '' };
}
// cards: from galleryCards. gallery: { view, index }, as it is now. action: the message that ended the match.
async function showFaced(cards, gallery, action) {
  const list = (await Promise.all(cards.map(async (c) => { const x = { ref: c.ref, ...partsOf(gallery.index, c.ref) }; if (!x.part) { x.part = await withoutPost(gallery, c.id); x.parts = [x.part]; } return x; }))).filter((x) => x.part); if (!list.length) return;
  if (!document.getElementById('wz-faced-css')) document.head.append(h('style', { id: 'wz-faced-css', text: CSS }));
  const row = h('div', { class: 'row_' }); const box = h('div', { id: 'wz-faced' }, h('div', { class: 'title', text: `Gallery cards you faced${list.length > 9 ? ` (${list.length})` : ''}` }), row); const draw = () => { row.replaceChildren(...list.map(one)); fitText(row); };
  const float = () => { box.classList.add('float'); document.body.append(box); };
  const at = action !== 'getResult' && (document.querySelector(`${action === 'getVictory' ? '#messageVictory' : '#messageDefeat'} .wzReturnHome`) || document.querySelector('.wzReturnHome'));
  if (at) at.after(box); else float();
  draw(); Promise.all([checkFrameImages(), whenFontsReady()]).then(draw); if (!at) return;
  // the end screen comes about 3 seconds after the message; if it doesn't, another script draws its own instead
  for (let i = 0; i < 30 && !box.getClientRects().length; i++) await new Promise((ok) => setTimeout(ok, 200));
  if (!box.getClientRects().length) { float(); return; }
  // Many cards: they scroll in what's left of the window under the links, however many there are (one row at the least).
  const fit = () => { row.style.maxHeight = `${Math.max(row.firstChild.offsetHeight, innerHeight - row.getBoundingClientRect().top - 12)}px`; }; fit(); window.addEventListener('resize', () => { if (!box.classList.contains('float')) fit(); });
  if (box.getBoundingClientRect().bottom <= innerHeight) return;
  // a small window: the page scrolls, or else they go to the bottom of the window
  for (const n of [document.documentElement, document.body]) n.style.overflowY = 'auto';
  const s = document.scrollingElement; if (s.scrollHeight <= s.clientHeight) float();
}
function one({ ref, part, parts }) {
  const n = h('div', { class: 'one' }, h('div', { class: `pic${part.type === 'Artifact' || part.picture ? ' mid' : ''}` }, tile(part, parts)));
  const mark = () => { const on = readBlacklist().has(ref); n.classList.toggle('black', on); b.textContent = on ? 'Blacklisted' : 'Blacklist'; b.title = on ? 'Take it off your Blacklist' : 'Not in your decks, and random effects won\'t make it'; b.setAttribute('aria-pressed', on); };
  const b = h('button', { type: 'button', onclick: () => { setBlacklisted([ref], !readBlacklist().has(ref)); mark(); } }); mark(); n.append(b); return n;
}

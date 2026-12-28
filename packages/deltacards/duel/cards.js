// packages/deltacards/duel/cards.js (1.10.0)
//
// "See their cards": the opponent's own cards, to read before you say Ready. Drawn like the Card Gallery's (its tiles), with
// every name and text going in as text. Not their deck: neither how many of each nor which other cards are in it.
import { fitText, tile, checkFrameImages, whenFontsReady, TILE_CSS } from '../../card-maker/gallery/render.js';
import { cleanDef, heart, isSoul, numericId, soulId, STANDARD_SOULS } from '../content.js';
import { galleryPictures } from '../collection.js';
import { HIDDEN_ART, getPictures, pictureOf, picturesShown, showPictures } from './pictures.js';

const words = (c) => c.toLowerCase().replace(/_/g, ' ').replace(/^./, (x) => x.toUpperCase());
// Text with the game's codes ({{KW:MAGIC}}, {{STATS:1|2}}) -> as a player would type it, which the gallery's tiles can draw.
export function plainCodes(text, nameOf = () => null) {
  let t = String(text || ''); const code = (m, c) => {
    const [, key, , rest] = /^([A-Z_]+)(:([\s\S]*))?$/.exec(c) || []; const a = String(rest || '').split('|');
    if (key === 'KW' || key === 'TRIBE') return words(a[0].replace(/^WZ_/, '').replace(/^QUEST_/, '')) + (key === 'TRIBE' && a[1] === '2' ? 's' : '');
    if (key === 'STATS') return a.join('/'); if (key === 'GOLD') return 'G'; if (key === 'COST') return 'cost'; if (/^(ATK|HP|DMG|KR)$/.test(key || '')) return key;
    if (key === 'SWITCH_LEFT' || key === 'SWITCH_RIGHT') return `[[${a.slice(1).join('|')}]]`; if (key === 'STYLE') return a.slice(1).join('|');
    if (key === 'RARITY' || key === 'SOUL') return /override=DT/.test(c) ? 'DT' : a[0]; if (key === 'CARD') return `{${nameOf(Number(a[0])) || 'a card'}}${a[1] === '2' ? 's' : ''}`;
    if (key === 'ARTIFACT') return `_${nameOf(Number(a[0])) || 'an artifact'}_`; if (key === 'ENCHANT') return `_${words(a[0].replace(/^GALLERY_/, ''))}_`; return '';
  };
  for (let i = 0; i < 4 && /\{\{[^{}]*\}\}/.test(t); i++) t = t.replace(/\{\{([^{}]*)\}\}/g, code);
  return t;
}

// cards: what the room gave ([{ contentId, kind, definition }]). artOf(picture id) -> address, or null.
function part(W, card, cards, artOf) {
  const d = cleanDef(card.definition || {}); const known = new Map(cards.map((c) => [numericId(c.contentId), cleanDef(c.definition || {}).name]));
  const name = (id) => known.get(id) || ((Array.isArray(W.allCards) ? W.allCards : []).find((c) => (c.fixedId || c.id) === id) || {}).name || null; const soul = card.kind === 'artifact' && d.wzSoul; const pic = d.wzGallery ? d.image && d.image.assetId : pictureOf(d);
  const colorOf = (s) => (STANDARD_SOULS.includes(s) ? s : ((cards.find((c) => c.contentId === s && isSoul(c)) || {}).definition || { wzSoul: {} }).wzSoul.color); const souls = card.kind === 'spell' ? (d.wzSouls || [d.soulId]).filter(Boolean).map((s) => colorOf(soulId(s) || s)) : [];
  return { type: { monster: 'Monster', spell: 'Spell', enchantment: 'Enchantment' }[card.kind] || 'Artifact', name: d.name, desc: plainCodes(d.description, name), rarity: soul ? 'SOUL' : d.rarity, cost: d.cost, atk: d.attack, hp: d.hp, soul: souls[0], souls,
    art: pic ? artOf(pic) || HIDDEN_ART : soul ? heart(d.wzSoul.color) : d.image && d.image.source === 'existing' ? `/images/${card.kind === 'artifact' ? 'artifacts' : 'cards'}/${encodeURIComponent(d.image.name)}.png` : HIDDEN_ART,
    tribes: (d.tribes || []).map((t) => ({ icon: `/images/tribes/${t}.png`, name: words(t) })), more: [...(d.wzCustomTribes || []).map((t) => `Tribe: ${t.name}`), ...(d.wzKeywords || []).filter((k) => k.text).map((k) => `${k.name}: ${plainCodes(k.text, name).replace(/[{}_]|\[\[|\]\]/g, '')}`)] };
}

const CSS = `${TILE_CSS}
.wz-duel-cards { display: flex; flex-wrap: wrap; gap: 14px; justify-content: center; max-height: 62vh; overflow: auto; padding: 4px; }
.wz-duel-card { width: 176px; } .wz-duel-card.wide { width: 355px; } .wz-duel-more { font-size: 12px; line-height: 1.4; color: #bbb; margin-top: 4px; overflow-wrap: anywhere; }`;
// Opens the window. -> { close }
export function showCards(W, { room, token, name, cards }) {
  if (!document.getElementById('wz-duel-css')) { const s = document.createElement('style'); s.id = 'wz-duel-css'; s.textContent = CSS; (document.head || document.documentElement).append(s); }
  const box = document.createElement('div'); const grid = document.createElement('div'); grid.className = 'wz-duel-cards'; box.append(grid);
  let art = new Map(); let shared = new Map(); let open = true; galleryPictures(cards).then((x) => { shared = x; if (x.size) draw(); }); const hasPictures = cards.some((c) => pictureOf(c.definition));
  function draw() {
    if (!open) return; const parts = cards.map((c) => part(W, c, cards, (id) => shared.get(id) || art.get(id)));
    grid.replaceChildren(...parts.map((p) => {
      const n = document.createElement('div'); n.className = 'wz-duel-card'; const t = tile(p, parts); n.append(t);
      if (p.souls.length > 1) { const s = t.querySelector('.wz-gl-name span'); if (s) { const at = 100 / p.souls.length; s.style.cssText += `;background:linear-gradient(90deg, ${p.souls.map((c, i) => `${COLOR[c] || c || '#fff'} ${i * at}% ${(i + 1) * at}%`).join(', ')});-webkit-background-clip:text;background-clip:text;color:transparent`; } }
      if (p.more.length) { const m = document.createElement('div'); m.className = 'wz-duel-more'; for (const line of p.more) { const x = document.createElement('div'); x.textContent = line; m.append(x); } n.append(m); }
      return n;
    }));
    requestAnimationFrame(() => { fitText(grid); for (const w of grid.querySelectorAll('.wz-gl-wide')) w.parentElement.classList.add('wide'); });
  }
  const label = () => (picturesShown(room) ? 'Hide pictures' : 'Show pictures');
  async function load(again = 0) {
    try { art = picturesShown(room) ? await getPictures(room, token) : new Map(); } catch (e) { art = new Map(); }
    draw(); if (!art.size && open && picturesShown(room) && again < 4) setTimeout(() => load(again + 1), 1500);   // (they may still be on their way to the room)
  }
  const buttons = [{ label: W.jQuery.i18n('dialog-ok') || 'Ok', cssClass: 'btn-primary', action: (d) => d.close() }];
  if (hasPictures) buttons.unshift({ id: 'wz-duel-pics', label: label(), title: 'Nobody has reviewed these pictures', cssClass: 'btn-primary', action: async () => { showPictures(room, !picturesShown(room)); const b = document.getElementById('wz-duel-pics'); if (b) b.textContent = label(); await load(); } });
  const dialog = W.BootstrapDialog.show({ title: `${name}'s own cards`, size: W.BootstrapDialog.SIZE_WIDE, message: () => W.jQuery(box), onhidden: () => { open = false; }, buttons });
  draw(); if (picturesShown(room)) load(); Promise.all([checkFrameImages(), whenFontsReady()]).then(draw);
  return { close: () => { if (open) dialog.close(); } };
}
const COLOR = { DETERMINATION: 'red', PATIENCE: '#41fcff', BRAVERY: '#fca500', INTEGRITY: '#0064ff', PERSEVERANCE: '#d535d9', KINDNESS: '#00c000', JUSTICE: '#ffff00' };

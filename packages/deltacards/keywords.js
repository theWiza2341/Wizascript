// packages/deltacards/keywords.js (1.10.2)
//
// Keywords made in the Deltacards Editor (definition.wzKeywords: name, text, icon, x), on cards outside the editor. They work like the
// game's: an icon on the card with its number, and a right-click on it or on the word in a card text opens Undercards' own window with
// the keyword's name and description (displayStringKeyMessage in its helper.js, which reads kw-<key> and kw-<key>-desc).
// Used by the Decks / Crafting / Artifacts pages, and in matches.
export const keywordSlug = (name) => String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
export const keywordKey = (name) => `kw-wz-${keywordSlug(name)}`;

// The icons after the game's own, with its markup (setInfoPowers): 20px each from the right, closer together when they'd need more than 135px.
// box: the card's .cardStatus. list: [{ name, x, icon }]; without a picture there's no icon (the word in the text still works).
export function addKeywordIcons(box, list) {
  if (!box || box.querySelector('.wz-kw')) return; const shown = (list || []).filter((k) => k && k.name && k.icon); if (!shown.length) return;
  const doc = box.ownerDocument; const icons = [...box.querySelectorAll('img.infoPowers')]; const numbers = new Map(icons.map((i) => [i, [...box.querySelectorAll('.infoPowersDetails')].filter((n) => n.style.right === i.style.right)]));
  for (const k of shown) {
    const open = `displayStringKeyMessage('${keywordKey(k.name)}'); return false;`;
    const img = doc.createElement('img'); img.className = 'infoPowers helpPointer wz-kw'; img.alt = k.name; img.title = k.name; img.setAttribute('oncontextmenu', open); img.src = k.icon; icons.push(img); numbers.set(img, []); box.append(img);
    if (k.x != null && Number(k.x) > 0) { const n = doc.createElement('span'); n.className = 'infoPowersDetails helpPointer wz-kw'; n.textContent = String(k.x); n.setAttribute('oncontextmenu', open); numbers.get(img).push(n); box.append(n); }
  }
  const step = (icons.length - 1) * 20 > 135 ? 135 / (icons.length - 1) : 20;
  icons.forEach((i, at) => { for (const n of [i, ...numbers.get(i)]) n.style.right = `${at * step}px`; });
}

// In matches, where the game draws a card's icons again at every change. of(card) -> its keywords.
export function hookKeywords(W, { of }) {
  const hook = () => {
    const power = W.setInfoPowers; if (typeof power !== 'function') return false; if (power.__wzKw) return true;
    W.setInfoPowers = function (box, card, ...a) {
      const out = power.call(this, box, card, ...a);
      try { const list = card && !(card.statuses || []).some((s) => /^silenced?$/i.test(s && s.name)) ? of(card) : []; if (list && list.length) addKeywordIcons((box.jquery ? box[0] : box).querySelector('.cardStatus'), list); } catch (e) { /* the card without them */ }
      return out;
    };
    W.setInfoPowers.__wzKw = true; return true;
  };
  if (!hook()) { const t = setInterval(() => { if (hook()) clearInterval(t); }, 200); setTimeout(() => clearInterval(t), 60000); }
}

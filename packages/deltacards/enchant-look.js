// packages/deltacards/enchant-look.js
//
// What a custom enchantment without a picture looks like on its slot (1.10.0). The game draws an enchantment as a 220x250
// picture behind the monster, so without one nothing showed there was an enchantment at all. The player picks a look on the
// Deltacards tab. A monster covers the middle of the slot, so every look also shows at its edges. The colour comes from the
// enchantment's name: the same one always has the same colour, two different ones usually don't.
// Used by boss-mode/runtime.js (matches) and watch-view.js (watched matches).

export const ENCHANT_LOOK_KEY = 'deltacards.enchantLook';
export const ENCHANT_LOOKS = ['Soft Glow', 'Colour Tint', 'Grey Tile', 'Outline', 'Stripes', 'Magic Circle', 'Nothing'];

const COLORS = ['#a47bff', '#35d0c0', '#ff9348', '#ff86c0', '#8fd0ff', '#a8e05f', '#ff6b6b', '#e6c86a'];
const colorOf = (name) => { let h = 7; for (const c of String(name)) h = (Math.imul(h, 31) + c.codePointAt(0)) >>> 0; return COLORS[((h ^ (h >>> 7)) >>> 0) % COLORS.length]; };

const DRAW = {
  'Soft Glow': (c) => `<defs><linearGradient id="a"><stop offset="0" stop-color="${c}" stop-opacity=".75"/><stop offset=".22" stop-color="${c}" stop-opacity=".12"/><stop offset=".78" stop-color="${c}" stop-opacity=".12"/><stop offset="1" stop-color="${c}" stop-opacity=".75"/></linearGradient>`
    + `<linearGradient id="b" x2="0" y2="1"><stop offset="0" stop-color="${c}" stop-opacity=".6"/><stop offset=".16" stop-color="${c}" stop-opacity="0"/><stop offset=".84" stop-color="${c}" stop-opacity="0"/><stop offset="1" stop-color="${c}" stop-opacity=".6"/></linearGradient></defs>`
    + '<rect width="220" height="250" fill="url(#a)"/><rect width="220" height="250" fill="url(#b)"/>',
  'Colour Tint': (c) => `<rect width="220" height="250" fill="${c}" fill-opacity=".3"/>`,
  'Grey Tile': () => '<rect width="220" height="250" fill="#9a9aa4" fill-opacity=".38"/><rect x="2" y="2" width="216" height="246" fill="none" stroke="#c9c9d2" stroke-opacity=".45" stroke-width="2"/>',
  Outline: (c) => `<rect width="220" height="250" fill="${c}" fill-opacity=".07"/><rect x="5" y="5" width="210" height="240" fill="none" stroke="${c}" stroke-width="4" stroke-dasharray="14 8"/>`,
  Stripes: (c) => `<defs><pattern id="p" width="22" height="22" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="11" height="22" fill="${c}" fill-opacity=".34"/><rect x="11" width="11" height="22" fill="${c}" fill-opacity=".1"/></pattern></defs><rect width="220" height="250" fill="url(#p)"/>`,
  'Magic Circle': (c) => {
    const star = (n, k, r, off) => Array.from({ length: n }, (_, i) => { const a = (((i * k) % n) / n) * 2 * Math.PI + off; return `${(110 + r * Math.sin(a)).toFixed(1)},${(125 - r * Math.cos(a)).toFixed(1)}`; }).join(' ');
    return `<rect width="220" height="250" fill="${c}" fill-opacity=".12"/><g fill="none" stroke="${c}" stroke-opacity=".85" stroke-width="2.5"><circle cx="110" cy="125" r="104"/><circle cx="110" cy="125" r="94" stroke-width="1.5"/><polygon points="${star(8, 3, 94, 0)}"/><circle cx="110" cy="125" r="35"/></g>`
      + `<path d="M8 34V8H34M186 8H212V34M212 216V242H186M34 242H8V216" fill="none" stroke="${c}" stroke-opacity=".85" stroke-width="4"/>`;
  }
};

// The picture (a data: address) for the enchantment `name`, or null for "Nothing".
export function enchantPicture(name, look) {
  const draw = DRAW[look]; if (!draw) return look === 'Nothing' ? null : enchantPicture(name, ENCHANT_LOOKS[0]);
  return 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="220" height="250" viewBox="0 0 220 250" preserveAspectRatio="none">${draw(colorOf(name))}</svg>`);
}
// Read straight from storage: match pages start before the settings exist.
export function enchantLook() {
  try { const v = localStorage.getItem('underscript.plugin.Wizascript.' + ENCHANT_LOOK_KEY); return ENCHANT_LOOKS.includes(v) ? v : ENCHANT_LOOKS[0]; } catch (e) { return ENCHANT_LOOKS[0]; }
}

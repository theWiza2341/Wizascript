// packages/boss-mode/watch-clean.js (1.10.0)
//
// What a spectator's page is given comes from another player's browser, and Undercards' page puts much of it into its HTML.
// So before any of it is used, nothing in it can still be HTML of its own:
//   cleanMessage(text)   a match message: every text in it (also in the JSON inside its JSON) loses < > " and `, and a
//                        picture's name can only be a name;
//   cleanEntry(text)     a card text: a few plain tags (colours, bold…) stay, any other tag becomes visible text.
const NAME_KEYS = new Set(['image', 'baseImage', 'overlay', 'emoteImage', 'avatar', 'profileSkin', 'extension', 'rarity', 'frameSkinName', 'animation', 'sound', 'gameType', 'action', 'statusType', 'statusBehavior', 'battleLogType']);
const text = (s, key) => (NAME_KEYS.has(key) ? s.replace(/'/g, '%27').replace(/[^\p{L}\p{N} _.,!?&+()%:-]/gu, '') : s.replace(/[<>]/g, '').replace(/["`]/g, '\u201d'));
export function cleanValue(v, key = '', depth = 0) {
  if (typeof v === 'string') {
    if (depth < 6 && /^\s*[[{]/.test(v)) { try { return JSON.stringify(cleanValue(JSON.parse(v), '', depth + 1)); } catch (e) { /* only text that starts like that */ } }
    return text(v, key);
  }
  if (Array.isArray(v)) return depth > 12 ? [] : v.map((x) => cleanValue(x, key, depth + 1));
  if (v && typeof v === 'object') return depth > 12 ? {} : Object.fromEntries(Object.entries(v).map(([k, x]) => [text(k, ''), cleanValue(x, k, depth + 1)]));
  return typeof v === 'number' || typeof v === 'boolean' ? v : null;
}
export function cleanMessage(t) { let m; try { m = JSON.parse(t); } catch (e) { return null; } return m && typeof m === 'object' && !Array.isArray(m) ? JSON.stringify(cleanValue(m)) : null; }

const TAG = /^<\/?(span|b|i|u|br|div|p|em|strong|small)( class="[\w -]*")?( style="(color|font-size|text-decoration): ?[#\w .%-]+;?")?( class="[\w -]*")? ?\/?>/i;
export function cleanEntry(t) {
  let s = String(t ?? '').slice(0, 6000); let out = '';
  // (a quote inside the game's own {{codes}} could end up inside a tag the game makes of them)
  s = s.replace(/\{\{[^{}]*\}\}/g, (c) => c.split('|').map((x) => (/^override=/.test(x) ? `override=${x.slice(9).replace(/["`<>=]/g, '')}` : x.replace(/["'`<>=]/g, ''))).join('|'));
  while (s) {
    const i = s.search(/[<>"]/); if (i < 0) return out + s;
    out += s.slice(0, i); s = s.slice(i); const tag = TAG.exec(s);
    if (tag) { out += tag[0]; s = s.slice(tag[0].length); } else { out += { '<': '&lt;', '>': '&gt;', '"': '&quot;' }[s[0]]; s = s.slice(1); }
  }
  return out;
}

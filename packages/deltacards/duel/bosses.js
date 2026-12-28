// packages/deltacards/duel/bosses.js (1.10.0)
//
// Playing a Custom game as one of the bosses (Legacy Boss Mode): its soul, deck, HP and artifacts, with a player making the
// choices. A boss is { id, bad } (bad = Bad Time). Only a host can start it; the other player can answer with a boss of their
// own: on Bad Time only if the host's is, and never two Omega Floweys (a match has one saved board).
import { BOSSES, bossById } from '../../boss-mode/bosses.js';
import { BOSS_LOOK, bossLevel } from '../../boss-mode/look.js';
import WIZA_AVATAR from '../../boss-mode/assets/wiza-avatar.png';

const RED = '#ff4b4b'; const LS = 'underscript.plugin.Wizascript.';
const el = (tag, css, ...kids) => { const n = document.createElement(tag); if (css) n.style.cssText = css; n.append(...kids); return n; };
export const isBoss = (b) => !!b && typeof b === 'object' && !!BOSS_LOOK[b.id] && !!bossById(b.id);
export const bossOf = (ref) => { const m = /^boss:(\w+):(normal|badtime)$/.exec(String(ref || '')); return m && BOSS_LOOK[m[1]] ? { id: m[1], bad: m[2] === 'badtime' } : null; };
export const bossName = (b) => `${bossById(b.id).name}${b.bad ? ' (Bad Time)' : ''}`;
export const bossPicture = (id) => (id === 'gallery' ? WIZA_AVATAR : `/images/avatars/${BOSS_LOOK[id].avatar.image}.png`);
// its icon and name, for the room list and the game room
export function bossLabel(b) {
  const pic = document.createElement('img'); pic.src = bossPicture(b.id); pic.alt = ''; pic.className = 'wz-duel-boss-pic'; pic.style.cssText = 'width:28px;height:28px;margin:0 8px 0 0;vertical-align:middle;border:1px solid #fff;image-rendering:pixelated';
  const s = el('span', 'white-space:nowrap', pic, bossById(b.id).name, ...(b.bad ? [' ', el('span', `color:${RED}`, 'Bad Time')] : [])); s.className = 'wz-duel-boss'; return s;
}
// The bosses this player can be: with Legacy Boss Mode on, and Wiza once met. host: the host's boss, when joining (null: it isn't one).
export function bossChoices(host) {
  const on = /^(1|true)$/.test(localStorage.getItem(LS + 'bossMode.enabled') || ''); if (!on || host === null) return [];
  const list = [...BOSSES.map((b) => b.id), ...(localStorage.getItem(LS + 'bossMode.g1') ? ['gallery'] : [])].filter((id) => !(host && host.id === 'omega' && id === 'omega'));
  return list.flatMap((id) => [false, ...(host && !host.bad ? [] : [true])].map((bad) => [`boss:${id}:${bad ? 'badtime' : 'normal'}`, bossName({ id, bad }), bad ? RED : '#fff']));
}
// How a player who is a boss looks in the match (their name stays theirs).
export const bossDress = (b) => ({ level: bossLevel(b.id), avatar: BOSS_LOOK[b.id].avatar, profileSkin: BOSS_LOOK[b.id].profileSkin });

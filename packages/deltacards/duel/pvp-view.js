// packages/deltacards/duel/pvp-view.js (1.10.0)
//
// Deltacards PvP: what players see and hear of the search (the search itself is pvp.js).
//   - The Play page: a button above Ranked with how many are searching, and its window: which deck, and how many cards of your
//     Blacklist they may have. The first time also how to link the Undercards account.
//   - While searching, on every page: a message like UnderScript's at the bottom right. Shrunk (and in matches it isn't paused for:
//     CPU, Story, bosses, watching) only a small button there. Nothing during the game's matches against other players.
//   - An opponent: a window in the middle of the page with half a minute to enter, or only a message (a setting); the game's own
//     sound for it, and a blinking title. A browser notification when no page of the game is in view, if UnderScript's are allowed.
// Names from other players only ever go in as text.
import { hasInstall, linkStart, refreshAccount, watchForLink } from '../../core/account.js';
import { isBossPage, isWatchPage } from '../../core/boss-page.js';
import { matchesPage } from '../../core/page-match.js';
import { PRIVACY_URL } from '../../core/privacy.js';
import { storedOn } from '../../core/stored.js';
import { toastClick } from '../../core/toast.js';
import { canOpenVoid, openVoid } from '../../core/uc-report.js';
import { getReady } from '../../boss-mode/ahead.js';
import { placeButtons, whenRow } from '../../boss-mode/play-button.js';
import { askedFor } from '../ask.js';
import { readBlacklist } from '../collection.js';
import { errorText, fillDecks } from './net.js';
import { ALLOWED, lastAllow, pvpSearch, searchCount } from './pvp.js';

const NAME = 'Deltacards PvP'; const ENTER = 30e3; const FIELD = 'background-color:#000;color:#fff';
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v !== false && v != null) n.setAttribute(k, v === true ? '' : v); for (const c of kids) if (c != null) n.append(c); return n; };
const clock = (ms) => { const s = Math.max(0, Math.floor(ms / 1000)); const two = (n) => String(n).padStart(2, '0'); return s < 3600 ? `${Math.floor(s / 60)}:${two(s % 60)}` : `${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`; };
const players = (n) => `${n} player${n === 1 ? '' : 's'}`;

// Two hearts and a blade
const ICON = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 15" shape-rendering="crispEdges"><path fill="#ff3d3d" d="M1 0h2v1h-2zM4 0h2v1h-2zM0 1h7v1h-7zM0 2h7v1h-7zM1 3h5v1h-5zM2 4h3v1h-3zM3 5h1v1h-1z"/><path fill="#ffffff" d="M13 1h1v1h-1zM12 2h2v1h-2zM11 3h2v1h-2zM10 4h2v1h-2zM9 5h2v1h-2zM8 6h2v1h-2zM7 7h2v1h-2zM6 8h2v1h-2zM5 9h2v1h-2zM4 10h2v1h-2zM3 11h2v1h-2zM2 12h2v1h-2zM2 13h1v1h-1z"/><path fill="#41fcff" d="M9 9h2v1h-2zM12 9h2v1h-2zM8 10h7v1h-7zM8 11h7v1h-7zM9 12h5v1h-5zM10 13h3v1h-3zM11 14h1v1h-1z"/></svg>')}`;
const icon = (size, spin) => el('span', { class: `wz-pvp-icon${spin ? ' spin' : ''}`, style: `width:${size}px;height:${size}px`, 'aria-hidden': 'true' }, el('img', { src: ICON, alt: '' }));

const CSS = `
.wz-pvp-icon { position: relative; flex: none; display: inline-flex; align-items: center; justify-content: center; }
.wz-pvp-icon img { width: 100%; height: 100%; object-fit: contain; image-rendering: pixelated; }
.wz-pvp-icon.spin img { width: 58%; height: 58%; }
.wz-pvp-icon.spin::before { content: ""; position: absolute; inset: 0; box-sizing: border-box; border: 3px dashed #ffd84a; border-radius: 50%; animation: wz-pvp-spin 6s linear infinite; }
@keyframes wz-pvp-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .wz-pvp-icon.spin::before { animation: none; } }
.wz-pvp-play { position: absolute; left: 50%; transform: translate(-50%, -50%); z-index: 5; box-sizing: border-box; width: max-content; min-width: 200px; height: 68px; padding: 0 14px 0 10px; display: flex; align-items: center; gap: 12px;
  background: #000; border: 3px solid #fff; border-radius: 4px; color: #fff; font: inherit; text-align: left; line-height: 1; cursor: pointer; box-shadow: 0 0 6px rgba(255,255,255,.25); }
.wz-pvp-play:hover { border-color: #ffd700; box-shadow: 0 0 8px rgba(255,215,0,.6); }
.wz-pvp-play:active { transform: translate(-50%, -50%) scale(.97); }
.wz-pvp-play .wz-pvp-icon { width: 46px !important; height: 46px !important; }
.wz-pvp-play b { display: block; font-size: 23px; font-weight: normal; color: #ffd84a; white-space: nowrap; }
.wz-pvp-play small { display: block; margin-top: 6px; font-size: 16px; color: #d6daea; white-space: nowrap; }
.wz-pvp-play small:empty { display: none; }
.wz-pvp-play.wz-low { border-width: 2px; }
.wz-pvp-play.wz-low .wz-pvp-icon { width: 32px !important; height: 32px !important; }
.wz-pvp-play.wz-low b { font-size: 20px; }
.wz-pvp-play.wz-low small { margin-top: 3px; font-size: 13px; }
.wz-pvp-play.wz-small { width: auto; min-width: 0; aspect-ratio: 1; padding: 0; justify-content: center; }
.wz-pvp-play.wz-small > span:last-child { display: none; }
.wz-pvp-window p { margin: 0 0 6px; }
.wz-pvp-window select { margin-bottom: 14px; }
.wz-pvp-window .wz-pvp-count { margin: 0 0 4px; color: #ffd84a; }
.wz-pvp-window .wz-pvp-black { display: block; margin: -8px 0 14px; font-size: .9em; color: #aaa; }
.wz-pvp-window a { color: #41fcff; text-decoration: underline; cursor: pointer; }
.wz-pvp-window .wz-pvp-err { margin: 6px 0 0; min-height: 1.4em; color: #ff5b5b; }
#AlertToast .wz-pvp-toast.wz-pvp-toast { box-sizing: border-box; display: flex; flex-wrap: wrap; gap: 6px 8px; width: 330px; max-width: calc(100vw - 8px); padding: 9px 12px; background-color: rgba(4, 8, 26, .94); border: 1px solid #5b6480; cursor: default; }
#AlertToast .wz-pvp-toast.wz-pvp-toast.found { border-color: #ffd84a; }
#AlertToast .wz-pvp-toast.wz-pvp-toast > span { display: block; flex: 0 0 100%; text-align: left; }
#AlertToast .wz-pvp-toast.wz-pvp-toast > span:last-of-type { text-align: right; }
#AlertToast .wz-pvp-toast.wz-pvp-toast > button { flex: 1 1 0; box-sizing: border-box; min-width: 0; max-width: none; height: auto; min-height: 36px; margin: 0; padding: 4px 6px; background: transparent; border: 1px solid #fff; border-radius: 0; color: #fafeff; font-family: DTM-Mono, monospace; font-size: 14px; text-shadow: none; text-transform: none; white-space: normal; cursor: pointer; }
#AlertToast .wz-pvp-toast.wz-pvp-toast > button:hover { opacity: .6; }
#AlertToast .wz-pvp-toast.wz-pvp-toast > button.hot { background: #ffd84a; border-color: #ffd84a; color: #14100a; font-weight: bold; }
.wz-pvp-row { display: flex; align-items: center; gap: 12px; padding: 3px 0; font-size: 14px; line-height: 1.35; white-space: normal; }
.wz-pvp-row b { display: block; font-weight: normal; }
.wz-pvp-row small { display: block; font-size: 13px; color: #b9c0d6; }
.wz-pvp-row small:empty { display: none; }
.wz-pvp-toast.found .wz-pvp-row b { color: #ffd84a; font-weight: bold; }
.wz-pvp-pill { box-sizing: border-box; display: flex; align-items: center; gap: 8px; height: 46px; margin: 4px; padding: 0 12px 0 7px; background: rgba(4, 8, 26, .94); border: 1px solid #5b6480; border-radius: 3px; color: #fafeff; font-family: DTM-Mono, monospace; font-size: 14px; text-shadow: none; cursor: pointer; }
.wz-pvp-pill:hover { border-color: #fff; }
.wz-pvp-corner { position: fixed; right: 0; bottom: 0; z-index: 1000; }
.wz-pvp-pop { position: fixed; inset: 0; z-index: 2147483000; display: flex; align-items: center; justify-content: center; padding: 10px; background: rgba(0, 0, 0, .62); }
.wz-pvp-box { box-sizing: border-box; width: 480px; max-width: 100%; padding: 24px 24px 22px; display: flex; flex-direction: column; align-items: center; gap: 14px; background: #000; border: 5px solid #ffd84a; color: #fff; text-align: center; font-size: 21px; line-height: 1.2; }
.wz-pvp-box h2 { margin: 0; font: inherit; font-size: 36px; line-height: 1; color: #ffd84a; }
.wz-pvp-box p { margin: 0; overflow-wrap: anywhere; }
.wz-pvp-box p i { font-style: normal; color: #ff8585; }
.wz-pvp-box small { display: block; min-height: 1.2em; font-size: 15px; color: #b9c0d6; }
.wz-pvp-bar { box-sizing: border-box; width: 100%; height: 12px; border: 2px solid #fff; }
.wz-pvp-bar span { display: block; height: 100%; background: #ffd84a; }
.wz-pvp-btns { display: flex; gap: 10px; width: 100%; }
.wz-pvp-btns button { box-sizing: border-box; min-height: 54px; padding: 8px 16px; border: 2px solid #fff; border-radius: 0; background: #ffd84a; color: #14100a; font: inherit; font-size: 24px; line-height: 1; cursor: pointer; }
.wz-pvp-btns button:first-child { flex: 1; }
.wz-pvp-btns button + button { background: #15161d; border-color: #8b90a5; color: #fff; font-size: 18px; }
.wz-pvp-btns button:hover { filter: brightness(1.15); }
.wz-pvp-btns button:disabled { background: #3a3414; color: #ffd84a; cursor: default; filter: none; }
`;

let view = null;
// openBlacklist: opens the gallery with only the cards on the Blacklist, or null when there's no gallery
export function startPvp(W, plugin, { openBlacklist = null } = {}) { return view || (view = create(W, plugin, openBlacklist)); }

function create(W, plugin, openBlacklist) {
  const pvp = pvpSearch(W); const compactPage = isBossPage() || isWatchPage() || matchesPage(['/Game', { prefix: '/Spectate' }, '/Story', { prefix: '/Tutorial' }]); const onGame = matchesPage('/Game');
  let s = null; let changed = false; let grown = false;   // grown: the whole message on a page where it starts as the small button
  let back = { name: null, at: 0 };   // who didn't enter just now (said for a while)
  const style = () => { if (!document.getElementById('wz-pvp-style')) (document.head || document.documentElement).append(el('style', { id: 'wz-pvp-style' }, CSS)); };
  const others = () => Math.max(0, s.n - (s.phase === 'busy' ? 0 : 1)); const waited = () => clock(Date.now() - s.since); const left = () => Math.max(0, Math.ceil((s.found.until - Date.now()) / 1000));
  const messageOnly = () => storedOn('deltacards.pvp.message');

  // ---- the message at the bottom right ----
  let toast = null;   // { key, handle, first, second, node }
  // buttons: [[text, fn, hot?]]. fn runs, and the message stays until there's something else to say.
  function showToast(key, { spin, found, buttons }) {
    if (toast && toast.key === key && toast.node && toast.node.isConnected) return toast; dropToast(); style();
    const mine = { key, handle: null, node: null, first: el('b'), second: el('small') }; toast = mine;
    const press = (fn) => toastClick((ev) => { if (ev && ev.preventDefault) { ev.preventDefault(); if (ev.stopPropagation) ev.stopPropagation(); } fn(); });
    mine.handle = plugin.toast({
      title: NAME, text: '<span class="wz-pvp-slot"></span>', className: `dismissable wz-pvp-toast${found ? ' found' : ''}`, dismissOnClick: false,
      buttons: buttons.map(([text, fn, hot]) => ({ text, className: hot ? 'hot' : '', dismiss: false, ...press(fn) })),
      onClose: () => { if (toast !== mine) return; toast = null; if (key.startsWith('end')) return; if (!found) small(true); else setTimeout(draw, 0); },   // (UnderScript 0.64: a click anywhere on it closes it)
    });
    const slot = mine.handle.element ? mine.handle.element.querySelector('.wz-pvp-slot') : [...document.querySelectorAll('#AlertToast .wz-pvp-slot')].pop();
    if (slot) { mine.node = slot.closest('.wz-pvp-toast'); slot.replaceWith(el('span', { class: 'wz-pvp-row' }, icon(spin ? 46 : 36, spin), el('span', {}, mine.first, mine.second))); }
    return mine;
  }
  function dropToast() { const t = toast; toast = null; if (t) try { t.handle.close(); } catch (e) { if (t.node) t.node.remove(); } }
  const words = (t, first, second = '') => { if (t.first.textContent !== first) t.first.textContent = first; if (t.second.textContent !== second) t.second.textContent = second; };

  // ---- shrunk ----
  let pill = null; const small = (on) => { pvp.put('small', on || null); grown = !on; draw(); };
  function showPill() {
    if (!pill) {
      style(); pill = el('button', { type: 'button', class: 'wz-pvp-pill', title: `${NAME}: searching. Click to see more` }, icon(32, true), el('span')); pill.addEventListener('click', () => small(false));
      let corner = document.getElementById('AlertToast'); if (!corner) { corner = el('div', { class: 'wz-pvp-corner' }); document.body.append(corner); } corner.append(pill);
    }
    const t = s.phase === 'busy' ? 'Paused' : s.phase === 'offline' ? 'Reconnecting…' : waited(); if (pill.lastChild.textContent !== t) pill.lastChild.textContent = t;
  }
  function dropPill() { if (!pill) return; const at = pill.parentElement; pill.remove(); pill = null; if (at && at.classList.contains('wz-pvp-corner')) at.remove(); }

  // ---- an opponent ----
  let pop = null;
  function showPop() {
    if (!pop) {
      style(); const born = Date.now(); const press = (fn) => (ev) => { ev.stopPropagation(); if (Date.now() - born > 400) fn(); };   // (it opens under whatever you were clicking)
      pop = { name: el('b', { style: 'font-weight:normal' }), note: el('small'), bar: el('span'), enter: el('button', { type: 'button', class: 'wz-pvp-enter' }), leave: el('button', { type: 'button', class: 'wz-pvp-leave' }, 'Leave') };
      pop.enter.addEventListener('click', press(() => pvp.enter())); pop.leave.addEventListener('click', press(() => pvp.leave()));
      pop.root = el('div', { class: 'wz-pvp-pop', role: 'alertdialog', 'aria-label': 'Opponent found' }, el('div', { class: 'wz-pvp-box' }, icon(72), el('h2', {}, 'Opponent found!'), el('p', {}, 'You ', el('i', {}, 'vs'), ' ', pop.name), pop.note, el('div', { class: 'wz-pvp-bar' }, pop.bar), el('div', { class: 'wz-pvp-btns' }, pop.enter, pop.leave)));
      (document.fullscreenElement || document.body).append(pop.root);
    }
    const wait = s.phase === 'wait'; pop.name.textContent = s.found.name; pop.note.textContent = wait ? `Waiting for ${s.found.name}…` : s.found.them ? `${s.found.name} has entered.` : '';
    pop.enter.disabled = wait; pop.enter.textContent = `${wait ? 'Entering…' : 'Enter Match'} (${left()})`; pop.bar.style.width = `${Math.min(100, Math.max(0, (s.found.until - Date.now()) / ENTER * 100))}%`;
  }
  const dropPop = () => { if (pop) pop.root.remove(); pop = null; };
  // Once per opponent, in one page of this browser: the one in view, or else any that may.
  let rung = null;
  function ring() {
    const id = s.found.id; if (rung === id) return; rung = id; const name = s.found.name; if (!document.hidden) pvp.put('shown', id);
    setTimeout(() => {
      if (pvp.get('rung') !== id) { pvp.put('rung', id); playSound().catch(() => { if (pvp.get('rung') === id) pvp.put('rung', null); }); }   // (a page nobody has clicked on isn't allowed to: another one tries)
      if (document.hidden && pvp.get('shown') !== id && pvp.get('told') !== id && window.Notification && Notification.permission === 'granted') {
        pvp.put('told', id); try { const n = new Notification(NAME, { body: `Opponent found: ${name}`, icon: '/images/favicon.ico' }); n.onclick = () => { window.focus(); n.close(); }; setTimeout(() => n.close(), ENTER); } catch (e) { /* not on this device */ }
      }
    }, document.hidden ? 400 + Math.random() * 400 : 0);
  }
  let blink = null;
  function title(on) {
    if (!on) { if (blink) { clearInterval(blink.timer); document.title = blink.was; blink = null; } return; } if (blink) return;
    let lit = false; blink = { was: document.title, timer: setInterval(() => { lit = !lit; document.title = lit ? 'Opponent found!' : blink.was; }, 600) };
  }

  // ---- what to show now ----
  function draw() {
    drawPlay(); if (!s) { dropPop(); dropPill(); title(false); if (toast && !toast.key.startsWith('end')) dropToast(); return; }
    const found = !!s.found && (s.phase === 'found' || s.phase === 'wait'); title(found && s.phase === 'found'); if (found) ring();
    if (found && !messageOnly()) { dropToast(); dropPill(); showPop(); return; } dropPop();
    if (found) {
      dropPill(); const wait = s.phase === 'wait'; const t = showToast(wait ? 'wait' : 'found', { found: true, buttons: wait ? [['Leave', pvp.leave]] : [['Enter Match', pvp.enter, true], ['Leave', pvp.leave]] });
      words(t, 'Opponent found!', wait ? `Waiting for ${s.found.name}: ${left()} seconds` : `${s.found.name} ${s.found.them ? 'has entered' : 'is waiting'}: ${left()} seconds`); return;
    }
    if (onGame && s.phase === 'busy') { dropToast(); dropPill(); return; }   // (it's in nobody's way there)
    const near = s.phase === 'search' && s.near > 0 && pvp.get('waited') !== s.near ? s.near : 0;
    if (!near && (compactPage ? !grown : !!pvp.get('small'))) { dropToast(); showPill(); return; } dropPill();
    if (near) {
      const t = showToast(`near${near}`, { spin: true, buttons: [[`Allow ${near}`, () => pvp.allow(near)], ['Keep waiting', () => { pvp.put('waited', near); draw(); }]] });
      words(t, `Someone is searching, but their deck has ${near} card${near === 1 ? '' : 's'} from your Blacklist.`); return;
    }
    if (s.phase === 'busy') { words(showToast('busy', { buttons: [['Stop', pvp.stop], ['Shrink', () => small(true)]] }), s.queued ? 'Paused while you\'re in Undercards\' own queue.' : 'Paused until your match is over.'); return; }
    if (changed) { words(showToast('changed', { spin: true, buttons: [['Use the new one', () => again()], ['Stop', pvp.stop]] }), 'Searching for opponent…', 'With your deck as it was before.'); return; }
    const t = showToast('search', { spin: true, buttons: [['Stop', pvp.stop], ['Shrink', () => small(true)]] });
    if (s.phase === 'offline') words(t, 'Connection lost. Reconnecting…'); else if (back.name && Date.now() - back.at < 25000) words(t, `${back.name} didn't enter.`, `You're first in line again: ${waited()}`);
    else words(t, 'Searching for opponent…', s.old && others() ? `Someone has a newer Wizascript: update to meet them. ${waited()}` : `${waited()} with ${s.deck}`);
  }
  // It's over, and not because you stopped it.
  const ENDS = { late: 'You didn\'t enter, so the search has ended.', away: 'Search stopped: you were away.', gone: 'The search has ended: the connection was lost.', replaced: 'You\'re searching on another device now.', paused: `${NAME} is turned off for now.` };
  function ended(why) {
    if (!ENDS[why]) return; const close = ['Close', () => dropToast()];
    words(showToast(`end-${why}`, { buttons: ['replaced', 'paused'].includes(why) ? [close] : [['Search again', () => again()], close] }), ENDS[why]);
  }
  const say = (text) => plugin.toast({ title: NAME, text: String(text).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]), className: 'dismissable' });
  let starting = false;
  async function again() { if (starting) return; starting = true; try { await pvp.again(); getReady(true); } catch (e) { if (e && e.code === 'not_linked') openLink(); else say(errorText(e)); } finally { starting = false; } }

  // ---- the window ----
  const primary = (label, action, id) => ({ id, label, cssClass: 'btn-primary', action }); const cancel = primary('Cancel', (d) => d.close());
  let open = null;   // the open window: { ref, draw() }
  const dialog = (box, buttons, draw = () => {}) => { style(); const it = { draw }; it.ref = W.BootstrapDialog.show({ title: NAME, message: () => W.jQuery(box), buttons, onhidden: () => { if (open === it) open = null; } }); open = it; return it; };
  function openWindow(problem = '') {
    if (open) return; if (!hasInstall()) { openLink(); return; }
    getReady(true); const black = readBlacklist().size; const now = pvp.running();
    const deck = el('select', { id: 'wz-pvp-deck', class: 'form-control', style: FIELD }, el('option', {}, 'Reading your decks…')); deck.disabled = true; const err = el('p', { class: 'wz-pvp-err' }, problem); const line = el('p', { class: 'wz-pvp-count' });
    const allow = el('select', { id: 'wz-pvp-allow', class: 'form-control', style: FIELD }, ...ALLOWED.map((n) => el('option', { value: n }, n === 0 ? 'None' : n === 99 ? 'Any number' : String(n)))); allow.value = String(lastAllow());
    const link = el('span', { class: 'wz-pvp-black' }, 'Your Blacklist: ', openBlacklist ? el('a', { href: '#' }, `${black} card${black === 1 ? '' : 's'}`) : `${black} card${black === 1 ? '' : 's'}`);
    const box = el('div', { class: 'wz-pvp-window' }, el('p', {}, 'Deck : '), deck, black ? el('p', {}, 'Cards from your Blacklist they may have : ') : null, black ? allow : null, black ? link : null, line, err);
    fillDecks(W, deck, [], true).then((n) => { deck.disabled = !n; if (!n) { deck.replaceChildren(el('option', {}, 'No deck')); err.textContent = 'You have no finished deck to play with.'; } });
    refreshAccount().then((a) => { if (a && !a.account && open === it) openLink(); }).catch(() => { /* searching says so */ });
    const go = async (d) => {
      if (deck.disabled || starting) return; starting = true; err.style.color = '#aaa'; err.textContent = 'Please wait…';
      try { await pvp.start(deck.value, black ? Number(allow.value) : lastAllow()); d.close(); } catch (e) { err.style.color = ''; if (e && e.code === 'not_linked') openLink(); else err.textContent = errorText(e); } finally { starting = false; }
    };
    const it = dialog(box, now ? [primary('Search with this deck', go, 'wz-pvp-go'), primary('Stop searching', (d) => { pvp.stop(); d.close(); }, 'wz-pvp-stop'), primary('Close', (d) => d.close())] : [primary('Find an opponent', go, 'wz-pvp-go'), cancel], () => {
      const n = s ? others() : count; const text = s ? `Searching for ${waited()}.${n ? ` ${n} other player${n === 1 ? ' is' : 's are'} searching too.` : ''}` : n === null ? '' : n ? `${players(n)} ${n === 1 ? 'is' : 'are'} searching.` : 'Nobody is searching right now. You can do other things while you wait.';
      if (line.textContent !== text) line.textContent = text;
    }); it.draw();
    link.addEventListener('click', (ev) => { if (ev.target.tagName !== 'A') return; ev.preventDefault(); it.ref.close(); openBlacklist(); });
  }
  // Once: who you are. The same way as "Undercards Account" in the settings (core/account.js), without the detour.
  function openLink() {
    if (open) open.ref.close(); const err = el('p', { class: 'wz-pvp-err' }); const box = el('div', { class: 'wz-pvp-window' },
      el('p', {}, 'Link your Undercards account first, so both players know who they\'re up against. You only do this once.'), el('p', {}, '1. Press Link my account. The chat opens with a line typed in.'), el('p', {}, '2. Press Enter to send it. This goes on by itself.'),
      el('p', { style: 'margin-top:12px' }, el('small', {}, 'Your account name, its Undercards id and this device are kept on the Wizascript server. ', el('a', { href: PRIVACY_URL, target: '_blank', rel: 'noopener' }, 'Privacy'))), err);
    let busy = false;
    dialog(box, [primary('Link my account', async (d) => {
      if (busy) return; busy = true; err.style.color = '#aaa'; err.textContent = 'Please wait…';
      try {
        const { line } = await linkStart(); watchForLink((r) => { if (r.account) { say(`Linked as ${r.account}.`); if (onPlay) openWindow(); } else say(r.error === 'cooldown' ? 'This install switched accounts less than a day ago. Try again later.' : 'Your account isn\'t linked yet: the line wasn\'t seen in the chat.'); });
        if (canOpenVoid()) { d.close(); openVoid(line); } else { err.style.color = '#fff'; err.replaceChildren('There\'s no chat on this page. Send this line in void (chat room 0) on another page: ', el('code', { style: 'user-select:all' }, line)); }
      } catch (e) { err.style.color = ''; err.textContent = errorText(e); } finally { busy = false; }
    }, 'wz-pvp-link'), cancel]);
  }

  // ---- the Play page ----
  const onPlay = matchesPage('/Play'); let button = null; let count = null; let stopCount = null;
  function drawPlay() {
    if (open) open.draw(); if (!button) return; const found = s && s.found; const text = !s ? (count ? `${count} searching` : '') : found ? 'Opponent found!' : s.phase === 'busy' ? 'Paused' : `Searching… ${waited()}`;
    if (button.line.textContent !== text) button.line.textContent = text; button.icon.classList.toggle('spin', !!s && !found); const tip = `${NAME}${text ? `: ${text}` : ''}`; if (button.root.title !== tip) button.root.title = tip;
  }
  function startPlay(row) {
    if (row.querySelector('.wz-pvp-play')) return; style(); if (getComputedStyle(row).position === 'static') row.style.position = 'relative';
    button = { icon: icon(46), line: el('small') }; button.root = el('button', { type: 'button', class: 'wz-pvp-play' }, button.icon, el('span', {}, el('b', {}, NAME), button.line)); button.root.addEventListener('click', (ev) => { ev.preventDefault(); openWindow(); });
    row.append(button.root); const place = () => placeButtons(row); place(); window.addEventListener('resize', place); window.addEventListener('load', place); setTimeout(place, 600); if (document.fonts && document.fonts.ready) document.fonts.ready.then(place);
    stopCount = searchCount((n) => { count = n; draw(); }); window.addEventListener('pagehide', () => stopCount()); draw(); if (askedFor('pvp')) openWindow(); if (askedFor('pvp-again')) again();   // (from Deltacards' first message, or after a match)
  }

  pvp.on((now, end) => { s = now; if (!s || !s.back) back.name = null; else if (back.name !== s.back) back = { name: s.back, at: Date.now() }; if (s && toast && toast.key.startsWith('end')) dropToast(); draw(); if (end) ended(end.why); });
  const look = () => { if (pvp.running()) pvp.changed().then((c) => { if (c !== changed) { changed = c; draw(); } }); else changed = false; };
  setInterval(() => { if (s) draw(); }, 500); setInterval(look, matchesPage('/Decks') ? 2500 : 15000); document.addEventListener('visibilitychange', () => { if (!document.hidden) { if (s) draw(); look(); } });
  pvp.on(look); pvp.begin(plugin); if (onPlay) whenRow(startPlay);
  return { stop: pvp.stop };

  // The game's own sound for a found match (/js/play.js), as loud as UnderScript is set to.
  async function playSound() {
    let v = null; try { v = localStorage.getItem('underscript.volume.gameFound'); } catch (e) { /* the usual */ } const volume = v !== null && Number(v) >= 0 && Number(v) <= 1 ? Number(v) : 0.3; if (!volume) return;
    for (const file of ['rk_matchfound', 'dr5_matchfound']) { const a = new Audio(`/musics/${file}.ogg`); a.volume = volume; try { await a.play(); return; } catch (e) { if (e && e.name === 'NotAllowedError') throw e; } }   // (not there any more: the other one)
  }
}

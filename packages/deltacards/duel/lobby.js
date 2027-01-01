// packages/deltacards/duel/lobby.js (1.10.0)
//
// Deltacards game rooms on Undercards' own Custom page (/GamesList), next to the game's:
//   - our rooms are rows in the game's table (type DELTACARDS), live from the Wizascript server (Worker src/duel.js);
//   - Create game gets a Game Type: CUSTOM is the game's own dialog, untouched; DELTACARDS makes a room of ours;
//   - the waiting room looks like the game's ("Your game" / "Game room"), plus Ready for the one who joined.
// Nothing about our rooms goes to Undercards: a room made there would start a real match. When the host starts, both pages go
// to the match (/Spectate?wzDuel=<room>, boss-mode/runtime.js). Names from other players only ever go in as text.
import { getReady } from '../../boss-mode/ahead.js';
import { hasInstall, server } from '../../core/account.js';
import { showCards } from './cards.js';
import { noteFriends } from './watch.js';
import { bossChoices, bossLabel, isBoss } from './bosses.js';
import { NOT_LINKED, bundleFor, connectRoom, deckLabel, duelUrl, errorText, fillDecks, forgetSeat, joinMatch, myLook, openMatch, rememberDeck } from './net.js';

const TYPE = 'DELTACARDS'; const TYPE_KEY = 'underscript.plugin.Wizascript.deltacards.duel.type'; const RETRY = [2000, 5000, 15000, 30000, 60000];
const ALT = 'Random effects can make gallery cards'; const ALT_NOTE = 'Except cards on either player\'s Blacklist. Off: only the game\'s own cards';
const WATCH = 'Others can watch'; const WATCH_NOTE = 'A setting on Wizascript\'s Deltacards tab. Both players have to allow it.';
// a room is always called after its host (the user, 2026-12-31: nobody writes room names)
const roomName = (host) => `${host}'s room`;
const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) if (v !== false && v != null) n.setAttribute(k, v === true ? '' : v); for (const c of kids) if (c != null) n.append(c); return n; };

export function startLobby(W) {
  const table = document.getElementById('games'); const lobby = document.getElementById('state1'); if (!table || !lobby) return;
  // the game's own words, in the player's language
  const t = (key, english) => { try { const x = W.jQuery.i18n(key); return x && x !== key ? String(x) : english; } catch (e) { return english; } };
  let games = []; let mine = null;   // mine: the room you're in

  // ---- the list ----
  function row(g) {
    const join = el('a', { href: '#' }, t('lobby-join-game', 'Join Game'));
    join.addEventListener('click', (ev) => { ev.preventDefault(); askJoin(g); });
    return el('tr', { class: 'wz-duel-row', 'data-room': g.id }, ...[roomName(g.owner), isBoss(g.boss) ? el('span', {}, TYPE, el('br'), 'vs ', bossLabel(g.boss)) : TYPE, g.owner, `${g.n}/2`, g.locked ? t('lobby-yes', 'YES') : t('lobby-no', 'NO'), join].map((x) => el('td', {}, x)));
  }
  // The page empties its table each time its own list changes, so our rows go back in (after the game's).
  function draw() {
    const rows = [...table.querySelectorAll('tr')]; const last = rows[rows.length - 1]; const ours = rows.filter((r) => r.classList.contains('wz-duel-row'));
    const sign = JSON.stringify(games); if (ours.length === games.length && table.dataset.wzRooms === sign && (!ours.length || last === ours[ours.length - 1])) return;
    for (const r of ours) r.remove(); table.dataset.wzRooms = sign;
    const left = [...table.querySelectorAll('tr')]; if (left.length) left[left.length - 1].after(...games.map(row));
  }
  new MutationObserver(draw).observe(table, { childList: true, subtree: true });

  let ws = null; let tries = 0;
  async function listen() {
    let base = ''; try { base = (await server()).replace(/\/+$/, '').replace(/^http/, 'ws'); } catch (e) { /* tried again below */ }
    const again = () => { games = []; draw(); setTimeout(listen, RETRY[Math.min(tries++, RETRY.length - 1)]); };
    if (!base) { again(); return; }
    ws = new WebSocket(`${base}/v1/duel/lobby`); let paused = false; const ping = setInterval(() => { if (ws.readyState === 1) ws.send('ping'); }, 30000);
    ws.onopen = () => { tries = 0; };
    ws.onmessage = (ev) => { if (ev.data === 'pong') return; let m; try { m = JSON.parse(ev.data); } catch (e) { return; } if (m.t === 'stop') { paused = true; ws.close(); return; } if (m.t === 'games' && Array.isArray(m.games)) { games = m.games.filter((g) => g && /^[0-9a-f]{64}$/.test(g.id)); draw(); } };
    ws.onclose = (ev) => { clearInterval(ping); paused = paused || ev.code === 4503; if (paused) tries = RETRY.length; again(); };
  }
  listen();
  // Refresh games: the page asks the game for its rooms; we ask for ours.
  lobby.addEventListener('click', (ev) => { if (ev.target.closest && ev.target.closest('.btn, button, input[type=button]') && ws && ws.readyState === 1) ws.send('list'); });

  // ---- dialogs ----
  const primary = (label, action, id) => ({ id, label, cssClass: 'btn-primary', action });
  const info = (text) => W.BootstrapDialog.show({ title: t('dialog-information', 'Information'), message: text, buttons: [primary(t('dialog-ok', 'Ok'), (d) => d.close())] });
  const FIELD = 'background-color:#000;color:#fff'; const checkbox = (id, on) => { const c = el('input', { type: 'checkbox', id, style: 'margin:0 8px 0 0;vertical-align:-2px' }); c.checked = on; return c; };
  // host: when joining, the host's boss, or null when they play a deck (then you do too)
  function deckPicker(id, host) {
    const sel = el('select', { id, class: 'form-control', style: FIELD }, el('option', {}, 'Reading your decks…')); sel.disabled = true;
    const err = el('p', { class: 'wz-duel-err', style: 'color:#ff5b5b;margin:10px 0 0;min-height:1.4em' }, hasInstall() ? '' : NOT_LINKED);
    fillDecks(W, sel, bossChoices(host)).then((n) => { sel.disabled = !n; if (!n) { sel.append(el('option', {}, 'No finished deck')); err.textContent = 'You have no finished deck.'; } });
    return { sel, err };
  }
  let busy = false;
  // Runs one request at a time; an error stays in the open dialog. -> true when it worked
  async function run(err, fn) {
    if (busy) return false; busy = true; err.style.color = '#aaa'; err.textContent = 'Please wait…';
    try { await fn(); err.textContent = ''; return true; } catch (e) { err.style.color = '#ff5b5b'; err.textContent = errorText(e); return false; } finally { busy = false; }
  }

  // Create game: the game's own dialog gets a Game Type. While that says CUSTOM, nothing about it changes.
  function dress(modal) {
    const name = modal.querySelector('#name'); const pass = modal.querySelector('#password'); const foot = modal.querySelector('.modal-footer');
    if (!name || !pass || !foot || modal.querySelector('#wz-duel-type')) return !!name;
    const type = el('select', { id: 'wz-duel-type', class: 'form-control', style: FIELD }, el('option', { value: 'CUSTOM' }, 'CUSTOM'), el('option', { value: TYPE }, TYPE));
    try { if (localStorage.getItem(TYPE_KEY) === TYPE) type.value = TYPE; } catch (e) { /* no storage */ }
    // the game's own name field (its label, the box, the line break after it): only for the game's own rooms
    const named = [name.previousElementSibling, name, name.nextElementSibling].filter((n) => n && (n === name || /^(P|BR|LABEL)$/.test(n.tagName)));
    let deck = null; const alt = checkbox('wz-duel-alt', true); const more = el('div', { id: 'wz-duel-more' });
    const show = () => {
      if (type.value === TYPE && !deck) { deck = deckPicker('wz-duel-deck'); more.append(el('br'), el('p', {}, 'Deck : '), deck.sel, el('label', { style: 'font-weight:normal;margin:14px 0 0', title: ALT_NOTE }, alt, ALT), deck.err); }
      const ours = type.value === TYPE; more.style.display = ours ? '' : 'none'; for (const n of named) n.style.display = ours ? 'none' : '';
    };
    type.addEventListener('change', () => { try { localStorage.setItem(TYPE_KEY, type.value); } catch (e) { /* no storage */ } show(); });
    const first = name.previousElementSibling || name; first.before(el('p', {}, `${t('lobby-game-type', 'Game Type')} : `), type, el('br')); pass.after(more); show();
    // The dialog's first button makes the room. Ours is caught before the game's own handler sees the click.
    foot.addEventListener('click', async (ev) => {
      const buttons = [...foot.querySelectorAll('button')]; if (type.value !== TYPE || !buttons[0] || !buttons[0].contains(ev.target)) return;
      ev.preventDefault(); ev.stopImmediatePropagation(); 
      if (deck.sel.disabled) return;
      const ok = await run(deck.err, async () => { const ref = deck.sel.value; const r = await openMatch(W, await bundleFor(W, ref), myLook(W), alt.checked, true, pass.value); rememberDeck(ref); enter(r.room, r.token, 0, deckLabel(deck.sel)); });
      if (ok && buttons[1]) buttons[1].click();
    }, true);
    return true;
  }
  new MutationObserver((list) => {
    for (const r of list) for (const n of r.addedNodes) if (n.nodeType === 1 && n.classList.contains('modal')) { let k = 0; const look = () => { if (!dress(n) && n.isConnected && ++k < 20) setTimeout(look, 25); }; look(); }
  }).observe(document.body, { childList: true });

  function askJoin(g) {
    if (mine) return; getReady(true); const boss = isBoss(g.boss) ? g.boss : null; const deck = deckPicker('wz-duel-join-deck', boss); const pass = g.locked ? el('input', { type: 'password', id: 'wz-duel-pass', class: 'form-control', autocomplete: 'off', style: FIELD }) : null;
    const box = el('div', {}, boss && el('p', { class: 'wz-duel-vs' }, 'You\'ll fight : ', bossLabel(boss)), el('p', {}, 'Deck : '), deck.sel, pass && el('br'), pass && el('p', {}, `${t('lobby-game-password', 'Password')} : `), pass, deck.err);
    W.BootstrapDialog.show({ title: t('lobby-join-game', 'Join Game'), message: () => W.jQuery(box), buttons: [
      primary(t('lobby-join-game', 'Join Game'), async (d) => {
        if (deck.sel.disabled) return; if (pass && !pass.value) { pass.focus(); return; }
        if (await run(deck.err, async () => { const ref = deck.sel.value; const r = await joinMatch(W, g.id, await bundleFor(W, ref), myLook(W), pass && pass.value); rememberDeck(ref); enter(r.room, r.token, 1, deckLabel(deck.sel)); })) d.close();
      }, 'wz-duel-join'), primary(t('dialog-cancel', 'Cancel'), (d) => d.close())] });
  }

  // ---- the waiting room ----
  const isFriend = (name) => { const low = String(name).toLowerCase(); return (Array.isArray(W.selfFriends) ? W.selfFriends : []).some((f) => f && [f.username, f.name].some((x) => String(x || '').toLowerCase() === low)); };
  function enter(room, token, seat, deck) {
    noteFriends(W);   // (who may see your hand, if the match can be watched)
    getReady(true);
    const line = (label, ...x) => el('p', {}, `${label} : `, ...x); const btn = (id, label) => el('button', { type: 'button', id, class: 'btn btn-primary', style: 'margin-right:8px' }, label);
    const ui = { name: el('span', { class: 'gameName' }), alt: el('span'), watch: el('span'), boss: el('p', { style: 'display:none' }), opp: el('span', { class: 'opponent' }), cards: el('p', { style: 'display:none' }), note: el('p', { id: 'wz-duel-note', style: 'color:#aaa;min-height:1.4em' }) };
    const start = btn('wz-duel-start', t('lobby-start-game', 'Start game')); const ready = btn('wz-duel-ready', 'Ready'); const cancel = btn('wz-duel-cancel', t('lobby-cancel', 'Cancel'));
    const friends = checkbox('wz-duel-friends', false); try { friends.checked = /^(1|true)$/.test(localStorage.getItem('underscript.custom.friendsOnly') || ''); } catch (e) { /* no storage */ }
    // the page's own heading, so it looks the same
    const model = document.querySelector('#state2 h1, #state2 h2, #state2 h3'); const head = el(model ? model.tagName : 'h2', { class: model ? model.className : null }, seat ? t('lobby-game-room', 'Game room') : t('lobby-your-game', 'Your game'));
    const box = el('div', { id: 'wz-duel-room' }, head, line(t('lobby-game-name', 'Game name'), ui.name), line(t('lobby-game-type', 'Game Type'), TYPE), line('Deck', deck),
      el('p', { title: ALT_NOTE }, `${ALT} : `, ui.alt), el('p', { title: WATCH_NOTE }, `${WATCH} : `, ui.watch), line(t('lobby-opponent', 'Opponent'), ui.opp), ui.boss, ui.cards, seat ? null : el('p', {}, el('label', { style: 'font-weight:normal;margin:0' }, friends, 'Friends only')), ui.note, seat ? ready : start, cancel);
    lobby.style.display = 'none'; lobby.after(box);
    // the opponent's own cards, to read before Ready
    const see = el('a', { href: '#', id: 'wz-duel-see', title: 'Cards they made themselves. Not their deck.' }); let shown = null; see.addEventListener('click', (ev) => { ev.preventDefault(); net.send({ t: 'cards' }); });
    const hideCards = () => { if (shown) shown.close(); shown = null; };
    let now = null; let going = false; let blink = null; const title = document.title;
    const calm = () => { clearInterval(blink); blink = null; document.title = title; };
    // as on the game's own page: a sound and a blinking title when somebody comes in (or, for the host, is ready)
    const call = (text) => { calm(); let on = false; blink = setInterval(() => { on = !on; document.title = on ? text : title; }, 500); try { new Audio('/sounds/playerJoined.wav').play().catch(() => {}); } catch (e) { /* no sound */ } };
    const net = connectRoom({ WebSocket, room, token, on });
    function leave(why) {
      if (mine !== leave) return; mine = null; calm(); hideCards(); net.send({ t: 'leave' }); net.stop(); forgetSeat(room); box.remove(); lobby.style.display = ''; window.removeEventListener('pagehide', bye); if (why) info(why);
    }
    const bye = () => { if (!going) net.send({ t: 'leave' }); };   // closing or leaving the page leaves the room
    mine = leave; window.addEventListener('pagehide', bye);
    function fill(r) {
      const had = now && now.names[1]; const was = now && now.ready; now = r; const other = r.names[1 - seat]; const ours = !!r.ready;
      ui.name.textContent = roomName(r.names[0]); ui.alt.textContent = r.altgen ? t('lobby-yes', 'YES') : t('lobby-no', 'NO'); ui.watch.textContent = r.watch ? t('lobby-yes', 'YES') : t('lobby-no', 'NO'); ui.opp.replaceChildren(other || ''); const own = (other && r.own && r.own[1 - seat]) || 0; if (had !== r.names[1] && !seat) hideCards();
      ui.cards.style.display = other ? '' : 'none'; see.textContent = `See ${own === 1 ? 'it' : 'them'} (${own})`; ui.cards.replaceChildren('Their own cards : ', own ? see : t('lobby-no', 'NO'));
      const foe = other && (r.bosses || [])[1 - seat]; ui.boss.style.display = isBoss(foe) ? '' : 'none'; ui.boss.replaceChildren('They play as : ', isBoss(foe) ? bossLabel(foe) : '');
      if (!seat && other) {
        const x = el('span', { id: 'wz-duel-ban', class: 'glyphicon glyphicon-remove red pointer', style: 'vertical-align:middle;margin-left:8px', title: 'Ban from this room' }); x.addEventListener('click', () => net.send({ t: 'ban' })); ui.opp.append(x);
        if (had !== other) { if (friends.checked && !isFriend(other)) { net.send({ t: 'ban' }); return; } call('PLAYER JOINED'); }
        if (ours && !was) call('GAME READY');
      }
      if (!seat && !other) calm(); if (!seat && !ours && was) calm();
      start.disabled = !ours; ready.textContent = ours ? 'Not ready' : 'Ready';
      ui.note.textContent = seat ? (ours ? 'Waiting for the host to start.' : 'Press Ready when you want to play.') : !other ? 'Waiting for an opponent…' : ours ? `${other} is ready.` : `Waiting for ${other} to be ready…`;
    }
    function on(m) {
      if (m.t === 'hi' && m.room) fill(m.room); else if (m.t === 'room') fill(m.room); else if (m.t === 'cards') { hideCards(); if (Array.isArray(m.cards) && m.cards.length) shown = showCards(W, { room, token, name: m.name, cards: m.cards }); }
      else if (m.t === 'start' || (m.t === 'hi' && !m.room)) { if (going) return; going = true; calm(); net.stop(); location.href = duelUrl(room); }   // (started while our connection was down: the seat is still ours)
      else if (m.t === 'line') { if (!m.up) ui.note.textContent = 'Connection lost. Reconnecting…'; } else if (m.t === 'stop') leave(m.why === 'banned' ? t('lobby-banned', 'You have been banned from this game room.') : m.why === 'paused' ? 'Deltacards multiplayer is paused for now.' : m.why === 'owner' ? 'This game room was closed by the Wizascript team.' : m.why === 'closed' ? (seat ? 'The host closed this game room.' : 'This game room was closed.') : 'You are no longer in this game room.');
    }
    friends.addEventListener('change', () => { if (friends.checked && now && now.names[1] && !isFriend(now.names[1])) net.send({ t: 'ban' }); });
    ready.addEventListener('click', () => net.send({ t: 'rdy', on: !(now && now.ready) })); start.addEventListener('click', () => net.send({ t: 'begin' })); cancel.addEventListener('click', () => leave()); start.disabled = true;
  }
}

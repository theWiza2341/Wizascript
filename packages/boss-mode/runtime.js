// packages/boss-mode/runtime.js
//
// The match side of Boss Mode: runs on /Spectate?wzBoss=<boss>&mode=<normal|badtime>&wzDeck=<SOUL>.
// (Not "deck=": UnderScript reads ?deck= as a deck code to import and errors on this page.)
// Ported from the private dev companion script (claude/tools/boss-dev.user.js, 0.26.x); see
// claude/boss-mode-devlog.md for how each piece came about.
//
// It must run at document-start: game.js opens its /game socket at the page's `load` event, and that
// socket has to be our FakeSocket. Wizascript's main bundle waits for DOMContentLoaded; this part is
// started early by early.js (build.js runs Wizascript at document-start since 1.9.0).
//
// Engine: Deltacards by rashidsh (GPL-3.0, https://github.com/rashidsh/deltacards), loaded at one
// commit from rashidsh's own repo into Pyodide (Python in WebAssembly, from jsDelivr). Nothing of it is
// bundled in Wizascript; the boss rules (py/*.py) are Deltacards content files run as runtime patches.

import SETUP_PY from './py/setup.py';
import MATCH_PY from './py/match.py';
import DUEL_PY from './py/duel.py'; // 1.10.0: matches between two players
import { engineFiles, findEngine } from '../deltacards/engine.js';
import { BLANK_PNG, PYTHON, START, coreOf, forgetSaved, galleryFolder, makeSaved, ourFiles, peekSaved, poolOf, readSaved, startSaved, switchedOff } from './saved-engine.js';
import { noteTry, takeTry } from '../deltacards/submit.js';
import SANS_PY from './py/sans.py';
import ASGORE_PY from './py/asgore.py';
import TORIEL_PY from './py/toriel.py';
import JEVIL_PY from './py/jevil.py';
import MUFFET_PY from './py/muffet.py';
import OMEGA_PY from './py/omega.py';
import GALLERY_PY from './py/gallery.py';
import WZ_IR_EXT_PY from './py/wz_ir_ext.py';
import WIZA_AVATAR from './assets/wiza-avatar.png';
import WIZA_PROFILE from './assets/wiza-profile.png';
import BALANCE_ICON from './assets/balance-icon.png';
import WZ_COUNTER_ICON from './assets/wz-counter-icon.png'; // 1.10.0: DC Editor card counters
import { bossById } from './bosses.js';
import { createPacer } from './pace.js';
import { POOL_SRC, SOUL_KEY, blendNames, cleanDef, dropSoulNames, isPoolId, isReady, isSoul, nearestSoul, neededRecords, numericId, poolSouls, poolThemes, themeName, galleryThemes, readPool, readSouls, reading, soulColor, soulCss, soulId, soulKey, soulSprites } from '../deltacards/content.js';
import { asPosted, deckCheck, galleryIndex, galleryPictures, poolEdits, poolPicture, poolSoulPictures, randomList, readAll, readRandom, settleNames } from '../deltacards/collection.js';
import { isGalleryPicture } from '../deltacards/pictures.js';
import { canHaveTheme, isTheme, playHosted, playInMatch, themeBlob } from '../deltacards/theme.js';
import { cardTextFormatter } from '../deltacards/card-text.js';
import { openDeck, readMine } from '../deltacards/decks/store.js';
import { HIDDEN_ART, getPictures, pictureOf, picturesShown, showPictures } from '../deltacards/duel/pictures.js';
import { createDuelWatch } from '../deltacards/duel/watch.js';
import { createFaced } from '../deltacards/duel/faced.js';
import { hookKeywords, keywordKey } from '../deltacards/keywords.js';
import { hookTribes, loadTribeTexts, readTribes, tribeCodes } from '../deltacards/tribes.js';
import { askFor } from '../deltacards/ask.js';
import { NOT_LINKED, brokePromise, bundleFor, connectRoom, dropMatch, duelUrl, engineDeck, errorText, fillDecks, flip, isRoom, joinMatch, keepMatch, runningMatch, mergeBundles, myLook, openMatch, rememberDeck, seatToken, usesPool, withGalleryCards } from '../deltacards/duel/net.js';
import { bossDress } from '../deltacards/duel/bosses.js';
import { hasInstall } from '../core/account.js';
import { BOSS_LOOK, BOSS_SOULS, DEFAULT_ART_BASE, hiddenBossArtifacts, oneTheme, resolveCustomLook, spectateLink, stripBossArtifacts } from './look.js';
import { createWatchHost } from './watch-host.js';
import { createArtSwap, MISSING_GIF } from './art-swap.js';
import { enchantLook, enchantPicture } from '../deltacards/enchant-look.js';
import { readSelfLook } from '../core/self-look.js';
import { takeOverSocket } from './late-socket.js';

const LS = 'underscript.plugin.Wizascript.';
const lsOn = (key) => { const v = localStorage.getItem(LS + key); return v === '1' || v === 'true'; };

export function startBossRuntime(W, { bossId, mode, deckRef, duelRoom = null, version }) {
  const deckSoul = deckRef ? deckRef.soul : '';
  const dcDeck = !!(deckRef && deckRef.dc);   // a Deltacards deck (1.10.0): its custom cards are loaded with it
  const VERSION = version;
  let engineId = '';   // which engine this page runs (deltacards/engine.js)
  const BOSS_FILES = { sans: SANS_PY, asgore: ASGORE_PY, toriel: TORIEL_PY, jevil: JEVIL_PY, muffet: MUFFET_PY, omega: OMEGA_PY, gallery: GALLERY_PY, gallerytest: GALLERY_PY };
  const STORE = 'wzBossDev.'; // console-only overrides (e.g. wzBossDev.waits), as in the dev build
  const boss = duelRoom ? { id: 'duel', name: 'Deltacards Match' } : bossById(bossId);
  // A secret boss's shown name can come from the page that sent you here (secret.js), never from the URL.
  const bossName = boss ? boss.name : 'Boss';
  const isGallery = bossId === 'gallery' || bossId === 'gallerytest';
  // Boss Mode tab settings (read straight from storage: this runs before UnderScript/Wizascript start).
  const animationsOff = lsOn('bossMode.disableAnimations');
  const originalPacing = lsOn('bossMode.originalPacing');
  const omegaDebug = lsOn('bossMode.omegaDebug');
  const lobotomized = lsOn('bossMode.lobotomizeCpus');   // bosses use Deltacards' own random AI

  const t0 = performance.now();
  const log = [];
  const note = (what, data) => {
    const entry = { t: Math.round(performance.now() - t0), what };
    if (data !== undefined) entry.data = data;
    log.push(entry);
    if (api.debug || /error|fail/i.test(what)) console.log('[Wizascript Boss Mode]', what, data !== undefined ? data : '');
  };

  const api = {
    version: VERSION, log, debug: false,
    status: () => ({ stage, engine: engineId, engineReady, started, socketOpen: !!(fake && fake.readyState === 1) }),
  };
  // Console/dev only, and only in the card test (never against a boss or another player): run Python in this match's engine.
  if (bossId === 'gallerytest') api.python = (code) => (py ? py.runPython(String(code)) : undefined);
  W.wzBoss = api;

  let stage = 'starting';
  let engineReady = false;
  let started = false;
  let py = null;
  let fake = null;
  let implemented = null; // Set of card ids with an implementation
  let customView = null;  // Deltacards' frontend view of the boss content in this match
  const customJingles = new Set(); // jingle names of Wizascript's own Legendary/DT cards (no file on UC's server)
  const customThemes = new Map(); // jingle name -> the theme of one of the player's own Legendary/DT cards (blob: address), or an approved one of the gallery's ({ url })
  const editorThemes = new Map(); // the same by card name, before the engine has named its cards
  const jingleKey = (n) => String(n).replace(/[\u200b-\u200d\u2060\ufeff]/g, '').trim().replace(/\s+/g, '_').toLowerCase();
  let myDeck = null;      // { soul, cardIds, artifactIds }
  let savedDeck = null;   // a Deltacards deck as saved (deltacards/decks/store.js openDeck), before the engine numbers its custom cards
  let gallery = null;     // everything the deck can use (collection.js readAll)
  const galleryIn = new Map(); // content id -> post-n (or ''), for the gallery cards with blocks that were loaded
  const galleryPics = new Map(); // picture id -> its address on the gallery
  let customIds = new Set();   // engine ids of that deck's custom cards
  const editorNames = {};   // content id → name, of all the player's own cards

  // ---------- fake game server socket ----------

  const RealWebSocket = W.WebSocket;
  const outbox = []; // game.js → engine, held until the match starts
  const stats = { in: {}, out: {}, audio: [], times: {}, result: null, endedAt: null, seq: [], jingles: [] };
  const SEQ_SKIP = new Set(['getBattleLog', 'getPlayersStats', 'getUpdateSlot', 'getUpdateSoul', 'getUpdateDustpile', 'getTurn']);
  function seqPush(action, text) {
    if (SEQ_SKIP.has(action)) return;
    const m = /"waitTime"\s*:\s*([0-9.]+)/.exec(text);
    let extra = '';
    if (action === 'getMonsterPlayed' || action === 'getSpellPlayed') {
      const r = /\\"rarity\\"\s*:\s*\\"([A-Z]+)\\"/.exec(text), n = /\\"name\\"\s*:\s*\\"([^\\]+)\\"/.exec(text);
      if (r && (r[1] === 'LEGENDARY' || r[1] === 'DETERMINATION')) { extra = ` [${r[1]} ${n ? n[1] : '?'}]`; stats.jingles.push(n ? n[1] : '?'); }
    }
    stats.seq.push(action + (m ? ':' + Number(m[1]) : '') + extra);
    if (stats.seq.length > 600) stats.seq.shift();
  }
  function actionOf(text) {
    const m = /"action"\s*:\s*"([^"]+)"/.exec(text.slice(0, 80));
    return m ? m[1] : '?';
  }

  // ---------- match look (STORY mode has no background/music of its own for us) ----------

  // Each boss's look and the custom background/music check: look.js (shared with watch-view.js, 1.9.2).
  // Custom files found at match start: { background: url | null, music: url | null }.
  let customLook = { background: null, music: null };
  // One theme per match. game.js picks a random one while it reads `connect` and starts it; ours came right after it, so
  // two were asked for, and a browser that lets no sound out before the first click could start with one and change to the
  // other at that click (the mulligan). So the page's own call already plays ours (oneTheme, look.js).
  const CUSTOM_THEME = 'wz:custom-theme';
  let picked = null;   // this match's { bg, music }
  function pickLook() {
    if (picked) return picked;
    const look = bossLook || (duelBoss() && BOSS_LOOK[duelBoss().id]); const bg = look && look.background != null ? look.background : 1 + Math.floor(Math.random() * 85);
    picked = { bg, music: customLook.music ? CUSTOM_THEME : look && look.music != null ? look.music : bg };
    picked.theme = oneTheme(W, picked.music, customLook.music, note);
    return picked;
  }
  // End screen: "Play again" (this fight) and UC's usual "Return Home" next to it. Plain DOM, separate from the
  // look, so nothing here can stop the background or music from being set.
  function setEndLinks() {
    try {
      for (const again of document.querySelectorAll('.returnLink:not(.wzReturnHome)')) {
        const pvp = duelRoom && duel && duel.pvp();   // (Deltacards PvP: the same search again)
        again.textContent = pvp ? 'Search again' : duelRoom ? 'Return to Lobby' : 'Play again'; again.onclick = pvp ? (ev) => { ev.preventDefault(); askFor('pvp-again', '/Play'); } : null;
        again.setAttribute('href', pvp ? '/Play' : duelRoom ? '/GamesList' : location.pathname + location.search);
        let home = again.nextElementSibling;
        if (home && (home.tagName === 'BR' || home.classList.contains('wzReturnGap'))) home = home.nextElementSibling;
        if (!home || !home.classList.contains('wzReturnHome')) {
          home = again.cloneNode(false);
          home.classList.add('wzReturnHome');
          home.style.display = 'inline-block';
          again.after(home);
          // On its own line under "Play again", with a clear gap so the two don't read as one button.
          const gap = document.createElement('div');
          gap.className = 'wzReturnGap';
          gap.style.height = '22px';
          again.after(gap);
        }
        home.textContent = 'Return Home';
        home.setAttribute('href', '/');
      }
    } catch (e) { note('end links failed', String(e)); }
  }
  function hookJingles() {
    const orig = W.playJingle;
    if (typeof orig !== 'function' || orig.__wz) return;
    const wrapped = function (name) {
      const theme = customThemes.get(jingleKey(name));
      if (theme) { note('custom theme', String(name)); return (typeof theme === 'string' ? playInMatch : playHosted)(W, orig, this, arguments, theme); }
      if (customJingles.has(jingleKey(name)) || /^told_/.test(jingleKey(name))) { note('jingle skipped (no file)', String(name)); return; }
      return orig.apply(this, arguments);
    };
    wrapped.__wz = true;
    W.playJingle = wrapped;
  }
  let bossLook = null;
  let duelBosses = [null, null];   // two players: the boss each of them plays as, if any (duel/bosses.js)
  const duelBoss = () => duelBosses.find(Boolean) || null;   // (the host is one whenever the other player is)
  // Boss artifacts have no final art yet (user, 2026-12-03): they still run in the engine (effects, battle
  // log), but the page never draws them; their effects are spelled out in the soul's text instead.
  // game.js copes with an artifact effect whose icon isn't there (it just finds nothing to highlight).
  let hideBossArtifacts = false; // false, true (all) or a list of artifact ids
  function stripEnemyArtifacts(action, text) {
    stats.hiddenArtifactMsgs = (stats.hiddenArtifactMsgs || 0) + 1;
    return stripBossArtifacts(action, text, hideBossArtifacts);
  }
  // Put the boss's avatar and profile skin into the connect message before game.js reads it.
  function dressConnect(text) {
    if (!bossLook) return text;
    try {
      const m = JSON.parse(text);
      if (bossLook.avatar) m.enemyAvatar = JSON.stringify(bossLook.avatar);
      if (bossLook.profileSkin) m.enemyProfileSkin = JSON.stringify(bossLook.profileSkin);
      if (bossLook.fitSkin) fitEnemyLook(JSON.parse(m.enemy).id);
      return JSON.stringify(m);
    } catch { return text; }
  }

  // A custom profile skin of any size fills the enemy's name bar (stretched), and a pixel-art avatar
  // stays sharp. UC's own skins are drawn at their natural size.
  function fitEnemyLook(enemyId) {
    const st = document.createElement('style');
    st.id = 'wzb-fit-look';
    st.textContent = `#user${Number(enemyId)}{background-size:100% 100% !important;image-rendering:pixelated}#enemyAvatar{image-rendering:pixelated}`;
    (document.head || document.documentElement).append(st);
  }

  function applyMatchLook() {
    try {
      const $ = W.jQuery;
      // background: a number (1–85…) or a name (e.g. 'Fight3', a profile skin's image); music: a theme name
      // (/musics/themes/<music>.ogg), defaulting to the background's own theme (wz-look-review.js finds both).
      hookJingles();
      spectateLink(W, () => (duelRoom ? duel.link() : watch && watch.room() ? `${location.origin}/Spectate?wzWatch=${watch.room()}&side=player` : null));
      if (duelRoom && !duelBoss()) { setEndLinks(); return; }   // two players: the page's own random background and theme (or your profile skin's)
      const { bg, music, theme } = pickLook();
      if (waveCfg) hookBlackOut();
      W.numBackground = music; // game.js's own variable (its music toggle replays this theme)
      const bgUrl = customLook.background || `images/backgrounds/${bg}.png`;
      if ($) {
        // Custom backgrounds are centered (UC's own stay top-left), so a window that isn't 16:9 crops both sides evenly.
        lookBg = { css: `#000 url('${bgUrl}') no-repeat${customLook.background ? ' center' : ''}`, file: String(bgUrl).split('/').pop() };
        applyBackground();
        keepBackground();
      }
      if (!theme.played() && typeof W.playBackgroundMusic === 'function') W.playBackgroundMusic(music);
      note('match look', { background: customLook.background || bg, music: customLook.music || music });
      setEndLinks();
    } catch (e) { note('match look failed', String(e)); }
  }

  // ---------- sound trace (debug: why don't legendary themes play?) ----------

  function traceAudio() {
    const wrap = (obj, name, label) => {
      const fn = obj && obj[name];
      if (typeof fn !== 'function' || fn.__wzWrapped) return;
      const w = function (...args) {
        stats.audio.push({ t: Math.round(performance.now() - t0), call: label, arg: typeof args[0] === 'object' ? JSON.stringify(args[0]) : String(args[0]).slice(0, 80) });
        if (stats.audio.length > 300) stats.audio.shift();
        return fn.apply(this, args);
      };
      w.__wzWrapped = true;
      obj[name] = w;
    };
    wrap(window, 'playJingle', 'playJingle');
    wrap(window, 'playBackgroundMusic', 'playBackgroundMusic');
    wrap(window, 'playMusic', 'playMusic');
    if (W.UCAudio) {
      wrap(W.UCAudio, 'playTrack', 'UCAudio.playTrack');
      wrap(W.UCAudio, 'pauseTrack', 'UCAudio.pauseTrack');
    }
  }
  W.addEventListener('load', () => setTimeout(traceAudio, 0));

  class FakeSocket extends EventTarget {
    constructor(u) {
      super();
      this.url = String(u);
      this.protocol = ''; this.extensions = ''; this.binaryType = 'blob'; this.bufferedAmount = 0;
      this.readyState = 0;
      this.onopen = this.onmessage = this.onclose = this.onerror = null;
      note('game.js opened its socket');
    }
    _emit(type, ev) {
      this.dispatchEvent(ev);
      const h = this['on' + type];
      if (typeof h === 'function') {
        try { h.call(this, ev); } catch (e) { note(`game.js error in on${type}`, String(e && e.stack || e)); }
      }
    }
    _open() {
      if (this.readyState !== 0) return;
      this.readyState = 1;
      this._emit('open', new Event('open'));
    }
    _deliver(text) {
      if (this.readyState !== 1) return;
      if (actionOf(text) === 'wzPoints') { showPoints(text); return; } // our debug overlay, not for game.js
      if (actionOf(text) === 'wzText') { loadText(text); return; } // a dialogue line's text, for the getDialog after it
      if (bossLook && actionOf(text) === 'connect') text = dressConnect(text);
      if (bossId === 'gallery' && actionOf(text) === 'getDefeat' && !this._wzEndSaid) {
        // Wiza's last word (no portrait): game.js holds the defeat screen until the box is closed.
        this._wzEndSaid = true;
        loadText(JSON.stringify({ entries: { 'gallery-end': 'You Created This.' } }));
        this._emit('message', new MessageEvent('message', { data: JSON.stringify({ action: 'getDialog', translationId: 'gallery-end', force: true }) }));
      }
      if (api.debug) note('engine →', text.length > 300 ? text.slice(0, 300) + '…' : text);
      const action = actionOf(text);
      trackWaveCounter(action, text);
      if (hideBossArtifacts && (action === 'connect' || action === 'getPlayersStats')) text = stripEnemyArtifacts(action, text);
      const paced = pacer ? pacer.feed(text) : [botDelayBefore(action, text), text].filter(Boolean);
      for (const t of paced.slice(0, -1)) { if (pacer) stats.beats = (stats.beats || 0) + 1; this._emit('message', new MessageEvent('message', { data: t })); }
      text = paced[paced.length - 1];
      stats.in[action] = (stats.in[action] || 0) + 1;
      seqPush(action, text);
      if (/Error/.test(action)) note('engine error message', text.slice(0, 500));
      // Match over: stop keeping the boss background, so game.js's game over screen can go black.
      if (action === 'getVictory' || action === 'getDefeat' || action === 'getResult') lookBg = null;
      if (action === 'getShowMulligan' && duelRoom && duel.isBoss()) return;
      if (action === 'connect' && (!duelRoom || duelBoss())) pickLook();
      this._emit('message', new MessageEvent('message', { data: text }));
      if (action === 'connect') { applyMatchLook(); }
      if (action === 'getVictory' || action === 'getDefeat' || action === 'getResult') { stats.result = action; stats.endedAt = Math.round(performance.now() - t0); if (duelRoom) duel.faced.show(action); }
    }
    send(data) {
      if (this.readyState !== 1) return;
      const text = String(data);
      const action = actionOf(text);
      stats.out[action] = (stats.out[action] || 0) + 1;
      if (action !== 'ping') stats.seq.push('>> ' + action);
      if (action === 'effectTarget' || action === 'cancelWaitingTarget' || action === 'surrender') releaseChoiceHold();
      if (!duelRoom) holdReplies(action);   // (another player's match has the real delay)
      if (pacer && PLAYER_ACTIONS.has(action)) pacer.acted();
      if (api.debug && action !== 'ping') note('game.js →', text);
      if (duelRoom) { if (action !== 'ping') duel.command(text); return; }
      if (started && py) pushToEngine(text); else outbox.push(text);
    }
    // game.js only closes on page unload; never fire onclose (it would show "Disconnected").
    close() { this.readyState = 3; }
  }
  FakeSocket.CONNECTING = 0; FakeSocket.OPEN = 1; FakeSocket.CLOSING = 2; FakeSocket.CLOSED = 3;

  const isGame = (u) => u.pathname === '/game' || u.pathname.startsWith('/spectate');
  W.WebSocket = new Proxy(RealWebSocket, {
    construct(target, args, newTarget) {
      if (isGame(new URL(args[0], location.href))) {
        fake = new FakeSocket(args[0]);
        if (started) fake._open();
        return fake;
      }
      return Reflect.construct(target, args, newTarget);
    },
  });
  note('page when Wizascript started', { state: document.readyState, ms: Math.round(performance.now()) });
  takeOverSocket(W, { isGame, note, make: (url) => (fake = new FakeSocket(url)) });

  // Engine → game.js, always on a fresh task (never inside a Python call stack). After one of the
  // player's own actions, replies are held for `latencyMs` (UC's real server answers over the
  // network; a local engine answers at once, which makes your own plays feel faster than UC).
  let latencyMs = 150;
  let holdUntil = 0;
  const deliveryQueue = [];
  let deliveryTimer = null;
  function pumpDelivery() {
    deliveryTimer = null;
    for (;;) {
      const wait = holdUntil - performance.now();
      if (wait > 0) { deliveryTimer = setTimeout(pumpDelivery, wait); return; }
      if (choiceHold || !deliveryQueue.length) return;
      if (choiceFirst()) return;
      blackOutBefore(deliveryQueue[0]);
      const t = deliveryQueue.shift();
      if (fake) fake._deliver(t);
      saveLoadAfter(t);
    }
  }

  // ---------- Save / Load (Omega Flowey) ----------
  // UC still has the "FILE SAVED" / "FILE LOADED" animations and the load sound; the engine doesn't send
  // them, so they are slipped in right after one of Omega Flowey's Save / Load spells is shown, or the
  // Omega Flowey card (117, its Magic saves) / Load (358) .
  const SAVE_LOAD = { 6500001: 'SAVE', 6500002: 'LOAD', 117: 'SAVE', 358: 'LOAD' };
  function saveLoadAfter(text) {
    const a = actionOf(text);
    if (animationsOff || !fake || (a !== 'getSpellPlayed' && a !== 'getShowCard' && a !== 'getMonsterPlayed')) return;
    let anim;
    try { const m = JSON.parse(text); anim = SAVE_LOAD[JSON.parse(m.card).fixedId]; } catch { return; }
    if (!anim) return;
    stats.saveLoads = (stats.saveLoads || 0) + 1;
    note(anim === 'SAVE' ? 'file saved' : 'file loaded');
    if (anim === 'LOAD') fake._deliver(JSON.stringify({ action: 'getPlaySound', sound: 'load' }));
    fake._deliver(JSON.stringify({ action: 'getAnimation', animation: anim, waitTime: 0 }));
  }

  // ---------- wave blackout (old Boss Mode: the screen blacks out before each of Sans's waves) ----------
  // UC's own animation: a getAnimation BLACK_OUT message makes game.js call blackOut() and wait its
  // waitTime. A wave is "armed" when the boss's counter artifact goes down; the BLACK_OUT is slipped in
  // just before the wave artifact's effect message. Optional (the "Disable Boss Animations" setting turns it off).
  const BOSS_WAVES = { sans: { counter: 6000101, wave: 6000102 } };
  let waveCfg = null, waveArmed = false, lastCounter = null, blackOutOn = true, blackOutWait = 0.7;
  function trackWaveCounter(action, text) {
    if (!waveCfg || (action !== 'connect' && action !== 'getPlayersStats')) return;
    try {
      const m = JSON.parse(text);
      const list = action === 'connect' ? JSON.parse(m.enemyArtifacts || '[]') : (JSON.parse(m.artifacts || '{}')[2] || []);
      const a = list.find((x) => x && x.id === waveCfg.counter);
      if (!a || typeof a.custom !== 'number') return;
      if (lastCounter !== null && a.custom < lastCounter) waveArmed = true;
      lastCounter = a.custom;
    } catch {}
  }
  function blackOutBefore(text) {
    if (!blackOutOn || !waveCfg || !waveArmed || actionOf(text) !== 'getArtifactDoingEffect') return;
    const id = /"artifactId"\s*:\s*(\d+)/.exec(text);
    if (!id || Number(id[1]) !== waveCfg.wave) return;
    waveArmed = false;
    stats.blackOuts = (stats.blackOuts || 0) + 1;
    note('wave blackout');
    if (fake) fake._deliver(JSON.stringify({ action: 'getAnimation', animation: 'BLACK_OUT', waitTime: blackOutWait }));
  }
  // game.js plays its events from a queue, so the blink happens when it reaches the BLACK_OUT (often well after
  // it was queued here): the hide runs from game.js's own blackOut(), for the BLACK_OUT's wait.
  function hookBlackOut() {
    const tryHook = () => {
      const orig = W.blackOut;
      if (typeof orig !== 'function') return false;
      if (orig.__wz) return true;
      const wrapped = function () { hideOverlaysForBlink(blackOutWait); return orig.apply(this, arguments); };
      wrapped.__wz = true;
      W.blackOut = wrapped;
      return true;
    };
    if (!tryHook()) { const t = setInterval(() => { if (tryHook()) clearInterval(t); }, 200); setTimeout(() => clearInterval(t), 60000); }
  }
  // game.js's blackout doesn't know about Wizascript's own on-screen parts (the Card Tracker's "+" button and
  // its tracker widgets), so they're hidden for the length of the blink too.
  // The boss's background is put back whenever something else replaces it outside a blink (game.js restores
  // its own background after blackOut(), from numBackground, which holds the boss's music name: black).
  let lookBg = null, inBlink = false, bgKept = false;
  function applyBackground() {
    if (!lookBg || !document.body) return;
    document.body.style.background = lookBg.css;
    document.body.style.backgroundSize = 'cover';
  }
  function keepBackground() {
    if (bgKept || !document.body) return;
    bgKept = true;
    new MutationObserver(() => {
      if (inBlink || !lookBg) return;
      if (!document.body.style.backgroundImage.includes(lookBg.file)) applyBackground();
    }).observe(document.body, { attributes: true, attributeFilter: ['style'] });
  }
  let blinkTimer = null;
  function hideOverlaysForBlink(seconds) {
    let st = document.getElementById('wzb-blink-hide');
    if (!st) {
      st = el('style', { id: 'wzb-blink-hide' }, '#dt-add-tracker-button, .dt-tracker-widget { visibility: hidden !important; }');
      (document.head || document.documentElement).append(st);
    }
    st.disabled = false;
    inBlink = true;
    clearTimeout(blinkTimer);
    blinkTimer = setTimeout(() => { st.disabled = true; inBlink = false; applyBackground(); }, Math.max(0, seconds) * 1000);
  }

  // ---------- choose-a-card menus (Discover etc.) like UC ----------
  // UC sends the choice (getSpellTemp / getMonsterTemp: the card shown "being cast" + the menu)
  // first, and the card's played animation after you choose. Deltacards sends the played animation
  // (1.5 s for a spell) first, then the choice. When one of YOUR played messages is followed by the
  // choice for the same card, deliver the choice first and hold the played message (and what came
  // between) until you answer.
  let choiceHold = null;
  const TEMP_OF = { getSpellPlayed: ['getSpellTemp', 'spell'], getMonsterPlayed: ['getMonsterTemp', 'monster'] };
  function choiceFirst() {
    const t = deliveryQueue[0];
    const pair = TEMP_OF[actionOf(t)];
    if (!pair || !fake) return false;
    let id;
    try { const m = JSON.parse(t); if (m.idPlayer !== 1) return false; id = JSON.parse(m.card).id; } catch { return false; }
    const j = deliveryQueue.findIndex((x, i) => {
      if (i === 0 || actionOf(x) !== pair[0]) return false;
      try { return JSON.parse(JSON.parse(x)[pair[1]]).id === id; } catch { return false; }
    });
    if (j < 0) return false;
    const temp = deliveryQueue.splice(j, 1)[0];
    choiceHold = deliveryQueue.splice(0, j);
    stats.choiceReorders = (stats.choiceReorders || 0) + 1;
    note('choice shown first', { card: id, held: choiceHold.map(actionOf) });
    fake._deliver(temp);
    return true;
  }
  function releaseChoiceHold() {
    if (!choiceHold) return;
    deliveryQueue.unshift(...choiceHold);
    choiceHold = null;
    if (deliveryTimer === null) deliveryTimer = setTimeout(pumpDelivery, 0);
  }

  W.wzBossDeliver_ = (text) => {
    if (duelRoom) { duel.saw(actionOf(text), text); duel.own(text); }
    if (watch) watch.player(text); // spectating (1.9.2): the engine's own output, before the pacing below
    deliveryQueue.push(text);
    if (deliveryTimer === null) deliveryTimer = setTimeout(pumpDelivery, 0);
    artSwap.early(text);
  };
  const PLAYER_ACTIONS = new Set(['playMonster', 'playSpell', 'attack', 'endTurn', 'effectTarget', 'cancelWaitingTarget', 'mulligan', 'surrender', 'deltacardsAddCard']);
  function holdReplies(action) {
    if (!latencyMs || !PLAYER_ACTIONS.has(action)) return;
    const jitter = latencyMs * (0.8 + Math.random() * 0.4);
    holdUntil = Math.max(holdUntil, performance.now() + jitter);
  }
  W.wzBossClosed_ = (code) => { note('engine closed the match socket', code); };

  // ---------- spectating (1.9.2, watch-host.js) ----------
  // The engine hands over the boss's side ('boss', a JSON list of events; only while someone watches it)
  // and full views for people who start watching ('snap:player' / 'snap:boss').
  let watch = null;
  const snapWaiters = { player: [], boss: [] };
  W.wzSpectate_ = (side, payload) => {
    side = String(side);
    if (side === 'pub') { if (duelRoom) { try { duel.pub(JSON.parse(String(payload))); } catch (e) { note('watch: view failed', String(e)); } } return; }
    if (side === 'boss') { if (watch) { try { watch.boss(JSON.parse(String(payload))); } catch (e) { note('watch: boss view failed', String(e)); } } return; }
    const m = /^snap:(player|boss)$/.exec(side);
    if (!m) return;
    let list = [];
    try { list = JSON.parse(String(payload)); } catch (e) { note('watch: snapshot unreadable', String(e)); }
    for (const done of snapWaiters[m[1]].splice(0)) done(list);
  };
  function engineSnapshot(side) {
    return new Promise((resolve) => {
      snapWaiters[side].push(resolve);
      try { py.globals.get('wz_snapshot_start')(side); } catch (e) { note('watch: snapshot failed', String(e)); }
      setTimeout(() => { const i = snapWaiters[side].indexOf(resolve); if (i >= 0) { snapWaiters[side].splice(i, 1); resolve([]); } }, 8000);
    });
  }
  // What a viewer's page needs to draw this boss's own cards (no engine there): their text, card data
  // and, for gallery cards, where their pictures are.
  let lastBuilt = null, watchContentCache = null;
  const artUrls = {};          // page path (/images/cards/X.png) → public URL, for viewers
  const standIns = new Map(); // hash of the tiny picture the engine has for a gallery card → where the real one is (prepareGallery)
  const hashBytes = (b) => { let h = 0x811c9dc5; for (let i = 0; i < b.length; i++) { h ^= b[i]; h = Math.imul(h, 0x01000193) >>> 0; } return `${b.length}:${h}`; };
  function watchContent() {
    if (watchContentCache) return watchContentCache;
    const cards = ((customView && customView.cards) || []).map((c) => { const { imageUrl, baseImageUrl, ...rest } = c; return rest; });
    const artifacts = ((customView && customView.artifacts) || []).map((a) => { const { imageUrl, overlayUrl, ...rest } = a; return rest; });
    const enchants = ((customView && customView.enchantments) || []).map((e) => e && e.name).filter(Boolean);
    watchContentCache = { boss: bossId, mode, translations: (lastBuilt && lastBuilt.translations) || {}, cards, artifacts, enchants, art: artUrls, multi: lastBuilt ? multiNames(lastBuilt) : [] };
    return watchContentCache;
  }
  function startWatch() {
    if (bossId === 'gallerytest' || !boss) return; // the card test isn't a boss fight
    if (hasCustomCards()) { note('not watchable', 'the deck has custom cards'); return; }
    const me = readSelfLook(W);
    watch = createWatchHost({
      W, RealWebSocket, note,
      info: {
        boss: bossId, mode, soul: deckSoul,
        level: me.level, avatar: me.avatar && me.avatar.image, rarity: me.avatar && me.avatar.rarity, banner: me.banner && me.banner.image,
      },
      content: watchContent,
      snapshot: engineSnapshot,
      bossSide: (on) => { if (py) py.globals.get('wz_watch_sides')(!!on); },
    });
    watch.start().then((ok) => { if (!ok) watch = null; });
    api.watch = () => (watch ? { room: watch.room(), ...watch.counts() } : null);
  }
  // The player's real LV, avatar and banner (core/self-look.js) and the boss's look, in the engine's
  // player views (py/match.py wz_set_looks), so every message shows them, for viewers too.
  function setLooks() {
    const me = readSelfLook(W);
    const p1 = {};
    if (me.level) p1.level = me.level;
    if (me.avatar) p1.avatar = me.avatar;
    if (me.banner) p1.profileSkin = me.banner;
    const p2 = bossLook ? { avatar: bossLook.avatar, profileSkin: bossLook.profileSkin } : {};
    try { py.globals.get('wz_set_looks')(JSON.stringify({ 1: p1, 2: p2 })); } catch (e) { note('looks failed', String(e)); }
  }

  function pushToEngine(text) {
    try { py.globals.get('wz_push')(text); } catch (e) { note('push failed', String(e)); }
  }


  // ---------- loading screen: a progress bar that ends in a "Play" button ----------

  let ui = null;
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === 'style') n.style.cssText = v; else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
    }
    for (const k of kids) if (k != null) n.append(k);
    return n;
  }
  function buildOverlay() {
    const css = `
      #wzb-ov{position:fixed;inset:0;z-index:100000;background:rgba(0,0,0,.92);color:#fff;font:14px/1.4 sans-serif;display:flex;align-items:center;justify-content:center}
      #wzb-box{width:min(520px,92vw);box-sizing:border-box;background:#111;border:2px solid #fff;padding:18px 20px;text-align:center}
      #wzb-box h2{margin:0 0 2px;font-size:20px}
      #wzb-sub{color:#aaa;font-size:12px;margin-bottom:14px}
      #wzb-row{display:flex;align-items:center;gap:10px}
      #wzb-bar{flex:1;height:10px;background:#333;border:1px solid #666}
      #wzb-bar>div{height:100%;width:0;background:#ff0;transition:width .25s}
      #wzb-go{min-width:64px}
      #wzb-go[disabled]{filter:grayscale(1);opacity:.5;cursor:default}
      #wzb-stage{margin-top:8px;color:#ccc;font-size:12px;min-height:16px}
      #wzb-warn{margin-top:8px;color:#f90;font-size:12px;white-space:pre-wrap;text-align:left}
      #wzb-err{margin-top:8px;color:#f55;font-size:12px;white-space:pre-wrap;text-align:left}
      #wzb-foot{margin-top:12px;color:#777;font-size:11px}
      #wzb-back{color:#aaa;font-size:12px}`;
    const mt = mode === 'badtime' ? 'Bad Time' : 'Normal';
    // Same look as UC's own green buttons (e.g. the Artifacts page's "Unlock").
    const go = el('input', { id: 'wzb-go', type: 'button', class: 'btn btn-sm btn-success', value: 'Play', disabled: '' });
    const box = el('div', { id: 'wzb-box' },
      el('h2', {}, boss && (boss.test || duelRoom) ? bossName : `${bossName} (${mt})`),
      el('div', { id: 'wzb-sub' }, deckLine()),
      el('div', { id: 'wzb-row' }, el('div', { id: 'wzb-bar' }, el('div')), go),
      el('div', { id: 'wzb-stage' }, 'Starting…'),
      el('div', { id: 'wzb-warn' }),
      el('div', { id: 'wzb-err' }),
      el('div', { id: 'wzb-foot' }, duelRoom ? 'Not an Undercards match: no rank, gold or XP. ' : 'Boss Mode runs on your computer; nothing is sent to Undercards. ',
        'Engine: Deltacards by rashidsh (GPL-3.0) ', el('span', { id: 'wzb-engine', title: 'Its version; after the +, updates from Wizascript' }, engineId), '. ', el('a', { id: 'wzb-back', href: '/' }, 'Leave')));
    const ov = el('div', { id: 'wzb-ov' }, el('style', {}, css), box);
    document.body.append(ov);
    ui = { ov, go, stage: box.querySelector('#wzb-stage'), bar: box.querySelector('#wzb-bar>div'), warn: box.querySelector('#wzb-warn'), err: box.querySelector('#wzb-err') };
    go.addEventListener('click', startMatch);
    if (duelRoom) duel.page(box, go);
  }
  function setStage(text, frac) {
    stage = text;
    note('stage', text);
    if (!ui) return;
    ui.stage.textContent = text;
    if (frac != null) ui.bar.style.width = Math.round(frac * 100) + '%';
  }
  function showError(text) {
    note('error', text);
    if (ui) ui.err.textContent = text;
  }
  function updateGo() {
    if (!ui) return;
    ui.go.disabled = !(engineReady && myDeck && !started && !starting);
  }

  // ---------- your deck (UnderScript, read-only) ----------

  async function loadMyDeck() {
    if (!deckRef) throw new Error('This link has no deck. Pick one on the Boss Mode tab.');
    if (dcDeck) {
      // its card numbers are only known once the engine has the cards: finishDeck() makes myDeck then
      savedDeck = openDeck(W, deckRef);
      showDeckLine();
      return;
    }
    for (let i = 0; i < 150 && !(W.underscript && W.underscript.user && W.underscript.user.getDecks); i++) await sleep(100);
    const us = W.underscript;
    if (!us || !us.user || typeof us.user.getDecks !== 'function') throw new Error('UnderScript 0.65 or newer is needed to read your decks.');
    const decks = await us.user.getDecks();
    const d = decks && decks[deckSoul];
    if (!d) throw new Error(`No saved ${deckSoul} deck. Pick another deck on the Boss Mode tab.`);
    const cards = (Array.isArray(d.cards) ? d.cards : JSON.parse(d.cards || '[]')).map((c) => Number(c && typeof c === 'object' ? c.id : c));
    const arts = (Array.isArray(d.artifacts) ? d.artifacts : JSON.parse(d.artifacts || '[]')).map((a) => Number(a && typeof a === 'object' ? a.id : a));
    if (cards.length !== 25 || !arts.length) throw new Error(`Your ${deckSoul} deck isn't complete (${cards.length}/25 cards).`);
    myDeck = { soul: deckSoul, cardIds: cards, artifactIds: arts };
    note('deck read', deckSoul);
    refreshWarnings();
    updateGo();
  }

  // Deltacards decks: every card must have made it into the engine. If one didn't, the match stops and names it
  // (never a different deck, never a deck with holes).
  function finishDeck() {
    const st = JSON.parse(String(py.globals.get('wz_editor_state')()));
    const why = new Map((st.skipped || []).map((x) => [x.id, x]));
    const lost = savedDeck.custom.filter((id) => (st.ids || {})[id] == null);
    if (lost.length) {
      const lines = lost.map((id) => { const x = why.get(id); return x ? `• ${x.name}: ${x.why}` : `• ${editorNames[id] || 'A card'}: ${editorNames[id] ? 'not finished in the Deltacards Editor' : 'no longer in your cards'}`; });
      throw Object.assign(new Error(`Your deck can't be played, because these custom cards didn't load:\n${lines.join('\n')}\nFix them in the Deltacards Editor, or take them out of the deck.`), { deckProblem: true });
    }
    const may = deckCheck(gallery); const off = [...new Set([...savedDeck.custom, savedDeck.poolSoul ? savedDeck.soul : null, ...savedDeck.pool])].filter((id) => id && !may(id));
    const black = off.filter((id) => may.black(id)).length; if (black) throw Object.assign(new Error(`Your deck can't be played: ${black === 1 ? 'one of its cards is' : `${black} of its cards are`} on your Blacklist. Swap ${black === 1 ? 'it' : 'them'} on the Decks page, or change your Blacklist in the Card Gallery.`), { deckProblem: true });
    if (off.length) throw Object.assign(new Error(`Your deck can't be played: ${off.length === 1 ? 'one of its gallery cards' : `${off.length} of its gallery cards`} can't be used any more. Open the deck on the Decks page to see what's left out.`), { deckProblem: true });
    const have = new Set([...(customView.cards || []).map((c) => c.fixedId), ...(customView.artifacts || []).map((a) => a.id)]);
    const gone = savedDeck.pool.filter((id) => !have.has(id));
    if (gone.length) throw Object.assign(new Error(`Your deck can't be played: ${gone.length === 1 ? 'one of its gallery cards isn\'t' : `${gone.length} of its gallery cards aren't`} available any more. Open the deck on the Decks page to see what's left out.`), { deckProblem: true });
    const num = (id) => (typeof id === 'string' ? st.ids[id] : id);
    customIds = new Set([...savedDeck.custom.filter((id) => id !== soulId(savedDeck.soul)).map(num), ...savedDeck.pool]);
    myDeck = { soul: savedDeck.soul, cardIds: savedDeck.cards.map(num), artifactIds: savedDeck.artifacts.map(num) };
    const wrong = JSON.parse(String(py.globals.get('wz_wrong_spells')(myDeck.soul, JSON.stringify(myDeck.cardIds))));
    if (wrong.length) throw Object.assign(new Error(`Your deck can't be played: ${SOUL_KEY.test(myDeck.soul) ? ownSoulName(myDeck.soul) : myDeck.soul[0] + myDeck.soul.slice(1).toLowerCase()} can't have these spells: ${wrong.join(', ')}. Take them out on the Decks page.`), { deckProblem: true });
    note('deltacards deck', { soul: myDeck.soul, custom: customIds.size });
    deckArt(myDeck);
    showDeckLine();   // (now it's known which cards are gallery ones)
  }
  // Your own deck's gallery pictures are asked for before the match starts; the others when they turn up in it.
  function deckArt(d) { const ids = new Set([...d.cardIds, ...d.artifactIds]); artSwap.early([...(customView.cards || []).filter((c) => ids.has(c.fixedId)), ...(customView.artifacts || []).filter((a) => ids.has(a.id))].map((x) => x.image).join(' ')); }
  // Other players' pages would show these cards' names, text and pictures, and nobody has reviewed them: a match with
  // any custom card in the deck can't be watched. The shared gallery cards (savedDeck.pool) can: they're the reviewed ones,
  // the same as in the Wiza fight, and viewers get their pictures from the gallery.
  const hasCustomCards = () => dcDeck && (!savedDeck || (SOUL_KEY.test(savedDeck.soul) && !savedDeck.poolSoul) || savedDeck.custom.some((id) => !galleryIn.has(id)));
  function showDeckLine() {
    if (!ui) return;
    ui.ov.querySelector('#wzb-sub').textContent = deckLine();
    ui.ov.querySelector('#wzb-foot').firstChild.textContent = `Boss Mode runs on your computer; nothing is sent to Undercards. ${dcDeck && savedDeck && hasCustomCards() ? "Others can't watch this match, because your deck has custom cards. " : ''}`;
  }
  const ownSoulName = (key) => (gallerySouls.find((s) => s.key === key) || {}).name || String(editorNames[soulId(key)] || 'your custom soul').toUpperCase();
  function deckLine() {
    const own = SOUL_KEY.test(deckSoul); const soul = own ? ownSoulName(deckSoul) : deckSoul || '?';
    if (!dcDeck) return `Your deck: ${soul}${testSoul ? `, played as ${String(editorNames[soulId(testSoul)] || 'your soul').toUpperCase()}` : ''}`;
    const custom = savedDeck ? savedDeck.custom.length - (own && !savedDeck.poolSoul ? 1 : 0) : 0;
    const slot = deckRef.slot ? ` ${deckRef.slot}` : '';
    return `Your Deltacards deck: ${soul}${slot}${savedDeck && savedDeck.name ? ` (${savedDeck.name})` : ''}${custom ? `, ${custom} custom` : ''}`;
  }

  // ---------- engine boot ----------

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // Every download a match can't do without goes through this: GitHub and the CDNs sometimes answer 503 (or not at all)
  // for a moment, so it's asked again over about 15 seconds before the match gives up. A 404 isn't asked again.
  const RETRY_WAITS = [1000, 2000, 4000, 8000];
  async function retry(fn, waits = RETRY_WAITS) {
    for (const wait of waits) {
      try { return await fn(); } catch (e) {
        if (/^4(?!29|08)\d\d /.test(String(e && e.message))) throw e;
        if (!retrying) { retrying = true; note('a download is asked for again', String(e && e.message || e)); if (ui) ui.warn.textContent = 'A download didn\'t arrive. Trying again…'; }
        await sleep(wait);
      }
    }
    return fn();
  }
  let retrying = false;
  // Hosts that couldn't be reached at all (not even with an error): usually something on the player's side blocks them.
  const noAnswer = new Set(); const hostOf = (url) => new URL(url, location.href).hostname;
  // A request that never answers counts as failed too.
  async function ask(url, opts = {}, ms = 25000) {
    const stop = new AbortController(); const timer = setTimeout(() => stop.abort(), ms);
    try {
      const r = await fetch(url, { ...opts, signal: stop.signal }); noAnswer.delete(hostOf(url));
      if (!r.ok) throw new Error(`${r.status} for ${url}`);
      return new Uint8Array(await r.arrayBuffer());
    } catch (e) { if (e instanceof TypeError) noAnswer.add(hostOf(url)); throw e; } finally { clearTimeout(timer); }
  }
  const askText = async (url, opts) => new TextDecoder().decode(await ask(url, opts));
  function downloadError() {
    if (navigator.onLine === false) return new Error('You\'re offline. Refresh once you\'re connected again.');
    if (noAnswer.size) return new Error(`Your browser can't reach ${[...noAnswer].join(' and ')}, where part of the match comes from. An ad blocker, or a school or work network, may be blocking it. Allow it, then refresh.`);
    return new Error('A file the match needs could not be downloaded, after several tries. GitHub or the download server may be down for a moment: refresh to try again.');
  }

  async function loadScript(src) {
    // At document-start the page may not have an element to attach to yet.
    while (!document.head && !document.documentElement) await sleep(5);
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src; s.async = true;
      s.onload = resolve; s.onerror = () => { noAnswer.add(hostOf(src)); reject(new Error('Could not load ' + src)); };
      (document.head || document.documentElement).append(s);
    });
  }

  // Which engine, and its files. A match you come back to goes on with the engine it began with.
  const fileFrom = (urls) => retry(async () => {
    let last;
    for (const u of urls) { try { return await askText(u, { cache: 'force-cache' }); } catch (e) { last = e; } }
    throw last;
  }).catch((e) => { note('engine file failed', String(e)); throw downloadError(); });
  let sameAsNew = true;   // (false: an older engine, for a match that began with it)
  async function whichEngine() {
    const match = duelRoom && runningMatch(); const want = match && match.room === duelRoom ? match.engine : null; const engine = await findEngine(W, { note, want }); sameAsNew = !want;
    engineId = engine.id; stats.engine = engine.id; const shown = document.getElementById('wzb-engine'); if (shown) shown.textContent = engineId;
    return engine;
  }

  async function waitForAllCards() {
    for (;;) {
      const a = W.allCards;
      if (Array.isArray(a) && a.length > 0) return a;
      await sleep(100);
    }
  }


  let python = null;   // where Python comes from (saved-engine.js, PYTHON), once it answered
  let poolIn = null; let poolBefore = false;   // the gallery's cards the saved engine came with; there was one with (older) gallery cards
  async function loadPython() {
    if (typeof W.loadPyodide === 'function') { python = PYTHON[0]; return python; }
    try { await loadScript(PYTHON[0].script); python = PYTHON[0]; }
    catch (e) { note('pyodide: cdnjs didn\'t answer, trying jsDelivr', String(e)); await retry(() => loadScript(PYTHON[1].script)).catch(() => { throw downloadError(); }); python = PYTHON[1]; noAnswer.delete(hostOf(PYTHON[0].script)); }
    return python;
  }
  const writeFiles = (list) => { const made = new Set(); for (const [p, x] of list) { const dir = p.slice(0, p.lastIndexOf('/')); if (!made.has(dir)) { py.FS.mkdirTree(dir); made.add(dir); } py.FS.writeFile(p, x); } };
  const engineRoom = (files, cards) => { py.FS.mkdirTree('/dc/custom_content'); writeFiles([...[...files].map(([p, x]) => [`/dc/${p}`, x]), ...ourFiles(cards)]); };

  // The engine as it was saved, started, on an earlier visit (saved-engine.js). -> true when the match can go on with it
  async function bootSaved(engineP, cardsP) {
    const kept = await peekSaved(); if (!kept) return false; setStage('Loading the engine…', 0.1);
    const same = Promise.all([engineP, cardsP]).then(async ([engine, cards]) => kept.core === await cards.core(engine.id) && (!kept.pool || !(usesGallery || duelRoom) || kept.pool === await poolOf(await galleryFiles())));
    const bytesP = readSaved(kept); let bytes = null; bytesP.catch(() => { /* below */ });
    try {
      const [ok, from] = await Promise.all([same, loadPython()]); if (!ok) { poolBefore = !!kept.pool; note('saved engine: something in it is newer now'); return false; }
      setStage('Loading the engine…', 0.4);
      const [files, cards] = await Promise.all([engineP.then((e) => engineFiles(e, fileFrom)), cardsP]);
      try { bytes = await bytesP; py = await startSaved(W, kept, bytes, from); } catch (e) { py = null; note('saved engine doesn\'t start', String((e && e.message) || e)); await forgetSaved(); return false; }
      engineRoom(files, cards.json); poolIn = kept.pool; stats.times.saved = Math.round(performance.now() - t0); note('saved engine started', { gallery: !!kept.pool, mb: Math.round(bytes.byteLength / 1e5) / 10 }); return true;
    } catch (e) { note('saved engine not used', String((e && e.message) || e)); return false; }
  }

  async function bootFresh(engineP, cardsP) {
    setStage('Loading Python (first time: ~6 MB, then kept)…', 0.05);
    const from = await loadPython();
    const pyP = W.loadPyodide({ ...from.opts }).catch((e) => {   // (it writes into what it's given)
      note('pyodide files: trying jsDelivr', String(e)); python = PYTHON[1];
      return retry(() => W.loadPyodide({ ...PYTHON[1].opts }));
    }).catch((e) => { note('pyodide failed', String(e)); if (!/fetch|network|load/i.test(String(e))) throw new Error(String(e && e.message || e)); noAnswer.add(hostOf(PYTHON[1].script)); throw downloadError(); });

    setStage('Loading the engine…', 0.15);
    const filesP = engineP.then((engine) => engineFiles(engine, fileFrom, (f) => { if (stage.startsWith('Loading the engine')) setStage(`Loading the engine… ${Math.round(f * 100)}%`, 0.15 + f * 0.45); }));
    const [pyodide, files] = await Promise.all([pyP.then((p) => { stats.times.python = Math.round(performance.now() - t0); return p; }), filesP.then((f) => { stats.times.engineFiles = Math.round(performance.now() - t0); return f; })]);
    py = pyodide;
    setStage('Waiting for the card list…', 0.65);
    const cards = await cardsP;

    setStage('Building the card catalog…', 0.75);
    engineRoom(files, cards.json);
    await sleep(30);
    const tc = performance.now();
    for (const code of START) await py.runPythonAsync(code);
    note('catalog ms', Math.round(performance.now() - tc));
  }

  // The next match can begin from this one's engine: it's saved in the background, unless there's one that fits.
  function saveForNext(engineP, cardsP) {
    if (!sameAsNew || switchedOff()) return;
    setTimeout(async () => {
      try {
        const [engine, cards, gallery] = await Promise.all([engineP, cardsP, usesGallery || poolBefore ? galleryFiles() : null]);
        await makeSaved(W, { files: await engineFiles(engine, fileFrom), cards: cards.json, core: await cards.core(engine.id), gallery, python: python || PYTHON[0], note });
      } catch (e) { note('started engine not saved', String((e && e.message) || e)); }
    }, 1000);
  }

  async function bootEngine() {
    try {
      expectGallery();
      const engineP = whichEngine(); engineP.catch(() => { /* (said where it's used) */ });
      // (as it is now: later this match's own cards are added to the page's list)
      const cardsP = waitForAllCards().then((a) => { const list = a.slice(); let core = null; return { list, json: JSON.stringify(list), core: (id) => (core = core || coreOf(id, list)) }; });
      if (switchedOff() || !(await bootSaved(engineP, cardsP))) await bootFresh(engineP, cardsP);
      implemented = new Set(py.globals.get('WZ_IMPLEMENTED').toJs());

      if (duelRoom) { saveForNext(engineP, cardsP); await duel.prepare(); return; }
      let chance = null;   // which gallery cards random effects may make
      setStage('Loading the boss…', 0.9);
      await prepareBoss();
      if (bossId === 'gallerytest') { if (dcDeck && savedDeck) gallery = await readMine(W); await prepareEditorCards(); }
      else if (dcDeck && savedDeck) {
        gallery = await readMine(W); let random = isGallery ? null : await readRandom(await randomList());
        // the gallery cards made for the Wiza fight. Only for random effects, and GitHub doesn't answer: then those just don't make any
        const inDeck = savedDeck.pool.length > 0 || savedDeck.poolSoul;
        if ((inDeck || (random && random.pool.length)) && !isGallery) try { await prepareGallery(); } catch (e) { if (inDeck) throw e; note('no gallery cards for random effects', String(e)); random = await readRandom([]); }
        if (savedDeck.custom.length || (random && random.records.length)) await prepareEditorCards(savedDeck.custom, null, random);
        chance = random && { pool: random.pool, hold: [...galleryIn.keys()].filter((id) => !random.records.some((r) => r.contentId === id && r.wzRandom)) };
      }
      const built = JSON.parse(py.globals.get('wz_build')(true)); if (chance) py.globals.get('wz_allow_random')(JSON.stringify(chance));
      formatTexts(built);
      showCustomOnPage(built);
      noteEditorCards();
      if (dcDeck) { if (!savedDeck) { setStage("This match can't start.", null); return; } finishDeck(); }   // (no deck: loadMyDeck already said why)

      if (retrying && ui) ui.warn.textContent = '';
      engineReady = true;
      stats.times.engineReady = Math.round(performance.now() - t0);
      setStage(`Ready (${Math.round((performance.now() - t0) / 100) / 10} s).`, 1);
      refreshWarnings();
      updateGo();
      saveForNext(engineP, cardsP);
    } catch (e) {
      setStage(e && e.deckProblem ? "This match can't start." : `${duelRoom ? 'The match' : 'Boss Mode'} failed to load.`, null);
      showError(String(e && e.message || e));
    }
  }

  // ---------- unsupported cards ----------

  function cardText(id) {
    try {
      const $ = W.jQuery;
      if (!$ || !$.i18n) return null;
      const key = 'card-' + id;
      const t = $.i18n(key);
      return t && t !== key ? String(t).replace(/<[^>]+>/g, '').trim() : '';
    } catch { return null; }
  }
  function cardName(id) {
    const c = (W.allCards || []).find((x) => x.fixedId === id || x.id === id);
    return c ? c.name : `#${id}`;
  }
  // Cards with no effect or flavour text only (the engine needs no code for them).
  const NO_CODE = new Set([2, 4, 15, 187, 270, 370, 553, 571, 602, 616, 688, 778, 913]);
  const norm = (s) => String(s).toLowerCase().replace(/[^a-z]/g, '');
  // True when the text is only keywords the card data already has (e.g. "Taunt.", "Dodge (1).").
  function dataOnly(id, text) {
    const c = (W.allCards || []).find((x) => x.fixedId === id || x.id === id);
    if (!c) return false;
    const have = new Set([...(c.statuses || []).map((x) => norm(x.name)), ...(c.tribes || []).map(norm)]);
    const parts = text.split(/[.\n]+/).map((x) => x.trim()).filter(Boolean);
    return parts.every((x) => have.has(norm(x.replace(/\s*\(\d+\)$/, ''))));
  }
  function unsupported(ids) {
    if (!implemented) return [];
    const seen = new Set(), out = [];
    for (const id of ids) {
      if (seen.has(id) || implemented.has(id) || NO_CODE.has(id) || customIds.has(id)) continue;
      seen.add(id);
      const text = cardText(id);
      if (text === '' || (text && dataOnly(id, text))) continue;
      out.push(cardName(id));
    }
    return out;
  }
  function refreshWarnings() {
    if (!ui) return;
    const lines = [];
    const mine = myDeck;
    if (mine && implemented) {
      const u = unsupported(mine.cardIds);
      if (u.length) lines.push(`Not supported yet (these play with no effect): ${u.join(', ')}.`);
    }
    ui.warn.textContent = lines.join('\n');
  }

  // ---------- animation pacing ----------
  // 'uc' = measured on a real UC match (probe #4, 2026-11-29): spells and shown cards 1.5 s,
  // effects (card/soul/artifact) 0.5 s, fights 0.5 s, monster plays and stat animations 0. Then frame by frame in a
  // recorded match (2026-12-25): a spell's own glow 1.5 s, a Dust 1 s shown + 1 s glowing.
  // 'dc' = Deltacards' own config.py WAIT_TIMES. Exact overrides from the console:
  // localStorage['wzBossDev.waits'] = '{"COMBAT_WAIT":1}'.
  const DC_WAITS = {
    MONSTER_PLAY_WAIT: 0.3, SPELL_PLAY_WAIT: 0.8, SHOW_CARD_WAIT: 1.0, OVERDRAW_WAIT: 1.0, EFFECT_WAIT: 0.3, COMBAT_WAIT: 0.5,
    BIG_DAMAGE: 0.3, BLACK_OUT: 0.7, BARRIER_BREAK: 3.0, SILENCE: 0.5, ATTACK_BUFF: 0.1, HP_BUFF: 0.1, ATTACK_DEBUFF: 0.1,
    HP_DEBUFF: 0.1, FREEZE: 0.25, POISON: 0.25, HEAL: 0.25, SPELL_EFFECT_WAIT: 0.3, DUST_WAIT: 0.5,
  };
  const UC_WAITS = {
    ...DC_WAITS,
    MONSTER_PLAY_WAIT: 0, SPELL_PLAY_WAIT: 1.5, SHOW_CARD_WAIT: 1.5, OVERDRAW_WAIT: 1.5, EFFECT_WAIT: 0.5, COMBAT_WAIT: 0.5,
    BIG_DAMAGE: 0, SILENCE: 0, ATTACK_BUFF: 0, HP_BUFF: 0, ATTACK_DEBUFF: 0, HP_DEBUFF: 0, FREEZE: 0, POISON: 0, HEAL: 0, SPELL_EFFECT_WAIT: 1.5, DUST_WAIT: 1,
  };
  function matchWaits(preset) {
    const base = preset === 'dc' ? DC_WAITS : UC_WAITS;
    const scale = preset === 'uc1.5' ? 1.5 : 1;
    const out = {};
    for (const [k, v] of Object.entries(base)) out[k] = Math.round(v * scale * 100) / 100;
    try { Object.assign(out, JSON.parse(localStorage.getItem(STORE + 'waits') || '{}')); } catch {}
    return out;
  }

  // CPU thinking: UC's server sends getBotDelay (measured median 2 s, 0–5 s) before the CPU's
  // actions; Deltacards sends the CPU's whole turn at once. We add one before each CPU action.
  const THINK = { uc: [1, 3], quick: [0.3, 0.8], none: null };
  let thinkRange = duelRoom ? null : THINK.uc;
  let cpuTurn = false;
  const CPU_ACTIONS = new Set(['getMonsterPlayed', 'getSpellPlayed', 'getFight', 'getFightPlayer', 'getTurnEnd']);
  function idPlayerOf(text) {
    const m = /"idPlayer"\s*:\s*(\d+)/.exec(text);
    return m ? Number(m[1]) : null;
  }
  function botDelayBefore(action, text) {
    if (action === 'getTurnStart') { cpuTurn = idPlayerOf(text) === 2; return null; }
    if (!cpuTurn || !thinkRange || !CPU_ACTIONS.has(action)) return null;
    const who = idPlayerOf(text);
    if (who !== null && who !== 2) return null;
    if (action === 'getTurnEnd') cpuTurn = false;
    const [lo, hi] = thinkRange;
    stats.botDelays = (stats.botDelays || 0) + 1;
    return JSON.stringify({ action: 'getBotDelay', waitTime: Math.round((lo + Math.random() * (hi - lo)) * 100) / 100 });
  }
  // 1.10.0: pace.js decides when each step is shown (and the CPU's thinking). "Original Match Pacing" brings the above back.
  const pacer = originalPacing ? null : createPacer(duelRoom ? { think: null } : {});   // (only a CPU gets thinking pauses)

  // ---------- report (paste back to Claude) ----------

  // Jingle check: is the file game.js asks for there? (one HEAD request per traced name)
  async function jingleCheck() {
    const names = [...new Set(stats.audio.filter((a) => a.call === 'playJingle').map((a) => a.arg))].slice(0, 10);
    const out = {};
    for (const n of names) {
      try { const r = await fetch(`/musics/cards/${n}.ogg`, { method: 'HEAD' }); out[n] = r.status; } catch (e) { out[n] = String(e); }
    }
    return out;
  }
  api.testJingle = (name) => {
    if (typeof W.playJingle !== 'function') return 'playJingle is not on this page';
    W.playJingle(name);
    return `asked game.js to play /musics/cards/${name}.ogg`;
  };
  api.report = async () => {
    const r = {
      version: VERSION,
      boot: stats.times,
      match: stats.match || null,
      result: stats.result, endedAtMs: stats.endedAt,
      engineToGame: stats.in, gameToEngine: stats.out,
      audio: stats.audio,
      legendaryPlays: stats.jingles,
      choiceReorders: stats.choiceReorders || 0,
      blackOuts: stats.blackOuts || 0,
      jingleFiles: await jingleCheck(),
      jingleSettings: { jingleEnabled: W.jingleEnabled, musicEnabled: W.musicEnabled, UCAudio: !!W.UCAudio },
      sequence: stats.seq.slice(-300).join(' | '),
      problems: log.filter((e) => /error|fail|stopped/i.test(e.what)),
    };
    const text = JSON.stringify(r, null, 1);
    console.log(text);
    return 'Report printed above: copy the text.';
  };


  // ---------- start ----------

  function selfName() {
    const n = W.selfUsername;
    return typeof n === 'string' && n ? n : 'You';
  }

  // The boss's content file goes in as the only custom content (the Gallery adds its cards and art).
  async function prepareBoss() {
    const wipe = (dir) => {
      for (const n of py.FS.readdir(dir)) {
        if (n === '.' || n === '..') continue;
        const p = dir + '/' + n;
        if (py.FS.isDir(py.FS.stat(p).mode)) { wipe(p); py.FS.rmdir(p); } else py.FS.unlink(p);
      }
    };
    wipe('/dc/custom_content');
    py.FS.writeFile(`/dc/custom_content/boss_${bossId}.py`, BOSS_FILES[bossId]);
    if (isGallery) await prepareGallery();
  }

  // Card test (1.10.0): cards made in Wizascript's DC Editor live in this site's IndexedDB
  // "deltacards-browser-content" (rashidsh's editor format). Read them (never creating the database
  // when it isn't there), hand them to the engine, and keep their uploaded pictures for the page.
  // Opened from the editor's "Test my Card" (?wzEditor=1), the cards ticked there (localStorage
  // wzDcEditor.testPick, content ids) are listed first and the Card Spawner opens by itself.
  const editorArt = {};   // assetId → blob URL
  let gallerySouls = [];  // the souls that come with the gallery cards (Switch)
  let editorSouls = [];   // your custom souls (content.js, readSouls)
  let testSoul = '';      // Test my Card with a soul ticked: its key
  // 1.10.0: Review → Try it: the cards of a post in the Card Gallery (submit.js) instead of your own ones.
  const fromReview = new URLSearchParams(location.search).get('wzTry') === '1'; let tried = null;
  const fromEditor = fromReview || new URLSearchParams(location.search).get('wzEditor') === '1';
  let editorPick = [];    // content ids ticked in the editor
  let pickedIds = new Set();   // their engine ids, once loaded
  const editorWords = { keywords: [], tribes: [] };   // names, for formatTexts
  const ownTribes = new Map();   // card number -> its tribes the game doesn't have (deltacards/tribes.js)
  const ownKeywords = new Map();   // card number -> its custom keywords, for their icons (deltacards/keywords.js)
  let editorKeywords = {};   // translations for the editor's custom keywords (kw-wz-…), shown in card text
  // only: the content ids a deck needs (plus the cards those mention); without it, every card you have (card test).
  // given: a match between two players brings both players' cards ({ entities, mine: Map(id there -> your card's id) }).
  // random: gallery cards random effects may make (collection.js readRandom), loaded too.
  async function prepareEditorCards(only, given, random) {
    try {
      if (fromReview) { tried = await takeTry(W); if (!tried) throw new Error('nothing to try'); editorPick = tried.cards; }
      else if (fromEditor) {
        try { const p = JSON.parse(localStorage.getItem('wzDcEditor.testPick') || 'null'); if (p && Array.isArray(p.ids)) editorPick = p.ids.map(String); } catch { /* none */ }
      }
      const got = tried || gallery || await readAll(W, !!given); const extra = random ? neededRecords(random.records, random.records.filter((r) => r.wzRandom).map((r) => r.contentId)) : [];
      const records = tried ? tried.entities : got.records;
      for (const r of records) if (r && r.contentId && r.definition) editorNames[r.contentId] = String(r.definition.name || 'Unnamed');
      showDeckLine();
      const myRecord = new Map(records.map((r) => [r.contentId, r]));
      const picked = given ? given.entities.map((e) => duel.withMine(e, myRecord.get(given.mine.get(e.contentId)))) : (only ? neededRecords(records, only) : [...new Set([...records.filter((r) => !r.wzPost), ...(savedDeck ? neededRecords((gallery || got).records, savedDeck.custom) : [])])]).filter(isReady)
        .map((r) => (only ? { ...r, definition: cleanDef(r.definition) } : r));
      const entities = tried ? picked : settleNames([...picked, ...extra.filter((r) => !picked.some((x) => x.contentId === r.contentId))]);
      for (const r of entities) if (r.wzPost || r.definition.wzGallery) galleryIn.set(r.contentId, r.definition.wzGallery || '');
      const shots = given ? await galleryPictures(entities) : new Map(); for (const from of [got.pics, random && random.pics, shots]) if (from) for (const [id, u] of from) { editorArt[id] = u; if (/^https:/.test(u)) galleryPics.set(id, u); }
      if (!entities.length) { py.globals.get('wz_set_editor_pack')(''); return; }
      for (const a of (got.assets || [])) if (a && a.assetId && a.blob) editorArt[a.assetId] = URL.createObjectURL(a.blob);
      { const sprites = await soulSprites(entities, (id) => ((got.assets || []).find((a) => a && a.assetId === id) || {}).blob); editorSouls = readSouls(entities, (id) => sprites.get(id) || editorArt[id] || null); }
      if (fromEditor) { const r = entities.find((x) => isSoul(x) && editorPick.includes(x.contentId)); if (r) testSoul = soulKey(r.contentId); }
      entities.sort((a, b) => a.contentId.localeCompare(b.contentId));
      for (const r of entities) {
        if (canHaveTheme(r.kind, r.definition.rarity) && isTheme(r.wzTheme)) editorThemes.set(jingleKey(r.definition.name), URL.createObjectURL(themeBlob(r.wzTheme)));
        for (const t of (r.definition.wzCustomTribes || [])) if (t && t.name) editorWords.tribes.push(String(t.name));
        if (r.definition.wzCustomTribes) ownTribes.set(numericId(r.contentId), readTribes(r.definition.wzCustomTribes));
        if ((r.definition.wzKeywords || []).length) ownKeywords.set(numericId(r.contentId), r.definition.wzKeywords);
        for (const k of (r.definition.wzKeywords || [])) {
          if (!k || !k.name) continue;
          editorWords.keywords.push(String(k.name));
          editorKeywords[keywordKey(k.name)] = String(k.name);
          editorKeywords[`${keywordKey(k.name)}-desc`] = String(k.text || '');
        }
      }
      const pack = { schemaVersion: 1, packId: '00000000-0000-4000-8000-00000000c0de', name: 'DC Editor',
        entities: entities.map((r) => ({ contentId: r.contentId, kind: r.kind, definition: (({ wzGallery, ...d }) => d)(r.definition), implementation: r.implementation })) };
      py.globals.get('wz_set_editor_pack')(JSON.stringify(pack));
      if (fromEditor && !fromReview) { try { py.globals.get('wz_trace')(true); startTrace(); } catch { /* older match.py */ } }
    } catch (e) { note('editor cards not read', String(e)); }
  }
  // DC Editor 0.29.0: the steps the editor cards' blocks took go to the editor's tab (same site), which lights
  // those blocks up and lists them. Only in a card test opened from Test my Card; nothing leaves the browser.
  let traceTimer = 0;
  function startTrace() {
    if (traceTimer || !W.BroadcastChannel) return;
    let ch;
    try { ch = new W.BroadcastChannel('wz-dceditor-trace'); } catch { return; }
    traceTimer = setInterval(() => {
      try {
        const steps = JSON.parse(String(py.globals.get('wz_trace_take')()));
        if (steps.length) ch.postMessage({ steps, at: Date.now() });
      } catch { /* engine busy or gone */ }
    }, 400);
  }
  let editorNote = '';
  function noteEditorCards() {
    try {
      const st = JSON.parse(String(py.globals.get('wz_editor_state')()));
      const left = st.skipped || [];
      pickedIds = new Set(editorPick.map((cid) => (st.ids || {})[cid]).filter((x) => typeof x === 'number'));   // (a soul is played, not spawned)
      editorNote = st.loaded || left.length ? `${tried ? 'Cards of the post' : 'Your DC Editor cards'}: ${st.loaded}${left.length ? ` (${left.length} left out: ${left.map((x) => x.name).join(', ')})` : ''}` : '';
      if (left.length) note('editor cards left out', left);
      if (tried) noteTry(tried.id, { ok: !left.length && st.loaded > 0, ...(left.length ? { why: left.map((x) => `${x.name}: ${x.why}`).join('; ').slice(0, 400) } : {}) });
      if (testSoul) {   // the saved deck, played as the soul you're testing
        if ((st.ids || {})[soulId(testSoul)]) { py.globals.get('wz_play_as')(testSoul); } else testSoul = '';
        showDeckLine();
      }
      const $ = W.jQuery;
      if ($ && $.i18n && Object.keys(editorKeywords).length) {
        const locales = [...new Set(['en', $.i18n().locale].filter(Boolean))];
        $.i18n().load(Object.fromEntries(locales.map((l) => [l, editorKeywords])));
      }
    } catch (e) { note('editor state failed', String(e)); }
  }

  // gallery-boss/cards.py + pool.json from the boss branch, and for each card a stand-in for its picture (saved-engine.js, galleryFolder).
  let galleryAsked = null; let posted = null; let edits = '{}';   // posted: those cards as their posts are now; edits: what of that the engine has to know
  const galleryFiles = () => (galleryAsked = galleryAsked || Promise.all(['cards.py', 'pool.json'].map((f) => retry(() => askText(POOL_SRC + f, { cache: 'no-cache' })))));
  // What the match will probably need from the gallery is asked for while Python still loads.
  let usesGallery = false;   // (what this player's own side needs; the other player's cards can need more)
  function expectGallery() {
    reading.wait = 8000;   // (rather a moment longer than yesterday's cards)
    usesGallery = isGallery || dcDeck || !!duelRoom; if (!usesGallery) return;   // (a deck of ours, or random effects)
    readPool(); galleryIndex(); galleryFiles().catch(() => { /* prepareGallery asks and says so */ });
  }
  async function prepareGallery() {
    let got;
    try { got = await galleryFiles(); } catch (e) { note('gallery cards failed', String(e)); throw downloadError(); }
    // (a saved engine with older gallery cards is only used when the match doesn't need them)
    if (poolIn && poolIn !== await poolOf(got)) { await forgetSaved(); throw new Error('The gallery cards were just updated. Refresh to play with them.'); }
    const [view, index] = await Promise.all([readPool(), galleryIndex()]);
    const { files, cards } = galleryFolder(got, (key) => !!poolPicture(index, key)); let none = 0;
    for (const [key, file] of cards) { const at = poolPicture(index, key); if (at) standIns.set(hashBytes(file), at); else none++; }
    writeFiles([...files, ['/dc/custom_content/gallery_pool.json', got[1]]]);
    py.globals.get('wz_use_pool')(true);
    posted = view && asPosted(view, index); edits = JSON.stringify(view && index ? poolEdits(view, posted) : {}); py.globals.get('wz_pool_edits')(edits);
    // (their souls: a heart in the soul's colour until its small picture is here)
    gallerySouls = poolSouls(posted, null); showDeckLine();
    poolSoulPictures(view, index).then((x) => { for (const s of gallerySouls) if (x.get(s.art)) { s.picture = x.get(s.art); registerArt(`/images/souls/${s.key}.png`, s.picture); } });
    note('gallery loaded', { cards: cards.size, withoutPicture: none });
  }

  // Card test mode (bottom left): "+ Custom card" plays Pick a Blueprint (gallery.py): choose a gallery
  // card for your hand. 1.9.2: "+ Custom artifact" (a gallery artifact) and "Card Spawner" (any card in
  // the engine, with your own cost/ATK/HP) add things straight away through the same command: the page
  // sets the spawn (match.py wz_spawn) and match.py runs it instead of Pick a Blueprint. Your turn only.
  const SP_STYLE = 'position:fixed;z-index:1001;width:300px;background:#1b1b1f;border:1px solid rgba(255,255,255,0.2);border-radius:8px;box-shadow:0 4px 18px rgba(0,0,0,0.5);color:#eee;font-size:13px;display:none;overflow:hidden';
  const SP_INPUT = 'width:100%;box-sizing:border-box;padding:6px 8px;margin-bottom:6px;background:#111;color:#eee;border:1px solid #444;border-radius:4px';
  let spawnList = null;
  function spawnables() {
    if (spawnList) return spawnList;
    try {
      const raw = JSON.parse(String(py.globals.get('wz_spawn_list')()));
      const $ = W.jQuery;
      // (1: the singular name, e.g. "Jerry" not "Jerrys": card names are {{PLURAL:…}} in UC's text)
      const tr = (key, fallback) => { try { const t = $ && $.i18n ? $.i18n(key, 1) : ''; return t && t !== key ? String(t).replace(/<[^>]*>/g, '').trim() : fallback; } catch { return fallback; } };
      // An artifact whose text starts with "Goal" is a quest, whatever the engine calls its rarity.
      const artRarity = (rarity, text) => (/^\s*goal\b/i.test(text) ? 'QUEST' : String(rarity || '').toUpperCase());
      spawnList = {
        // custom / gallery: 2 = made in the DC Editor (1.10.0); picked = ticked in its Test my Card
        cards: raw.cards.map(([id, name, monster, cost, atk, hp, rarity, custom]) => ({ id, name: tr('card-name-' + id, name), engineName: name, monster: !!monster, cost, atk, hp, rarity, custom: !!custom, mine: custom === 2, picked: pickedIds.has(id) })),
        artifacts: raw.artifacts.map(([id, name, rarity, gallery]) => { const text = tr('artifact-' + id, ''); return { id, name: tr('artifact-name-' + id, name), rarity: artRarity(rarity, text), gallery: !!gallery, mine: gallery === 2, picked: pickedIds.has(id), text }; })
      };
    } catch (e) { note('spawn list failed', String(e)); spawnList = { cards: [], artifacts: [] }; }
    return spawnList;
  }
  function spawnState() { try { return JSON.parse(String(py.globals.get('wz_spawn_state')())); } catch { return { hand: 0, max: 7, myMove: true }; } }
  // Returns '' when sent, or why not.
  function spawnNow(spec) {
    if (!started || !py) return 'The match hasn\'t started yet.';
    const st = spawnState();
    if (!st.myMove) return 'Wait for your turn.';
    if (spec.card && st.hand >= st.max) return `Your hand is full (${st.max} cards).`;
    py.globals.get('wz_spawn')(JSON.stringify(spec));
    holdReplies('deltacardsAddCard');
    pushToEngine(JSON.stringify({ action: 'deltacardsAddCard' }));
    return '';
  }
  // A dark draggable panel: header (drag, ×), body. Opened by its button; shown at the button's right.
  function spawnPanel(title, corner = false) {
    const panel = el('div', { style: SP_STYLE });
    const close = el('span', { style: 'float:right;cursor:pointer;opacity:.7', title: 'Close' }, '×');
    const header = el('div', { style: 'padding:10px 12px;font-weight:600;cursor:move;background:rgba(255,255,255,0.06);border-bottom:1px solid rgba(255,255,255,0.15)' }, title, close);
    const body = el('div', { style: 'padding:10px 12px' });
    panel.append(header, body);
    close.addEventListener('click', () => { panel.style.display = 'none'; });
    let drag = null;
    header.addEventListener('mousedown', (e) => { if (e.target === close) return; const r = panel.getBoundingClientRect(); drag = [e.clientX - r.left, e.clientY - r.top]; });
    document.addEventListener('mousemove', (e) => {
      if (!drag) return;
      panel.style.left = Math.max(0, Math.min(innerWidth - 60, e.clientX - drag[0])) + 'px';
      panel.style.top = Math.max(0, Math.min(innerHeight - 40, e.clientY - drag[1])) + 'px';
      panel.style.bottom = 'auto';
    });
    document.addEventListener('mouseup', () => { drag = null; });
    const log = el('div', { style: 'margin-top:8px;max-height:90px;overflow-y:auto;font-size:11px;color:#7fdc7f;font-family:ui-monospace,Consolas,monospace' });
    const say = (text, bad) => { const line = el('div', bad ? { style: 'color:#ff8a8a' } : {}, text); log.append(line); log.scrollTop = log.scrollHeight; };
    document.body.append(panel);
    return { panel, body, log, say, toggle(btn) {
      const open = panel.style.display === 'none';
      if (open && !panel.style.top && !panel.style.bottom) {
        if (corner) { panel.style.top = '80px'; panel.style.left = (innerWidth - 316) + 'px'; }   // top right, out of the artifacts' way
        else { const r = btn.getBoundingClientRect(); panel.style.left = Math.min(innerWidth - 310, r.left) + 'px'; panel.style.bottom = (innerHeight - r.top + 8) + 'px'; }
      }
      panel.style.display = open ? 'block' : 'none';
      return open;
    } };
  }
  const resultsBox = () => el('div', { style: 'max-height:160px;overflow-y:auto;overflow-x:hidden;border:1px solid rgba(255,255,255,0.15);border-radius:4px;margin-bottom:8px;display:none' });
  function resultRow(text, title, onPick) {
    const row = el('div', { style: 'padding:6px 8px;cursor:pointer;overflow:hidden;text-overflow:ellipsis;white-space:nowrap', title: title || '' }, text);
    row.addEventListener('mouseenter', () => { row.style.background = 'rgba(255,255,255,0.1)'; });
    row.addEventListener('mouseleave', () => { row.style.background = ''; });
    row.addEventListener('click', onPick);
    return row;
  }

  // Any card in the engine (UC's and the gallery's) to your hand, with your own cost/ATK/HP.
  function cardSpawner() {
    const ui = spawnPanel('Card Spawner', true);
    let picked = null;
    const search = el('input', { type: 'text', placeholder: 'Search cards…', style: SP_INPUT });
    const results = resultsBox();
    const label = el('div', { style: 'margin-bottom:8px;color:#9ab' }, 'No card selected.');
    const field = (name) => {
      const input = el('input', { type: 'text', inputmode: 'numeric', placeholder: 'default', style: 'flex:1;padding:5px 7px;background:#111;color:#eee;border:1px solid #444;border-radius:4px' });
      ui.body.append(el('div', { style: 'display:flex;align-items:center;gap:8px;margin-bottom:6px' }, el('label', { style: 'width:60px;flex-shrink:0;color:#aaa' }, name), input));
      return input;
    };
    ui.body.append(search, results, label);
    const cost = field('Cost'), atk = field('Attack'), hp = field('HP');
    const go = el('button', { type: 'button', style: 'width:100%;padding:8px;margin-top:4px;background:#2e7d32;color:#fff;border:none;border-radius:4px;cursor:pointer;font-weight:600' }, 'Spawn');
    ui.body.append(go, ui.log);
    const pick = (c) => {
      picked = c;
      label.textContent = `Selected: ${c.name} (${c.monster ? 'Monster' : 'Spell'})`;
      for (const i of [atk, hp]) { i.disabled = !c.monster; i.style.opacity = c.monster ? '1' : '0.4'; }
      // The card's own stats fill the boxes; change any of them before spawning.
      cost.value = String(c.cost); atk.value = c.monster ? String(c.atk) : ''; hp.value = c.monster ? String(c.hp) : '';
      atk.placeholder = hp.placeholder = c.monster ? '' : '-';
      results.style.display = 'none';
      search.value = c.name;
    };
    // An empty search lists your DC Editor cards (the ones ticked in Test my Card first); typing searches
    // everything, yours first.
    const list = () => {
      const q = search.value.trim().toLowerCase();
      results.replaceChildren();
      const all = spawnables().cards;
      const hits = (q ? all.filter((c) => c.name.toLowerCase().includes(q) || c.engineName.toLowerCase().includes(q)) : all.filter((c) => c.mine))
        .sort((a, b) => b.picked - a.picked || b.mine - a.mine || (a.name.toLowerCase().startsWith(q) ? 0 : 1) - (b.name.toLowerCase().startsWith(q) ? 0 : 1) || a.name.localeCompare(b.name)).slice(0, 25);
      for (const c of hits) results.append(resultRow(`${c.picked ? '★ ' : ''}${c.name}  ·  ${c.monster ? 'Monster' : 'Spell'}${c.mine ? '  ·  yours' : c.custom ? '  ·  custom' : ''}`, c.rarity, () => pick(c)));
      results.style.display = hits.length ? 'block' : 'none';
    };
    search.addEventListener('input', list);
    search.addEventListener('focus', () => { if (!search.value.trim()) list(); });
    if (editorNote) ui.body.append(el('div', { style: 'margin-top:6px;color:#888;font-size:11px' }, editorNote));
    const num = (i) => { const v = i.value.trim(); if (!v || i.disabled) return null; const n = Number(v); return Number.isInteger(n) && n >= 0 && n <= 99 ? n : NaN; };
    // Test my Card (1.10.0): every card ticked in the editor, one after another, while the hand has room
    const mineCards = () => spawnables().cards.filter((c) => c.picked);
    if (mineCards().length) {
      const addAll = el('button', { type: 'button', id: 'wzb-spawn-picked', style: 'width:100%;padding:8px;margin-top:6px;background:#1e5b8a;color:#fff;border:none;border-radius:4px;cursor:pointer;font-weight:600' }, 'Add all to my hand');
      addAll.title = 'The cards you ticked in the DC Editor\'s Test my Card';
      addAll.addEventListener('click', async () => {
        addAll.disabled = true;
        try {
          for (const c of mineCards()) {
            const before = spawnState().hand;
            const why = spawnNow({ card: c.id, cost: null, attack: null, hp: null });
            if (why) { ui.say(why, true); break; }
            for (let i = 0; i < 30 && spawnState().hand === before; i++) await sleep(100);   // wait for it to land
            ui.say(`Spawned ${c.name}`);
          }
        } finally { addAll.disabled = false; }
      });
      ui.body.insertBefore(addAll, ui.log);
    }
    go.addEventListener('click', () => {
      if (!picked) { ui.say('Pick a card first.', true); return; }
      const spec = { card: picked.id, cost: num(cost), attack: picked.monster ? num(atk) : null, hp: picked.monster ? num(hp) : null };
      if ([spec.cost, spec.attack, spec.hp].some((n) => Number.isNaN(n))) { ui.say('Stats are whole numbers from 0 to 99.', true); return; }
      const why = spawnNow(spec);
      if (why) { ui.say(why, true); return; }
      const shown = { cost: spec.cost ?? picked.cost, atk: spec.attack ?? picked.atk, hp: spec.hp ?? picked.hp };
      ui.say(`Spawned ${picked.name} (${picked.monster ? `${shown.cost}G ${shown.atk}/${shown.hp}` : `${shown.cost}G`})`);
    });
    return ui;
  }

  // A gallery artifact (or any of the engine's, ticked) added to yours.
  function artifactSpawner() {
    const ui = spawnPanel('Custom Artifacts');
    const search = el('input', { type: 'text', placeholder: 'Search artifacts…', style: SP_INPUT });
    // Gallery artifacts only, until "Show UC Artifacts" (the button says what a click does).
    let showUc = false;
    const all = el('button', { type: 'button', style: 'display:block;margin-bottom:6px;padding:4px 8px;background:#2a2a30;color:#ddd;border:1px solid #555;border-radius:4px;cursor:pointer' }, 'Show UC Artifacts');
    const list = el('div', { style: 'max-height:220px;overflow-y:auto;overflow-x:hidden;border:1px solid rgba(255,255,255,0.15);border-radius:4px' });
    ui.body.append(search, all, list,
      el('div', { style: 'margin-top:6px;color:#888;font-size:11px' }, 'Click one to add it to your artifacts (your turn).'), ui.log);
    const draw = () => {
      const q = search.value.trim().toLowerCase();
      const arts = spawnables().artifacts.filter((a) => (showUc || a.gallery) && (!q || a.name.toLowerCase().includes(q)))
        .sort((a, b) => b.picked - a.picked || b.mine - a.mine || b.gallery - a.gallery || a.name.localeCompare(b.name)).slice(0, 200);
      list.replaceChildren(...arts.map((a) => resultRow(`${a.picked ? '★ ' : ''}${a.name}  ·  ${a.rarity}${a.mine ? '  ·  yours' : a.gallery ? '' : '  ·  UC'}`, a.text, () => {
        const why = spawnNow({ artifact: a.id });
        ui.say(why || `Added ${a.name}`, !!why);
      })));
      if (!arts.length) list.append(el('div', { style: 'padding:6px 8px;color:#888' }, showUc || q ? 'No match.' : 'No gallery artifacts.'));
    };
    search.addEventListener('input', draw);
    all.addEventListener('click', () => { showUc = !showUc; all.textContent = showUc ? 'Hide UC Artifacts' : 'Show UC Artifacts'; draw(); });
    return { ...ui, draw };
  }

  function addCustomButton() {
    if (!document.body) return;
    const btn = (label, title, color) => el('button', { type: 'button', title, style: `padding:6px 10px;background:${color};color:#000;border:0;font-weight:bold;cursor:pointer` }, label);
    const b = btn('+ Custom card', 'Choose a gallery card for your hand (your turn only)', '#ff0');
    b.id = 'wzb-add';
    const ba = btn('+ Custom artifact', 'Add a gallery artifact to yours (your turn only)', '#ff0');
    ba.id = 'wzb-art';
    const bs = btn('Card Spawner', 'Any card to your hand, with your own stats. Right-click: open by itself', '#9be7a0');
    bs.id = 'wzb-spawner';
    // Groups of 20 (the choice window can't take every card at once): pick a group, then the button.
    const ids = ((customView && customView.cards) || []).map((c) => c.fixedId).filter((i) => i < 7100900).sort((x, y) => x - y);
    const pick = el('select', { id: 'wzb-group', title: 'Which 20 gallery cards the button shows', style: 'position:fixed;left:8px;bottom:42px;z-index:1000;padding:4px;background:#222;color:#fff;border:1px solid #ff0' });
    for (let g = 0; g * 20 < ids.length; g++) pick.append(el('option', { value: String(g) }, `Cards ${g * 20 + 1}–${Math.min(ids.length, g * 20 + 20)}`));
    b.addEventListener('click', () => {
      if (!started || !py) return;
      try { py.globals.get('wz_spawn')(''); py.globals.get('wz_gallery_group')(Number(pick.value) || 0); } catch (e) { note('card group failed', String(e)); }
      holdReplies('deltacardsAddCard');
      pushToEngine(JSON.stringify({ action: 'deltacardsAddCard' }));
    });
    let arts = null, spawner = null;
    ba.addEventListener('click', () => { if (!arts) arts = artifactSpawner(); if (arts.toggle(ba)) arts.draw(); });
    const AUTO = 'wzBossSpawnerOpen';
    const openSpawner = () => { if (!spawner) spawner = cardSpawner(); return spawner.toggle(bs); };
    bs.addEventListener('click', openSpawner);
    bs.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      let on = false;
      try { on = localStorage.getItem(AUTO) !== '1'; localStorage.setItem(AUTO, on ? '1' : '0'); } catch { /* no storage */ }
      bs.style.outline = on ? '2px solid #2e7d32' : '';
      bs.title = on ? 'Opens by itself in card tests. Right-click: stop that' : 'Any card to your hand, with your own stats. Right-click: open by itself';
    });
    // Card Spawner sits above the group picker and + Custom card (a third button in the row reached the hand).
    bs.style.cssText += ';position:fixed;left:8px;bottom:76px;z-index:1000';
    const bar = el('div', { id: 'wzb-tools', style: 'position:fixed;left:8px;bottom:8px;z-index:1000;display:flex;gap:6px' }, b, ba);
    document.body.append(bs, pick, bar);
    let auto = fromEditor && pickedIds.size > 0;   // 1.10.0: opened from the DC Editor's Test my Card
    try { if (localStorage.getItem(AUTO) === '1') { bs.style.outline = '2px solid #2e7d32'; auto = true; } } catch { /* no storage */ }
    if (auto) openSpawner();
  }

  // A boss's dialogue line text (sent by the engine just before UC's own getDialog event).
  function loadText(text) {
    try {
      const $ = W.jQuery;
      const entries = Object.fromEntries(Object.entries(JSON.parse(text).entries || {}).map(([k, v]) => [k, String(v).replace(/\$/g, '＄')]));
      if ($ && $.i18n) {
        const locales = [...new Set(['en', $.i18n().locale].filter(Boolean))];
        $.i18n().load(Object.fromEntries(locales.map((l) => [l, entries])));
      }
    } catch (e) { note('dialogue text failed', String(e)); }
  }

  let starting = false;
  async function startMatch() {
    if (!engineReady || !myDeck || started || starting) return;
    starting = true;
    updateGo();
    const botSpec = bossId === 'gallerytest' ? 'gallerytest' : `boss:${bossId}:${mode}`;
    const seed = Math.floor(Math.random() * 1e9);
    const waits = matchWaits('uc');
    thinkRange = THINK.uc;
    latencyMs = 150;
    bossLook = BOSS_LOOK[bossId] || null;
    customLook = await resolveCustomLook(bossLook, DEFAULT_ART_BASE, note);
    hideBossArtifacts = hiddenBossArtifacts(bossId);
    waveCfg = BOSS_WAVES[bossId] || null;
    waveArmed = false; lastCounter = null;
    blackOutOn = !animationsOff;
    blackOutWait = (waits && waits.BLACK_OUT) || 0.7;
    let started_ = null;
    try {
      py.globals.get('wz_ai_set')(!lobotomized);
      setLooks();
      started_ = JSON.parse(py.globals.get('wz_start')(JSON.stringify(testSoul ? { ...myDeck, soul: testSoul } : myDeck), botSpec, selfName(), seed, JSON.stringify(waits), false, 'none', true));
    } catch (e) {
      const msg = String(e && e.message || e);
      showError('The engine refused this match:\n' + (msg.split('\n').filter(Boolean).slice(-3).join('\n') || msg));
      starting = false;
      updateGo();
      return;
    }
    started = true;
    note('match started', { you: myDeck.soul, cpu: botSpec, seed, animationsOff, omegaDebug, lobotomized, notes: started_.notes });
    stats.times.start = Math.round(performance.now() - t0);
    stats.match = { you: myDeck.soul, cpu: botSpec, notes: started_.notes };
    ui.ov.remove();
    if (bossId === 'omega' && omegaDebug) startPointsOverlay();
    if (bossId === 'gallerytest') addCustomButton();
    startWatch();
    for (const text of outbox.splice(0)) pushToEngine(text);
    if (fake) fake._open();
  }

  // ---------- custom art on the page: the game asks for images/cards/<name>.png ----------
  // (art-swap.js; registerArt also notes where each gallery picture is, for viewers, watchContent)
  const artSwap = createArtSwap(W, note);
  const hookArt = artSwap.hookArt;
  function registerArt(path, url) {
    artSwap.registerArt(path, url);
    if (isGalleryPicture(url)) artUrls[path] = url;   // (viewers take it from the gallery too)
  }
  function serveCustomArt(built) {
    const pics = {};         // the engine's address of a picture → the one to show
    const empty = new Set(); // gallery cards without a picture (prepareGallery's blank file)
    for (const [u, a] of Object.entries(built.assets || {})) {
      const bin = Uint8Array.from(atob(a.b64), (c) => c.charCodeAt(0));
      pics[u] = standIns.get(hashBytes(bin)) || URL.createObjectURL(new Blob([bin], { type: a.type || 'image/png' }));
      if (a.b64 === BLANK_PNG) empty.add(u);
    }
    const v = built.view || {};
    for (const c of v.cards || []) {
      if (c.imageUrl && pics[c.imageUrl]) {
        registerArt(`/images/cards/${c.image}.png`, pics[c.imageUrl]);
        if (c.baseImage) registerArt(`/images/cards/${c.baseImage}.png`, pics[c.baseImageUrl || c.imageUrl] || pics[c.imageUrl]);
      }
    }
    for (const a of v.artifacts || []) {
      if (a.imageUrl && pics[a.imageUrl]) {
        registerArt(`/images/artifacts/${a.image}.png`, pics[a.imageUrl]);
        registerArt(`/images/artifacts/overlays/${a.image}.png`, pics[a.overlayUrl] || pics[a.imageUrl]);
      }
    }
    for (const sl of v.souls || []) if (sl.imageUrl && pics[sl.imageUrl]) registerArt(`/images/souls/${sl.name}.png`, pics[sl.imageUrl]);
    // DC Editor cards (card test): uploaded pictures come from the editor's own database (a picture
    // that isn't there any more shows as nothing rather than asking UC's server for it)
    const mine = (id) => editorArt[id] || (duelRoom ? HIDDEN_ART : MISSING_GIF);   // (the other player's pictures: only after "Show pictures", duel/pictures.js)
    for (const c of v.cards || []) if (c.clientAssetId) registerArt(`/images/cards/${c.image}.png`, mine(c.clientAssetId));
    for (const a of v.artifacts || []) {
      if (a.clientAssetId) registerArt(`/images/artifacts/${a.image}.png`, mine(a.clientAssetId));
      // 1.10.0: editor quests use Deltacards' default meter (their own sprite); meter pictures are no longer made
      if (a.clientAssetId) registerArt(`/images/artifacts/overlays/${a.image}.png`, mine(a.clientAssetId));
    }
    // Enchantments: slot background, overlay and battle-log icon (the log uses the background, as in
    // Deltacards' own bridge). One without any picture gets the look picked on the Deltacards tab.
    const look = enchantLook();
    for (const en of v.enchantments || []) {
      const real = (u) => (empty.has(u) ? null : pics[u]);
      const ov = real(en.overlayUrl); const bg = real(en.backgroundUrl) || (en.clientAssetId && editorArt[en.clientAssetId]) || (ov ? null : enchantPicture(en.name, look));
      registerArt(`/images/enchants/backgrounds/${en.name}.png`, bg || MISSING_GIF);
      registerArt(`/images/enchants/overlays/${en.name}.png`, ov || MISSING_GIF);
      registerArt(`/images/enchants/logs/${en.name}.png`, bg || ov || MISSING_GIF);
    }
    if (bossId === 'gallery' || duelBosses.some((b) => b && b.id === 'gallery')) {
      registerArt('/images/avatars/Wz_Wiza.png', WIZA_AVATAR);
      registerArt('/images/profiles/Wz_Wiza.png', WIZA_PROFILE);
      // Balance's status icon (16×16 green check): UC draws images/powers/<status name>.png.
      registerArt('/images/powers/Balance.png', BALANCE_ICON);
    }
    // Anything else of ours without a picture: a blank one, never a request UC can only answer with "not found".
    for (const c of v.cards || []) for (const n of [c.image, c.baseImage]) if (/^deltacards_/.test(n || '') && !artSwap.has(`/images/cards/${n}.png`)) registerArt(`/images/cards/${n}.png`, MISSING_GIF);
    for (const a of v.artifacts || []) for (const d of ['', 'overlays/']) if (/^deltacards_/.test(a.image || '') && !artSwap.has(`/images/artifacts/${d}${a.image}.png`)) registerArt(`/images/artifacts/${d}${a.image}.png`, MISSING_GIF);
    // A DC Editor card's visible counter (card memory shown on the card) has no UC icon: a small gold diamond.
    registerArt('/images/powers/WzCounter.png', WZ_COUNTER_ICON);
    registerArt('/images/powers/WzTough.png', '/images/powers/Armor.png');   // "takes N less DMG": Armor's icon with a number
    // Boss souls have no icon on UC's server: bosses use UC's standard MONSTER soul icon.
    for (const s of BOSS_SOULS) { registerArt(`/images/souls/${s}.png`, '/images/souls/MONSTER.png'); registerArt(`/images/breakAnimations/${s}_Soul_Break.gif`, '/images/breakAnimations/DETERMINATION_Soul_Break.gif'); }
    // Custom souls: their sprite (or a heart in their colour), the breaking animation of the closest normal soul, their colour.
    for (const s of [...gallerySouls, ...editorSouls]) { registerArt(`/images/souls/${s.key}.png`, s.picture); registerArt(`/images/breakAnimations/${s.key}_Soul_Break.gif`, `/images/breakAnimations/${nearestSoul(s.color)}_Soul_Break.gif`); }
    if (gallerySouls.length + editorSouls.length && !document.getElementById('wzb-souls')) { const st = document.createElement('style'); st.id = 'wzb-souls'; st.textContent = soulCss([...gallerySouls, ...editorSouls]); (document.head || document.documentElement).append(st); }
    note('custom art served', artSwap.size());
    if (artSwap.size()) hookArt();
  }

  // Your cards' and the gallery cards' texts, with the words the game colours or underlines as its own codes (deltacards/card-text.js).
  // A gallery card has the name and text its post has now. The bosses' own texts are written with codes already.
  function formatTexts(built) {
    try {
      const v = built.view || {}; const tr = built.translations || {}; for (const id of Object.keys(built.multi || {})) if (typeof tr[`card-${id}`] === 'string') tr[`card-${id}`] = dropSoulNames(tr[`card-${id}`]);
      const now = new Map(posted ? [...posted.cards, ...posted.artifacts].map((c) => [c.id, c]) : []);
      for (const c of [...(v.cards || []), ...(v.artifacts || [])]) { const id = c.fixedId ?? c.id; const p = now.get(id); if (p) { const k = `${'typeCard' in c ? 'card' : 'artifact'}-name-${id}`; if (k in tr) tr[k] = p.name.replace(/[<>]/g, ''); c.name = p.name; } }
      const post = new Set([...galleryIn].filter(([, ref]) => ref).map(([id]) => numericId(id)));   // the gallery's cards with blocks: a name in them means the game's card first
      const format = cardTextFormatter(W, { cards: (v.cards || []).map((c) => ({ id: c.fixedId, name: tr[`card-name-${c.fixedId}`] || c.name })), artifacts: v.artifacts || [], keywords: editorWords.keywords, tribes: editorWords.tribes, tribeCodes: tribeCodes(allTribes()), switchSoul: (gallerySouls.find((s) => s.name === 'SWITCH') || {}).key });
      if (posted && W.jQuery && W.jQuery.i18n) W.jQuery.i18n().load({ en: Object.fromEntries(Object.entries(tr).filter(([k]) => /^enchant-/.test(k) && !/-desc$/.test(k)).map(([k, n]) => [k, String(n).replace(/\$/g, '＄')])) });   // (texts mention these by name)
      for (const k of Object.keys(tr)) {
        const id = Number((/^(?:card|artifact)-(\d+)$/.exec(k) || [])[1]); const p = now.get(id);
        if (id && isPoolId(id)) tr[k] = p && p.typed ? format(p.typed.text, p.typed) : format(tr[k], {}); else if (id >= 1e9) tr[k] = format(tr[k], post.has(id) ? {} : null);
        else if (/^enchant-gallery-.*-desc$/.test(k)) { const x = posted && (posted.notes || {})[k.slice(8, -5).toUpperCase().replace(/-/g, '_')]; tr[k] = x ? format(x.text, x) : format(tr[k], {}); }
      }
      for (const k of Object.keys(editorKeywords)) if (k.endsWith('-desc')) editorKeywords[k] = format(editorKeywords[k]);
      // (UC asks for a soul's texts by its name in small letters)
      for (const s of [...gallerySouls, ...editorSouls]) { tr[`soul-${s.key.toLowerCase()}`] = s.name; tr[`soul-${s.key.toLowerCase()}-desc`] = s.typed ? format(s.typed.text, s.typed) : format(s.text, s.pool ? {} : null); }
    } catch (e) { note('card texts not formatted', String(e)); }
  }
  const allTribes = () => { if (posted) for (const c of posted.cards) if (c.ownTribes) ownTribes.set(c.id, readTribes(c.ownTribes)); return [...new Map([...ownTribes.values()].flat().map((t) => [t.code, t])).values()]; };
  // spells of several souls: [{ name, colors }]
  function multiNames(built) {
    const color = (s) => soulColor(s) || ([...gallerySouls, ...editorSouls].find((x) => x.key === s) || {}).color || '#ffffff'; const tr = built.translations || {};
    return Object.entries(built.multi || {}).filter(([id]) => tr[`card-name-${id}`]).map(([id, souls]) => ({ name: String(tr[`card-name-${id}`]).replace(/\$/g, '＄'), colors: souls.map(color) }));
  }
  function showCustomOnPage(built) {
    lastBuilt = built;
    customView = built.view;
    serveCustomArt(built);
    blendNames(new Map(multiNames(built).map((x) => [x.name, x.colors])));
    const $ = W.jQuery;
    if ($ && $.i18n) {
      // UC's translation parser (jquery.i18n) reads "$" as a placeholder ($1…), so a text like
      // "Fluffy $$$$ing Tail" throws while a card is drawn and freezes the game: show "＄" instead.
      const tr = Object.fromEntries(Object.entries(built.translations || {}).map(([k, v]) => [k, typeof v === 'string' ? v.replace(/\$/g, '＄') : v]));
      // (a text that's empty would show its own code, "card-1234")
      for (const [kind, list] of [['card', customView.cards], ['artifact', customView.artifacts]]) for (const c of list || []) { const k = `${kind}-${c.fixedId ?? c.id}`; if (!tr[k]) tr[k] = '\u200b'; }
      const locales = [...new Set(['en', $.i18n().locale].filter(Boolean))];
      $.i18n().load(Object.fromEntries(locales.map((l) => [l, tr])));
    }
    // game.js plays a Legendary/DT card's own theme as /musics/cards/<Name>.ogg; Wizascript's cards have none there: the
    // player's own and the gallery's can have a theme (deltacards/theme.js), the others stay quiet.
    for (const c of customView.cards || []) {
      for (const n of [c.name, (built.translations || {})[`card-name-${c.fixedId}`]]) if (n) customJingles.add(jingleKey(n));
      const theme = c.fixedId >= 1e9 && [c.name, (built.translations || {})[`card-name-${c.fixedId}`]].map((n) => n && editorThemes.get(jingleKey(n))).find(Boolean);
      if (theme) for (const n of [c.name, (built.translations || {})[`card-name-${c.fixedId}`]]) if (n) customThemes.set(jingleKey(n), theme);
    }
    // The gallery cards' approved themes come in the background: a match never waits for them.
    const shown = customView; if ((shown.cards || []).some((c) => isPoolId(c.fixedId))) poolThemes().then((themes) => {
      for (const c of shown.cards) if (themes.has(c.fixedId)) for (const n of [c.name, (built.translations || {})[`card-name-${c.fixedId}`]]) { const t = themes.get(c.fixedId); const k = n && jingleKey(themeName(t, n)); if (k && !customThemes.has(k)) customThemes.set(k, t); }
      if (themes.size) note('gallery themes', themes.size);
    });
    if ([...galleryIn.values()].some(Boolean)) galleryThemes().then((themes) => {
      const ids = JSON.parse(String(py.globals.get('wz_editor_state')())).ids || {}; const at = new Map([...galleryIn].map(([id, k]) => [ids[id], k]));
      for (const c of shown.cards || []) { const t = themes[at.get(c.fixedId)]; if (t) for (const n of [c.name, (built.translations || {})[`card-name-${c.fixedId}`]]) if (n && !customThemes.has(jingleKey(n))) customThemes.set(jingleKey(n), t); }
    });
    const cards = (customView.cards || []).map((c) => ({ ...c, quantity: 0, selectCards: [], ownerId: 0, playedTurn: -1, drawnTurn: -1 }));
    if (Array.isArray(W.allCards)) {
      const have = new Set(W.allCards.map((c) => c.fixedId));
      for (const c of cards) if (!have.has(c.fixedId)) W.allCards.push(c);
    }
    if (allTribes().length) { loadTribeTexts(W, allTribes()); hookTribes(W, { of: (c) => ownTribes.get(c.fixedId || c.id) || [] }); }
    if (ownKeywords.size) hookKeywords(W, { of: (c) => ownKeywords.get(c.fixedId || c.id) || [] });
    note('custom content', customView.contentIds);
  }

  // ---------- score overlay (Omega Flowey, temporary debug) ----------
  // Board points of both sides (the numbers the boss's Save/Load choices use), bottom-left.
  let pointsBox = null;
  function startPointsOverlay() {
    pointsBox = el('div', {
      id: 'wzb-points-box',
      style: 'position:fixed;left:8px;bottom:8px;z-index:1000;padding:6px 9px;background:rgba(0,0,0,.8);color:#fff;border:1px solid #fff;font:12px/1.35 monospace;pointer-events:none;white-space:pre',
    }, 'Points: waiting…');
    document.body.append(pointsBox);
    note('score overlay on');
  }
  // Updated from 'wzPoints' messages: the engine sends one after every step that changed the numbers,
  // in order with the game's own messages, so the numbers match what the page is showing.
  function showPoints(text) {
    if (!pointsBox) return;
    let d;
    try { d = JSON.parse(JSON.parse(text).points); } catch (e) { pointsBox.textContent = 'Points: ' + e; return; }
    if (d.error) { pointsBox.textContent = 'Points: ' + d.error; return; }
    const f = (n) => (Math.round(n * 10) / 10).toFixed(1);
    const lines = [`Boss ${f(d.boss)}  |  You ${f(d.you)}  (margin ${f(d.boss - d.you)})`];
    lines.push(d.saved ? `Saved: Boss ${f(d.saved.boss)}  |  You ${f(d.saved.you)}  (margin ${f(d.saved.boss - d.saved.you)})` : 'Saved: none');
    if (d.last) lines.push(`Last: ${d.last[0]} (turn ${d.last[1]})`);
    if (d.decay) lines.push(`Loads of this save: ${d.decay[0]}  |  roll bonus: ${d.decay[2] || 0}%  |  decay Save chance: ${d.decay[1]}%`);
    if (d.tune) lines.push(`Save ${d.tune[0]}..${d.tune[1]}  |  Load ${-d.tune[2] || 0}..${-d.tune[3] || 0}`);
    pointsBox.textContent = lines.join('\n');
    stats.pointsShown = (stats.pointsShown || 0) + 1;
  }


  // ---------- a match between two players (1.10.0) ----------
  // Both browsers run this same page and the same match; the room (Worker src/duel.js) gives every move its place and its
  // dice. deltacards/duel/net.js has the room and the decks, py/duel.py the engine's side.

  const WHY = {
    versions: 'Your versions don\'t match. Both of you: update Wizascript, then refresh and make a new match.',
    desync: 'The two games stopped matching, so the match was closed. It has no result.', crash: 'An effect stopped the match. It has no result.',
    left: 'This match was cancelled: both players were gone.', long: 'This match was open for too long and was closed.', gone: 'This match doesn\'t exist any more.',
    paused: 'Deltacards multiplayer is paused for now.', offline: 'The connection to the match was lost.', replaced: 'This match is open on another page.', over: 'The match has ended.', owner: 'This match was closed by the Wizascript team.',
    cards: 'This match was closed: a deck had more blacklisted cards than it was searched with. It has no result.', noshow: 'Your opponent didn\'t show up, so this match was closed.',
  };
  const duel = duelRoom ? (() => {
    let room = isRoom(duelRoom) ? duelRoom : null; let net = null; let seat = 0; let setup = null; let done = null; let over = false;
    let ready = false; let goNow = false; const moves = []; const mineAt = new Map(); let lastMine = null; let others = []; let bar = null; let part = {};
    const setupHere = new Promise((r) => { done = r; });
    const call = (name, ...a) => py.globals.get(name)(...a);

    // ---- before the match ----
    function page(box, go) {
      go.remove();   // it starts by itself
      const sel = el('select', { id: 'wzd-deck', style: 'background:#000;color:#fff;border:1px solid #888;padding:4px;max-width:100%' }, el('option', {}, 'Reading your decks…'));
      const alt = el('input', { id: 'wzd-alt', type: 'checkbox', style: 'margin:0 6px 0 0;vertical-align:-2px' }); alt.checked = true;
      const start = el('input', { id: 'wzd-go', type: 'button', class: 'btn btn-sm btn-success', value: room ? 'Join match' : 'Create match', disabled: '' });
      const form = el('div', { id: 'wzd-form', style: 'display:none;margin-bottom:14px' }, el('div', {}, 'Your deck: ', sel),
        room ? '' : el('div', { style: 'margin-top:8px', title: 'Except cards on either player\'s Blacklist. Off: only the game\'s own cards' }, el('label', { style: 'font-weight:normal;margin:0' }, alt, 'Random card effects can make gallery cards')), el('div', { style: 'margin-top:10px' }, start));
      const url = el('input', { id: 'wzd-link', type: 'text', readonly: '', style: 'flex:1;min-width:0;background:#000;color:#fff;border:1px solid #888;padding:4px' });
      const copy = el('input', { type: 'button', class: 'btn btn-sm btn-primary', value: 'Copy' });
      const link = el('div', { id: 'wzd-share', style: 'display:none;margin-bottom:14px' }, el('div', { style: 'margin-bottom:4px' }, 'Send this link to your opponent:'), el('div', { style: 'display:flex;gap:6px' }, url, copy));
      copy.addEventListener('click', async () => { url.select(); try { await navigator.clipboard.writeText(url.value); } catch (e) { document.execCommand('copy'); } copy.value = 'Copied'; setTimeout(() => { copy.value = 'Copy'; }, 1500); });
      start.addEventListener('click', () => begin(sel.value, alt.checked));
      box.querySelector('#wzb-row').before(form, link); box.querySelector('#wzb-sub').textContent = room ? 'You were invited to a match.' : 'Play against another Wizascript player.';
      part = { sel, form, link, url, go: start, sub: box.querySelector('#wzb-sub') };
    }
    const share = () => { part.url.value = duelUrl(room); part.link.style.display = ''; };
    async function begin(ref, altgen) {
      part.go.disabled = true; ui.err.textContent = '';
      try {
        const bundle = await bundleFor(W, ref); const look = myLook(W);
        const r = room ? await joinMatch(W, room, bundle, look) : await openMatch(W, bundle, look, altgen);
        rememberDeck(ref);
        if (!room) { room = r.room; history.replaceState(null, '', `/Spectate?wzDuel=${room}`); share(); }
        part.form.style.display = 'none'; connect(r.token);
      } catch (e) { part.go.disabled = false; showError(errorText(e)); }
    }
    function enter() {
      const token = room && seatToken(room);
      if (token) { connect(token); return; }
      if (!hasInstall()) showError(NOT_LINKED);
      part.form.style.display = ''; fillDecks(W, part.sel).then((n) => { part.go.disabled = !n; if (!n) showError('You have no finished deck.'); });
    }

    // ---- the room ----
    let token = null; let eng = null; let from = 0; const at = new Map();   // eng: whose turn it is in the engine; at: when each move was made (the room's clock)
    function connect(tok) { token = tok; net = connectRoom({ WebSocket: RealWebSocket, room, token, on }); }
    function on(m) {
      if (watching.on(m)) return;
      if (m.t === 'hi') { seat = m.seat; if (m.setup) haveSetup(m.setup); else if (!setup) { share(); part.sub.textContent = 'Waiting for your opponent…'; } if (m.started) { goNow = true; at.set(0, m.started); skew = Date.now() - (m.now || Date.now()); } peer(!!m.over || !m.setup || m.on[1 - m.seat]); if (started) { releaseChoiceHold(); call('wz_duel_again'); } else begun(); } else if (m.t === 'setup') { haveSetup(m.setup); playSoundOnce(); } else if (m.t === 'go') { goNow = true; begun(); } else if (m.t === 'm') { at.set(m.n, m.a); if (started) apply(m); else moves.push(m); } else if (m.t === 'peer') peer(m.on); else if (m.t === 'line') line(m.up); else if (m.t === 'stop') stopped(m.why);
    }
    function playSoundOnce() { try { new Audio('/sounds/playerJoined.wav').play().catch(() => {}); } catch (e) { /* no sound */ } }
    function haveSetup(s) { if (setup) return; setup = s; part.link.style.display = 'none'; part.form.style.display = 'none'; part.sub.textContent = `${s.names[seat]} vs ${s.names[1 - seat]}`; askPictures(s); done(s); }
    function stopped(why) {
      if (over || (why === 'over' && ended())) return; over = true; note('match closed', why); if (why !== 'replaced' && why !== 'offline') dropMatch(room); if (net) net.stop(); const text = WHY[why] || WHY.over;
      if (!started) { setStage("This match can't start.", null); showError(text); for (const k of ['form', 'link']) part[k].style.display = 'none'; const err = document.getElementById('wzb-err'); if (err && setup && setup.pvp) err.after(onward(why)); return; }
      if (bar) bar.remove(); buildNotice(text, why);
    }
    // From Deltacards PvP: the same search again, unless that wouldn't help.
    function onward(why) {
      const same = ['noshow', 'left', 'cards', 'desync', 'crash', 'long', 'offline'].includes(why); const a = el('a', { id: 'wzd-onward', class: 'btn btn-sm btn-primary', href: '/Play' }, same ? 'Search again' : 'Back to Play');
      if (same) a.addEventListener('click', (ev) => { ev.preventDefault(); askFor('pvp-again', '/Play'); }); return a;
    }
    const ended = () => { try { return !!py && started && call('wz_duel_over'); } catch (e) { return false; } };
    function buildNotice(text, why) {
      document.body.append(el('div', { id: 'wzd-notice', style: 'position:fixed;inset:0;z-index:100000;background:rgba(0,0,0,.8);display:flex;align-items:center;justify-content:center;color:#fff;font:15px/1.5 sans-serif' },
        el('div', { style: 'background:#111;border:2px solid #fff;padding:18px 22px;text-align:center;max-width:min(440px,90vw)' }, el('div', { style: 'margin-bottom:14px' }, text), setup && setup.pvp ? onward(why) : el('a', { class: 'btn btn-sm btn-primary', href: '/GamesList' }, 'Return to Lobby'), ' ', el('a', { class: 'btn btn-sm btn-primary', href: '/' }, 'Return Home'))));
    }
    // a small line at the top: the other player is gone, or your own connection is
    let isOn = true; let isUp = true;
    function showBar() {
      const text = !isUp ? 'Connection lost. Reconnecting…' : !isOn && setup ? `${setup.names[1 - seat]} left. They can still come back.` : '';
      if (!text || !started || over || ended()) { if (bar) bar.style.display = 'none'; return; }
      if (!bar) { bar = el('div', { id: 'wzd-bar', style: 'position:fixed;left:50%;top:6px;transform:translateX(-50%);z-index:1000;padding:3px 12px;background:rgba(0,0,0,.8);color:#fff;border:1px solid #fff;border-radius:10px;font:13px/1.5 sans-serif;pointer-events:none' }); document.body.append(bar); }
      bar.textContent = text; bar.style.display = '';
    }
    const peer = (v) => { isOn = v; showBar(); };
    const line = (v) => { isUp = v; showBar(); };

    // ---- the engine ----
    // your own cards keep what was never sent: their small pictures and themes
    function withMine(e, r) {
      if (!r) return e; const d = { ...e.definition }; const own = cleanDef(r.definition);
      for (const k of ['wzCustomTribes', 'wzKeywords']) if (d[k]) d[k] = d[k].map((x, i) => ({ ...x, icon: ((own[k] || [])[i] || {}).icon || null }));
      return { ...e, definition: d, wzTheme: r.wzTheme };
    }
    // Their own cards' pictures: a "?" until you press "Show pictures" (in the game room, or here while the match loads).
    let theirs = false;
    async function loadPictures() { if (theirs) return; theirs = true; try { for (const [id, url] of await getPictures(room, token)) if (!editorArt[id]) editorArt[id] = url; } catch (e) { theirs = false; note('pictures not read', String(e)); } }
    function askPictures(s) {
      if (part.pics || !s.decks[1 - seat].entities.some((e) => pictureOf(e.definition))) return; const box = el('input', { type: 'checkbox', id: 'wzd-pics', style: 'margin:0 6px 0 0;vertical-align:-2px' }); box.checked = picturesShown(room);
      part.pics = el('div', { style: 'margin-top:10px', title: 'Nobody has reviewed these pictures' }, el('label', { style: 'font-weight:normal;margin:0' }, box, `Show ${s.names[1 - seat]}'s card pictures`)); part.sub.after(part.pics);
      box.addEventListener('change', async () => {
        showPictures(room, box.checked); if (!lastBuilt) return;   // (they're put in place later)
        const own = new Set(s.decks[seat].entities.map((e) => pictureOf(e.definition)));
        if (box.checked) await loadPictures(); else { theirs = false; for (const e of s.decks[1 - seat].entities) { const id = pictureOf(e.definition); if (id && !own.has(id)) delete editorArt[id]; } }
        serveCustomArt(lastBuilt);
      });
    }
    async function prepare() {
      if (!setup) setStage('Ready when your opponent is.', 0.85);
      const s = await setupHere; setStage('Loading the cards…', 0.88);
      const wipe = (dir) => { for (const n of py.FS.readdir(dir)) if (n !== '.' && n !== '..') { const p = `${dir}/${n}`; if (py.FS.isDir(py.FS.stat(p).mode)) { wipe(p); py.FS.rmdir(p); } else py.FS.unlink(p); } };
      wipe('/dc/custom_content');
      if (s.pvp && await brokePromise(room, s.decks[1 - seat].deck)) { net.send({ t: 'bad', why: 'cards' }); return; }
      const got = mergeBundles(s.pvp ? await withGalleryCards(W, s.decks) : s.decks, seat); let shared = ''; const random = s.altgen ? await readRandom(got.random) : null;
      duelBosses = got.bosses; const files_ = [...new Set(duelBosses.filter(Boolean).map((b) => b.id))].sort().map((id) => { py.FS.writeFile(`/dc/custom_content/boss_${id}.py`, BOSS_FILES[id]); return BOSS_FILES[id]; });
      if (duelBoss()) customLook = await resolveCustomLook(BOSS_LOOK[duelBoss().id], DEFAULT_ART_BASE, note);
      if ((random && random.pool.length) || usesPool(got.decks) || duelBosses.some((b) => b && b.id === 'gallery')) { await prepareGallery(); shared = (await galleryFiles()).join('\n') + (edits === '{}' ? '' : edits); }
      await py.runPythonAsync(DUEL_PY);
      if (random && random.records.length) shared += JSON.stringify(random.records.map((r) => [r.contentId, r.definition, r.implementation, r.wzRandom]));
      if (got.entities.length || (random && random.records.length)) await prepareEditorCards(null, got, random);
      if (picturesShown(room)) await loadPictures();   // (after your own cards: a soul of theirs keeps its heart, and your pictures win)
      const built = JSON.parse(call('wz_build', true)); formatTexts(built); showCustomOnPage(built); noteEditorCards();
      const st = JSON.parse(String(call('wz_editor_state'))); const decks = got.decks.map((d) => engineDeck(d, st.ids || {}, got.entities, st.skipped)); deckArt(decks[seat]);
      for (const d of [...got.entities, ...(random ? random.records : [])]) { const id = (st.ids || {})[d.contentId]; if (id != null) customIds.add(id); }
      const looks = {}; s.looks.forEach((l, i) => { const o = {}; if (l.level) o.level = l.level; if (l.avatar) o.avatar = { image: l.avatar, rarity: l.rarity }; if (l.banner) o.profileSkin = { name: l.banner.replace(/_/g, ' '), image: l.banner }; looks[i === seat ? 1 : 2] = duelBosses[i] ? bossDress(duelBosses[i]) : o; });
      const files = [__WZ_MATCH_ID__, 'random effects: both lists', engineId, SETUP_PY, MATCH_PY, DUEL_PY, WZ_IR_EXT_PY, shared, ...files_].join('\n');
      const r = JSON.parse(call('wz_duel_start', JSON.stringify({ seat, decks, bosses: duelBosses, names: s.names, seed: s.seed, random: random ? { pool: random.pool, ids: random.records.filter((r) => r.wzRandom).map((r) => r.contentId) } : null, watch: s.watch, waits: matchWaits('uc'), files })));
      call('wz_set_looks', JSON.stringify(looks)); mineAt.set(0, r.hash);
      engineReady = true; ready = true; stats.times.engineReady = Math.round(performance.now() - t0);
      setStage(goNow ? 'Going back to the match…' : `Ready. Waiting for ${s.names[1 - seat]}…`, 1); if (!goNow) net.send({ t: 'ready', fp: r.fp }); begun();
    }
    // ---- time ----
    // The page's own clock (90 s, it stops while something moves) is the one that counts for your turn: at 0 your turn is
    // ended. If the other player's clock is long past 0 here and their page did nothing, we ask the room, which only agrees
    // once that much time has really passed. The same for the mulligan's 15 seconds.
    let skew = 0; let since = 0; let asked = -1; let askedAt = 0; let mullAt = 0;
    // Away from the page for a whole turn (no key, click or mouse move) = AFK: from then on your turns last 10 seconds, until
    // you do anything on the page again (duel.py keeps count, the same in both browsers).
    let touched = performance.now(); let backAt = 0;
    for (const t of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart']) window.addEventListener(t, (e) => { if (!e.isTrusted) return; touched = performance.now(); imBack(); }, { capture: true, passive: true });
    function imBack() { const now = performance.now(); if (!eng || !eng.afk || !started || over || !isUp || ended() || now - backAt < 2000) return; backAt = now; command('{"action":"here"}'); }
    const spent = () => (!from ? 0 : eng && eng.short ? Math.min(88, 80 + Math.round(gone())) : Math.min(85, Math.round(gone())));   // seconds of this turn that are gone
    const gone = () => { const b = at.get(from); return b ? Math.max(0, (Date.now() - skew - b) / 1000) : 0; };
    function clock() {
      if (over || !started || !eng || ended() || !isUp) return; const now = performance.now(); if (asked === from && now - askedAt < 4000) return;
      const here = (now - since) / 1000; const t = typeof W.time === 'number' ? W.time / 10 : null; const shown = W.userTurn === undefined || (W.userTurn === W.userId) === eng.mine;   // the page has got to this turn
      let up = false;
      if (eng.setup) up = eng.asked ? mullAt && now - mullAt > 15500 : here > 25;
      else if (eng.mine) up = shown && ((t !== null && t < 0) || (t === null && here > 100)); else up = (shown && t !== null && t < -5) || (t === null && here > 105);
      if (!eng.setup && here > (eng.short ? 60 : 200)) up = true;   // (a page in the background counts slowly)
      if (!up) return; asked = from; askedAt = now; note('time up', { mine: eng.mine, setup: eng.setup, from });
      command(JSON.stringify(eng.setup && eng.asked ? { action: 'mulligan', ids: [] } : { action: 'timeout', from, ...(eng.mine && touched < since ? { idle: true } : {}) }));
    }
    function turnIs(r) { if (r.from === undefined) return; if (!eng || r.from !== from) since = performance.now(); from = r.from; eng = { mine: r.mine, setup: r.setup, asked: r.asked, afk: !!r.afk, short: !!r.short }; if (eng.afk && touched > since) imBack(); }
    const faced = createFaced({ note, played: () => JSON.parse(call('wz_duel_played')), names: () => { const ids = JSON.parse(String(call('wz_editor_state'))).ids || {}; return new Map([...galleryIn].filter(([, ref]) => ref).flatMap(([id, ref]) => [[String(ids[id]), ref], [soulKey(id), ref]])); } });
    const saw = (action, text) => { if (action === 'getShowMulligan') mullAt = performance.now(); faced.saw(action, text); };
    let playing = false;
    function begun() {
      if (playing || !ready || !goNow || over) return; playing = true;
      if (moves.length) { const t = performance.now(); after(moves[moves.length - 1], JSON.parse(call('wz_duel_catch_up', JSON.stringify(moves.map((m) => ({ ...m, c: seat ? flip(m.c) : m.c })))))); note('caught up', { moves: moves.length, ms: Math.round(performance.now() - t) }); moves.length = 0; }
      started = true; stats.times.start = Math.round(performance.now() - t0); ui.ov.remove(); note('match started', { seat });
      if (!eng) turnIs({ from: 0, mine: false, setup: true, asked: true });
      const away = gone(); since -= away * 1000; call('wz_duel_show', spent()); if (fake) fake._open(); showBar();
      if (duelBosses[seat] && eng.setup && eng.asked) command('{"action":"mulligan","ids":[]}');   // (a boss's real deck comes in after the mulligan: nothing to pick)
      if (!ended()) keepMatch({ room, token, seat, engine: engineId, vs: setup.names[1 - seat] }); setInterval(clock, 250); watching.start();
    }
    // An open choice of yours holds the page's messages back until you answer; when the time or the match runs out, nobody will.
    function apply(m) { if (m.c.action === 'timeout' || m.c.action === 'surrender') releaseChoiceHold(); after(m, JSON.parse(call('wz_duel_move', JSON.stringify({ ...m, c: seat ? flip(m.c) : m.c })))); }
    // Every move carries what its sender's game looked like a moment before: if ours looked different, the two have come apart.
    function after(m, r) {
      turnIs(r); if (r.hash) { mineAt.set(m.n, r.hash); mineAt.delete(m.n - 60); lastMine = m.n; }
      if (m.h && m.s !== seat && mineAt.has(m.h[0]) && mineAt.get(m.h[0]) !== m.h[1]) { note('the games differ', m.h); net.send({ t: 'bad', why: 'desync' }); return; }
      if (r.err) { net.send({ t: 'bad', why: 'crash' }); return; }
      if (r.over && r.hash) { dropMatch(room); watching.flush(); net.send({ t: 'over' }); if (bar) bar.style.display = 'none'; }
    }
    function command(text) {
      if (over || !started) return; let c; try { c = JSON.parse(text); } catch (e) { return; }
      const n = lastMine === null ? 0 : lastMine;
      if (!net.send({ t: 'c', c: seat ? flip(c) : c, h: [n, mineAt.get(n)] })) call('wz_duel_again');
    }
    // ---- spectators (duel/watch.js) ----
    // Everything a page without the engine needs to draw this match's own cards: texts, card data, souls, and which pictures
    // are whose (`own`: they stay a "?" there too, until the spectator asks for them) or don't exist (`blank`).
    let content = null;
    function watchStuff() {
      if (content) return content; const c = { ...watchContent(), boss: 'duel', mode: null, bosses: duelBosses }; c.translations = { ...c.translations, ...editorKeywords }; c.souls = editorSouls.map(({ key, color, color2 }) => ({ key, color, color2 })); c.own = {}; c.blank = []; const v = customView || {};
      for (const [list, paths] of [[v.cards, ['cards/']], [v.artifacts, ['artifacts/', 'artifacts/overlays/']]]) for (const x of list || []) if (x.clientAssetId && !galleryPics.has(x.clientAssetId)) for (const p of paths) c.own[`/images/${p}${x.image}.png`] = x.clientAssetId;
      for (const x of v.enchantments || []) if (x.clientAssetId && !galleryPics.has(x.clientAssetId)) for (const p of ['backgrounds', 'logs']) c.own[`/images/enchants/${p}/${x.name}.png`] = x.clientAssetId;
      for (const [u, to] of artSwap.entries()) { const p = new URL(u).pathname; if (/^(data|blob):/.test(to) && !artUrls[p] && !c.own[p] && !/^\/images\/(souls|enchants|breakAnimations)\//.test(p)) c.blank.push(decodeURIComponent(p)); }
      return (content = c);
    }
    const watching = createDuelWatch({ W, note, send: (m) => !!net && net.up() && net.send(m), content: watchStuff, snapshot: (k) => JSON.parse(call('wz_duel_snapshot', k, spent())) });
    api.duel = () => ({ room, seat, started, over, moves: lastMine || 0, hash: mineAt.get(lastMine || 0), ended: ended(), afk: !!(eng && eng.afk), short: !!(eng && eng.short), watching: watching.counts() });
    return { page, enter, prepare, command, withMine, saw, faced, pvp: () => !!(setup && setup.pvp), isBoss: () => !!duelBosses[seat], link: () => (setup && setup.watch ? `${location.origin}/Spectate?wzWatch=${room}&seat=${seat}` : null), own: watching.own, pub: watching.pub };
  })() : null;

  // ---------- go ----------

  bootEngine();
  const onReady = () => {
    buildOverlay();
    setStage(stage, null);
    updateGo();
    if (duelRoom) { duel.enter(); return; }
    if (!boss || !BOSS_FILES[bossId]) { showError('Unknown boss.'); return; }
    loadMyDeck().catch((e) => showError(String(e && e.message || e)));
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', onReady, { once: true });
  else onReady();
}

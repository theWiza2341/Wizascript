// packages/boss-mode/watch-view.js (1.9.2)
//
// Spectating, the viewer's end: /Spectate?wzWatch=<room>&side=player|boss. The normal Spectate page, with
// game.js fed from the match's room on the gallery server instead of UC's: the same messages the player's
// game.js gets (or the boss's, from the other side), sent on by the player's browser (watch-host.js).
// No engine here (instant, works on phones). Started at document-start by early.js, like a boss match,
// so the page's socket is ours before game.js connects.
//
// Room → this page: { t: "meta" } who's playing; { t: "snap", c, m } the whole match so far (content for
// the boss's own cards + messages); { t: "f", m } what happened since; { t: "end" } / { t: "gone" }.
// A match between two players (1.10.0, /Spectate?wzWatch=<room>&seat=0|1): the same, from the match's own room
// (deltacards/duel/watch.js). No hand is shown, unless the player you watch has you as a friend; someone who plays in
// that match goes back to it. Everything another player's browser sent is cleaned first (watch-clean.js).
// Clicks on the board do nothing: game.js's messages are never sent anywhere.

import { hookTribes, loadTribeTexts, readTribes } from '../deltacards/tribes.js';
import { authed, call, hasInstall, server } from "../core/account.js";
import { bossById } from "./bosses.js";
import { BOSS_LOOK, BOSS_SOULS, DEFAULT_ART_BASE, hiddenBossArtifacts, oneTheme, resolveCustomLook, spectateLink, stripBossArtifacts } from "./look.js";
import { bossName, isBoss } from "../deltacards/duel/bosses.js";
import { createArtSwap, MISSING_GIF } from "./art-swap.js";
import { enchantLook, enchantPicture } from "../deltacards/enchant-look.js";
import { VIEWER_DROP } from "./watch-host.js";
import { cleanEntry, cleanMessage, cleanValue } from "./watch-clean.js";
import { createPacer } from "./pace.js";
import { duelUrl, runningMatch, takeSeat } from "../deltacards/duel/net.js";
import { HIDDEN_ART, picturesShown, showPictures, watchPictures } from "../deltacards/duel/pictures.js";
import { UUID, SOUL_KEY, blendNames, heart, isPoolId, nearestSoul, poolSouls, poolThemes, readPool, themeName, soulCss } from "../deltacards/content.js";
import { galleryIndex, poolSoulPictures } from "../deltacards/collection.js";
import { playHosted } from "../deltacards/theme.js";
import WIZA_AVATAR from "./assets/wiza-avatar.png";
import WIZA_PROFILE from "./assets/wiza-profile.png";
import BALANCE_ICON from "./assets/balance-icon.png";
import WZ_COUNTER_ICON from "./assets/wz-counter-icon.png";
import { toastClick } from "../core/toast.js";
import { takeOverSocket } from "./late-socket.js";

const LS = "underscript.plugin.Wizascript.";
const lsOn = (key) => { const v = localStorage.getItem(LS + key); return v === "1" || v === "true"; };
const actionOf = (text) => { const m = /"action"\s*:\s*"([^"]+)"/.exec(String(text).slice(0, 80)); return m ? m[1] : "?"; };
const RED = "#ff4b4b";

export function startWatchView(W, { room, side, duelSeat = null }) {
  const duel = duelSeat !== null;
  const boss = !duel && side === "boss";
  const log = [];
  const note = (what, data) => { log.push({ t: Math.round(performance.now()), what, data }); if (api.debug) console.log("[Wizascript Watch]", what, data ?? ""); };
  const api = { log, debug: false, status: () => ({ room, side, meta, live, ended }) };
  W.wzWatch = api;

  let wiza = false;
  let meta = null, live = false, ended = false, ws = null, pingTimer = null, contentApplied = false;
  let hide = false, bossId = null, look = null, customLook = { background: null, music: null }, lookApplied = false;
  const animationsOff = lsOn("bossMode.disableAnimations");
  // (the player's page sends the engine's own output, so a viewer paces it here, like the player's page does: pace.js)
  const pacer = lsOn("bossMode.originalPacing") ? null : createPacer(duel ? { think: null } : {});
  const artSwap = createArtSwap(W, note);

  // ---------- the page's game socket ----------
  const RealWebSocket = W.WebSocket;
  let fake = null;
  let told = false;   // the viewer knows it's over
  const pending = []; // messages that came before game.js opened its socket
  class FakeSocket extends EventTarget {
    constructor(u) {
      super();
      this.url = String(u); this.protocol = ""; this.extensions = ""; this.binaryType = "blob"; this.bufferedAmount = 0;
      this.readyState = 0;
      this.onopen = this.onmessage = this.onclose = this.onerror = null;
    }
    _emit(type, ev) {
      this.dispatchEvent(ev);
      const h = this["on" + type];
      if (typeof h === "function") { try { h.call(this, ev); } catch (e) { note(`game.js error in on${type}`, String(e && e.stack || e)); } }
    }
    _open() { if (this.readyState !== 0) return; this.readyState = 1; this._emit("open", new Event("open")); }
    _message(text) { this._emit("message", new MessageEvent("message", { data: text })); }
    send() { /* watching: nothing goes anywhere */ }
    close() { this.readyState = 3; }
  }
  FakeSocket.CONNECTING = 0; FakeSocket.OPEN = 1; FakeSocket.CLOSING = 2; FakeSocket.CLOSED = 3;
  const isGame = (u) => u.hostname === location.hostname && (u.pathname === "/game" || u.pathname.startsWith("/spectate"));
  W.WebSocket = new Proxy(RealWebSocket, {
    construct(target, args, newTarget) {
      if (isGame(new URL(args[0], location.href))) {
        fake = new FakeSocket(args[0]);
        if (live) { fake._open(); for (const t of pending.splice(0)) deliverClean(t); }
        return fake;
      }
      return Reflect.construct(target, args, newTarget);
    },
  });
  takeOverSocket(W, { isGame, note, make: (url) => (fake = new FakeSocket(url)) });   // (the page was quicker than Wizascript)

  // ---------- what a message needs before game.js sees it ----------
  // The CPU "thinking" pause UC's server sends before each of the boss's moves (Boss Mode adds it on the
  // player's page the same way, runtime.js botDelayBefore).
  const CPU_ACTIONS = new Set(["getMonsterPlayed", "getSpellPlayed", "getFight", "getFightPlayer", "getTurnEnd"]);
  let cpuTurn = false;
  const idPlayerOf = (text) => { const m = /"idPlayer"\s*:\s*(\d+)/.exec(text); return m ? Number(m[1]) : null; };
  function botDelayBefore(action, text) {
    if (duel) return null;   // (nobody here is a CPU)
    if (action === "getTurnStart") { cpuTurn = idPlayerOf(text) === 2; return null; }
    if (!cpuTurn || !CPU_ACTIONS.has(action)) return null;
    const who = idPlayerOf(text);
    if (who !== null && who !== 2) return null;
    if (action === "getTurnEnd") cpuTurn = false;
    return JSON.stringify({ action: "getBotDelay", waitTime: Math.round((1 + Math.random() * 2) * 100) / 100 });
  }
  // Omega Flowey's FILE SAVED / FILE LOADED and Sans's wave blackout, as on the player's page (runtime.js).
  const SAVE_LOAD = { 6500001: "SAVE", 6500002: "LOAD", 117: "SAVE", 358: "LOAD" };
  const WAVES = { sans: { counter: 6000101, wave: 6000102 } };
  let lastCounter = null, waveArmed = false;
  function trackWave(action, text) {
    const cfg = WAVES[bossId];
    if (!cfg || (action !== "connect" && action !== "getPlayersStats")) return;
    try {
      const m = JSON.parse(text);
      const list = action === "connect" ? JSON.parse(m[boss ? "yourArtifacts" : "enemyArtifacts"] || "[]") : (JSON.parse(m.artifacts || "{}")[2] || []);
      const a = list.find((x) => x && x.id === cfg.counter);
      if (!a || typeof a.custom !== "number") return;
      if (lastCounter !== null && a.custom < lastCounter) waveArmed = true;
      lastCounter = a.custom;
    } catch { /* not ours */ }
  }

  function deliver(text) {
    if (actionOf(text) !== "wzText") text = cleanMessage(text);   // (a boss's lines are card texts: loadText cleans them)
    if (text === null) return;
    deliverClean(text);
  }
  function deliverClean(text) {
    artSwap.early(text);
    if (!fake || fake.readyState !== 1) { pending.push(text); return; }
    const action = actionOf(text);
    if (VIEWER_DROP.has(action)) return;
    if (action === "wzText") { loadText(text); return; }
    trackWave(action, text);
    if (hide && (action === "connect" || action === "getPlayersStats")) text = stripBossArtifacts(action, text, hide, boss);
    if (!animationsOff && waveArmed && action === "getArtifactDoingEffect" && WAVES[bossId] && Number((/"artifactId"\s*:\s*(\d+)/.exec(text) || [])[1]) === WAVES[bossId].wave) {
      waveArmed = false;
      fake._message(JSON.stringify({ action: "getAnimation", animation: "BLACK_OUT", waitTime: 0.7 }));
    }
    const paced = pacer ? pacer.feed(text) : [botDelayBefore(action, text), text].filter(Boolean);
    for (const t of paced.slice(0, -1)) fake._message(t);
    text = paced[paced.length - 1];
    if (action === "getVictory" || action === "getDefeat" || action === "getResult") { if (told) return; ended = told = true; if (action !== "getResult") text = asResult(action, text); }
    if (action === "connect") { pickTheme(); onlyWatching(); try { const c = JSON.parse(text); names = [c.you, c.enemy].map((p) => (typeof p === "string" ? JSON.parse(p) : p).username || "?"); } catch (e) { /* no names */ } }
    fake._message(text);
    if (action === "connect") applyMatchLook();
    if (!animationsOff && (action === "getSpellPlayed" || action === "getShowCard" || action === "getMonsterPlayed")) {
      let anim;
      try { anim = SAVE_LOAD[JSON.parse(JSON.parse(text).card).fixedId]; } catch { anim = null; }
      if (anim === "LOAD") fake._message(JSON.stringify({ action: "getPlaySound", sound: "load" }));
      if (anim) fake._message(JSON.stringify({ action: "getAnimation", animation: anim, waitTime: 0 }));
    }
  }

  // ---------- the boss's own cards (their text, card data, pictures) ----------
  function whenJq(fn) {
    if (W.jQuery && W.jQuery.i18n) { fn(W.jQuery); return; }
    const t = setInterval(() => { if (W.jQuery && W.jQuery.i18n) { clearInterval(t); fn(W.jQuery); } }, 50);
    setTimeout(() => clearInterval(t), 60000);
  }
  function loadEntries(entries) {
    whenJq(($) => {
      try {
        const clean = Object.fromEntries(Object.entries(entries || {}).filter(([k]) => /^[\w.-]+$/.test(k)).map(([k, v]) => [k, cleanEntry(typeof v === "string" ? v : "").replace(/\$/g, "＄")]));
        const locales = [...new Set(["en", $.i18n().locale].filter(Boolean))];
        $.i18n().load(Object.fromEntries(locales.map((l) => [l, clean])));
      } catch (e) { note("text failed", String(e)); }
    });
  }
  function loadText(text) { try { loadEntries(JSON.parse(text).entries); } catch (e) { note("dialogue text failed", String(e)); } }
  const customJingles = new Set();
  const customThemes = new Map(); // jingle name -> an approved theme of a gallery card ({ url })
  const jingleKey = (n) => String(n).replace(/[​-‍⁠﻿]/g, "").trim().replace(/\s+/g, "_").toLowerCase();
  function applyContent(c) {
    if (contentApplied || !c) return;
    contentApplied = true;
    c = { ...c, cards: cleanValue(Array.isArray(c.cards) ? c.cards : []), enchants: (Array.isArray(c.enchants) ? c.enchants : []).filter((n) => /^[\w-]+$/.test(n)) };
    loadEntries(c.translations);
    for (const card of c.cards || []) for (const n of [card.name, (c.translations || {})[`card-name-${card.fixedId}`]]) if (n) customJingles.add(jingleKey(n));
    if ((c.cards || []).some((x) => isPoolId(x.fixedId))) poolThemes().then((themes) => { for (const card of c.cards) if (themes.has(card.fixedId)) for (const n of [card.name, (c.translations || {})[`card-name-${card.fixedId}`]]) if (n) customThemes.set(jingleKey(themeName(themes.get(card.fixedId), n)), themes.get(card.fixedId)); });
    const addCards = () => {
      if (!Array.isArray(W.allCards)) return false;
      const have = new Set(W.allCards.map((x) => x.fixedId));
      for (const card of c.cards || []) if (!have.has(card.fixedId)) W.allCards.push({ ...card, quantity: 0, selectCards: [], ownerId: 0, playedTurn: -1, drawnTurn: -1 });
      return true;
    };
    if (!addCards()) { const t = setInterval(() => { if (addCards()) clearInterval(t); }, 100); setTimeout(() => clearInterval(t), 60000); }
    // Pictures: gallery cards from the gallery branch, downloaded when they're shown (paths the player's page served from the engine).
    const ok = (u) => typeof u === "string" && /^https:\/\/raw\.githubusercontent\.com\/theWiza2341\/Wizascript\//.test(u);
    for (const [path, url] of Object.entries(c.art || {})) if (/^\/images\//.test(path) && ok(url)) artSwap.registerArt(path, url);
    // tribes the gallery cards' authors made up: icon, and the list of their cards on a right-click
    if ((c.cards || []).some((x) => isPoolId(x.fixedId))) readPool().then((view) => {
      const own = new Map(((view && view.cards) || []).filter((x) => x.ownTribes).map((x) => [x.id, readTribes(x.ownTribes)])); if (!own.size) return;
      whenJq(() => { try { loadTribeTexts(W, [...own.values()].flat()); } catch (e) { note("tribes failed", String(e)); } }); hookTribes(W, { of: (x) => own.get(x.fixedId || x.id) || [] });
    });
    // the souls that come with the gallery cards (Switch): sprite, breaking animation, colours
    if ((c.cards || []).some((x) => x.fixedId > 7100000 && x.fixedId < 7100900)) Promise.all([readPool(), galleryIndex()]).then(async ([view, index]) => {
      const souls = poolSouls(view, await poolSoulPictures(view, index)); if (!souls.length) return;
      for (const s of souls) { artSwap.registerArt(`/images/souls/${s.key}.png`, s.picture); artSwap.registerArt(`/images/breakAnimations/${s.key}_Soul_Break.gif`, `/images/breakAnimations/${nearestSoul(s.color)}_Soul_Break.gif`); }
      const st = document.createElement("style"); st.textContent = soulCss(souls); (document.head || document.documentElement).append(st);
    });
    for (const name of c.enchants || []) {
      const has = (kind) => (c.art || {})[`/images/enchants/${kind}/${name}.png`];
      const none = has("backgrounds") || has("overlays") ? null : enchantPicture(name, enchantLook());   // no picture at all: the viewer's own pick
      for (const kind of ["backgrounds", "overlays", "logs"]) if (!has(kind)) artSwap.registerArt(`/images/enchants/${kind}/${name}.png`, (kind !== "overlays" && none) || MISSING_GIF);
    }
    if (bossId === "gallery" || wiza) {
      artSwap.registerArt("/images/avatars/Wz_Wiza.png", WIZA_AVATAR);
      artSwap.registerArt("/images/profiles/Wz_Wiza.png", WIZA_PROFILE);
      artSwap.registerArt("/images/powers/Balance.png", BALANCE_ICON);
    }
    artSwap.registerArt("/images/powers/WzCounter.png", WZ_COUNTER_ICON); // a DC Editor card's counter
    artSwap.registerArt("/images/powers/WzTough.png", "/images/powers/Armor.png"); // "takes N less DMG"
    for (const s of BOSS_SOULS) artSwap.registerArt(`/images/souls/${s}.png`, "/images/souls/MONSTER.png");
    blendNames(new Map((Array.isArray(c.multi) ? c.multi : []).filter((x) => x && typeof x.name === "string" && Array.isArray(x.colors) && x.colors.length < 12 && x.colors.every((k) => /^#[0-9a-f]{6}$/i.test(k))).map((x) => [x.name, x.colors])));
    if (duel) ownPictures(c);
    artSwap.hookArt();
  }

  // ---------- two players' own cards: pictures only when asked for ----------
  let own = {}; const PATH = /^\/images\/[\w/ .-]+\.png$/;
  function ownPictures(c) {
    for (const p of Array.isArray(c.blank) ? c.blank : []) if (PATH.test(p) && !artSwap.has(p)) artSwap.registerArt(p, MISSING_GIF);
    own = Object.fromEntries(Object.entries(c.own || {}).filter(([p, id]) => PATH.test(p) && UUID.test(id)));
    for (const p of Object.keys(own)) if (!/\/enchants\//.test(p)) artSwap.registerArt(p, HIDDEN_ART);   // (an enchantment has a look without one)
    const souls = (Array.isArray(c.souls) ? c.souls : []).filter((s) => s && SOUL_KEY.test(s.key) && /^#[0-9a-f]{6}$/i.test(s.color)).map((s) => ({ key: s.key, color: s.color, color2: /^#[0-9a-f]{6}$/i.test(s.color2) ? s.color2 : undefined }));
    for (const s of souls) { artSwap.registerArt(`/images/souls/${s.key}.png`, heart(s.color)); artSwap.registerArt(`/images/breakAnimations/${s.key}_Soul_Break.gif`, `/images/breakAnimations/${nearestSoul(s.color)}_Soul_Break.gif`); }
    if (souls.length) { const st = document.createElement("style"); st.textContent = soulCss(souls); (document.head || document.documentElement).append(st); }
    tellPictures();
  }
  async function loadPictures() {
    if (!duel || !Object.keys(own).length || !picturesShown(room)) return; const got = new Map();
    for (const s of [0, 1]) { try { for (const [id, url] of await watchPictures(room, s)) if (!got.has(id)) got.set(id, url); } catch (e) { note("pictures not read", String(e)); } }
    for (const [p, id] of Object.entries(own)) if (got.has(id)) artSwap.registerArt(p, got.get(id));
  }

  // ---------- the match's look (background, music, jingles, end screen) ----------
  let lookBg = null, bgKept = false;
  function applyBackground() {
    if (!lookBg || !document.body) return;
    document.body.style.background = lookBg.css;
    document.body.style.backgroundSize = "cover";
  }
  let theme = null;   // (one theme from the start: look.js, oneTheme)
  function pickTheme() {
    if (theme || (duel && !look)) return; const music = customLook.music ? "wz:custom-theme" : look && look.music != null ? look.music : look && look.background != null ? look.background : 1;
    theme = { music, ...oneTheme(W, music, customLook.music, note) };
  }
  function hookJingles() {
    const orig = W.playJingle;
    if (typeof orig !== "function" || orig.__wz) return;
    const wrapped = function (name) { const theme = customThemes.get(jingleKey(name)); if (theme) return void playHosted(W, orig, this, arguments, theme); if (customJingles.has(jingleKey(name)) || /^told_/.test(jingleKey(name))) return; return orig.apply(this, arguments); };
    wrapped.__wz = true;
    W.playJingle = wrapped;
  }
  function applyMatchLook() {
    if (lookApplied) return;
    lookApplied = true;
    try {
      hookJingles(); spectatorPage(); spectateLink(W, () => `${location.origin}/Spectate?wzWatch=${room}&${duel ? `seat=${duelSeat}` : `side=${side}`}`);
      if (duel && !look) return;   // (two players: the page's own background and theme, as in their match)
      const bg = look && look.background != null ? look.background : 1;
      pickTheme(); const { music } = theme;
      W.numBackground = music;
      const bgUrl = customLook.background || `images/backgrounds/${bg}.png`;
      lookBg = { css: `#000 url('${bgUrl}') no-repeat${customLook.background ? " center" : ""}`, file: String(bgUrl).split("/").pop() };
      applyBackground();
      if (!bgKept && document.body) {
        bgKept = true;
        new MutationObserver(() => { if (lookBg && !document.body.style.backgroundImage.includes(lookBg.file)) applyBackground(); })
          .observe(document.body, { attributes: true, attributeFilter: ["style"] });
      }
      if (!theme.played() && typeof W.playBackgroundMusic === "function") W.playBackgroundMusic(music);
      if (look && look.fitSkin) {
        // Wiza's profile skin (any size) fills the name bar; its pixel-art avatar stays sharp.
        const st = document.createElement("style");
        st.textContent = `#user2{background-size:100% 100% !important;image-rendering:pixelated}#enemyAvatar,#yourAvatar{image-rendering:pixelated}`;
        (document.head || document.documentElement).append(st);
      }
    } catch (e) { note("match look failed", String(e)); }
  }
  // The glow of what can be played (getPlayableCards) also makes those cards something to drag and click, for whoever game.js
  // takes for the player. Here it's only a glow. (game.js's own `spectate` can't be used for that: with it on, it leaves out the
  // end of the match, because Undercards tells its spectators in another way.)
  function onlyWatching() {
    for (const f of ["makeDraggable", "enableDraggable", "makeClickable"]) if (typeof W[f] === "function") W[f] = () => {};
    if (!document.getElementById("wzw-glow")) (document.head || document.documentElement).append(el("style", { id: "wzw-glow" }, ".card.canPlay{cursor:default !important}"));
  }
  // What game.js does on its own spectate links (it knows them by ?gameId=): the Return Home button next to the settings
  // button, no End Turn, and no Surrender in the settings window or on Esc.
  function spectatorPage() {
    const out = document.getElementById("btn-exit");
    if (out) out.style.display = getComputedStyle(out).display === "none" ? "inline-block" : out.style.display;
    else { const cog = document.querySelector('[onclick*="openSettings"]'); if (cog) cog.after(" ", el("a", { id: "btn-exit", class: String(cog.className || "btn btn-sm btn-primary"), href: "/" }, "Return Home")); }
    const end = document.getElementById("endTurnBtn"); if (end) end.remove();
    document.body.classList.add("spectate");
    const open = W.openSettings; if (typeof open === "function" && !open.__wz) { W.openSettings = function (...a) { const was = W.spectate; W.spectate = true; try { return open.apply(this, a); } finally { W.spectate = was; } }; W.openSettings.__wz = true; }
    if (typeof W.askSurrender === "function") W.askSurrender = () => {};
  }
  // The end. Undercards tells its own spectators with `getResult`, and UnderScript makes that a small message, "Game Finished", with
  // a Return Home button (or, with that turned off, the game shows its results window). So viewers get the same here, and not the
  // player's own end screen. After a surrender it's said at once: what was still waiting to be shown doesn't matter any more.
  let names = ["?", "?"];
  function asResult(action, text) {
    let m = {}; try { m = JSON.parse(text); } catch (e) { /* only the outcome counts */ } const won = action === "getVictory";
    const cause = m.wzCause === "surrender" ? "game-end-surrender" : m.wzCause === "left" ? "game-end-disconnection" : "game-end-lethal";
    if (m.wzCause && Array.isArray(W.eventQueue)) W.eventQueue.length = 0;
    return JSON.stringify({ action: "getResult", winner: names[won ? 0 : 1], looser: names[won ? 1 : 0], cause });
  }

  // ---------- the overlay while connecting, and messages ----------
  let box = null;
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) { if (k === "style") n.style.cssText = v; else n.setAttribute(k, v); }
    for (const k of kids) if (k != null) n.append(k);
    return n;
  }
  function overlay(text, { home = false, reload = false } = {}) {
    const show = () => {
      if (!box) {
        box = el("div", { id: "wzw-ov", style: "position:fixed;inset:0;z-index:100000;background:rgba(0,0,0,.85);color:#fff;font:14px/1.5 sans-serif;display:flex;align-items:center;justify-content:center" });
        document.body.append(box);
      }
      const inner = el("div", { style: `min-width:280px;max-width:92vw;background:#111;border:2px solid #fff;padding:16px 20px;text-align:center` },
        el("div", { style: `color:${RED};font-weight:bold;margin-bottom:6px` }, duel ? "Deltacards match" : "WZ Boss Match"), el("div", {}, text));
      if (reload) { const r = el("a", { href: location.href, style: "display:inline-block;margin:10px 10px 0;color:#ccc" }, "Reload"); inner.append(r); }
      if (home) inner.append(el("a", { href: "/", style: "display:inline-block;margin:10px 10px 0;color:#ccc" }, "Return Home"));
      box.replaceChildren(inner);
      box.style.display = "flex";
    };
    if (document.body) show(); else document.addEventListener("DOMContentLoaded", show, { once: true });
  }
  function hideOverlay() { if (box) box.style.display = "none"; }
  const noTags = (t) => String(t).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
  // Messages, as UnderScript's toasts (it's there a moment after the page).
  function say(text, buttons, tries = 0) {
    if (typeof WZ_SHARED !== "object" || !WZ_SHARED.toast) { if (tries < 60) setTimeout(() => say(text, buttons, tries + 1), 500); return; }
    try { WZ_SHARED.toast({ title: "Deltacards", text, className: "dismissable", ...(buttons ? { buttons } : {}) }); } catch (e) { note("message not shown", String(e)); }
  }
  let toldPics = false;   // the players' own cards: their pictures only show once this viewer wants them
  function tellPictures() {
    if (toldPics || !duel || !Object.keys(own).length) return; toldPics = true; const on = picturesShown(room);
    say(on ? "You're seeing the pictures of cards the players made." : "The players made some of these cards. Their pictures are hidden, because nobody has reviewed them.",
      [{ text: on ? "Hide pictures" : "Show pictures", className: "wzw-pics", ...toastClick(() => { showPictures(room, !on); location.reload(); }) }]);
  }

  // ---------- the room ----------
  function onMeta(m) {
    meta = m || {};
    bossId = String(meta.boss || "");
    const played = duel && Array.isArray(meta.bosses) ? meta.bosses.filter(isBoss) : [];   // (two players: someone plays as a boss)
    look = BOSS_LOOK[bossId] || (played[0] && BOSS_LOOK[played[0].id]) || null;
    wiza = played.some((b) => b.id === "gallery");
    hide = hiddenBossArtifacts(bossId);
  }
  async function onSnap(m) {
    if (live) return;
    if (!meta) onMeta({ boss: m.c && m.c.boss, mode: m.c && m.c.mode });
    applyContent(m.c);
    customLook = await resolveCustomLook(look, DEFAULT_ART_BASE, note);
    await loadPictures();
    live = true;
    hideOverlay();
    if (fake) { fake._open(); for (const t of pending.splice(0)) deliverClean(t); }
    for (const t of m.m || []) deliver(t);
  }
  const queued = []; // frames that come while the snapshot's look is still loading
  function onFrame(list) {
    if (!live) { queued.push(list); return; }
    for (const t of list || []) deliver(t);
  }

  async function connect() {
    let base;
    try { base = (await server()).replace(/\/+$/, ""); } catch (e) { overlay("Couldn't reach the Wizascript server.", { home: true, reload: true }); return; }
    let url = `${base.replace(/^http/, "ws")}/v1/watch/room/${encodeURIComponent(room)}/view?side=${boss ? "b" : "p"}`;
    if (duel) {
      const mine = runningMatch(); if (mine && mine.room === room) { location.replace(duelUrl(room)); return; }   // your own match
      try {
        const r = await (hasInstall() ? authed : (m, p, body) => call(m, p, { body }))("POST", "/v1/duel/watch", { room, seat: duelSeat });
        if (r.you) { takeSeat(room, r.token); location.replace(duelUrl(room)); return; }
        url = `${base.replace(/^http/, "ws")}/v1/duel/room/${encodeURIComponent(room)}/view?seat=${duelSeat}${r.ticket ? `&ticket=${encodeURIComponent(r.ticket)}` : ""}`;
      } catch (e) { overlay(e && e.message ? String(e.message) : "Couldn't connect to the match.", { home: true, reload: true }); ended = true; return; }
    }
    try { ws = new RealWebSocket(url); } catch (e) { overlay("Couldn't connect to the match.", { home: true, reload: true }); return; }
    ws.onopen = () => { pingTimer = setInterval(() => { if (ws.readyState === 1) ws.send("ping"); }, 45000); };
    ws.onmessage = async (ev) => {
      if (ev.data === "pong") return;
      let m; try { m = JSON.parse(ev.data); } catch { return; }
      if (m.t === "meta") onMeta(m.meta);
      else if (m.t === "snap") { await onSnap(m); for (const l of queued.splice(0)) onFrame(l); }
      else if (m.t === "f") onFrame(m.m);
      else if (m.t === "wait") { if (!live) overlay("Waiting for the player's game…"); else if (duel && !ended) say(`${noTags((meta && Array.isArray(meta.names) && meta.names[duelSeat]) || "The player")} left, but can still come back.`); }
      else if (m.t === "again") { if (!ended) setTimeout(() => location.reload(), Math.random() * 1500); }   // (what happened while the player was away was never sent)
      else if (m.t === "end" || m.t === "gone") {
        if (!ended && m.t === "gone") overlay(m.why === "paused" ? "Live matches are paused for now." : m.why === "left" && duel ? "Both players left the match." : m.why === "left" ? "The player left the match." : "This match has ended.", { home: true });
        ended = true;
        // (its last messages can get lost, when the player's page closes right after)
        if (m.t === "end") setTimeout(() => { if (!told) overlay("This match has ended.", { home: true }); }, 1500);
      }
    };
    ws.onclose = (ev) => {
      clearInterval(pingTimer);
      if (ended) return;
      // No automatic retries (a full view can't be rebuilt mid-page): the player can reload.
      const why = { 4404: "This match has ended.", 4429: "This match has as many people watching as it can take.", 4503: "Live matches are paused for now." }[ev.code];
      overlay(why || "Lost the connection to the match.", { home: true, reload: !why || ev.code === 4429 });
    };
  }

  overlay("Connecting to the match…", { home: true });
  connect();
}

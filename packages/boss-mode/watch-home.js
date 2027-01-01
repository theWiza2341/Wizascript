// packages/boss-mode/watch-home.js (1.9.2)
//
// Spectating on the home page: Wizascript players' live boss matches as rows in UC's own list of games,
// under the Ranked and Standard games and above the CPU ones (1.10.2), newest first. Same markup and classes as UC's rows, so
// UC's styles apply; the timer is WZ red. Left cell: the player (banner, avatar, deck soul, name, LV);
// right cell: the boss (LV 999, Wiza LV ???). Clicking a cell watches from that side
// (/Spectate?wzWatch=<room>&side=player|boss, watch-view.js). UC's own "Games N" count is left alone.
//
// The list comes from the server's lobby over one WebSocket per home page visit, and changes are pushed
// as they happen. Names from the server only ever go in as text.
//
// 1.10.0: matches between two players (Deltacards multiplayer) are in the same list, above the boss matches; each cell watches
// from that player's side (/Spectate?wzWatch=<room>&seat=0|1). And the rows no longer blink: UnderScript loads the list anew
// every 10 seconds (and when you come back to the tab), which throws our rows out. They go back in the same moment, before
// the browser draws, as the very same elements.

import { server } from "../core/account.js";
import { getPageWindow } from "../core/page-window.js";
import { isPluginEnabled } from "../core/plugins.js";
import { heart, poolSouls, readPool, soulCss } from "../deltacards/content.js";
import { galleryIndex, poolSoulPictures } from "../deltacards/collection.js";
import { bossById } from "./bosses.js";
import { BOSS_LOOK, bossLevel } from "./look.js";
import { isBoss } from "../deltacards/duel/bosses.js";
import WIZA_AVATAR from "./assets/wiza-avatar.png";
import WIZA_PROFILE from "./assets/wiza-profile.png";

const RED = "#ff4b4b";
const SOULS = ["DETERMINATION", "BRAVERY", "JUSTICE", "KINDNESS", "PATIENCE", "INTEGRITY", "PERSEVERANCE"];
const RARITIES = ["BASE", "COMMON", "RARE", "EPIC", "LEGENDARY", "DETERMINATION", "TOKEN", "SHINY"];
const NAME_RE = /^[A-Za-z0-9_\-]{1,64}$/; // UC image names (avatars, banners)
const RETRY = [15000, 30000, 60000];

const rooms = new Map(); // id → room
let ws = null, tries = 0, timer = null, stopped = false;

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) { if (k === "class") n.className = v; else if (k === "style") n.style.cssText = v; else n.setAttribute(k, v); }
  for (const c of kids) if (c != null) n.append(c);
  return n;
}

export function clock(startedAt, now = Date.now()) {
  const s = Math.max(0, Math.floor((now - Number(startedAt || now)) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function soulName(soul) {
  try { const $ = getPageWindow().jQuery; const t = $ && $.i18n ? $.i18n(`soul-${soul.toLowerCase()}`) : ""; return t && !/^soul-/.test(t) ? t : soul; } catch (e) { return soul; }
}

function cell({ banner, avatar, rarity, soul, soulText, soulPic, color, name, level, extra, href, title }) {
  const td = el("td", { class: "spectate-player", title });
  td.style.backgroundImage = `url('${banner}')`;
  td.style.cursor = "pointer";
  td.addEventListener("click", () => { location.href = href; });
  const group = el("div", { class: "avatarGroup" });
  if (avatar) group.append(el("img", { class: `avatar ${rarity || "COMMON"}`, src: avatar }));
  const nameSpan = el("span", { class: soul });
  if (color) nameSpan.style.setProperty("color", color, "important");
  // (the soul's colours are on the name alone: a two-colour soul changes at the middle of its box)
  nameSpan.style.display = "inline-block"; nameSpan.append(String(name));
  td.append(group, " ", el("span", { class: "playerInfo" }, el("img", { src: soulPic || `images/souls/${soulText}.png` }), " ", nameSpan, " ", extra, extra ? " " : null, el("span", { class: "blue" }, `LV ${level}`)));   // (spaces as in UC's own rows)
  return td;
}

const image = (kind, n, fallback) => (NAME_RE.test(String(n || "")) ? `images/${kind}/${n}.png` : fallback);
let shared = null; // the gallery's souls (Switch), read when a match with one is listed
function sharedSouls() {
  if (shared) return shared; shared = [];
  Promise.all([readPool(), galleryIndex()]).then(async ([view, index]) => { shared = poolSouls(view, await poolSoulPictures(view, index)); if (!shared.length) return; document.head.append(el("style", {}, soulCss(shared))); for (const [id, tr] of rows) if ((rooms.get(id) || {}).duel) { rows.delete(id); tr.remove(); } place(); }).catch(() => {});
  return shared;
}
function duelRow(r) {
  const cells = r.players.slice(0, 2).map((p, seat) => {
    const href = `/Spectate?wzWatch=${encodeURIComponent(r.id)}&seat=${seat}`; const who = String(p.name || "?").slice(0, 32);
    if (isBoss(p.boss)) {   // a player as a boss: the boss's own look, with the player's name
      const look = BOSS_LOOK[p.boss.id], b = bossById(p.boss.id), wiza = p.boss.id === "gallery";
      const td = cell({ banner: wiza ? WIZA_PROFILE : `images/profiles/${look.profileSkin.image}.png`, avatar: wiza ? WIZA_AVATAR : `images/avatars/${look.avatar.image}.png`, rarity: look.avatar.rarity, soul: "MONSTER", soulText: "MONSTER",
        name: `${who} (${b.name})`, extra: p.boss.bad ? el("span", { style: `color:${RED}` }, "Bad Time") : null, level: bossLevel(p.boss.id), href, title: `Deltacards match: watch ${who} as ${b.name}` });
      if (wiza) td.style.backgroundSize = "100% 100%"; return td;
    }
    const custom = /^WZS[0-9A-F]{32}$/.test(String(p.soul)); const color = custom && /^#[0-9a-f]{6}$/i.test(String(p.color)) ? p.color : null; const known = custom && !color ? sharedSouls().find((s) => s.key === p.soul) : null; const soul = SOULS.includes(p.soul) ? p.soul : known ? known.key : "DETERMINATION";
    return cell({
      banner: image("profiles", p.banner, "images/profiles/Base.png"), avatar: image("avatars", p.avatar, null), rarity: RARITIES.includes(p.rarity) ? p.rarity : "COMMON",
      soul: color ? "" : soul, soulText: soul, soulPic: color ? heart(color) : known ? known.picture : null, color, name: who, level: Number.isInteger(p.level) && p.level > 0 ? p.level : "?",
      href, title: `Deltacards match: watch ${who}`,
    });
  });
  const tr = el("tr", { class: "wz-boss-live", "data-room": r.id }, ...cells, el("td", { class: "home-match-time WZDUEL", style: `color:${RED};border-left:3px solid ${RED}` }, clock(r.startedAt)));
  tr.dataset.started = String(r.startedAt || Date.now()); return tr;
}

export function buildRow(r) {
  if (r.duel) return duelRow(r);
  const b = bossById(r.boss);
  if (!b || b.test) return null;
  const look = BOSS_LOOK[r.boss] || {};
  const soul = SOULS.includes(r.soul) ? r.soul : "DETERMINATION";
  const img = image;
  const watch = (side) => `/Spectate?wzWatch=${encodeURIComponent(r.id)}&side=${side}`;
  const player = cell({
    banner: img("profiles", r.banner, "images/profiles/Base.png"),
    avatar: img("avatars", r.avatar, null),
    rarity: RARITIES.includes(r.rarity) ? r.rarity : "COMMON",
    soul, soulText: soul, name: String(r.name || "?").slice(0, 32),
    level: Number.isInteger(r.level) && r.level > 0 ? r.level : "?",
    href: watch("player"), title: "Watch from the player's side",
  });
  const gallery = r.boss === "gallery";
  const bad = r.mode === "badtime" ? el("span", { style: `color:${RED}` }, "Bad Time") : null;
  const bossCell = cell({
    banner: gallery ? WIZA_PROFILE : `images/profiles/${(look.profileSkin && look.profileSkin.image) || "Base"}.png`,
    avatar: gallery ? WIZA_AVATAR : `images/avatars/${b.avatar}.png`,
    rarity: (look.avatar && look.avatar.rarity) || "LEGENDARY",
    soul: "MONSTER", soulText: "MONSTER", name: b.name, extra: bad,
    level: bossLevel(r.boss),
    href: watch("boss"), title: `Watch from ${b.name}'s side`,
  });
  if (gallery) bossCell.style.backgroundSize = "100% 100%";
  const time = el("td", { class: "home-match-time WZBOSS", style: `color:${RED};border-left:3px solid ${RED}` }, clock(r.startedAt));
  const tr = el("tr", { class: "wz-boss-live", "data-room": r.id }, player, bossCell, time);
  tr.dataset.started = String(r.startedAt || Date.now());
  return tr;
}

function homeBody() {
  const t = document.querySelector("td.home-match-time");
  return (t && t.closest("tbody")) || document.querySelector('tbody[style*="648px"]');
}

// Our rows go right after the Ranked and Standard ones, so above CPU, Story and Custom; with none of those, at the end of the list.
const rows = new Map(); // id → its row, kept while the match runs
const shows = (r) => (r.duel ? duelsOn && Array.isArray(r.players) && r.players.length === 2 : bossesOn && bossById(r.boss) && !bossById(r.boss).test);
let bossesOn = true, duelsOn = true;
function place() {
  const body = homeBody();
  if (!body) return;
  const list = [...rooms.values()].filter(shows)
    .sort((a, b) => !!b.duel - !!a.duel || (b.startedAt || 0) - (a.startedAt || 0));
  const want = list.map((r) => r.id);
  const have = [...body.querySelectorAll("tr.wz-boss-live")];
  const anchor = [...body.querySelectorAll("tr")].find((tr) => !tr.classList.contains("wz-boss-live") && tr.querySelector("td.home-match-time:not(.RANKED):not(.STANDARD)")) || null;
  const inOrder = have.length === want.length && have.every((tr, i) => tr.dataset.room === want[i]
    && tr.nextElementSibling === (i < have.length - 1 ? have[i + 1] : anchor));
  if (!inOrder) {
    have.forEach((tr) => tr.remove());
    for (const id of rows.keys()) if (!rooms.has(id)) rows.delete(id);
    for (const r of list) {
      if (!rows.has(r.id)) rows.set(r.id, buildRow(r));
      body.insertBefore(rows.get(r.id), anchor);
    }
  }
  for (const tr of body.querySelectorAll("tr.wz-boss-live")) {
    const t = tr.querySelector("td.home-match-time");
    const c = clock(Number(tr.dataset.started));
    if (t && t.textContent !== c) t.textContent = c;
  }
}

function connect() {
  server().then((base) => {
    try { ws = new WebSocket(`${base.replace(/\/+$/, "").replace(/^http/, "ws")}/v1/watch/lobby`); } catch (e) { return; }
    let ping = null;
    ws.onopen = () => { tries = 0; ping = setInterval(() => { if (ws.readyState === 1) ws.send("ping"); }, 45000); };
    ws.onmessage = (ev) => {
      if (ev.data === "pong") return;
      let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (m.t === "list") { rooms.clear(); for (const r of m.rooms || []) if (r && r.id) rooms.set(String(r.id), r); }
      else if (m.t === "add" && m.room && m.room.id) rooms.set(String(m.room.id), m.room);
      else if (m.t === "del") rooms.delete(String(m.id));
      else if (m.t === "stop") { stopped = true; rooms.clear(); try { ws.close(1000); } catch (e) { /* gone */ } }
      place();
    };
    ws.onclose = (ev) => {
      clearInterval(ping);
      rooms.clear(); place();
      // 4503: live matches are paused. Otherwise a few spaced-out tries, then give up until the next visit.
      if (stopped || ev.code === 4503 || ev.code === 1000 || tries >= RETRY.length) return;
      setTimeout(connect, RETRY[tries++]);
    };
  }, () => { /* no server address: nothing to show */ });
}

export function initWatchHome() {
  if (location.hostname !== "undercards.net" || !/^\/?$/.test(location.pathname)) return;
  const on = (key) => { const v = localStorage.getItem(`underscript.plugin.Wizascript.${key}`); return v !== "0" && v !== "false"; };
  bossesOn = isPluginEnabled("bossMode") && on("bossMode.showLive"); duelsOn = isPluginEnabled("deltacards") && on("deltacards.duel.showLive");
  if (!bossesOn && !duelsOn) return;
  connect();
  const body = homeBody(), list = body && (body.closest("table") || body.parentElement);
  if (list) new MutationObserver(place).observe(list, { childList: true, subtree: true }); // UnderScript's refresh, or the page's own
  timer = setInterval(place, 1000); // timers, and our rows back after the page redraws its list
  window.addEventListener("pagehide", () => { clearInterval(timer); try { ws && ws.close(1000); } catch (e) { /* gone */ } });
}

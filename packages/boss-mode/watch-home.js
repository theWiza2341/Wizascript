// packages/boss-mode/watch-home.js (1.9.2)
//
// Spectating on the home page: Wizascript players' live boss matches as rows in UC's own list of games,
// right above Story Mode (after the CPU games), newest first. Same markup and classes as UC's rows, so
// UC's styles apply; the timer is WZ red. Left cell: the player (banner, avatar, deck soul, name, LV);
// right cell: the boss (LV 999, Wiza LV ???). Clicking a cell watches from that side
// (/Spectate?wzWatch=<room>&side=player|boss, watch-view.js). UC's own "Games N" count is left alone.
//
// The list comes from the server's lobby over one WebSocket per home page visit, and changes are pushed
// as they happen. Names from the server only ever go in as text.

import { server } from "../core/account.js";
import { getPageWindow } from "../core/page-window.js";
import { bossById } from "./bosses.js";
import { BOSS_LOOK, bossLevel } from "./look.js";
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

function cell({ banner, avatar, rarity, soul, soulText, name, level, extra, href, title }) {
  const td = el("td", { class: "spectate-player", title });
  td.style.backgroundImage = `url('${banner}')`;
  td.style.cursor = "pointer";
  td.addEventListener("click", () => { location.href = href; });
  const group = el("div", { class: "avatarGroup" });
  if (avatar) group.append(el("img", { class: `avatar ${rarity || "COMMON"}`, src: avatar }));
  const nameSpan = el("span", { class: soul });
  nameSpan.append(document.createTextNode(`${name} `));
  if (extra) nameSpan.append(extra, " ");
  nameSpan.append(el("span", { class: "blue" }, `LV ${level}`));
  td.append(group, el("span", { class: "playerInfo" }, el("img", { src: `images/souls/${soulText}.png`, style: "margin-right:5px" }), nameSpan));
  return td;
}

export function buildRow(r) {
  const b = bossById(r.boss);
  if (!b || b.test) return null;
  const look = BOSS_LOOK[r.boss] || {};
  const soul = SOULS.includes(r.soul) ? r.soul : "DETERMINATION";
  const img = (kind, n, fallback) => (NAME_RE.test(String(n || "")) ? `images/${kind}/${n}.png` : fallback);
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
  const time = el("td", { class: "home-match-time WZBOSS", style: `color:${RED}` }, clock(r.startedAt));
  const tr = el("tr", { class: "wz-boss-live", "data-room": r.id }, player, bossCell, time);
  tr.dataset.started = String(r.startedAt || Date.now());
  return tr;
}

function homeBody() {
  const t = document.querySelector("td.home-match-time");
  return (t && t.closest("tbody")) || document.querySelector('tbody[style*="648px"]');
}

// Our rows go right before the first Story row; with no Story rows, at the end of the list.
function place() {
  const body = homeBody();
  if (!body) return;
  const list = [...rooms.values()].filter((r) => { const b = bossById(r.boss); return b && !b.test; })
    .sort((a, b) => (b.startedAt || 0) - (a.startedAt || 0));
  const want = list.map((r) => r.id);
  const have = [...body.querySelectorAll("tr.wz-boss-live")];
  const anchor = [...body.querySelectorAll("tr")].find((tr) => !tr.classList.contains("wz-boss-live") && tr.querySelector("td.home-match-time.STORY")) || null;
  const inOrder = have.length === want.length && have.every((tr, i) => tr.dataset.room === want[i]
    && tr.nextElementSibling === (i < have.length - 1 ? have[i + 1] : anchor));
  if (!inOrder) {
    have.forEach((tr) => tr.remove());
    for (const r of list) {
      const tr = buildRow(r);
      if (tr) body.insertBefore(tr, anchor);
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
  const v = localStorage.getItem("underscript.plugin.Wizascript.bossMode.showLive");
  if (v === "0" || v === "false") return;
  connect();
  timer = setInterval(place, 1000); // timers, and our rows back after the page redraws its list
  window.addEventListener("pagehide", () => { clearInterval(timer); try { ws && ws.close(1000); } catch (e) { /* gone */ } });
}

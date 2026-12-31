// packages/boss-mode/watch-chat.js (1.10.0)
//
// UnderScript's player card (click or right-click a name in chat) has a Spectate button while that player is in one of the
// game's own matches. Deltacards and boss matches aren't on Undercards' server, so it can't know about those: this adds the
// same button when the player has a match that Wizascript players may watch (the home page's list, and its two settings).
//
// The list is asked for when a card opens, once every 10 seconds at most, and the connection is closed right after it.
// The card itself is UnderScript's: div#underscript-profile, its name in .us-profile-name, one div.us-profile-button per button.
import { server } from "../core/account.js";
import { isPluginEnabled } from "../core/plugins.js";
import { bossById } from "./bosses.js";

const KEEP = 10e3;
let last = null; // { at, list: Promise<rooms> }

function liveMatches() {
  if (last && Date.now() - last.at < KEEP) return last.list;
  const list = server().then((base) => new Promise((ok) => {
    let ws; const done = (rooms) => { clearTimeout(late); try { ws.close(1000); } catch (e) { /* closed */ } ok(rooms); };
    const late = setTimeout(() => done([]), 8000);
    try { ws = new WebSocket(`${base.replace(/\/+$/, "").replace(/^http/, "ws")}/v1/watch/lobby`); } catch (e) { done([]); return; }
    ws.onmessage = (ev) => { let m; try { m = JSON.parse(ev.data); } catch (e) { return; } if (m.t === "list") done(Array.isArray(m.rooms) ? m.rooms : []); };
    ws.onclose = ws.onerror = () => done([]);
  })).catch(() => []);
  last = { at: Date.now(), list };
  return list;
}

const same = (a, b) => String(a || "").trim().toLowerCase() === b;
// Where to watch this player, or null. duels / bosses: which kinds the settings show.
export function watchLink(rooms, name, { duels = true, bosses = true } = {}) {
  const who = String(name || "").trim().toLowerCase(); if (!who) return null;
  for (const r of rooms) {
    if (!r || !r.id) continue;
    const at = `/Spectate?wzWatch=${encodeURIComponent(r.id)}`;
    if (r.duel) { const seat = duels && Array.isArray(r.players) ? r.players.slice(0, 2).findIndex((p) => p && same(p.name, who)) : -1; if (seat >= 0) return `${at}&seat=${seat}`; }
    else if (bosses && same(r.name, who)) { const b = bossById(r.boss); if (b && !b.test) return `${at}&side=player`; }
  }
  return null;
}

const on = (key) => { const v = localStorage.getItem(`underscript.plugin.Wizascript.${key}`); return v !== "0" && v !== "false"; };
async function add(card) {
  const kinds = { bosses: isPluginEnabled("bossMode") && on("bossMode.showLive"), duels: isPluginEnabled("deltacards") && on("deltacards.duel.showLive") };
  if (!kinds.bosses && !kinds.duels) return;
  const row = card.querySelector(".us-profile-buttons"), name = card.querySelector(".us-profile-name > span");
  if (!row || !name) return;
  // UnderScript's own, hidden while there's nothing to watch. Your own card has none, so it gets none from here either.
  const own = [...row.children].find((x) => x.querySelector('a[href^="/Spectate"]')); if (!own) return;
  const href = watchLink(await liveMatches(), name.textContent, kinds);
  if (!href || !row.isConnected || row.querySelector(".wz-spectate")) return;
  const item = document.createElement("div"); item.className = "us-profile-button wz-spectate";
  const a = document.createElement("a"); a.href = href;
  const icon = document.createElement("span"); icon.className = "us-profile-icon glyphicon glyphicon-eye-open green"; icon.setAttribute("aria-hidden", "true");
  const label = document.createElement("span"); label.className = "us-profile-label"; label.textContent = (own.querySelector(".us-profile-label") || {}).textContent || "Spectate";
  a.append(icon, label); item.append(a);
  own.after(item);
}

export function initWatchChat() {
  if (location.hostname !== "undercards.net") return;
  let seen = null, tries = 0;
  const look = () => {
    const box = document.getElementById("underscript-profile"), card = box && box.querySelector(".us-profile-card");
    if (card && card !== seen) { seen = card; add(card).catch(() => { /* no list: no button */ }); return; }
    if (tries++ < 8) setTimeout(look, 40);   // (the card is made in the same click; an older UnderScript has none)
  };
  const opened = (ev) => { if (ev.target instanceof Element && ev.target.closest("[data-underscript-user]")) { tries = 0; setTimeout(look, 0); } };
  // On window, before UnderScript's own listener on the document: it stops the click there.
  window.addEventListener("click", opened, true); window.addEventListener("contextmenu", opened, true);
}

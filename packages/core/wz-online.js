// packages/core/wz-online.js (1.9.2)
//
// "WZ Users" (1.9.2; called WZ Online in the code and on the server): how many players with a linked Wizascript account have Undercards
// open right now. Every Wizascript tab pings the gallery server (Worker 1.19,
// /v1/presence) every 3 minutes, but only one tab per browser actually sends
// (the last ping time is shared through localStorage). An install that exists
// sends its credentials, so its linked account counts as online; without one,
// only the number is read, and only on the home page. The server keeps one row
// per linked account with the time it was last seen, for at most 15 minutes.
//
// On the home page the count goes into the "Online 105 | Games 22 :" line:
// "Online 105 | WZ Users 24 | Games 22 :" (the WZ Users part in red). The line is redrawn by the page now
// and then, so the part is put back whenever it goes missing.

import { presencePing, onAccountLinked, hasInstall } from "./account.js";
import { isBossPage } from "./boss-page.js";

const KEY = "wizascript.wzOnline";   // localStorage { at, online }: shared by this browser's tabs
const EVERY = 180e3;                  // ping (and refresh the number) every 3 minutes
const CHECK = 30e3;                   // how often a tab looks whether a ping is due

const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { return null; } };
const write = (v) => { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private mode: every tab pings */ } };

function onlineLine() {
  const games = document.querySelector('p > span[data-i18n="[html]home-games"]');
  return games && games.parentElement.querySelector('span[data-i18n="[html]home-online"]') ? games : null;
}

function show() {
  const games = onlineLine();
  if (!games) return false;
  const c = read();
  const n = c && Number.isInteger(c.online) ? c.online : null;
  let part = games.parentElement.querySelector(".wz-online");
  if (n === null) { if (part) part.remove(); return true; }
  if (!part || part.nextElementSibling !== games) {
    if (part) part.remove();
    part = document.createElement("span");
    part.className = "wz-online";
    part.title = "Players with a linked Wizascript account online now";
    games.before(part);
  }
  // "WZ Users 24" in red, then the line's own " | ".
  const text = `WZ Users ${n}`;
  if (part.textContent !== text + " | ") {
    const label = document.createElement("span");
    label.style.color = "#ff4b4b";
    label.textContent = text;
    part.replaceChildren(label, " | ");
  }
  return true;
}

async function ping(force = false) {
  const c = read();
  if (!force && c && Date.now() - c.at < EVERY - 5e3) return;
  // Without an install there's nothing to count: only read the number where it's shown.
  if (!hasInstall() && !onlineLine()) return;
  write({ at: Date.now(), online: c ? c.online : null }); // claim it, so other tabs wait
  try {
    const r = await presencePing();
    if (r && Number.isInteger(r.online)) write({ at: Date.now(), online: r.online });
  } catch (e) { /* the server is down or paused: keep the last number, try again later */ }
  show();
}

let watched = null;
function watchLine() {
  const games = onlineLine();
  const p = games && games.parentElement;
  if (!p || p === watched) return;
  watched = p;
  new MutationObserver(() => show()).observe(p, { childList: true, subtree: true, characterData: true });
  show();
}

export function initWzOnline() {
  if (location.hostname !== "undercards.net" || isBossPage()) return;
  ping();
  setInterval(() => { ping(); show(); watchLine(); }, CHECK);
  // The home page's line may arrive after us: look for it for a while.
  let tries = 0;
  const look = setInterval(() => { watchLine(); if (watched || ++tries > 40) clearInterval(look); }, 500);
  // Another tab's newer number.
  window.addEventListener("storage", (e) => { if (e.key === KEY) show(); });
  // Just linked: count this player now, not in 3 minutes.
  onAccountLinked(() => ping(true));
}

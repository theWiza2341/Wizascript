// packages/core/self-look.js (1.9.2)
//
// The player's own avatar and profile banner, for Boss Mode: its matches show the player's real LV, avatar
// and banner (Deltacards gives everyone LV 1 and a default look), and so do the home page rows of a match
// others can watch. The boss page itself has neither (no top bar), so they're noted on normal pages:
// - the avatar from the top bar (img.avatar.<RARITY>, src images/avatars/<Name>.png);
// - the banner from the player's own Profile page (img.profileSkin, src images/profiles/<Name>.png), only
//   with no ?id= or the player's own id (other players' profiles are never noted).
// Kept on this device only (GM wizascript.self, not in backups), with the account id it belongs to, so an
// alt never shows another account's look. The LV is read live (the selfLevel global, on every page).

import { getPageWindow } from "./page-window.js";
import { isBossPage, isWatchPage } from "./boss-page.js";

const KEY = "wizascript.self";
const AVATAR_RE = /images\/avatars\/([^/?#"']+)\.(png|gif)/i;
const BANNER_RE = /images\/profiles\/([^/?#"']+)\.(png|gif)/i;
const RARITIES = ["BASE", "COMMON", "RARE", "EPIC", "LEGENDARY", "DETERMINATION", "TOKEN", "UT", "DELTARUNE", "UTY", "SHINY"];

function read() {
  try { const v = JSON.parse(GM_getValue(KEY, "null")); return v && typeof v === "object" ? v : null; } catch (e) { return null; }
}
function write(v) { try { GM_setValue(KEY, JSON.stringify(v)); } catch (e) { /* no GM */ } }

const selfId = (w) => { const n = Number(w && w.selfId); return Number.isInteger(n) && n > 0 ? n : null; };

// { level, avatar: { image, rarity } | null, banner: { name, image } | null } for whoever is logged in.
export function readSelfLook(w = getPageWindow()) {
  const id = selfId(w);
  const v = read();
  const mine = v && (!id || !v.id || v.id === id) ? v : null;
  const lvRaw = w && w.selfLevel;
  const lv = Number(lvRaw);
  return {
    level: Number.isInteger(lv) && lv > 0 ? lv : null,
    avatar: mine && mine.avatar ? { image: mine.avatar, rarity: mine.rarity || "COMMON" } : null,
    banner: mine && mine.banner ? { name: mine.banner.replace(/_/g, " "), image: mine.banner } : null,
  };
}

// The top bar's avatar: an img.avatar outside the page's tables, lists and windows (home page match rows,
// chat, profiles and dialogs have avatars of other players).
function topBarAvatar(doc) {
  const OTHER = "table, td, .avatarGroup, .chat-box, #game, .modal, .bootstrap-dialog, .profile, #enemyAvatar, #yourAvatar";
  const pick = (root) => [...root.querySelectorAll("img.avatar")].find((img) => AVATAR_RE.test(img.getAttribute("src") || "") && !img.closest(OTHER));
  const nav = doc.querySelector("nav, header, .navbar");
  return (nav && pick(nav)) || pick(doc);
}

function ownProfile(w, loc) {
  if (!/^\/profile\/?$/i.test(loc.pathname)) return false;
  const q = new URLSearchParams(loc.search).get("id");
  const me = selfId(w);
  return !q || (me !== null && Number(q) === me);
}

export function noteSelfLook(doc = document, loc = location, w = getPageWindow()) {
  if (isBossPage(loc) || isWatchPage(loc) || /^\/(spectate|game)/i.test(loc.pathname)) return false;
  const id = selfId(w);
  if (!id) return false; // not logged in, or a page without chat globals: don't guess whose it is
  const old = read();
  const v = old && old.id === id ? { ...old } : { id };
  let changed = !old || old.id !== id;
  const img = topBarAvatar(doc);
  const m = img && AVATAR_RE.exec(img.getAttribute("src") || "");
  if (m) {
    const rarity = [...img.classList].find((c) => RARITIES.includes(c.toUpperCase())) || "COMMON";
    if (v.avatar !== m[1] || v.rarity !== rarity.toUpperCase()) { v.avatar = m[1]; v.rarity = rarity.toUpperCase(); changed = true; }
  }
  if (ownProfile(w, loc)) {
    const sk = doc.querySelector("img.profileSkin");
    const b = sk && BANNER_RE.exec(sk.getAttribute("src") || "");
    if (b && v.banner !== b[1]) { v.banner = b[1]; changed = true; }
  }
  if (changed) { v.at = Date.now(); write(v); }
  return changed;
}

// Main bundle: once the page has drawn its top bar (and a Profile its banner).
export function initSelfLook() {
  let n = 0;
  const t = setInterval(() => { noteSelfLook(); if (++n >= 5) clearInterval(t); }, 2000);
  noteSelfLook();
}

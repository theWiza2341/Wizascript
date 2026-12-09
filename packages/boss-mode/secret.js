// packages/boss-mode/secret.js
//
// The way into Boss Mode's secret boss (the Gallery, py/gallery.py). It isn't on the Boss Mode tab: it's
// one player's name. Who that is isn't written here, only a tag of their player id (FNV-1a, below), so
// the source doesn't say; names are learned from chat on this device.
//
// - Chat: the first time you click that name (and you're not in a match, a boss match or a queue),
//   you're pulled straight into the fight. After that, UnderScript's player card gets a red Challenge.
// - Staff page: names are plain text there; a name seen with that id in chat starts the fight.
// Needs Boss Mode on. Nothing is sent anywhere; the fight is a local Boss Mode match.
import { isPluginEnabled } from "../core/plugins.js";
import { isBossPage } from "../core/boss-page.js";
import { matchesPage } from "../core/page-match.js";
import { getPageWindow } from "../core/page-window.js";

const BOSS = "gallery";
const TAG = "45bad26f";
const LS = "underscript.plugin.Wizascript.bossMode.";
const MET = LS + "g1";     // pulled in once already (per browser)
const NAMES = LS + "g2";   // names seen with that id in chat
const LAST_DECK = LS + "lastDeck";
const SOULS = ["DETERMINATION", "BRAVERY", "JUSTICE", "KINDNESS", "PATIENCE", "INTEGRITY", "PERSEVERANCE"];

export function idTag(id) {
  let h = 0x811c9dc5;
  for (const ch of `wz-gallery:${id}`) { h ^= ch.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; }
  return h.toString(16).padStart(8, "0");
}

let queued = false;

// In any match (playing, spectating, story, a boss match) or a queue / custom lobby.
export function isBusy(loc = location, doc = document) {
  if (isBossPage(loc)) return true;
  // "/Game" exactly: a prefix would also catch /GamesList (the custom lobby, checked below).
  if (matchesPage(["/Game", { prefix: "/Spectate" }, "/Story", { prefix: "/Tutorial" }], loc.pathname)) return true;
  if (matchesPage("/Play", loc.pathname) && queued) return true;
  if (matchesPage("/GamesList", loc.pathname)) {
    const lobby = doc.getElementById("state2");
    if (lobby && lobby.offsetParent !== null) return true;
  }
  return false;
}

// The Play page's Wizascript button, clicked one time too many (play-button.js).
export function unlockAndFight(preferDeck) {
  localStorage.setItem(MET, "1");
  return goFight(false, preferDeck);
}

function knownNames() {
  try { return JSON.parse(localStorage.getItem(NAMES) || "[]"); } catch (e) { return []; }
}
// Once pulled in (or challenged), Wiza stays on the Boss Mode tab (index.js).
export function isUnlocked() {
  return !!localStorage.getItem(MET);
}

function remember(name) {
  if (!name) return;
  const names = knownNames();
  if (!names.includes(name)) localStorage.setItem(NAMES, JSON.stringify([...names, name].slice(-5)));
}

async function deckSoul(prefer) {
  const last = SOULS.includes(prefer) ? prefer : localStorage.getItem(LAST_DECK);
  if (SOULS.includes(last)) return last;
  try {
    const decks = await getPageWindow().underscript.user.getDecks();
    for (const soul of SOULS) {
      const d = decks && decks[soul];
      const cards = d && (Array.isArray(d.cards) ? d.cards : JSON.parse(d.cards || "[]"));
      if (cards && cards.length === 25) return soul;
    }
  } catch (e) { /* fall through */ }
  return null;
}

async function goFight(newTab, prefer) {
  const soul = await deckSoul(prefer);
  if (!soul) {
    const W = getPageWindow();
    if (W.BootstrapDialog) W.BootstrapDialog.alert("Build a complete deck first.");
    return;
  }
  const url = `/Spectate?wzBoss=${BOSS}&mode=normal&wzDeck=${encodeURIComponent(soul)}`;
  if (newTab) getPageWindow().open(url, "_blank");
  else location.href = url;
}

// UnderScript's player card (div#underscript-profile … .us-profile-buttons): one more, red, button.
function addChallenge(tries = 0) {
  const row = document.querySelector("#underscript-profile .us-profile-buttons");
  if (!row) {
    if (tries < 15) setTimeout(() => addChallenge(tries + 1), 100);
    return;
  }
  if (row.querySelector(".wz-challenge")) return;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.style.color = "#ff3c3c";
  const icon = document.createElement("span");
  icon.className = "us-profile-icon";
  icon.textContent = "⚔";
  const label = document.createElement("span");
  label.className = "us-profile-label";
  label.textContent = "Challenge";
  btn.append(icon, label);
  const wrap = document.createElement("div");
  wrap.className = "us-profile-button wz-challenge";
  wrap.append(btn);
  btn.addEventListener("click", (e) => { e.preventDefault(); localStorage.setItem(MET, "1"); goFight(isBusy()); });
  row.append(wrap);
}

function onChatClick(e) {
  if (e.button !== 0 || !isPluginEnabled("bossMode")) return;
  const el = e.target && e.target.closest && e.target.closest("[data-underscript-user]");
  if (!el || idTag(el.getAttribute("data-underscript-user")) !== TAG) return;
  remember((el.textContent || "").trim());
  if (!localStorage.getItem(MET) && !isBusy()) {
    // First time: straight into the fight (the player card never opens).
    e.preventDefault();
    e.stopImmediatePropagation();
    localStorage.setItem(MET, "1");
    goFight(false);
    return;
  }
  setTimeout(() => addChallenge(), 0);
}

function hookStaffPage() {
  const names = knownNames();
  if (!names.length) return;
  for (const li of document.querySelectorAll("li")) {
    if (li.children.length || !names.includes((li.textContent || "").trim())) continue;
    li.style.cursor = "pointer";
    li.addEventListener("click", () => {
      if (!isPluginEnabled("bossMode")) return;
      remember((li.textContent || "").trim());
      localStorage.setItem(MET, "1");
      goFight(false);
    });
  }
}

export function initSecretBoss(plugin) {
  if (isBossPage()) return;
  document.addEventListener("click", onChatClick, true);
  if (plugin && plugin.events && matchesPage("/Play")) {
    plugin.events.on("getJoinedQueue", () => { queued = true; });
    plugin.events.on("getLeaveQueue", () => { queued = false; });
    plugin.events.on("getWaitingQueue", () => { queued = true; }); // match found: about to play
  }
  if (matchesPage("/Staff")) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", hookStaffPage, { once: true });
    else hookStaffPage();
  }
}

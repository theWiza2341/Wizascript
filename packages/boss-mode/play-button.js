// packages/boss-mode/play-button.js
//
// Boss Mode on the Play page (1.9.1). Players couldn't find the bosses in Settings, so with Boss Mode
// on, a Wizascript button sits in the deck row above Ranked. Clicking it opens the same boss list as
// the Boss Mode tab (index.js buildPicker), without the settings; the Play page's selected deck is
// picked first.
//
// Clicking it again and again is another way into the secret fight (secret.js): a few rapid clicks get
// a line from Wiza, more get a warning, more still and you're pulled in. After that the list shows Wiza
// and the card test, as on the tab. A normal click (no streak) just opens the list.
import { matchesPage } from "../core/page-match.js";
import { getPageWindow } from "../core/page-window.js";
import { buildPicker } from "./index.js";
import { isBusy, unlockAndFight } from "./secret.js";
import { askedFor } from "../deltacards/welcome.js";
import LOGO from "../../assets/logo.png";

// Clicks closer together than this count as one streak; once Wiza has said something, the player
// gets longer to read it and carry on.
const STREAK_GAP_MS = 700;
const TALKING_GAP_MS = 3000;
// Streak lengths for each line, and the one that starts the fight. Each step needs more clicks than the
// last (5, then 8 more, then 12 more), so only a real effort to annoy the button gets through.
export const LINES = [
  { at: 5, text: "Stop that. It tickles." },
  { at: 13, text: "The only rule of Wizascript: Don't make me mad....." },
  { at: 25, text: "Ok buddy, I hope you're ready" }
];
const FIGHT_AT = 25;
const FIGHT_DELAY_MS = 2200;
// A single click opens the list once no second click follows.
const OPEN_DELAY_MS = 350;
const SOULS = ["DETERMINATION", "BRAVERY", "JUSTICE", "KINDNESS", "PATIENCE", "INTEGRITY", "PERSEVERANCE"];

function addStyle() {
  if (document.getElementById("wz-boss-play-style")) return;
  const s = document.createElement("style");
  s.id = "wz-boss-play-style";
  s.textContent = `
    .wz-boss-play { position: absolute; left: 50%; top: 22px; transform: translate(-50%, -50%); z-index: 5;
      width: 40px; height: 40px; padding: 0; border: 2px solid #fff; border-radius: 4px; background: #000 center / cover no-repeat;
      cursor: pointer; image-rendering: auto; box-shadow: 0 0 6px rgba(255,255,255,.25); }
    .wz-boss-play:hover { border-color: #ffd700; box-shadow: 0 0 8px rgba(255,215,0,.6); }
    .wz-boss-play:active { transform: translate(-50%, -50%) scale(.92); }
    .wz-boss-play.wz-shake { animation: wz-boss-shake .25s linear infinite; }
    @keyframes wz-boss-shake { 0%,100% { margin-left: 0 } 25% { margin-left: -2px } 75% { margin-left: 2px } }
    .wz-boss-say { position: absolute; left: 50%; top: 50px; transform: translateX(-50%); z-index: 6;
      min-width: 220px; max-width: 320px; padding: 8px 12px; background: #000; color: #fff; border: 3px solid #fff;
      font-size: 14px; line-height: 1.35; text-align: left; white-space: normal; pointer-events: none; }
    .wz-boss-say.wz-mad { color: #ff3c3c; border-color: #ff3c3c; }
    .wz-boss-dialog .wz-boss-row:first-of-type { border-top: 0; }
  `;
  document.head.appendChild(s);
}

// The row with the Play page's deck picker: the first ancestor of select#playDecks wide enough to
// span the mode buttons below it (the select's own wrapper is narrow).
function findRow() {
  const select = document.getElementById("playDecks");
  if (!select) return null;
  let row = select.parentElement;
  while (row && row !== document.body && row.getBoundingClientRect().width < 500) row = row.parentElement;
  return row && row !== document.body ? row : select.parentElement;
}

async function completeDeck(soul) {
  if (!SOULS.includes(soul)) return null;
  try {
    const decks = await getPageWindow().underscript.user.getDecks();
    const d = decks && decks[soul];
    const cards = d && (Array.isArray(d.cards) ? d.cards : JSON.parse(d.cards || "[]"));
    const arts = d && (Array.isArray(d.artifacts) ? d.artifacts : JSON.parse(d.artifacts || "[]"));
    return cards && cards.length === 25 && arts && arts.length ? soul : null;
  } catch (e) { return null; }
}

function playDeck() {
  const select = document.getElementById("playDecks");
  return select ? select.value : null;
}

function openList() {
  const W = getPageWindow();
  const box = document.createElement("div");
  box.className = "wz-boss wz-boss-dialog";
  buildPicker(box, { settings: false, preferDeck: playDeck() });
  if (W.BootstrapDialog && W.jQuery) {
    W.BootstrapDialog.show({
      title: "Boss Mode",
      message: () => W.jQuery(box),
      buttons: [{ label: "Close", action: (d) => d.close() }]
    });
  }
}

export function attachPlayButton(row) {
  if (!row || row.querySelector(".wz-boss-play")) return null;
  addStyle();
  if (getComputedStyle(row).position === "static") row.style.position = "relative";
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "wz-boss-play";
  btn.title = "Boss Mode";
  btn.setAttribute("aria-label", "Boss Mode");
  btn.style.backgroundImage = `url("${LOGO}")`;
  row.appendChild(btn);
  let streak = 0;
  let last = 0;
  let openTimer = null;
  let say = null;
  let fighting = false;
  // Level with the deck picker, however tall the row turns out to be.
  const place = () => {
    const select = document.getElementById("playDecks");
    if (!select || !btn.isConnected) return;
    const y = select.getBoundingClientRect().top + select.offsetHeight / 2 - row.getBoundingClientRect().top;
    btn.style.top = `${Math.round(y)}px`;
    if (say) say.style.top = `${Math.round(y) + 28}px`;
  };
  place();
  window.addEventListener("resize", place);

  const speak = (text, mad) => {
    if (!say) {
      say = document.createElement("div");
      say.className = "wz-boss-say";
      say.setAttribute("role", "status");
      row.appendChild(say);
    }
    say.classList.toggle("wz-mad", !!mad);
    place();
    say.textContent = "";
    let i = 0;
    clearInterval(say._typing);
    say._typing = setInterval(() => {
      say.textContent = text.slice(0, ++i);
      if (i >= text.length) clearInterval(say._typing);
    }, 30);
  };
  let hideTimer = null;
  const hush = () => { if (say) { clearInterval(say._typing); say.remove(); say = null; } btn.classList.remove("wz-shake"); };

  btn.addEventListener("click", (e) => {
    e.preventDefault();
    if (fighting) return;
    const now = Date.now();
    const gap = streak >= LINES[0].at ? TALKING_GAP_MS : STREAK_GAP_MS;
    streak = now - last <= gap ? streak + 1 : 1;
    last = now;
    clearTimeout(openTimer);
    const line = LINES.find((l) => l.at === streak);
    if (line) {
      const mad = streak >= LINES[1].at;
      speak(line.text, mad);
      btn.classList.toggle("wz-shake", mad);
      clearTimeout(hideTimer);
      if (streak !== FIGHT_AT) hideTimer = setTimeout(hush, 4000);
      if (streak === FIGHT_AT && !isBusy()) {
        fighting = true;
        setTimeout(async () => unlockAndFight(await completeDeck(playDeck())), FIGHT_DELAY_MS);
      }
      return;
    }
    if (streak === 1) {
      openTimer = setTimeout(() => {
        // A lone click: open the list (and let Wiza's last line fade).
        if (streak === 1) { hush(); openList(); }
      }, OPEN_DELAY_MS);
    }
  });
  return btn;
}

export function initPlayButton() {
  if (!matchesPage("/Play")) return;
  let tries = 0;
  const tryAttach = () => {
    const row = findRow();
    if (row) { attachPlayButton(row); if (askedFor("bosses")) openList(); return; }   // (from Deltacards' first message)
    if (++tries < 100) setTimeout(tryAttach, 100);
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", tryAttach, { once: true });
  else tryAttach();
}

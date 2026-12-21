// packages/boss-mode/index.js
//
// Boss Mode (1.9.0): UC's old monthly bosses (Seasons 42-47, 2020) as local matches against your own
// decks. Since 1.10.0 its switch is "Legacy Boss Mode" on the Deltacards tab. This file is the "Boss Mode" settings tab: pick a deck, see each boss (avatar, soul, passive)
// and press Normal or Bad Time. The match itself runs on /Spectate?wzBoss=... (runtime.js, started early
// by early.js). Nothing here is sent to Undercards; the engine runs in the browser.

import { createFeatureSettings } from "../core/settings.js";
import { isPluginEnabled } from "../core/plugins.js";
import { registerSettingWidget } from "../core/setting-widgets.js";
import { getPageWindow } from "../core/page-window.js";
import { BOSSES, BOSS_TEXT, SECRET_BOSSES } from "./bosses.js";
import { initSecretBoss, isUnlocked } from "./secret.js";
import { initPlayButton } from "./play-button.js";
import { initWatchHome } from "./watch-home.js";
import { initSelfLook } from "../core/self-look.js";
import WIZA_AVATAR from "./assets/wiza-avatar.png";

const TAB = "Boss Mode";
const LAST_DECK = "underscript.plugin.Wizascript.bossMode.lastDeck";
const SOULS = ["DETERMINATION", "BRAVERY", "JUSTICE", "KINDNESS", "PATIENCE", "INTEGRITY", "PERSEVERANCE"];

let styleAdded = false;
function addStyle() {
  if (styleAdded) return;
  styleAdded = true;
  const s = document.createElement("style");
  s.id = "wz-boss-style";
  s.textContent = `
    .wz-boss { width: 100%; }
    .wz-boss-deck { display: flex; align-items: center; gap: 10px; margin: 2px 0 10px; }
    .wz-boss-deck select { width: 220px; }
    .wz-boss-note { color: #ccc; font-size: 12px; }
    .wz-boss-row { display: flex; align-items: center; gap: 10px; padding: 6px 0; border-top: 1px solid #333; }
    .wz-boss-avatar { width: 48px; height: 48px; image-rendering: pixelated; flex: none; }
    .wz-boss-who { flex: 1; display: flex; align-items: center; gap: 6px; cursor: pointer; }
    .wz-boss-who img { width: 24px; height: 24px; image-rendering: pixelated; }
    .wz-boss-who span { text-decoration: underline dotted; }
    .wz-boss-hp { color: #aaa; font-size: 12px; text-decoration: none !important; }
    .wz-boss-row .btn { min-width: 74px; }
    .wz-boss-settings { margin-top: 12px; padding-top: 6px; border-top: 1px solid #555; font-weight: bold; }
  `;
  document.head.appendChild(s);
}

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v);
  }
  for (const c of kids) if (c != null) n.append(c);
  return n;
}

// UC's own markup ({{KW:…}}, {{STATS:…}}, …) rendered by the page's $.i18n, with the few boss-only names
// the passives mention added first.
function renderPassive(boss) {
  const $ = getPageWindow().jQuery;
  const key = `wz-boss-passive-${boss.id}`;
  try {
    if ($ && $.i18n) {
      const locales = [...new Set(["en", $.i18n().locale].filter(Boolean))];
      const entries = { ...BOSS_TEXT, [key]: boss.passive };
      $.i18n().load(Object.fromEntries(locales.map((l) => [l, entries])));
      const html = $.i18n(key);
      if (html && html !== key) return html;
    }
  } catch (e) { /* fall back to plain text */ }
  return boss.passive.replace(/\{\{[^}]*\}\}/g, "").replace(/<br>/g, "\n");
}

function showPassive(boss) {
  const W = getPageWindow();
  const html = renderPassive(boss);
  if (W.BootstrapDialog) {
    W.BootstrapDialog.show({
      title: `${boss.name} — soul passive`,
      message: () => W.jQuery("<div>").css({ "white-space": "normal", "line-height": "1.5" }).html(html),
      buttons: [{ label: "Close", action: (d) => d.close() }]
    });
  } else {
    alert(`${boss.name}\n\n${html.replace(/<[^>]+>/g, "")}`);
  }
}

async function readDecks() {
  const us = getPageWindow().underscript;
  if (!us || !us.user || typeof us.user.getDecks !== "function") return { error: "Boss Mode needs UnderScript 0.65 or newer to read your decks." };
  try {
    const decks = await us.user.getDecks();
    const valid = [];
    for (const soul of SOULS) {
      const d = decks && decks[soul];
      if (!d) continue;
      const cards = Array.isArray(d.cards) ? d.cards : JSON.parse(d.cards || "[]");
      const arts = Array.isArray(d.artifacts) ? d.artifacts : JSON.parse(d.artifacts || "[]");
      if (cards.length === 25 && arts.length > 0) valid.push(soul);
    }
    return { valid };
  } catch (e) {
    return { error: `Couldn't read your decks: ${e && e.message || e}` };
  }
}

function startMatch(bossId, mode, soul) {
  localStorage.setItem(LAST_DECK, soul);
  location.href = `/Spectate?wzBoss=${encodeURIComponent(bossId)}&mode=${mode}&wzDeck=${encodeURIComponent(soul)}`;
}

// opts.settings: the "Settings" heading under the list (the settings tab); off in the Play page's window.
// opts.preferDeck: a deck to pick first if it's complete (the Play page's selected deck).
export function buildPicker(box, opts = {}) {
  addStyle();
  const W = getPageWindow();
  const $ = W.jQuery;
  const soulName = (soul) => {
    try { const t = $ && $.i18n ? $.i18n(`soul-${soul.toLowerCase()}`) : ""; return t && !/^soul-/.test(t) ? t : soul; } catch (e) { return soul; }
  };

  // Like UC's own deck picker on the Play page (select#playDecks.form-control.<SOUL>).
  const select = el("select", { class: "form-control", id: "wz-boss-deck" });
  const note = el("span", { class: "wz-boss-note" }, "Reading your decks…");
  const setSoulClass = () => { select.className = `form-control ${select.value || ""}`; };
  select.addEventListener("change", () => { setSoulClass(); localStorage.setItem(LAST_DECK, select.value); syncButtons(); });
  box.append(el("div", { class: "wz-boss-deck" }, el("b", {}, "Play deck"), select, note));

  const buttons = [];
  const syncButtons = () => buttons.forEach((b) => { b.disabled = !select.value; });
  const addRow = (boss, avatarSrc) => {
    const normal = el("input", { type: "button", class: "btn btn-sm btn-success", value: "Normal", title: `Fight ${boss.name}` });
    const bad = el("input", { type: "button", class: "btn btn-sm btn-danger", value: "Bad Time", title: `Fight ${boss.name} on Bad Time` });
    normal.addEventListener("click", () => select.value && startMatch(boss.id, "normal", select.value));
    bad.addEventListener("click", () => select.value && startMatch(boss.id, "badtime", select.value));
    buttons.push(normal, bad);
    const who = el("div", { class: "wz-boss-who", title: "Show this boss's passive", role: "button", tabindex: "0" },
      el("img", { src: "/images/souls/MONSTER.png", alt: "" }),
      el("span", {}, boss.name),
      el("em", { class: "wz-boss-hp" }, ` ${boss.hp} HP`));
    who.addEventListener("click", () => showPassive(boss));
    who.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showPassive(boss); } });
    box.append(el("div", { class: "wz-boss-row", "data-boss": boss.id },
      el("img", { class: "wz-boss-avatar", src: avatarSrc, alt: boss.name }),
      who, normal, bad));
  };
  for (const boss of BOSSES) addRow(boss, `/images/avatars/${boss.avatar}.png`);
  if (isUnlocked()) {
    // Wiza, once unlocked from chat; then the card test (a normal CPU match with + Custom card).
    addRow(SECRET_BOSSES.find((b) => b.id === "gallery"), WIZA_AVATAR);
    const play = el("input", { type: "button", class: "btn btn-sm btn-primary", value: "Play", title: "A normal match where you can spawn any card or gallery artifact" });
    play.addEventListener("click", () => select.value && startMatch("gallerytest", "normal", select.value));
    buttons.push(play);
    box.append(el("div", { class: "wz-boss-row", "data-boss": "gallerytest" },
      el("div", { class: "wz-boss-who", style: "cursor:default" }, el("span", { style: "text-decoration:none" }, "Test gallery cards"),
        el("em", { class: "wz-boss-hp" }, " vs a normal CPU: spawn cards and artifacts")),
      play));
  }
  if (opts.settings !== false) box.append(el("div", { class: "wz-boss-settings" }, "Settings"));
  syncButtons();

  readDecks().then((r) => {
    if (r.error) { note.textContent = r.error; return; }
    if (!r.valid.length) { note.textContent = "No complete deck yet: build one on the Decks page."; return; }
    note.textContent = "";
    for (const soul of r.valid) select.append(el("option", { class: soul, value: soul }, soulName(soul)));
    const last = localStorage.getItem(LAST_DECK);
    select.value = r.valid.includes(opts.preferDeck) ? opts.preferDeck : r.valid.includes(last) ? last : r.valid[0];
    setSoulClass();
    syncButtons();
  });
}

export function initBossMode(plugin) {
  initSecretBoss(plugin);
  if (isPluginEnabled("bossMode")) {
    initPlayButton(plugin);
    initSelfLook();   // your avatar and banner for your boss matches (1.9.2)
    initWatchHome();  // live boss matches on the home page (1.9.2)
  }
  // 1.10.0: the DC Editor's "Test my Card" looks for this before opening the card test (early.js runs that page
  // with Legacy Boss Mode on, or with just the Deltacards Editor on)
  if (isPluginEnabled("bossMode") || isPluginEnabled("dcEditor")) {
    try { document.documentElement.dataset.wzBossTest = "1"; } catch (e) { /* no page */ }
  }
  const settings = createFeatureSettings(plugin, "bossMode", {
    tab: TAB,
    visible: () => isPluginEnabled("bossMode")
  });
  settings.add("picker", { name: "Bosses", type: "text", default: "" });
  settings.add("disableAnimations", {
    name: "Disable Boss Animations",
    note: "Sans's wave blackout and Omega Flowey's file save/load animations.",
    type: "boolean",
    default: false
  });
  settings.add("lobotomizeCpus", {
    name: "Lobotomize CPUs",
    note: "Bosses go back to Deltacards' original AI (random plays) instead of planning their turns.",
    type: "boolean",
    default: false
  });
  settings.add("allowWatch", {
    name: "Let Others Watch My Boss Matches",
    note: "Lists your boss matches on Wizascript home pages. Needs a linked account.",
    type: "boolean",
    default: true
  });
  settings.add("showLive", {
    name: "Show Live Boss Matches on Home",
    note: "Wizascript players' boss matches in the home page's list of games.",
    type: "boolean",
    default: true
  });
  settings.add("omegaDebug", {
    name: "Enable Omega Flowey Debug UI",
    note: "Shows the board points Omega Flowey uses to choose Save and Load.",
    type: "boolean",
    default: false
  });

  registerSettingWidget("bossMode.picker", (input) => {
    input.readOnly = true;
    input.tabIndex = -1;
    input.style.display = "none";
    const row = input.closest(".flex-start");
    if (!row) return;
    const label = row.querySelector("label");
    if (label) label.style.display = "none";
    row.style.display = "block";
    const box = el("div", { class: "wz-boss" });
    row.appendChild(box);
    buildPicker(box);
  });
}

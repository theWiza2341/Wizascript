// packages/boss-mode/index.js
//
// Boss Mode (1.9.0): UC's old monthly bosses (Seasons 42-47, 2020) as local matches against your own
// decks. Since 1.10.0 its switch is "Legacy Boss Mode" on the Deltacards tab. This file is the "Boss Mode" settings tab: pick a deck, see each boss (avatar, soul, passive)
// and press Normal or Bad Time. The match itself runs on /Spectate?wzBoss=... (runtime.js, started early
// by early.js). Nothing here is sent to Undercards; the engine runs in the browser.

import { BASE_WORD_COLORS } from "../patch-maker/formatting.js";
import { createFeatureSettings } from "../core/settings.js";
import { isPluginEnabled } from "../core/plugins.js";
import { registerSettingWidget } from "../core/setting-widgets.js";
import { getPageWindow } from "../core/page-window.js";
import { getReadyWhenSeen } from "./ahead.js";
import { BOSSES, BOSS_TEXT, SECRET_BOSSES } from "./bosses.js";
import { matchUrl, playableDecks, rememberDeck } from "./decks.js";
import { parseRef } from "../deltacards/decks/store.js";
import { dressSoulSelect } from "../deltacards/soul-select.js";
import { initSecretBoss, isUnlocked } from "./secret.js";
import { initPlayButton } from "./play-button.js";
import { initWatchHome } from "./watch-home.js";
import { initWatchChat } from "./watch-chat.js";
import { initSelfLook } from "../core/self-look.js";
import WIZA_AVATAR from "./assets/wiza-avatar.png";

const TAB = "Boss Mode";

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

function startMatch(bossId, mode, ref, hadDeltacards) {
  rememberDeck(ref, hadDeltacards);
  location.href = matchUrl(bossId, mode, ref);
}

// opts.settings: the "Settings" heading under the list (the settings tab); off in the Play page's window.
// opts.preferDeck: the soul to pick first if it has a complete deck (the Play page's selected deck).
export function buildPicker(box, opts = {}) {
  addStyle();
  const W = getPageWindow();
  const $ = W.jQuery;
  const own = new Map();   // custom souls: key -> { name, color }
  const soulName = (soul) => {
    if (own.has(soul)) return own.get(soul).name;
    try { const t = $ && $.i18n ? $.i18n(`soul-${soul.toLowerCase()}`) : ""; return t && !/^soul-/.test(t) ? t : soul; } catch (e) { return soul; }
  };

  // Like UC's own deck picker on the Play page (select#playDecks.form-control.<SOUL>).
  const select = el("select", { class: "form-control", id: "wz-boss-deck" });
  const note = el("span", { class: "wz-boss-note" }, "Reading your decks…");
  let hadDeltacards = false;
  // Each deck in its soul's colour (Patch Maker's list). Set on the element itself: page styles colour every <option>.
  const paint = (node, soul) => { const c = (own.get(soul) || {}).color || BASE_WORD_COLORS[soul]; if (c) node.style.setProperty("color", c, "important"); else node.style.removeProperty("color"); };
  const setSoulClass = () => { const r = parseRef(select.value); select.className = `form-control ${r ? r.soul : ""}`; paint(select, r && r.soul); };
  select.addEventListener("change", () => { setSoulClass(); rememberDeck(select.value, hadDeltacards); syncButtons(); });
  // a soul of two colours (Switch) needs its own list
  const twoOf = (o) => { const r = parseRef(o.value); const c = r && own.get(r.soul); return c && c.color2 ? [c.color, c.color2] : null; };
  box.append(el("div", { class: "wz-boss-deck" }, el("b", {}, "Play deck"), select, note));
  const soulList = dressSoulSelect(select, twoOf);

  const buttons = [];
  const syncButtons = () => buttons.forEach((b) => { b.disabled = !select.value; });
  const addRow = (boss, avatarSrc) => {
    const normal = el("input", { type: "button", class: "btn btn-sm btn-success", value: "Normal", title: `Fight ${boss.name}` });
    const bad = el("input", { type: "button", class: "btn btn-sm btn-danger", value: "Bad Time", title: `Fight ${boss.name} on Bad Time` });
    normal.addEventListener("click", () => select.value && startMatch(boss.id, "normal", select.value, hadDeltacards));
    bad.addEventListener("click", () => select.value && startMatch(boss.id, "badtime", select.value, hadDeltacards));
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
    play.addEventListener("click", () => select.value && startMatch("gallerytest", "normal", select.value, hadDeltacards));
    buttons.push(play);
    box.append(el("div", { class: "wz-boss-row", "data-boss": "gallerytest" },
      el("div", { class: "wz-boss-who", style: "cursor:default" }, el("span", { style: "text-decoration:none" }, "Test gallery cards"),
        el("em", { class: "wz-boss-hp" }, " vs a normal CPU: spawn cards and artifacts")),
      play));
  }
  if (opts.settings !== false) box.append(el("div", { class: "wz-boss-settings" }, "Settings"));
  syncButtons();
  getReadyWhenSeen(box);

  playableDecks(opts.preferDeck).then((r) => {
    hadDeltacards = r.dc.length > 0;
    for (const d of r.dc) if (d.custom) own.set(d.soul, d.custom);
    if (r.error) { note.textContent = r.error; return; }
    if (!r.dc.length && !r.uc.length) { note.textContent = "No complete deck yet: build one on the Decks page."; return; }
    note.textContent = "";
    const real = r.uc.map((soul) => el("option", { class: soul, value: soul }, soulName(soul)));
    if (!r.dc.length) select.append(...real);
    else {
      // "Patience" (the one you're on), "Patience 3: Aggro" (a save slot); one that can't be played says why
      const mine = r.dc.map((d) => el("option", { class: d.soul, value: d.ref, ...(d.problem ? { disabled: "" } : {}) },
        `${soulName(d.soul)}${d.slot ? ` ${d.slot}` : ""}${d.name ? `: ${d.name}` : ""}${d.problem ? ` (${d.problem})` : ""}`));
      select.append(el("optgroup", { label: "Deltacards decks" }, ...mine));
      if (real.length) select.append(el("optgroup", { label: "Undercards decks" }, ...real));
    }
    for (const o of select.querySelectorAll("option")) { const p = parseRef(o.value); if (!o.disabled) paint(o, p && p.soul); }
    for (const g of select.querySelectorAll("optgroup")) g.style.setProperty("color", "#fff", "important");   // (or it takes the picked deck's)
    select.value = r.selected || "";
    setSoulClass(); soulList.refresh();
    syncButtons();
  });
}

export function initBossMode(plugin) {
  initSecretBoss(plugin);
  if (isPluginEnabled("bossMode")) {
    initPlayButton(plugin);
  }
  if (isPluginEnabled("bossMode") || isPluginEnabled("deltacards")) {
    initSelfLook();   // your avatar and banner for your boss matches (1.9.2) and Deltacards matches (1.10.0)
    initWatchHome();  // live matches on the home page (1.9.2; two players: 1.10.0)
    initWatchChat();  // ...and on UnderScript's player card in chat (1.10.0)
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
    note: "Sans's blackout and Omega Flowey's save/load animations.",
    type: "boolean",
    default: false
  });
  settings.add("originalPacing", {
    name: "Original Match Pacing",
    note: "Undercards' own timing, without Wizascript's smoother steps in between.",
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

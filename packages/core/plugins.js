// packages/core/plugins.js
//
// The Wizascript "Plugins" list: one enable toggle per feature, shown on
// the main Wizascript settings tab. Everything else in the suite hangs
// off these toggles - a feature's own settings tab, its keyboard
// keybinds, and its controller bindings are all hidden unless the
// feature is enabled here.
//
// The toggles deliberately REUSE each feature's pre-1.5.0 enable key
// (e.g. patchmaker.enabled, misc.enableCardTags), so anyone upgrading
// keeps whatever they already had switched on or off. See
// runMigrations() for the one case that needs help.
//
// `category` is the box the toggle appears in on the main tab. Order
// matters: categories render in the order they're first used, and
// toggles in array order within them.
//
// 1.10.0: the General tab was getting crowded, so some toggles live on a
// tab of their own instead (`tab`), right after General: "Miscellaneous"
// (the small extras) and "Deltacards" (custom UC content: Legacy Boss
// Mode and the Deltacards Editor). A toggle with a `parent` only counts
// as on while its parent is on too ("Enable Deltacards" on General),
// and is hidden until then. Those start turned on (`startsOn`): ticking
// Enable Deltacards is all a player has to do (deltacards/welcome.js).
//
// `note` is the hover tooltip in the settings list - keep it at or under
// 75 characters so it stays a one-liner.

export const PLUGINS = [
  {
    id: "patchMaker",
    category: "Plugins",
    name: "Patch Maker",
    key: "patchmaker.enabled",
    note: "Write your own patch notes on the Patch Notes page.",
    usesKeybinds: true,
    legacyDefaultOn: true
  },
  {
    id: "trueHub",
    category: "Plugins",
    name: "True Hub Bridge",
    key: "truehubbridge.enabled",
    note: "Browse a larger library of community decks on the Hub page.",
    legacyDefaultOn: true
  },
  {
    id: "cardTracker",
    category: "Plugins",
    name: "Card Tracker",
    key: "decktracker.enabled",
    note: "Add click-to-count card counters to your screen during matches.",
    legacyDefaultOn: true
  },
  {
    id: "ucTv",
    category: "Plugins",
    name: "UC TV",
    key: "ucTv.enabled",
    note: "Channel-surf other players' live matches while spectating.",
    usesKeybinds: true,
    legacyDefaultOn: true
  },
  {
    id: "tierList",
    category: "Plugins",
    name: "Tier List Maker",
    // Stored under "misc." because it started as a Miscellaneous
    // feature in 1.6.0 development - kept so nobody's toggle resets.
    key: "misc.enableTierList",
    note: "Rank cards in your own drag-and-drop tier lists, on any page.",
    usesKeybinds: true
  },
  {
    id: "cardMaker",
    category: "Plugins",
    name: "Card Maker",
    key: "cardMaker.enabled",
    note: "Make custom cards in a community card editor without leaving the game.",
    usesKeybinds: true
  },
  {
    id: "floweryMode",
    category: "Plugins",
    name: "Flowery Mode",
    key: "floweryMode.enabled",
    note: "Flowery's voice lines, even when Flowery isn't on the board."
  },
  {
    id: "usageStats",
    category: "Plugins",
    name: "Usage Statistics",
    key: "usageStats.enabled",
    // Opt-in: turning it on asks once more, since it sends your games.
    note: "Opt in: share your PvP games for card stats and more Profile/History.",
    usesKeybinds: true
  },
  {
    id: "controller",
    category: "Plugins",
    name: "Controller Support",
    key: "misc.enableController",
    note: "Play and navigate Undercards with a gamepad."
  },
  {
    // 1.10.0: one switch for everything built on Deltacards (custom UC content). Its own tab holds the rest.
    id: "deltacards",
    category: "Deltacards (Custom UC Content)",
    name: "Enable Deltacards",
    key: "deltacards.enabled",
    note: "Custom cards, decks and bosses. Its tab has a switch for each of them."
  },
  {
    id: "notepad",
    tab: "Miscellaneous",
    name: "Notepad",
    key: "misc.enableNotepad",
    note: "A small drawing notepad you can keep on screen anywhere.",
    usesKeybinds: true
  },
  {
    id: "cardTags",
    tab: "Miscellaneous",
    name: "Card Tags",
    key: "misc.enableCardTags",
    note: "Right-click cards in Crafting/Decks to tag and search them."
  },
  {
    id: "wishlist",
    tab: "Miscellaneous",
    name: "Cosmetic Wishlist",
    key: "wishlist.enabled",
    // The one Miscellaneous plugin with a tab of its own (its list of pins).
    note: "Pin avatars, emotes and profile skins; hear when the shop has them."
  },
  {
    id: "cardHistory",
    tab: "Miscellaneous",
    name: "Card History",
    key: "cardHistory.enabled",
    note: "Middle-click a card or artifact to see its earlier versions."
  },
  {
    // 1.10.0: misc/viewers.js and core/eye.js; also for boss and Deltacards matches.
    id: "viewers",
    tab: "Miscellaneous",
    name: "Dynamic Spectators in your Matches",
    key: "misc.viewers.enabled",
    note: "An eye above the timer when Wizascript players are watching you."
  },
  {
    // A joke setting (community suggestion, 1.9.0): no tab, no guide page, works without a refresh.
    id: "bog",
    tab: "Miscellaneous",
    name: "Click here to Bog",
    key: "bog.enabled",
    note: "Bog.",
    live: true
  },
  {
    id: "dcDecks",
    tab: "Deltacards",
    parent: "deltacards",
    startsOn: true,
    name: "Deltacards Decks",
    key: "deltacards.decks.enabled",
    note: "Custom cards on Decks, Crafting and Artifacts, and decks to play them in."
  },
  {
    id: "dcPvp",
    tab: "Deltacards",
    parent: "deltacards",
    startsOn: true,
    name: "Deltacards PvP",
    key: "deltacards.pvp.enabled",
    note: "Fight random players with your decks. The button is on the Play page."
  },
  {
    // Shown as "Legacy Boss Mode" since 1.10.0 (UC's old monthly bosses); same key, so nobody's toggle resets.
    id: "bossMode",
    tab: "Deltacards",
    parent: "deltacards",
    startsOn: true,
    name: "Legacy Boss Mode",
    key: "bossMode.enabled",
    note: "Fight UC's old monthly bosses again, with your own decks."
  },
  {
    id: "dcEditor",
    tab: "Deltacards",
    parent: "deltacards",
    startsOn: true,
    name: "Deltacards Editor",
    key: "deltacards.editor.enabled",
    note: "Make your own cards with blocks. Open it with DCE in the footer, or F8."
  }
];

import { registerSettingWidget } from "./setting-widgets.js";
import { storedOn } from "./stored.js";
import { ENCHANT_LOOKS, ENCHANT_LOOK_KEY, enchantPicture } from "../deltacards/enchant-look.js";

const LS_PREFIX = "underscript.plugin.Wizascript.";
const MIGRATION_FLAG = "wizascript.migration.v150";
const MIGRATION_FLAG_1100 = "wizascript.migration.v1100";
const MIGRATION_FLAG_GALLERY = "wizascript.migration.v1100.gallery";

const toggles = {}; // plugin id -> UnderScript setting object
const subs = {};    // sub-setting key -> UnderScript setting object
let notepadOpenOnLoad = null;

// Sub-settings shown indented directly under a plugin's toggle, and
// only while that toggle is ticked (and, with `requires`, while that
// other sub-setting is ticked too). Shown/hidden live via the DOM (see
// applySubSettingVisibility) rather than UnderScript's `hidden`, which
// only takes effect when the settings dialog is reopened.
// None of these needs a page refresh: what reads them reads them when used.
const SUB_SETTINGS = {
  notepad: [{ key: "misc.notepadOpenOnLoad", name: "Open Notepad on Page Load",
    note: "Show the notepad automatically whenever a page loads.", default: true }],
  // 1.10.0: the Deltacards Editor reads these each time it opens (both off until the player turns them on).
  dcEditor: [
    { key: "deltacards.editor.advanced", name: "Show Advanced Mode",
      note: "Adds the editor's Advanced mode: write cards in Deltacards Python.", default: false },
    { key: "deltacards.editor.aiBrief", name: "Enable AI Compatibility", requires: "deltacards.editor.advanced", indent: 2,
      note: "Adds \"Copy AI brief\" to Advanced mode, a prompt for an AI to help.", default: false }
  ],
  dcDecks: [
    { key: "deltacards.decks.startEmpty", name: "Start New Deltacards Decks Empty",
      note: "Off: a new Deltacards deck starts as a copy of your real deck.", default: false }
  ],
  dcPvp: [
    { key: "deltacards.pvp.message", name: "Opponent Found: Only a Message",
      note: "Off: a window in the middle of the page.", default: false }
  ]
};

function subOn(key) {
  const s = subs[key];
  return s ? !!s.value() : storedOn(key);
}

function applySubSettingVisibility(pluginId, forceEnabled) {
  const enabled = forceEnabled !== undefined ? forceEnabled : isPluginEnabled(pluginId);
  (SUB_SETTINGS[pluginId] || []).forEach((sub) => {
    const el = document.getElementById(LS_PREFIX + sub.key);
    const row = el && el.closest(".flex-start");
    if (row) row.style.display = enabled && (!sub.requires || subOn(sub.requires)) ? "" : "none";
  });
}

function injectSubSettingStyle() {
  if (document.getElementById("wizascript-subsetting-style")) return;
  const style = document.createElement("style");
  style.id = "wizascript-subsetting-style";
  style.textContent = ".underscript-dialog .wizascript-subsetting { margin-left: 22px; }"
    + " .underscript-dialog .wizascript-subsetting-2 { margin-left: 44px; }";
  (document.head || document.documentElement).appendChild(style);
}

// The settings API a toggle goes on: the General tab, or its own tab.
function apiFor(settingsApi, p) {
  return p.tab ? settingsApi.page(p.tab) : settingsApi;
}

export function registerPluginToggles(plugin) {
  const settingsApi = plugin.settings();
  injectSubSettingStyle();
  // General first, then the Miscellaneous and Deltacards tabs: a tab shows up where its first setting is
  // registered, so this puts both straight after General (before every plugin's own tab).
  const ordered = PLUGINS.filter((p) => !p.tab).concat(PLUGINS.filter((p) => p.tab));
  ordered.forEach((p) => {
    const api = apiFor(settingsApi, p);
    toggles[p.id] = api.add({
      key: p.key,
      name: p.name,
      note: p.note,
      type: "boolean",
      default: !!p.startsOn,
      // Appends UnderScript's own "requires a page refresh" note (not for live toggles).
      refresh: !p.live,
      // On its own tab a toggle needs no box; a child of a switch that's off isn't shown at all.
      ...(p.tab ? {} : { category: p.category }),
      ...(p.parent ? { hidden: () => !isPluginEnabled(p.parent) } : {}),
      onChange: (value) => {
        applySubSettingVisibility(p.id, !!value);
        (toggleListeners[p.id] || []).forEach((fn) => { try { fn(!!value); } catch (e) { /* a listener's problem */ } });
      }
    });

    (SUB_SETTINGS[p.id] || []).forEach((sub) => {
      subs[sub.key] = api.add({
        key: sub.key,
        name: sub.name,
        note: sub.note,
        type: "boolean",
        default: sub.default,
        ...(p.tab ? {} : { category: p.category }),
        ...(p.parent ? { hidden: () => !isPluginEnabled(p.parent) } : {}),
        // a sub-setting that others depend on shows or hides them at once
        onChange: () => setTimeout(() => applySubSettingVisibility(p.id), 0)
      });
      if (sub.key === "misc.notepadOpenOnLoad") notepadOpenOnLoad = subs[sub.key];
    });
  });

  // 1.10.0, the Deltacards tab's one option of its own: what a custom enchantment without a picture looks like.
  try {   // (a look that was taken out again: back to the default, or the list would be empty)
    const at = "underscript.plugin.Wizascript." + ENCHANT_LOOK_KEY; const had = localStorage.getItem(at);
    if (had && !ENCHANT_LOOKS.includes(had)) localStorage.removeItem(at);
  } catch (e) { /* no storage */ }
  settingsApi.page("Deltacards").add({
    key: "deltacards.duel.watch",
    name: "Let Others Watch My Deltacards Matches",
    note: "Both players have to allow it. Only your friends see your hand.",
    type: "boolean",
    default: true,
    hidden: () => !isPluginEnabled("deltacards")
  });
  settingsApi.page("Deltacards").add({
    key: "deltacards.duel.showLive",
    name: "Show Live Deltacards Matches on Home",
    note: "Matches between Wizascript players, in the home page's list of games.",
    type: "boolean",
    default: true,
    hidden: () => !isPluginEnabled("deltacards")
  });
  settingsApi.page("Deltacards").add({
    key: ENCHANT_LOOK_KEY,
    name: "Enchantments Without a Picture",
    note: "What their slot looks like in matches. Counts from your next match.",
    type: "select",
    options: ENCHANT_LOOKS,
    default: ENCHANT_LOOKS[0],
    hidden: () => !isPluginEnabled("deltacards")
  });
  registerSettingWidget(ENCHANT_LOOK_KEY, (el) => {   // a small sample of the picked look, next to the list
    const sample = document.createElement("span");
    sample.className = "wz-enchant-sample";
    sample.style.cssText = "display:inline-flex;gap:4px;margin-left:8px;vertical-align:middle;";
    const draw = () => {
      sample.replaceChildren(...["Honey", "Coolant"].map((n) => {
        const box = document.createElement("span"); const pic = enchantPicture(n, el.value);
        box.style.cssText = "width:44px;height:50px;border:1px solid #555;background:rgba(0,0,0,.6) center/100% 100% no-repeat;";
        if (pic) box.style.backgroundImage = `url("${pic.replace(/"/g, "%22")}")`;
        return box;
      }));
    };
    el.addEventListener("change", draw);
    el.insertAdjacentElement("afterend", sample);
    draw();
  });

  Object.entries(SUB_SETTINGS).forEach(([pluginId, list]) => {
    list.forEach((sub) => registerSettingWidget(sub.key, (el) => {
      const row = el.closest(".flex-start");
      if (row) row.classList.add(sub.indent === 2 ? "wizascript-subsetting-2" : "wizascript-subsetting");
      applySubSettingVisibility(pluginId);
    }));
  });
}

// Runs fn(on) when the player ticks or unticks a plugin's toggle (the change
// itself; the plugin starts or stops after the refresh). Flowery Mode plays a
// line when it's turned on.
const toggleListeners = {};
export function onPluginToggled(id, fn) {
  (toggleListeners[id] = toggleListeners[id] || []).push(fn);
}

export function getNotepadOpenOnLoadSetting() {
  return notepadOpenOnLoad;
}

export function getPluginToggle(id) {
  return toggles[id];
}

// Safe to call before registerPluginToggles() - falls back to reading
// the stored value directly.
// A toggle with a parent (1.10.0: the Deltacards tab) only counts while its parent is on as well.
export function isPluginEnabled(id) {
  const p = PLUGINS.find((x) => x.id === id);
  if (p && p.parent && !isPluginEnabled(p.parent)) return false;
  const toggle = toggles[id];
  if (toggle) return !!toggle.value();
  return p ? storedOn(p.key, !!p.startsOn) : false;
}

export function anyKeybindPluginEnabled() {
  return PLUGINS.some((p) => p.usesKeybinds && isPluginEnabled(p.id));
}

// Maps the `packageLabel` strings used by keybind / controller
// registrations to plugin ids.
const LABEL_TO_PLUGIN = {
  "Patch Maker": "patchMaker",
  "UC TV": "ucTv",
  "Notepad": "notepad",
  "Card Tracker": "cardTracker",
  "Tier List": "tierList",
  "Card Maker": "cardMaker",
  "Usage Statistics": "usageStats"
};

export function pluginIdForLabel(label) {
  return LABEL_TO_PLUGIN[label] || null;
}

// Before 1.5.0, Patch Maker / True Hub Bridge / Deck Tracker / UC TV were
// ON by default, and UnderScript only stores a boolean once it's been
// changed - so an existing user who never touched those toggles has no
// stored value at all. 1.5.0 flips every default to OFF (a fresh install
// starts with an empty settings page), which would silently switch
// those features off for them.
//
// So, once: if this browser shows ANY sign of a previous Wizascript
// install, write an explicit "on" for each previously-default-on plugin
// that has no stored value. Returns "fresh" | "upgrade" | "done".
export function runMigrations() {
  migrateDeltacards();
  migrateGallery();
  if (GM_getValue(MIGRATION_FLAG, false)) return "done";

  let existing = false;
  try {
    existing = Object.keys(localStorage).some((k) => k.startsWith(LS_PREFIX));
  } catch (e) { /* storage blocked - treat as fresh */ }
  if (!existing && typeof GM_listValues === "function") {
    try {
      existing = GM_listValues().some((k) => k.startsWith("wizascript.") && k !== MIGRATION_FLAG);
    } catch (e) { /* ignore */ }
  }

  if (existing) {
    PLUGINS.forEach((p) => {
      if (!p.legacyDefaultOn) return;
      if (localStorage.getItem(LS_PREFIX + p.key) === null) {
        localStorage.setItem(LS_PREFIX + p.key, "1");
      }
    });
  }

  GM_setValue(MIGRATION_FLAG, true);
  return existing ? "upgrade" : "fresh";
}

// 1.10.0: Boss Mode moved under "Enable Deltacards" (as Legacy Boss Mode). Anyone who already had Boss Mode on
// gets Deltacards switched on too, once, so their boss matches don't silently disappear.
function migrateDeltacards() {
  if (GM_getValue(MIGRATION_FLAG_1100, false)) return;
  try {
    const boss = localStorage.getItem(LS_PREFIX + "bossMode.enabled");
    if ((boss === "1" || boss === "true") && localStorage.getItem(LS_PREFIX + "deltacards.enabled") === null) {
      localStorage.setItem(LS_PREFIX + "deltacards.enabled", "1");
    }
  } catch (e) { /* storage blocked */ }
  GM_setValue(MIGRATION_FLAG_1100, true);
}

// The Card Gallery (where the Blacklist is) lives in the Card Maker. Enable Deltacards ticks it along (deltacards/welcome.js);
// this does the same, once, for players who had Deltacards on already and never touched the Card Maker's toggle.
function migrateGallery() {
  if (GM_getValue(MIGRATION_FLAG_GALLERY, false)) return;
  try {
    const at = LS_PREFIX + "cardMaker.enabled";
    if (storedOn("deltacards.enabled") && localStorage.getItem(at) === null) localStorage.setItem(at, "1");
  } catch (e) { /* storage blocked */ }
  GM_setValue(MIGRATION_FLAG_GALLERY, true);
}

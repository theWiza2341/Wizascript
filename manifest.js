import { bootstrap } from "./packages/core/bootstrap.js";
import { flushKeybindRegistrations, initKeybinds } from "./packages/core/keybinds.js";
import { registerPluginToggles, runMigrations } from "./packages/core/plugins.js";
import { registerAboutSection, showWhatsNew } from "./packages/core/about.js";
import { registerAccountSetting } from "./packages/core/account.js";
import { initWzOnline } from "./packages/core/wz-online.js";
import { registerBackupSection } from "./packages/core/backup.js";
import { registerDebugSetting } from "./packages/core/debug.js";
import { registerPluginGuides } from "./packages/core/plugin-guides.js";
import { initTabBar } from "./packages/core/tab-bar.js";
import { initDarkInputs } from "./packages/core/dark-inputs.js";

import { initPatchMaker } from "./packages/patch-maker/index.js";
import { initTrueHubBridge } from "./packages/true-hub-bridge/index.js";
import { initDeckTracker } from "./packages/deck-tracker/index.js";
import { initUcTv } from "./packages/uc-tv/index.js";
// Tier List Maker is a full plugin with its own tab; its files live in
// packages/misc/tier-list/ because it started out as a Misc feature.
import { initTierList } from "./packages/misc/tier-list/index.js";
import { initCardMaker } from "./packages/card-maker/index.js";
import { initFloweryMode } from "./packages/flowery-mode/index.js";
import { initBossMode } from "./packages/boss-mode/index.js";
import { initDeltacards, initDeltacardsDecks, initDeltacardsLobby, initDeltacardsPvp } from "./packages/deltacards/index.js";
import { shareFaced } from "./packages/deltacards/duel/faced-view.js";
import { initUsageStats } from "./packages/usage-stats/index.js";
import { initMisc } from "./packages/misc/index.js";
import { initWishlist } from "./packages/misc/wishlist/index.js";
import { initCardHistory } from "./packages/misc/card-history/index.js";
import { initViewers } from "./packages/misc/viewers.js";
import { initBog } from "./packages/misc/bog.js";
import { initController } from "./packages/controller/index.js";

// NOTE: Doom Reminder (both "Classic" chat-ping and "Evil" clickbait-
// overlay modes) has been removed entirely - confirmed by UC
// moderation to cross the line on automatically hooking into game
// events, even though the underlying information (turn count) isn't
// itself hidden. The sound-effect assets remain in the assets repo in
// case a future, compliant feature ends up reusing them, but the
// feature's own source code has been deleted, not just unwired.
//
// The "misc" package houses Notepad and Card Tags, and hands back the
// Controller Support toggle for initController(). Since 1.5.0 all three
// are regular entries in the Plugins list rather than "Miscellaneous"
// toggles.

// Settings layout (see packages/core/plugins.js; 1.10.0 moved Miscellaneous to its own tab and added Deltacards):
//   General tab     - "Plugins" list + "Deltacards (Custom UC Content)" (Enable Deltacards) + "Wizascript" (version, changelog)
//   Miscellaneous   - the small extras (Notepad, Card Tags, Cosmetic Wishlist, Card History, Dynamic Spectators, Bog)
//   Deltacards      - only while Enable Deltacards is on: Deltacards Decks, Deltacards PvP, Legacy Boss Mode, Deltacards Editor (+ their options)
//                     (UnderScript names it "Wizascript"; core/tab-bar.js renames it; on UnderScript 0.64 it also adds paging arrows, 0.65+ has its own)
//   one tab per ENABLED plugin, in the order registered below
//   Keybinds tab    - only while a keybind-using plugin is enabled
//   Controller tab  - only while Controller Support is enabled
// Tabs appear in the order their first setting is registered, so the
// order of calls here is the order players see.
// 1.10.0: dark text boxes in every Wizascript window (light text on a white box looked empty)
initDarkInputs();
shareFaced(); // what a match page needs of this part of the script (1.10.0)

bootstrap(plugin => {
  shareFaced(plugin);
  // Must run before anything reads a plugin toggle.
  const installState = runMigrations();

  registerPluginToggles(plugin);
  registerAboutSection(plugin);
  registerAccountSetting(plugin);
  registerBackupSection(plugin);
  registerDebugSetting(plugin);
  initTabBar(plugin);

  initPatchMaker(plugin);
  initTrueHubBridge(plugin);
  initDeckTracker(plugin); // shown to players as "Card Tracker"
  initUcTv(plugin);
  initTierList(plugin);
  initCardMaker(plugin);
  initFloweryMode(plugin);
  initBossMode(plugin); // "Legacy Boss Mode" on the Deltacards tab (1.10.0)
  initDeltacards(plugin); // the Deltacards Editor, and the first steps after turning Deltacards on (1.10.0)
  initDeltacardsLobby(plugin); // Deltacards rooms on the Custom page (1.10.0)
  initDeltacardsPvp(plugin); // Deltacards PvP, random opponents (1.10.0)
  initDeltacardsDecks(plugin); // your cards on the Decks, Crafting and Artifacts pages (1.10.0)
  initUsageStats(plugin);
  const miscSettings = initMisc(plugin);
  initWishlist(plugin); // Miscellaneous, but with its own tab
  initCardHistory(plugin); // Miscellaneous, no tab
  initViewers(plugin); // Miscellaneous, no tab: how many Wizascript players watch your match
  initBog(); // Miscellaneous joke toggle, live
  initKeybinds(plugin); // creates the Keybinds tab ahead of Controller Support's
  initController(plugin, miscSettings.enableController);
  // Last on each plugin's tab: the "How to use" box (plus the "?" links).
  registerPluginGuides(plugin);
  flushKeybindRegistrations(); // must come after all of the above

  showWhatsNew(plugin, installState);
  initWzOnline(); // "WZ Online" on the home page (linked accounts count; core/wz-online.js)
});

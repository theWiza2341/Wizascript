// packages/boss-mode/early.js
//
// Runs at document-start (its own small bundle, before the rest of Wizascript, which waits for
// DOMContentLoaded; see build.js). On a Boss Mode match page it starts the match runtime right away, so
// its fake game socket is in place before game.js connects at the page's `load` event. Since 1.9.2 it also
// starts the page for watching someone's boss match (/Spectate?wzWatch=…, watch-view.js).
import { getPageWindow } from "../core/page-window.js";
import { isBossPage, isWatchPage } from "../core/boss-page.js";
import { startBossRuntime } from "./runtime.js";
import { startWatchView } from "./watch-view.js";

const LS_ENABLED = "underscript.plugin.Wizascript.bossMode.enabled";

export function earlyBossMode() {
  const boss = isBossPage(), watching = isWatchPage();
  if (!boss && !watching) return;
  const on = localStorage.getItem(LS_ENABLED);
  if (on !== "1" && on !== "true") return; // plugin off: leave the page alone
  const params = new URLSearchParams(location.search);
  if (watching) {
    startWatchView(getPageWindow(), { room: params.get("wzWatch"), side: params.get("side") === "boss" ? "boss" : "player" });
    return;
  }
  const mode = params.get("mode") === "badtime" ? "badtime" : "normal";
  startBossRuntime(getPageWindow(), {
    bossId: params.get("wzBoss"),
    mode,
    deckSoul: (params.get("wzDeck") || params.get("deck") || "").toUpperCase(), // "deck" = links from before 1.9.0-dev17
    version: __WIZASCRIPT_VERSION__
  });
}

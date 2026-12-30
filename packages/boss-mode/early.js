// packages/boss-mode/early.js
//
// Runs at document-start (its own small bundle, before the rest of Wizascript, which waits for
// DOMContentLoaded; see build.js). On a Boss Mode match page it starts the match runtime right away, so
// its fake game socket is in place before game.js connects at the page's `load` event. Since 1.9.2 it also
// starts the page for watching someone's boss match (/Spectate?wzWatch=…, watch-view.js).
import { getPageWindow } from "../core/page-window.js";
import { duelPage, isBossPage, isWatchPage } from "../core/boss-page.js";
import { storedOn } from "../core/stored.js";
import { parseRef } from "../deltacards/decks/store.js";
import { startBossRuntime } from "./runtime.js";
import { prepareAhead } from "./saved-engine.js";
import { startWatchView } from "./watch-view.js";

// (core/plugins.js isn't loaded this early, so the stored toggles are read directly: core/stored.js)

export function earlyBossMode() {
  if (typeof WZ_SHARED === "object") WZ_SHARED.prepareAhead = prepareAhead;   // (build.js; the engine's Python files are only in this bundle)
  const boss = isBossPage(), watching = isWatchPage();
  if (!boss && !watching) return;
  const params = new URLSearchParams(location.search);
  // 1.10.0: Boss Mode is "Legacy Boss Mode" under Enable Deltacards. The Deltacards Editor's "Test my Card"
  // uses the card test page too, so that one also runs with just the editor on.
  const editorTest = boss && params.get("wzBoss") === "gallerytest" && params.get("wzEditor") === "1" && storedOn("deltacards.editor.enabled", true);
  // (Enable Deltacards never set yet but Boss Mode on = a player who updated and opened a boss page first:
  // core/plugins.js turns Deltacards on for them anyway, on the next ordinary page.)
  const deltacards = storedOn("deltacards.enabled", storedOn("bossMode.enabled"));
  const duel = duelPage();
  const duelSeat = watching && /^[01]$/.test(params.get("seat") || "") ? Number(params.get("seat")) : null;   // a match between two players
  if (!deltacards) { offNotice(); return; }
  if (!(storedOn("bossMode.enabled", true) || editorTest || duel || duelSeat !== null)) return; // off: leave the page alone
  if (watching) {
    startWatchView(getPageWindow(), { room: params.get("wzWatch"), side: params.get("side") === "boss" ? "boss" : "player", duelSeat });
    return;
  }
  if (duel) { startBossRuntime(getPageWindow(), { bossId: "duel", mode: "normal", deckRef: null, duelRoom: duel, version: __WIZASCRIPT_VERSION__ }); return; }
  const mode = params.get("mode") === "badtime" ? "badtime" : "normal";
  startBossRuntime(getPageWindow(), {
    bossId: params.get("wzBoss"),
    mode,
    // which deck: a real one ("PATIENCE") or a Deltacards one ("dc:PATIENCE:3"); "deck" = links from before 1.9.0-dev17
    deckRef: parseRef(params.get("wzDeck") || params.get("deck")),
    version: __WIZASCRIPT_VERSION__
  });
}

// Deltacards is off: the page would only say "Disconnected" (Undercards knows no such match), so say why.
function offNotice() {
  const show = () => {
    const n = document.createElement("div"); n.id = "wz-off-notice";
    n.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:2000;padding:8px 12px;background:#000;border-bottom:2px solid #fff;color:#ffd84a;text-align:center;font-size:16px";
    n.textContent = 'This is a Deltacards match. Turn on "Enable Deltacards" in Wizascript\'s settings, then refresh.';
    document.body.append(n);
  };
  if (document.body) show(); else document.addEventListener("DOMContentLoaded", show, { once: true });
}

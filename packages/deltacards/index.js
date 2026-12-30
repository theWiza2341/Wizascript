// packages/deltacards/index.js
//
// Deltacards (1.10.0): custom UC content on rashidsh's Deltacards engine, behind one switch on the General tab
// ("Enable Deltacards"). Its own tab (registered with the other toggles in core/plugins.js) holds Deltacards Decks,
// Deltacards PvP, Legacy Boss Mode (packages/boss-mode/) and the Deltacards Editor, all on until someone turns them
// off (welcome.js); this file starts all but Boss Mode.
//
// The editor is the DC Editor that was tested as its own userscript (dev builds 0.3.0-0.31.0). It is built
// elsewhere (a chain of patches, see claude/editor/README.md in the project) and kept here as one file,
// editor/dc-editor.txt, which runs in the page itself as that userscript did (@grant none): it needs the
// page's own globals (jQuery, appendCard, the game's card data). It's almost 1 MB, so it only goes into a page when it's
// opened there: with DCE in the footer (core/footer.js) or F8.
//
// The editor reads two settings itself each time it opens (Show Advanced Mode, Enable AI Compatibility),
// straight from UnderScript's storage, so turning them on or off needs no refresh.

import { getPluginToggle, isPluginEnabled, onPluginToggled } from "../core/plugins.js";
import { isBossPage, isWatchPage } from "../core/boss-page.js";
import { matchesPage } from "../core/page-match.js";
import { addFooterIcon, footerIcon } from "../core/footer.js";
import { getPageWindow } from "../core/page-window.js";
import { cardTextFormatter } from "./card-text.js";
import { startDeckPages } from "./decks/page.js";
import { canHaveTheme, isTheme, pickTheme, playTheme, stopTheme } from "./theme.js";
import { startLobby } from "./duel/lobby.js";
import { startPvp } from "./duel/pvp-view.js";
import { gather, needs } from "./submit.js";
import { canOpenGallery, openGallery, openSubmit } from "../card-maker/index.js";
import { initDeltacardsSwitch, initDeltacardsWelcome } from "./welcome.js";
import { offerReturn } from "./duel/back.js";
import { findEngine } from "./engine.js";
import EDITOR_SOURCE from "./editor/dc-editor.txt";

// Deltacards Decks (decks/page.js): your cards on the Decks, Crafting and Artifacts pages.
export function initDeltacardsDecks(plugin) {
  if (!isPluginEnabled("dcDecks") || !matchesPage(["/Decks", "/Crafting", "/Artifacts"]) || window.top !== window.self) return;
  startDeckPages(getPageWindow(), plugin);
}

// Deltacards game rooms on Undercards' Custom page (duel/lobby.js).
export function initDeltacardsLobby(plugin) {
  if (isPluginEnabled("deltacards") && window.top === window.self) offerReturn(plugin); // a match of yours that's still running
  if (!isPluginEnabled("deltacards") || !matchesPage("/GamesList") || window.top !== window.self) return;
  startLobby(getPageWindow());
}

// Deltacards PvP: random opponents, from the Play page (duel/pvp-view.js). On every page, because the search goes on in the background.
export function initDeltacardsPvp(plugin) {
  if (!isPluginEnabled("dcPvp") || window.top !== window.self) return;
  const start = () => {
    const pvp = startPvp(getPageWindow(), plugin, { openBlacklist: canOpenGallery() ? () => openGallery("blacklist") : null });
    for (const id of ["deltacards", "dcPvp"]) onPluginToggled(id, (on) => { if (!on) pvp.stop(); });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start, { once: true }); else start();
}

export function initDeltacards(plugin) {
  initDeltacardsSwitch();
  const editor = startEditorButton();
  initDeltacardsWelcome(plugin, { gallery: canOpenGallery() ? openGallery : null, editor });
  // Turned off: the engine that matches keep in the browser goes too (about 13 MB; boss-mode/saved-engine.js, engine.js).
  onPluginToggled("deltacards", (on) => { if (!on) try { for (const kept of ["wizascript-started", "wizascript-engine"]) caches.delete(kept).catch(() => {}); } catch (e) { /* nothing kept */ } });
}

// DCE in the footer, and F8. -> a function that opens the editor, or null where there's none
function startEditorButton() {
  if (!isPluginEnabled("dcEditor")) return null;
  // Not on Boss Mode's match pages (they're a game page), nor inside frames (the editor is full-screen).
  if (isBossPage() || isWatchPage()) return null;
  // Nor in any match, played or spectated: F8 would cover it.
  if (matchesPage(["/Game", { prefix: "/Spectate" }, "/Story", { prefix: "/Tutorial" }])) return null;
  if (window.top !== window.self) return null;
  const W = getPageWindow();
  if (W.wzDcEditor) return null; // the dev test script is installed and already running: leave it be
  let off = false;   // turned off from the footer: gone at once
  const open = () => {
    if (off) return;
    if (!W.wzDcEditor) startEditor(W);
    if (W.wzDcEditor) W.wzDcEditor.open().catch((e) => console.warn("[Wizascript] The Deltacards Editor didn't open.", e));
  };
  // It's on for everyone who has Deltacards on, so it's easy to turn off right here: right-click.
  const turnOff = (icon) => W.BootstrapDialog.show({
    title: "Deltacards Editor", message: "Turn the editor off? Your cards stay. You can turn it on again on Wizascript's Deltacards tab.",
    buttons: [
      { label: "Turn it off", cssClass: "btn-primary", action: (d) => { d.close(); off = true; getPluginToggle("dcEditor").set(false); icon.remove(); } },
      { label: "Cancel", cssClass: "btn-primary", action: (d) => d.close() }
    ]
  });
  addFooterIcon("wz-dceditor-btn", () => {
    const icon = footerIcon("Deltacards Editor (F8). Right-click to turn it off", "DCE", open);
    icon.addEventListener("contextmenu", (e) => { if (!W.BootstrapDialog) return; e.preventDefault(); turnOff(icon); });
    return icon;
  });
  // (once it's in the page, the editor listens for F8 itself)
  W.addEventListener("keydown", (e) => { if (e.key === "F8" && !e.repeat && !off && !W.wzDcEditor) { e.preventDefault(); open(); } });
  return open;
}

function startEditor(W) {
  // The editor's card preview formats plain words ("1 G", "Magic") the way decks and matches do.
  W.wzCardText = (text, d) => cardTextFormatter(W, { keywords: ((d && d.wzKeywords) || []).map((k) => k.name), tribes: ((d && d.wzCustomTribes) || []).map((t) => t.name) })(String(text || ""));
  // Card themes: its crop window and player (theme.js), shared with the rest of Wizascript.
  W.wzCardTheme = { can: canHaveTheme, is: isTheme, pick: pickTheme, play: playTheme, stop: stopTheme };
  // Submit to Gallery: which cards go together, and off to the Card Gallery's Submit (submit.js). send -> null or what's wrong.
  W.wzGallery = { needs: (id) => needs(W, id), send: async (id) => { try { return openSubmit(await gather(W, id)); } catch (e) { return String((e && e.message) || e); } } };
  // Which engine it checks cards with: the same one matches run (engine.js).
  W.wzDeltacardsEngine = () => findEngine(W);
  const script = document.createElement("script");
  // __wzDcEditorHost tells the editor it runs inside Wizascript (so it follows the settings above).
  script.textContent = `window.__wzDcEditorHost = ${JSON.stringify(`wizascript ${__WIZASCRIPT_VERSION__}`)};\n`
    + `${EDITOR_SOURCE}\n//# sourceURL=wizascript-deltacards-editor.js`;
  (document.head || document.documentElement).appendChild(script);
  script.remove();
}

// packages/boss-mode/ahead.js (1.10.0)
//
// Gets the next match's engine ready while you're still choosing: called when the boss list is on screen, and when you're about to
// join or are in a Deltacards game room. What it does is in saved-engine.js (prepareAhead): once per page, in the background, and
// nothing but a short question to GitHub when everything is already here. That file is in the early bundle with the engine's
// Python files, so it's reached through WZ_SHARED (build.js).
import { getPageWindow } from "../core/page-window.js";
import { savedDecks } from "../deltacards/decks/store.js";
import { POOL_SRC } from "../deltacards/content.js";
import { isUnlocked } from "./secret.js";

const file = async (name) => { const r = await fetch(POOL_SRC + name, { cache: "no-cache" }); if (!r.ok) throw new Error(`${r.status} for ${name}`); return r.text(); };

// room: for a match against another player.
export function getReady(room = false) {
  if (typeof WZ_SHARED !== "object" || !WZ_SHARED.prepareAhead) return;
  // The gallery's cards too, for matches that load them: against another player, with a Deltacards deck, or against Wiza.
  const W = getPageWindow(); const needed = () => { try { return room || isUnlocked() || savedDecks(W).length > 0; } catch (e) { return false; } };
  setTimeout(() => WZ_SHARED.prepareAhead(W, async () => (needed() ? Promise.all(["cards.py", "pool.json"].map(file)) : null)), 300);
}

// ...once this is on the screen: the settings window builds all of its tabs at once.
export function getReadyWhenSeen(box) {
  if (typeof IntersectionObserver !== "function") return;
  const look = new IntersectionObserver((seen) => { if (seen.some((x) => x.isIntersecting)) { look.disconnect(); getReady(); } });
  look.observe(box);
}

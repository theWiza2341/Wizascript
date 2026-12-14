// packages/core/boss-page.js
//
// Boss Mode (1.9.0) plays its matches on /Spectate?wzBoss=<boss>&mode=…&wzDeck=… : game.js drawing a local
// match from Wizascript's engine instead of a server. Plugins that treat /Spectate as "watching someone
// else's match" (UC TV, Flowery Mode's spectating lines) check this first. A real spectate link has a
// gameId and is never a boss page.
export function isBossPage(loc = location) {
  const path = loc.pathname.replace(/\/+$/, "").toLowerCase();
  if (path !== "/spectate") return false;
  const params = new URLSearchParams(loc.search);
  return params.has("wzBoss") && !params.has("gameId");
}

// Spectating a Boss Mode match (1.9.2): /Spectate?wzWatch=<room>&side=player|boss, fed by the gallery
// server from the player's browser (boss-mode/watch-view.js). Someone else's match, but not UC's: plugins
// that need UC's gameId (UC TV) leave it alone.
export function isWatchPage(loc = location) {
  const path = loc.pathname.replace(/\/+$/, "").toLowerCase();
  if (path !== "/spectate") return false;
  const params = new URLSearchParams(loc.search);
  return params.has("wzWatch") && !params.has("gameId") && !params.has("wzBoss");
}

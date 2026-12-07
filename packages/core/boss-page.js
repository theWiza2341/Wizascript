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

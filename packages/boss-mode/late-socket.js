// packages/boss-mode/late-socket.js (1.10.0)
//
// A match of ours needs its own socket in place before the page's game.js connects (at the page's `load`). Script managers don't
// promise that: the first page after a break, or a slow computer, can run Wizascript later than document-start. Then game.js has
// connected to Undercards' own server, which knows no such match and hangs up, and the page says "Disconnected" with only a Refresh
// button. Players were caught in that until a refresh happened to be quick enough (the original Deltacards script has the same).
// So when that happened, its connection is swapped for ours and the message goes away.
//   isGame(url)   is this one of the game's sockets?      make(url)   the stand-in for it
// -> the stand-in, or null when we were in time. Only ever used on our own match pages: a real match is never touched.
export function takeOverSocket(W, { isGame, make, note }) {
  let real = null; try { real = W.socketGame; } catch (e) { return null; }   // (game.js's own variable)
  if (!real || typeof real.close !== 'function' || !real.url || !isGame(new URL(real.url, location.href))) return null;
  const was = real.readyState; const ours = make(real.url);
  for (const k of ['onopen', 'onmessage', 'onclose', 'onerror']) { ours[k] = real[k]; real[k] = null; } if (was) ours.onopen = null;   // (it had its "open" already)
  try { real.close(); } catch (e) { /* closed already */ } W.socketGame = ours;
  let said = 0; if (was > 1) try { for (const d of Object.values((W.BootstrapDialog || {}).dialogs || {})) if (d && d.isOpened()) { d.close(); said++; } } catch (e) { /* nothing open */ }
  note('the page connected before Wizascript was there: taken over', { state: was, dialogs: said }); console.info(`[Wizascript] The page was quicker than Wizascript: took over its connection (${was}, ${said}).`);
  return ours;
}

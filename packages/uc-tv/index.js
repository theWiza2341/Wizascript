// packages/uc-tv/index.js
//
// Unlike the standalone prototype this was developed as, this package
// does NOT register its own separate UnderScript plugin - it receives
// the same shared `plugin` object every other Wizascript package
// does, wired in by manifest.js/bootstrap.js.
//
// Settings (including keybinds) register unconditionally (site-wide),
// same as how UnderScript's own settings are always reachable
// regardless of what page you're on - so people can see/adjust what
// UC TV will do, and remap its keybinds, without needing to be
// actively spectating. This applies even while "Enable UC TV" itself
// is off - unlike the Filter Settings category (which only makes
// sense once UC TV is actually running), keybinds are just
// preferences and stay visible/editable 24/7 regardless of either
// page or enabled state. Only the ACTUAL effect of pressing a
// keybind - and the getResult auto-continue listener - stay gated to
// Spectate pages, since neither does anything meaningful anywhere
// else.

import { matchesPage } from '../core/page-match.js';
import { isBossPage, isWatchPage } from '../core/boss-page.js';
import { DIVISION_TIERS } from './divisions.js';
import { registerUcTvSettings, setSettingsRef, dumpSettingsState, CONFIG, logDebug } from './settings.js';
import { bindChannelKeybinds, goToNextMatch } from './channel-switch.js';
import { bindChannelGuideKeybinds } from './channel-guide.js';
import { scopeActiveGames } from './debug.js';

function isSpectatePage() {
  // Boss Mode's match page is on /Spectate too, but isn't someone else's match.
  return matchesPage({ prefix: '/Spectate' }) && !isBossPage() && !isWatchPage();
}

export function initUcTv(plugin) {
  const settings = registerUcTvSettings(plugin, DIVISION_TIERS);
  setSettingsRef(settings);
  // Previously logged unconditionally on every page load.
  if (CONFIG.debugLogs) dumpSettingsState();

  // Debug console commands - available from anywhere, same as the
  // settings themselves, not just while actively spectating.
  window.__ucTVScope = scopeActiveGames;
  window.__ucTVSettings = dumpSettingsState;

  // Registers the actual keybind settings unconditionally - each
  // binding checks internally whether it's on a Spectate page before
  // doing anything, so the settings stay visible/remappable
  // everywhere while pressing them stays a no-op elsewhere.
  bindChannelKeybinds(plugin);
  bindChannelGuideKeybinds(plugin);
  logDebug('Channel switching and channel guide keybinds registered (see the Keybinds settings category).');

  if (!isSpectatePage()) return;

  let handled = false; // guards against getResult firing more than once per page load
  plugin.events.on('getResult', (data) => {
    logDebug('getResult fired - match ended.', data);
    if (handled) return;
    handled = true;
    if (!CONFIG.masterEnabled) {
      logDebug('Enable UC TV is off - staying put.');
      return;
    }
    if (!CONFIG.autoMode) {
      logDebug('Auto-mode is off - staying put.');
      return;
    }
    goToNextMatch(plugin);
  });
}

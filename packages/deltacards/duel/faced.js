// packages/deltacards/duel/faced.js (1.10.0)
//
// After a match with another player: the Card Gallery's cards they played, each with a Blacklist button (faced-view.js). This is the
// part that runs during the match. Only cards they PLAYED, and their artifacts and custom SOUL (on screen all match): never what
// stayed in their hand or deck, or was only shown, burned, made or summoned. That would tell more about a deck than the match did.
// Only what can be on a Blacklist: not their own cards, and no tokens.
import { galleryCards, galleryIndex } from '../collection.js';
import { readPool } from '../content.js';

const ACTIONS = /^(connect|getPlayersStats|getUpdateSoul)$/;
const CUSTOM = /\b7\d{6}\b|\b\d{10}\b|WZS\d/;   // (numbers only custom cards have, and custom souls)
const inner = (v) => (typeof v === 'string' ? JSON.parse(v) : v); const all = (v) => (v && typeof v === 'object' ? Object.values(v) : []);
// played(): the cards they played as the engine counts them, also before a refresh. names(): Map(engine number or soul name ->
// "post-n") for the gallery cards with blocks in this match.
export function createFaced({ note, played, names }) {
  const seen = new Set(); let them = null; let shown = false; const add = (id) => { if (id != null && CUSTOM.test(String(id))) seen.add(String(id)); };
  // every message to this player, as the game's page gets it: for what is on screen without being played
  function saw(action, text) {
    if (!ACTIONS.test(action) || (action !== 'connect' && !CUSTOM.test(text))) return;
    try {
      const m = JSON.parse(text);
      if (action === 'connect') { them = String(inner(m.enemy).id); all(inner(m.enemyArtifacts)).forEach((a) => add(a.id)); add((inner(m.enemySoul) || {}).name); }
      else if (action === 'getPlayersStats') all((inner(m.artifacts) || {})[them]).forEach((a) => add(a && a.id));
      else if (String(m.idPlayer) === them) add((inner(m.soul) || {}).name);
    } catch (e) { note('cards not read', `${action}: ${e}`); }
  }
  // the match is over: action is the message that said so
  async function show(action) {
    if (shown) return; shown = true;
    try {
      played().forEach(add); if (!seen.size) return;
      const [view, index] = await Promise.all([readPool(), galleryIndex()]); if (!index) return;
      const cards = new Map(galleryCards(view, index).map((c) => [c.ref, c])); const ref = new Map([...[...cards.values()].map((c) => [String(c.id), c.ref]), ...names()]);
      const list = [...new Set([...seen].map((id) => ref.get(id)))].map((r) => cards.get(r)).filter(Boolean);
      if (list.length && typeof WZ_SHARED === 'object' && WZ_SHARED.showFaced) await WZ_SHARED.showFaced(list, { view, index }, action);   // (the later part of the script draws them: build.js)
    } catch (e) { note('cards you faced: failed', String(e && e.stack || e)); }
  }
  return { saw, show };
}

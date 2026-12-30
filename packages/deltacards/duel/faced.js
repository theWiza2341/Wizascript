// packages/deltacards/duel/faced.js (1.10.0)
//
// After a match with another player: the Card Gallery's cards they had, each with a Blacklist button (faced-view.js). This is the
// part that runs during the match. The cards come from what the game showed (never what stayed hidden). This tab keeps them, so a
// refresh doesn't lose any. Only what can be on a Blacklist: not their own cards, and no tokens.
import { galleryCards, galleryIndex } from '../collection.js';
import { readPool } from '../content.js';

const WITH_CARDS = /^(connect|getMonsterPlayed|getSpellPlayed|getShowCard|getCardDestroyedHandFull|getUpdateBoard|updateCard|getPlayersStats|getUpdateSoul)$/;
const CUSTOM = /\b7\d{6}\b|\b\d{10}\b|WZS\d/;   // (numbers only custom cards have, and custom souls)
const inner = (v) => (typeof v === 'string' ? JSON.parse(v) : v); const all = (v) => (v && typeof v === 'object' ? Object.values(v) : []);
// room(): this match's room. names(): Map(engine number or soul name -> "post-n") for the gallery cards with blocks in this match.
export function createFaced({ note, room, names }) {
  const seen = new Set(); let them = null; let shown = false; const KEY = () => `wzDuel.faced.${room()}`;
  const keep = () => { try { sessionStorage.setItem(KEY(), JSON.stringify([...seen])); } catch (e) { /* a refresh starts over */ } };
  const kept = () => { try { for (const id of JSON.parse(sessionStorage.getItem(KEY()) || '[]')) seen.add(String(id)); } catch (e) { /* none */ } };
  // every message to this player, as the game's page gets it
  function saw(action, text) {
    if (!WITH_CARDS.test(action) || (action !== 'connect' && !CUSTOM.test(text))) return;
    try {
      const m = JSON.parse(text); const had = seen.size; const add = (id) => { if (id != null && CUSTOM.test(String(id))) seen.add(String(id)); };
      const card = (c) => { if (c && String(c.ownerId) === them) add(c.fixedId); };
      if (action === 'connect') { kept(); them = String(inner(m.enemy).id); all(inner(m.enemyArtifacts)).forEach((a) => add(a.id)); add((inner(m.enemySoul) || {}).name); all(inner(m.board)).forEach(card); }
      else if (action === 'getUpdateBoard') all(inner(m.board)).forEach(card);
      else if (action === 'getPlayersStats') all((inner(m.artifacts) || {})[them]).forEach((a) => add(a && a.id));
      else if (action === 'getUpdateSoul') { if (String(m.idPlayer) === them) add((inner(m.soul) || {}).name); }
      else card(inner(m.card));
      if (seen.size > had) keep();
    } catch (e) { note('cards not read', `${action}: ${e}`); }
  }
  // the match is over: action is the message that said so
  async function show(action) {
    if (shown || !seen.size) return; shown = true;
    try {
      const [view, index] = await Promise.all([readPool(), galleryIndex()]); if (!index) return;
      const cards = new Map(galleryCards(view, index).map((c) => [c.ref, c])); const ref = new Map([...[...cards.values()].map((c) => [String(c.id), c.ref]), ...names()]);
      const list = [...new Set([...seen].map((id) => ref.get(id)))].map((r) => cards.get(r)).filter(Boolean);
      if (list.length && typeof WZ_SHARED === 'object' && WZ_SHARED.showFaced) await WZ_SHARED.showFaced(list, { view, index }, action);   // (the later part of the script draws them: build.js)
    } catch (e) { note('cards you faced: failed', String(e && e.stack || e)); }
  }
  return { saw, show };
}

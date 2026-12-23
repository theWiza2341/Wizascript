// packages/boss-mode/decks.js
//
// The decks a Deltacards match can be played with, for every place that starts one (the Boss Mode list, the Play
// page button, Wiza). Deltacards decks come first, then the real UC decks. The player's choice travels in the
// match page's address as a ref (deltacards/decks/store.js), so the match loads that deck or says why it can't:
// it never swaps in another one.
import { isPluginEnabled } from "../core/plugins.js";
import { getPageWindow } from "../core/page-window.js";
import { SOULS, listDecks, parseRef } from "../deltacards/decks/store.js";

const LS = "underscript.plugin.Wizascript.bossMode.";
const LAST_DECK = LS + "lastDeck";
const CHOSEN = LS + "lastDeckDc"; // set once the player picked a deck from a list that had Deltacards decks in it

const list = (v) => (Array.isArray(v) ? v : JSON.parse(v || "[]"));

async function realDecks(W) {
  const us = W.underscript;
  if (!us || !us.user || typeof us.user.getDecks !== "function") throw new Error("Boss Mode needs UnderScript 0.65 or newer to read your decks.");
  const decks = await us.user.getDecks();
  return SOULS.filter((soul) => {
    const d = decks && decks[soul];
    return d && list(d.cards).length === 25 && list(d.artifacts).length > 0;
  });
}

// { dc: [{ ref, soul, slot, name, problem }], uc: [soul], selected: ref | null, error }
// preferSoul: the Play page's selected deck.
export async function playableDecks(preferSoul) {
  const W = getPageWindow();
  let dc = [], uc = [], error = null;
  if (isPluginEnabled("dcDecks")) { try { dc = await listDecks(W); } catch (e) { console.warn("[Wizascript] Deltacards decks not read", e); } }
  try { uc = await realDecks(W); } catch (e) { error = e && e.message || String(e); }
  const ready = dc.filter((d) => !d.problem);
  const refs = [...ready.map((d) => d.ref), ...uc];
  // Your last pick, unless it was made before you had Deltacards decks to choose from.
  const last = localStorage.getItem(LAST_DECK);
  const keep = refs.includes(last) && (!ready.length || localStorage.getItem(CHOSEN)) ? last : null;
  const ofSoul = (soul) => (ready.find((d) => d.soul === soul) || {}).ref || (uc.includes(soul) ? soul : null);
  const selected = preferSoul && keep && parseRef(keep).soul === preferSoul ? keep
    : (preferSoul && ofSoul(preferSoul)) || keep || refs[0] || null;
  return { dc, uc, selected, error: refs.length ? null : error };
}

export function rememberDeck(ref, hadDeltacards) {
  localStorage.setItem(LAST_DECK, ref);
  if (hadDeltacards) localStorage.setItem(CHOSEN, "1");
}

export const matchUrl = (bossId, mode, ref) => `/Spectate?wzBoss=${encodeURIComponent(bossId)}&mode=${mode}&wzDeck=${encodeURIComponent(ref)}`;

// packages/card-maker/gallery/collect.js
//
// Browse: "+ Add" puts a post's cards with your own custom cards (1.10.0; Undercards only, with Deltacards Decks on).
// What was added and what can be is deltacards/collection.js; this is only the buttons.
//   Add ALL as New Custom Cards: a switch, after an are-you-sure. While it's on, cards approved later are added too.

import { h, button } from "./dom.js";
import { readPool } from "../../deltacards/content.js";
import { canAdd, galleryIndex, poolItems, postsIn, readCollection, setAdded, setAll } from "../../deltacards/collection.js";
import { savedDecks } from "../../deltacards/decks/store.js";

export const COLLECT_CSS = `
.wz-gl-add { background: none; border: 1px solid #41fcff88; color: #41fcff; font-size: 11px; line-height: 15px; padding: 0 5px; margin-left: 4px; cursor: pointer; white-space: nowrap; }
.wz-gl-add:hover:not(:disabled) { border-color: #fff; color: #fff; }
.wz-gl-add.on { border-color: #3ee05a88; color: #9cff9c; }
.wz-gl-add:disabled { cursor: default; opacity: .75; }
.wz-gl-sure { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 8px; border: 2px solid #ffd84a; background: #1d1806; padding: 8px 12px; margin-bottom: 8px; font-size: 13px; line-height: 1.4; flex: none; }
`;

export function createCollect(ctx) {
  // ctx: { on: may this page add cards, render(), say(t), page() }
  const st = { items: null, used: new Set(), loading: false, sure: false };
  async function load(force) {
    if (!ctx.on || st.loading || (st.items && !force)) return; st.loading = true;
    try { const [view, index] = await Promise.all([readPool(), galleryIndex(force)]); st.items = poolItems(view, index); st.used = postsIn(savedDecks(ctx.page()), st.items, index); } catch (e) { console.warn("[Wizascript] Which cards can be added isn't known.", e); }
    st.loading = false; ctx.render();
  }
  const can = (e) => !!st.items && e.status === "approved" && canAdd(e, st.items);
  const added = (c, id) => c.all || id in c.posts || st.used.has(id);

  function addButton(e) {
    if (!ctx.on) return null; load(); if (!can(e)) return null;
    const c = readCollection(), on = added(c, e.id), inDeck = st.used.has(e.id), stuck = on && (c.all || inDeck), many = e.parts.length > 1;
    return h("button", { type: "button", class: `wz-gl-add${on ? " on" : ""}`, disabled: stuck, text: on ? "✓ Added" : "+ Add",
      title: stuck ? (inDeck ? "One of your Deltacards decks uses it" : "Add ALL is on") : on ? "Take it out of your custom cards" : `Add ${many ? "these cards" : "this card"} to your custom cards, for Deltacards decks`,
      onclick: () => { setAdded(e.id, !on); ctx.say(on ? `Took "${e.title}" out of your custom cards.` : `Added "${e.title}" to your custom cards.`); ctx.render(); } });
  }
  function allButton() {
    if (!ctx.on) return null; const on = readCollection().all;
    return h("button", { type: "button", class: `wz-gl-filter${on ? " on" : ""}`, "aria-pressed": on ? "true" : "false", title: on ? "Every playable gallery card is one of your custom cards. Click to turn it off" : "Every gallery card that can be played, also later ones",
      onclick: () => { st.sure = !st.sure; ctx.render(); } }, h("span", { class: "box", text: on ? "✓" : "" }), "Add ALL as New Custom Cards");
  }
  function sure() {
    if (!ctx.on || !st.sure) return null; const on = readCollection().all;
    const go = () => { setAll(!on); st.sure = false; ctx.say(on ? "Add ALL is off. The cards you added yourself, or use in a deck, stay." : "Every playable gallery card is now one of your custom cards."); ctx.render(); };
    return h("div", { class: "wz-gl-sure", role: "alertdialog" }, h("span", { text: on ? "Turn Add ALL off? Only the cards you added yourself, or use in a deck, stay." : "Are you sure? Every playable gallery card joins your custom cards, new ones too, and random effects can make them." }),
      button("Yes", go, { primary: true }), button("No", () => { st.sure = false; ctx.render(); }));
  }
  return { on: ctx.on, can, addButton, allButton, sure, load, refresh: () => { if (st.items) load(true); }, isAdded: (e) => can(e) && added(readCollection(), e.id) };
}

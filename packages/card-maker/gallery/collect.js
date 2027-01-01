// packages/card-maker/gallery/collect.js
//
// Browse: the Blacklist (1.10.0; Undercards only, with Deltacards on). Everyone can use every playable gallery card; what a player
// doesn't want goes on their Blacklist, card by card. What that means, and where it's kept, is deltacards/collection.js; this is
// only what Browse shows:
//   - a Blacklist button under each card (in a set also one for the whole set), and the game's Silence icon on the ones that are on it;
//   - with a search or a filter on: one button for everything it found.

import { h, button } from "./dom.js";
import { readPool } from "../../deltacards/content.js";
import { galleryCards, galleryIndex, readBlacklist, setBlacklisted, usedIn } from "../../deltacards/collection.js";
import { savedDecks } from "../../deltacards/decks/store.js";

export const COLLECT_CSS = `
.wz-gl-col { display: flex; flex-direction: column; align-items: center; gap: 3px; }
.wz-gl-black { background: none; border: 1px solid #777; color: #bbb; font-size: 11px; line-height: 15px; padding: 0 5px; margin-left: 4px; cursor: pointer; white-space: nowrap; }
.wz-gl-black:hover { border-color: #fff; color: #fff; }
.wz-gl-black.on { border-color: #ff5b5b; color: #ff8585; }
.wz-gl-col > .wz-gl-black { margin: 0; }
.wz-gl-out { position: relative; }
.wz-gl-out > * { opacity: .5; }
.wz-gl-out::after { content: ""; position: absolute; left: 0; right: 0; top: 52%; height: 32%; background: url(/images/cardAssets/silence.png) center / contain no-repeat; pointer-events: none; }
.wz-gl-out.mid::after { top: 34%; }
.wz-gl-bulk { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; font-size: 13px; line-height: 1.4; flex: none; }
`;

const cards = (n) => `${n} card${n === 1 ? "" : "s"}`;

export function createCollect(ctx) {
  // ctx: { on: does this page have a Blacklist, render(), say(t), page() }
  const st = { posts: null, used: new Map(), loading: false };   // posts: post id -> Set(n), its parts that can be played or met
  async function load(force) {
    if (!ctx.on || st.loading || (st.posts && !force)) return; st.loading = true;
    try {
      const [view, index] = await Promise.all([readPool(), galleryIndex(force)]); const all = galleryCards(view, index); const posts = new Map();
      for (const c of all) { if (!posts.has(c.post)) posts.set(c.post, new Set()); posts.get(c.post).add(c.n); }
      st.posts = posts; st.used = usedIn(savedDecks(ctx.page()), all);
    } catch (e) { console.warn("[Wizascript] Which cards can be played isn't known.", e); }
    st.loading = false; ctx.render();
  }
  // A post's cards that can be on the Blacklist: ["post-n"]
  const refs = (e) => (st.posts && e.status === "approved" && st.posts.has(e.id) ? [...st.posts.get(e.id)].filter((n) => n < e.parts.length).map((n) => `${e.id}-${n}`) : []);
  const can = (e) => refs(e).length > 0;
  const isBlack = (e, black = readBlacklist()) => refs(e).some((r) => black.has(r));

  function put(list, on, name) {
    setBlacklisted(list, on); const decks = on ? Math.max(0, ...list.map((r) => st.used.get(r) || 0)) : 0; const one = list.length === 1;
    ctx.say(!on ? `${name || cards(list.length)} ${one ? "is" : "are"} off your Blacklist.`
      : `${name || cards(list.length)} ${one ? "is" : "are"} on your Blacklist: not in your decks, and random effects don't make ${one ? "it" : "them"}.${decks ? ` ${decks === 1 ? "One of your decks has" : `${decks} of your decks have`} ${one ? "it" : "some of them"}.` : ""}`);
    ctx.render();
  }
  const toggle = (list, on, name, label, title) => h("button", { type: "button", class: `wz-gl-black${on ? " on" : ""}`, "aria-pressed": on ? "true" : "false", text: label, title, onclick: () => put(list, !on, name) });

  // One card in Browse: the Silence icon when it's on the Blacklist, and in a set its own button. node: the card as drawn
  function card(e, n, node) {
    if (!ctx.on) return node; load(); const ref = `${e.id}-${n}`; if (!refs(e).includes(ref)) return node;
    const on = readBlacklist().has(ref); const p = e.parts[n]; const shown = on ? h("div", { class: `wz-gl-out${p.type === "Artifact" || p.picture ? " mid" : ""}` }, node) : node;
    return e.parts.length < 2 ? shown : h("div", { class: "wz-gl-col" }, shown, toggle([ref], on, `"${p.name}"`, on ? "Blacklisted" : "Blacklist", on ? "Take it off your Blacklist" : "Don't play with this card"));
  }
  // Under a post: its card's button, or the whole set's.
  function postButton(e) {
    if (!ctx.on) return null; load(); const list = refs(e); if (!list.length) return null;
    const black = readBlacklist(); const on = list.every((r) => black.has(r)); const set = e.parts.length > 1;
    if (set && list.length < 2) return null;   // (that one card has its button)
    return toggle(list, on, set ? null : `"${e.title || e.parts[0].name}"`, set ? (on ? "Set blacklisted" : "Blacklist set") : on ? "Blacklisted" : "Blacklist", on ? `Take ${set ? "them" : "it"} off your Blacklist` : `Don't play with ${set ? "these cards" : "this card"}`);
  }
  // Above the list, while a search or a filter is on: everything it found, on all pages.
  function bulk(entries, narrowed) {
    if (!ctx.on || !narrowed || !st.posts) return null; const list = entries.flatMap(refs); if (!list.length) return null;
    const black = readBlacklist(); const off = list.filter((r) => !black.has(r)); const on = list.filter((r) => black.has(r));
    return h("div", { class: "wz-gl-bulk" }, h("span", { text: `${cards(list.length)} you can play with here${on.length ? `, ${on.length} blacklisted` : ""}:` }),
      off.length ? button(`Blacklist ${off.length === 1 ? "it" : `all ${off.length}`}`, () => put(off, true)) : null, on.length ? button(`Take ${on.length === 1 ? "it" : `all ${on.length}`} off`, () => put(on, false)) : null);
  }
  return { on: ctx.on, can, isBlack, count: () => readBlacklist().size, card, postButton, bulk, load, refresh: () => { if (st.posts) load(true); } };
}

// packages/card-maker/gallery/play.js
//
// Review: cards that came with their blocks (1.10.0, Worker 1.31). The owner tries them in a match (Boss Mode's card test,
// in a new tab), which also tells whether the engine takes them, and then says what they may be used for:
//   Players can put it in decks / Random effects can make it / Allowed against random opponents.
// Players never see these. None ticked: it's a post like any other (or a card for the Wiza fight only).

import { h, button } from "./dom.js";
import { reviewPlay, postBlocks } from "./api.js";
import { postPack, putTry, tryResults } from "../../deltacards/submit.js";

export const PLAY_CSS = `
.wz-gl-play { border: 1px solid #41fcff66; padding: 6px 10px; margin-top: 8px; font-size: 13px; }
.wz-gl-play table { border-collapse: collapse; margin-top: 4px; }
.wz-gl-play td, .wz-gl-play th { padding: 2px 14px 2px 0; text-align: left; font-weight: normal; }
.wz-gl-play th { color: #aaa; font-size: 12px; }
.wz-gl-play select { background: #000; color: #fff; border: 1px solid #777; }
.wz-gl-play .ok { color: #9cff9c; } .wz-gl-play .no { color: #ff9c9c; }
`;
export const MARKS = [["add", "Players can put it in decks"], ["random", "Random effects can make it"], ["queue", "Allowed in the queue"]];
const SOULS = ["DETERMINATION", "BRAVERY", "JUSTICE", "KINDNESS", "PATIENCE", "INTEGRITY", "PERSEVERANCE"], DECK = "wizascript.tryDeck";
const HERE = /(^|\.)undercards\.net$/.test(location.hostname);
export const startMarks = (p) => ({ add: !/(^|_)(TOKEN|SOUL)$/.test(p.rarity || ""), random: !/(^|_)(TOKEN|SOUL|LEGENDARY|DETERMINATION)$/.test(p.rarity || "") && p.type !== "Artifact" && p.type !== "Enchantment", queue: false });

export function createPlay(ctx) {
  // ctx: { key(), isOwner(), render(), say(t), errText(e), page(), changed(post) }
  const marks = {}, busy = {}, loaded = {}; let deck = "KINDNESS"; try { deck = localStorage.getItem(DECK) || deck; } catch (e) { /* no storage */ }
  // The other tab says how it went: show it here at once.
  window.addEventListener("storage", (e) => { if (e.key === "wizascript.tryResults") ctx.render(); });
  const has = (post) => !!(post && post.blocks);
  const idsOf = (post) => (typeof post.blocks === "string" ? post.parts.map((p) => (p.dc && p.dc.id) || null) : post.blocks.cards);
  // (what was tried: an approved post's blocks have their own address, a waiting one's can't change)
  const keyOf = (post) => (typeof post.blocks === "string" ? post.blocks : post.id);
  const marksOf = (post) => {
    if (!marks[keyOf(post)]) { const r = tryResults()[keyOf(post)]; if (typeof post.blocks !== "string" && !(r && r.ok)) return post.parts.map(() => ({})); marks[keyOf(post)] = post.parts.map((p, i) => (!idsOf(post)[i] ? null : typeof post.blocks === "string" ? { add: !!p.dc.add, random: !!p.dc.random, queue: !!p.dc.queue } : startMarks(p))); }
    return marks[keyOf(post)];
  };
  async function tryIt(post) {
    const tab = window.open("about:blank", "_blank"); // (opened by the click: later the browser would block it)
    try {
      const blocks = typeof post.blocks === "string" ? loaded[post.blocks] || (loaded[post.blocks] = await postBlocks(post.blocks)) : post.blocks;
      await putTry(ctx.page(), keyOf(post), postPack(post, blocks));
      const url = `${location.origin}/Spectate?wzBoss=gallerytest&mode=normal&wzDeck=${encodeURIComponent(deck)}&wzTry=1`;
      if (tab) tab.location.href = url; else window.open(url, "_blank");
    } catch (e) { if (tab) tab.close(); ctx.say(`Couldn't open the test: ${ctx.errText(e)}`); }
  }
  async function save(post) {
    busy[post.id] = true; ctx.render();
    try { const r = await reviewPlay(ctx.key(), post.id, marksOf(post)); post.parts.forEach((p, i) => { if (p.dc) p.dc = r.play[i]; }); delete marks[keyOf(post)]; ctx.say(`Saved what "${post.title}" may be used for.`); ctx.changed(post); }
    catch (e) { ctx.say(`Couldn't save that: ${ctx.errText(e)}`); }
    delete busy[post.id]; ctx.render();
  }
  function row(post) {
    if (!has(post)) return null;
    const live = typeof post.blocks === "string", ids = idsOf(post), res = tryResults()[keyOf(post)], ok = !!(res && res.ok), now = marksOf(post);
    const more = live ? [] : post.blocks.entities.filter((e) => !ids.includes(e.contentId)).map((e) => `${(e.definition || {}).name || "?"}${(e.definition || {}).wzSoul ? " (soul)" : ""}`);
    const can = ctx.isOwner() && (ok || live);
    const changed = live && post.parts.some((p, i) => p.dc && p.dc.id && MARKS.some(([k]) => !!p.dc[k] !== !!now[i][k]));
    return h("div", { class: "wz-gl-play" },
      h("div", { class: "wz-gl-bar" }, h("b", { text: "Has block code" }), more.length ? h("span", { class: "dim", text: `Also comes with: ${more.join(", ")}` }) : null, h("span", { class: "wz-gl-grow" }),
        HERE ? ["Your deck", h("select", { title: "One of your saved Undercards decks", onchange: (e) => { deck = e.target.value; try { localStorage.setItem(DECK, deck); } catch (x) { /* no storage */ } } }, SOULS.map((s) => h("option", { value: s, selected: s === deck, text: s[0] + s.slice(1).toLowerCase() }))),
          button("▶ Try it", () => tryIt(post), { title: "Play it against a CPU in a new tab. Nothing is added to your own cards." })] : null),
      res ? h("div", { class: ok ? "ok" : "no", text: ok ? `✓ The engine takes it (tried ${new Date(res.at).toLocaleString()}).` : `✗ The engine doesn't take it: ${res.why || "unknown problem"}` })
        : h("div", { class: "dim", text: !HERE ? "Try it on Undercards (Card Maker → Review) before letting players use it." : live ? "Not tried in this browser yet." : ctx.isOwner() ? "Try it first. Then you can say what it may be used for. Approved without that, nobody can play it yet." : "The owner decides what it may be used for." }),
      ctx.isOwner() ? h("table", {}, h("tr", {}, h("th", { text: "Card" }), MARKS.map(([, t]) => h("th", { text: t }))),
        post.parts.map((p, i) => (!ids[i] ? null : h("tr", {}, h("td", { text: p.name }), MARKS.map(([k, t]) => h("td", {}, h("input", { type: "checkbox", "aria-label": `${p.name}: ${t}`, disabled: !can || !!busy[post.id], checked: !!(now[i] || {})[k], onchange: (e) => { now[i][k] = e.target.checked; ctx.render(); } }))))))) : null,
      changed ? button(busy[post.id] ? "Saving…" : "Save", () => save(post), { primary: true }) : null);
  }
  // for approving: what's ticked, or nothing when it wasn't tried
  const chosen = (post) => { if (!has(post) || !ctx.isOwner()) return null; const r = tryResults()[keyOf(post)]; return r && r.ok ? marksOf(post) : null; };
  return { row, chosen };
}

// packages/card-maker/gallery/boss-pool.js
//
// Review → Boss pool (owner only, 1.9.0). The owner ticks which gallery cards
// may be used by a Boss Mode fight (monsters, spells, and since dev3 their
// quests/artifacts and enchantments), then downloads the ticked list. Each row
// says whether the card is already built (in the boss branch's
// gallery-boss/pool.json, with the same fingerprint), changed since, or new. The list is
// what Claude turns into working cards (see claude/boss-gallery.md in the
// project); the compiled cards are published separately, so ticking a card
// here changes nothing in any match by itself.
//
// Built cards also have the three marks of cards with blocks (play.js): what players and random effects may do with them
// (Worker 1.32). They count as soon as they're saved. A card nobody marked goes by its rarity (collection.js marksOf).
//
// Tags live on the gallery server (Worker 1.17: GET/POST /v1/admin/boss, owner
// key only); players never see them, and reviewers don't either (not in their
// log, no section).

import { h, button } from "./dom.js";
import { bossTags, bossTag, getBossRegistry, bossSig, reviewPlayMany } from "./api.js";
import { MARKS } from "./play.js";
import { readPool } from "../../deltacards/content.js";
import { marksOf, poolItems } from "../../deltacards/collection.js";

export const BOSS_POOL_CSS = `
.wz-gl-boss-bar { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; margin: 4px 0 8px; }
.wz-gl-boss-bar input[type=text] { width: 180px; }
.wz-gl-boss-row { display: flex; gap: 8px; align-items: flex-start; border: 1px solid #333; background: #111; padding: 4px 6px; margin-bottom: 3px; }
.wz-gl-boss-row.on { border-color: #b8860b; background: #1d1806; }
.wz-gl-boss-row.off { opacity: .55; }
.wz-gl-boss-row img { width: 36px; height: 36px; object-fit: cover; flex: none; image-rendering: pixelated; }
.wz-gl-boss-row .t { flex: 1; min-width: 0; }
.wz-gl-boss-row .d { color: #aaa; font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.wz-gl-boss-row input[type=checkbox] { margin-top: 10px; }
.wz-gl-boss-row .m { flex: none; display: flex; gap: 8px; font-size: 11px; color: #ccc; margin-top: 8px; }
.wz-gl-boss-row .m label { display: flex; gap: 3px; align-items: center; margin: 0; font-weight: normal; }
.wz-gl-boss-row .m input[type=checkbox] { margin: 0; }
.wz-gl-boss-row .b { flex: none; font-size: 11px; padding: 1px 5px; border-radius: 3px; margin-top: 9px; }
.wz-gl-boss-row .b.built { background: #164d16; color: #9f9; }
.wz-gl-boss-row .b.changed { background: #5a3d00; color: #fc6; }
.wz-gl-boss-row .b.new { background: #333; color: #ccc; }
`;

const TYPES = ["Monster", "Spell", "Artifact", "Enchantment"];
const USABLE = (p) => TYPES.includes(p.type) && (!!p.art || p.type === "Enchantment");
const key = (post, n) => `${post}:${n}`;

export function createBossPool(ctx) {
  // ctx: { adminKey(), approved(), ensureGallery(), render(), say(text), errText(e) }
  const st = { tags: null, loading: false, error: "", filter: "", show: "all", busy: {}, built: null, sigs: {}, kinds: new Map(), marks: {}, saving: false };
  // What a built card may be used for: as ticked here, as saved, or by its rarity.
  const savedMarks = (p, k) => marksOf(p, { rarity: String(p.rarity || "").replace(/^[A-Z]+_/, ""), kind: st.kinds.get(k) });
  async function saveMarks() {
    const posts = ctx.approved().filter((p) => p.parts.some((c, n) => st.marks[key(p.id, n)])).map((p) => ({ id: p.id, play: p.parts.map((c, n) => st.marks[key(p.id, n)] || (c.dc && c.dc.id ? { add: !!c.dc.add, random: !!c.dc.random, queue: !!c.dc.queue } : null)) }));
    st.saving = true; ctx.render();
    try {
      while (posts.length) { const some = posts.splice(0, 60); const r = await reviewPlayMany(ctx.adminKey(), some); for (const x of r.posts) { ctx.keep(x.id, x.play.map((dc) => (dc ? { dc } : null))); for (const k of Object.keys(st.marks)) if (k.startsWith(`${x.id}:`)) delete st.marks[k]; } }
      ctx.say("Saved what those cards may be used for. Players have it in a few minutes."); ctx.changedGallery();
    } catch (e) { ctx.say(`Couldn't save all of it: ${ctx.errText(e)}`); }
    st.saving = false; ctx.render();
  }

  async function load(force) {
    if (st.loading || (st.tags && !force)) return;
    st.loading = true; st.error = "";
    try {
      const [r, reg, view] = await Promise.all([bossTags(ctx.adminKey()), getBossRegistry().catch(() => ({ cards: [] })), readPool()]);
      st.kinds = new Map(poolItems(view, null).filter((i) => i.kind !== "quest").map((i) => [key(i.post, i.n), i.kind]));
      st.tags = new Set((r.tags || []).map((t) => key(t.post, t.part)));
      st.built = new Map(reg.cards.map((c) => [c.key, c.sig]));
    } catch (e) { st.error = ctx.errText(e); }
    st.loading = false;
    ctx.render();
  }

  async function toggle(post, n, on) {
    const k = key(post.id, n);
    if (st.busy[k]) return;
    st.busy[k] = true;
    on ? st.tags.add(k) : st.tags.delete(k); // shown at once; put back if the server says no
    ctx.render();
    try { await bossTag(ctx.adminKey(), post.id, n, on); }
    catch (e) { on ? st.tags.delete(k) : st.tags.add(k); ctx.say(`Couldn't change it: ${ctx.errText(e)}`); }
    delete st.busy[k];
    ctx.render();
  }

  // The ticked cards with everything Claude needs: each tagged post in full
  // (its other cards too: quests, tokens and sets refer to each other).
  async function download() {
    try {
      const r = await bossTags(ctx.adminKey(), true);
      const text = JSON.stringify(r, null, 1);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      a.download = `gallery-boss-pool-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      ctx.say(`Downloaded the list (${(r.posts || []).reduce((n, p) => n + (p.tagged || []).length, 0)} cards).`);
    } catch (e) { ctx.say(`Couldn't download it: ${ctx.errText(e)}`); }
  }

  // Fingerprints of the gallery's cards (to tell built / changed / new apart), worked out once each,
  // whenever the gallery list has cards without one yet (it may load after this section opens).
  let sigging = false;
  async function fillSigs() {
    if (sigging) return;
    sigging = true;
    let added = 0;
    for (const post of ctx.approved()) {
      for (const [n, p] of (post.parts || []).entries()) {
        const k = key(post.id, n);
        if (TYPES.includes(p.type) && !(k in st.sigs)) { st.sigs[k] = await bossSig(p); added++; }
      }
    }
    sigging = false;
    if (added) ctx.render();
  }

  function view() {
    if (st.error) return h("div", {}, h("div", { class: "wz-gl-issues", text: st.error }), button("Try again", () => load(true)));
    if (!st.tags) { load(); return h("p", { class: "wz-gl-note", text: "Loading…" }); }
    if (ctx.ensureGallery) ctx.ensureGallery(); // Review may be opened before Browse loaded the gallery
    const q = st.filter.trim().toLowerCase();
    const rows = [];
    let total = 0;
    for (const post of ctx.approved()) {
      (post.parts || []).forEach((p, n) => {
        if (!TYPES.includes(p.type)) return;
        total++;
        const on = st.tags.has(key(post.id, n));
        if (st.show === "tagged" && !on) return;
        if (st.show === "untagged" && on) return;
        const k = key(post.id, n);
        const was = st.built && st.built.get(k);
        if (!(k in st.sigs)) fillSigs();
        const state = !was ? "new" : !(k in st.sigs) ? "new" : was === st.sigs[k] ? "built" : "changed";
        if (st.show === "todo" && !(on && state !== "built")) return;
        const hay = `${p.name} ${post.author} ${p.desc || ""}`.toLowerCase();
        const usable = USABLE(p);
        const stats = p.type === "Monster" ? `${p.cost ?? "?"}G ${p.atk ?? "?"}/${p.hp ?? "?"}` : p.type === "Spell" ? `${p.cost ?? "?"}G spell` : p.type.toLowerCase();
        const rar = String(p.rarity || "").replace(/^[A-Z]+_/, "");
        rows.push(h("div", { class: `wz-gl-boss-row${on ? " on" : ""}${usable ? "" : " off"}`, "data-hay": hay, style: q && !hay.includes(q) ? { display: "none" } : null, title: usable ? "" : "Picture-only upload: it has no card data to build from." },
          h("input", { type: "checkbox", checked: on, disabled: !usable || !!st.busy[key(post.id, n)], onchange: (e) => toggle(post, n, e.target.checked) }),
          usable && p.art ? h("img", { src: p.art, alt: "", loading: "lazy" }) : h("span", { style: { width: "36px", flex: "none" } }),
          h("div", { class: "t" },
            h("div", {}, h("b", { text: p.name }), h("span", { class: "dim", text: ` · ${stats} · ${rar || "?"} · by ${post.author}` })),
            h("div", { class: "d", text: p.desc || "" })),
          st.kinds.has(k) && !(p.dc && p.dc.id) ? h("span", { class: "m", onclick: (e) => e.stopPropagation() }, MARKS.map(([m, t]) => h("label", { title: t }, h("input", { type: "checkbox", "aria-label": `${p.name}: ${t}`, disabled: st.saving, checked: (st.marks[k] || savedMarks(p, k))[m], onchange: (e) => { const was = savedMarks(p, k), now = { ...(st.marks[k] || was), [m]: e.target.checked }; if (MARKS.every(([x]) => now[x] === was[x])) delete st.marks[k]; else st.marks[k] = now; ctx.render(); } }), { add: "Players", random: "Random", queue: "Queue" }[m]))) : null,
          h("span", { class: `b ${state}`, text: state === "built" ? "built" : state === "changed" ? "changed" : "not built", title: state === "built" ? "Already a working card." : state === "changed" ? "Built before, but the card has changed since: it gets built again." : "Not built yet." })));
      });
    }
    const pick = (v, label) => button(label, () => { st.show = v; ctx.render(); }, { primary: st.show === v, cls: "wz-gl-small" });
    // Filters the rows in place (a redraw would take the focus out of the box).
    const filter = h("input", { type: "text", value: st.filter, placeholder: "Search name, author, text", oninput: (e) => {
      st.filter = e.target.value;
      const v = st.filter.trim().toLowerCase();
      e.target.closest(".wz-gl-boss").querySelectorAll(".wz-gl-boss-row").forEach((r) => { r.style.display = !v || r.dataset.hay.includes(v) ? "" : "none"; });
    } });
    return h("div", { class: "wz-gl-boss" },
      h("p", { class: "wz-gl-note", text: `Tick the cards a Boss Mode fight may use (${st.tags.size} ticked of ${total}; ${[...st.tags].filter((k) => st.built && st.built.get(k) === st.sigs[k]).length} built). Tick a DT card's quest and any enchantment or token it uses too. Only you see this; ticking changes nothing in matches until the cards are built and published. Players, Random, Queue: players can put it in decks, random effects can make it, allowed in the queue. None: only for the Wiza fight.` }),
      Object.keys(st.marks).length ? h("div", { class: "wz-gl-boss-bar" }, button(st.saving ? "Saving…" : `Save marks of ${Object.keys(st.marks).length} card${Object.keys(st.marks).length === 1 ? "" : "s"}`, saveMarks, { primary: true }), button("Undo", () => { st.marks = {}; ctx.render(); })) : null,
      h("div", { class: "wz-gl-boss-bar" }, filter, pick("all", "All"), pick("tagged", "Ticked"), pick("untagged", "Not ticked"), pick("todo", "To build"),
        button("Download list", download, { title: "The ticked cards with their posts, as a .json file to hand over" }),
        button("↻", () => load(true), { cls: "wz-gl-small", title: "Reload the ticks" })),
      rows.length ? rows : h("p", { class: "dim", text: "Nothing here." }));
  }

  return { view, load };
}

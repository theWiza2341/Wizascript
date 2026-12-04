// packages/card-maker/gallery/boss-pool.js
//
// Review → Boss pool (owner only, 1.9.0). The owner ticks which gallery cards
// may be used by a Boss Mode fight, then downloads the ticked list. The list is
// what Claude turns into working cards (see claude/boss-gallery.md in the
// project); the compiled cards are published separately, so ticking a card
// here changes nothing in any match by itself.
//
// Tags live on the gallery server (Worker 1.17: GET/POST /v1/admin/boss, owner
// key only); players never see them, and reviewers don't either (not in their
// log, no section).

import { h, button } from "./dom.js";
import { GALLERY_RAW, bossTags, bossTag } from "./api.js";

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
`;

const USABLE = (p) => (p.type === "Monster" || p.type === "Spell") && !!p.art;
const key = (post, n) => `${post}:${n}`;

export function createBossPool(ctx) {
  // ctx: { adminKey(), approved(), ensureGallery(), render(), say(text), errText(e) }
  const st = { tags: null, loading: false, error: "", filter: "", show: "all", busy: {} };

  async function load(force) {
    if (st.loading || (st.tags && !force)) return;
    st.loading = true; st.error = "";
    try {
      const r = await bossTags(ctx.adminKey());
      st.tags = new Set((r.tags || []).map((t) => key(t.post, t.part)));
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

  function view() {
    if (st.error) return h("div", {}, h("div", { class: "wz-gl-issues", text: st.error }), button("Try again", () => load(true)));
    if (!st.tags) { load(); return h("p", { class: "wz-gl-note", text: "Loading…" }); }
    if (ctx.ensureGallery) ctx.ensureGallery(); // Review may be opened before Browse loaded the gallery
    const q = st.filter.trim().toLowerCase();
    const rows = [];
    let total = 0;
    for (const post of ctx.approved()) {
      (post.parts || []).forEach((p, n) => {
        if (p.type !== "Monster" && p.type !== "Spell") return;
        total++;
        const on = st.tags.has(key(post.id, n));
        if (st.show === "tagged" && !on) return;
        if (st.show === "untagged" && on) return;
        const hay = `${p.name} ${post.author} ${p.desc || ""}`.toLowerCase();
        const usable = USABLE(p);
        const stats = p.type === "Monster" ? `${p.cost ?? "?"}G ${p.atk ?? "?"}/${p.hp ?? "?"}` : `${p.cost ?? "?"}G spell`;
        const rar = String(p.rarity || "").replace(/^[A-Z]+_/, "");
        rows.push(h("label", { class: `wz-gl-boss-row${on ? " on" : ""}${usable ? "" : " off"}`, "data-hay": hay, style: q && !hay.includes(q) ? { display: "none" } : null, title: usable ? "" : "Picture-only upload: it has no card data to build from." },
          h("input", { type: "checkbox", checked: on, disabled: !usable || !!st.busy[key(post.id, n)], onchange: (e) => toggle(post, n, e.target.checked) }),
          usable ? h("img", { src: GALLERY_RAW + p.art, alt: "", loading: "lazy" }) : h("span", { style: { width: "36px", flex: "none" } }),
          h("div", { class: "t" },
            h("div", {}, h("b", { text: p.name }), h("span", { class: "dim", text: ` · ${stats} · ${rar || "?"} · by ${post.author}` })),
            h("div", { class: "d", text: p.desc || "" }))));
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
      h("p", { class: "wz-gl-note", text: `Tick the cards a Boss Mode fight may use (${st.tags.size} ticked of ${total}). Only you see this. Ticking changes nothing in matches until the list is turned into cards and published.` }),
      h("div", { class: "wz-gl-boss-bar" }, filter, pick("all", "All"), pick("tagged", "Ticked"), pick("untagged", "Not ticked"),
        button("Download list", download, { title: "The ticked cards with their posts, as a .json file to hand over" }),
        button("↻", () => load(true), { cls: "wz-gl-small", title: "Reload the ticks" })),
      rows.length ? rows : h("p", { class: "dim", text: "Nothing here." }));
  }

  return { view, load };
}

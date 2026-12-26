// packages/card-maker/gallery/themes.js
//
// Card themes in the Card Gallery (1.10.0, Worker 1.22): the sound a Legendary or DETERMINATION monster plays when it's
// played in the game. The crop window and the player are deltacards/theme.js, shared with the Deltacards Editor.
//   Submit  - "♪ Add theme" under a card that can have one; it's sent with the upload.
//   Browse  - click the art of a card with a theme to hear it (render.js draws the ♪). ♪ under your own posts adds,
//             changes or takes back a theme later.
//   Review  - Themes: every sound waiting, with its card. Only the owner decides, and apart from the card: approving a
//             card never approves its theme. Nothing is public before that.
// Approved themes are files on the `sounds` branch (themes/, written by the Worker).

import { h, button } from "./dom.js";
import { tile } from "./render.js";
import { removeButton } from "./browse.js";
import { canHaveTheme, isTheme, pickTheme, playTheme, stopTheme, THEME_SECONDS } from "../../deltacards/theme.js";
import { themeAdd, themeDelete, reviewTheme, reviewThemeDecide, reviewThemeDown } from "./api.js";

export const themeable = (c) => !!c && canHaveTheme(c.type, c.rarity);

export const THEMES_CSS = `
.wz-gl-throw { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px; }
.wz-gl-throw .nm { max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wz-gl-part .wz-gl-throw { gap: 3px; margin: 2px 0; font-size: 11px; }
.wz-gl-part .wz-gl-throw .nm { flex: 1 1 40px; min-width: 0; }
.wz-gl-part .wz-gl-throw .wz-cm-btn { height: 20px; font-size: 11px; padding: 0 5px; line-height: 16px; }
.wz-gl-thlist { display: flex; flex-direction: column; gap: 12px; }
.wz-gl-thone { display: flex; gap: 14px; align-items: flex-start; border: 1px solid #444; background: #111; padding: 10px; }
.wz-gl-thone .wz-gl-zoom { flex: none; margin: 0; cursor: default; }
.wz-gl-thone .info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
.wz-gl-thone .info input { max-width: 460px; width: 100%; }
.wz-gl-thback { position: fixed; inset: 0; z-index: 2147481000; background: rgba(0,0,0,.7); display: flex; align-items: center; justify-content: center; }
.wz-gl-thbox { width: min(560px, 94vw); max-height: 88vh; overflow: auto; background: #0d0d0d; color: #fff; border: 2px solid #fff; padding: 14px 16px; font: 13px/1.45 Arial, sans-serif; text-align: left; }
.wz-gl-thbox .card { border-top: 1px solid #333; padding: 9px 0; }
.wz-gl-thbox .bad { color: #ffb4b4; }
.wz-gl-thbox .wait { color: #ffd84a; }
@media (max-width: 700px) { .wz-gl-thone { flex-direction: column; } }
`;

// ▶ / ■ for a sound we have (theme) or get first (load). key: what's playing.
function playButton(key, load, { cls } = {}) {
  const b = button("▶", async () => {
    if (b.textContent === "■") { stopTheme(); return; }
    b.disabled = true;
    try { const t = await load(); if (t) b.textContent = playTheme(t, key, () => { b.textContent = "▶"; }) ? "■" : "▶"; } finally { b.disabled = false; }
  }, { title: "Play the theme", cls });
  return b;
}

// ctx: { adminKey(), isOwner(), acct, render(), say(t), errText(e), changed() }
export function createThemes(ctx) {
  let list = [];                 // waiting for review
  const got = {}, busy = {}, reasons = {}; // by theme id

  // ---- Submit ----
  function draftRow(p, changed) {
    if (!themeable(p)) { return null; }
    const pick = async () => { const t = await pickTheme(); if (t) { p.theme = t; changed(); } };
    if (!isTheme(p.theme)) return h("div", { class: "wz-gl-throw" }, button("♪ Add theme", pick, { title: `A sound for when it's played, up to ${THEME_SECONDS} seconds (optional)` }));
    return h("div", { class: "wz-gl-throw" }, playButton("draft" + p.id, () => p.theme), h("span", { class: "nm", text: `♪ ${p.theme.name}`, title: `${p.theme.name} (${p.theme.seconds} s)` }),
      button("✕", () => { stopTheme(); delete p.theme; changed(); }, { title: "Take the theme off" }));
  }

  // ---- your posts ----
  const mine = (post, part) => (ctx.acct.themes || []).filter((t) => t.post === post && t.part === part);
  const canEdit = (e) => e.mine && !e.contest && (e.status === "approved" || e.status === "pending") && e.parts.some(themeable);
  function ownButton(e) {
    if (!ctx.acct.themes || !canEdit(e)) return null;
    const waiting = e.parts.some((_, i) => mine(e.id, i).some((t) => t.status === "pending"));
    return h("button", { type: "button", class: `wz-nt-btn wz-gl-thown${waiting ? " unread" : ""}`, text: "♪", title: waiting ? "Your theme is waiting for approval" : "Add or change a theme", onclick: () => ownBox(e) });
  }
  function ownBox(e) {
    const box = h("div", { class: "wz-gl-thbox", role: "dialog", "aria-label": "Card themes" });
    const back = h("div", { class: "wz-gl-thback", onclick: (ev) => { if (ev.target === back) close(); } }, box);
    const close = () => { stopTheme(); back.remove(); };
    let working = "", problem = "";
    const run = async (text, f) => {
      working = text; problem = ""; draw();
      try { const r = await f(); if (r && r.themes) ctx.acct.themes = r.themes; ctx.render(); } catch (err) { problem = ctx.errText(err); }
      working = ""; draw();
    };
    const add = async (i) => { const t = await pickTheme(); if (t) run("Sending…", () => themeAdd(e.id, i, t)); };
    function card(c, i) {
      const all = mine(e.id, i), live = all.find((t) => t.status === "approved"), wait = all.find((t) => t.status === "pending"), no = !wait && all.find((t) => t.status === "rejected");
      const drop = (t, label, title) => button(label, () => run("Removing…", () => themeDelete(t.id)), { title });
      return h("div", { class: "card" }, h("b", { text: c.name }),
        live ? h("div", { class: "wz-gl-throw" }, c.theme ? playButton("own" + live.id, () => c.theme) : null, h("span", { class: "nm", text: `♪ ${live.name}` }), drop(live, "Remove", "Take it off for everyone")) : null,
        wait ? h("div", { class: "wz-gl-throw" }, h("span", { class: "nm wait", text: `♪ ${wait.name}: waiting for approval` }), drop(wait, "Cancel", "Take it back before it's reviewed")) : null,
        no ? h("div", { class: "wz-gl-throw" }, h("span", { class: "bad", text: `♪ ${no.name}: not approved${no.reason ? ` (${no.reason})` : ""}` }), drop(no, "✕", "Clear this")) : null,
        h("div", { class: "wz-gl-throw" }, button(live || wait ? "Send another…" : "♪ Add theme…", () => add(i), { primary: !live && !wait })));
    }
    function draw() {
      box.replaceChildren(...[h("div", { class: "wz-gl-bar" }, h("b", { text: `Themes: ${e.title || e.parts[0].name}` }), h("span", { class: "wz-gl-grow" }), button("Close", close)),
        h("p", { class: "wz-gl-note", text: `A sound for when the card is played, up to ${THEME_SECONDS} seconds. Legendary and DT monsters only. Everyone hears it once it's approved.` }),
        problem ? h("div", { class: "wz-gl-issues", text: problem }) : null, working ? h("div", { class: "wz-gl-note", text: working }) : null,
        ...e.parts.map((c, i) => (themeable(c) ? card(c, i) : null))].filter(Boolean));
      if (working) box.querySelectorAll("button").forEach((b) => { b.disabled = true; });
    }
    for (const ev of ["keydown", "keyup", "keypress"]) back.addEventListener(ev, (x) => { if (ev === "keydown" && x.key === "Escape") close(); x.stopPropagation(); });
    draw(); document.body.appendChild(back); box.querySelector("button").focus();
  }

  // ---- Review ----
  const listen = async (t) => { try { return got[t.id] || (got[t.id] = await reviewTheme(ctx.adminKey(), t.id)); } catch (e) { ctx.say(`Couldn't load that theme: ${ctx.errText(e)}`); return null; } };
  async function act(t, action) {
    busy[t.id] = true; ctx.render();
    try {
      const r = await reviewThemeDecide(ctx.adminKey(), t.id, action, reasons[t.id]);
      stopTheme(); list = list.filter((x) => x.id !== t.id); delete got[t.id];
      ctx.say(action === "reject" ? `Refused the theme "${t.name}".` : r.published === true ? `Approved the theme "${t.name}". Everyone hears it within a few minutes.` : r.published === false ? `Approved "${t.name}". GitHub didn't answer, so it's published within half an hour.` : `Approved "${t.name}". It goes public once its card is approved.`);
      ctx.changed();
    } catch (e) { ctx.say(`Couldn't do that: ${ctx.errText(e)}`); }
    delete busy[t.id]; ctx.render();
  }
  function controls(t) {
    const yes = button("Approve theme", () => act(t, "approve"), { primary: true, title: "Publish this sound (its card is decided apart from it)" }), no = button("Refuse theme", () => act(t, "reject"), { title: "Never published; the card isn't affected" });
    yes.disabled = no.disabled = !!busy[t.id];
    return h("div", { class: "wz-gl-throw", "data-theme-id": t.id }, playButton("rev" + t.id, () => listen(t)), h("span", { class: "nm", text: `♪ ${t.name}`, title: t.name }), h("span", { class: "dim", text: `${t.seconds} s` }), ctx.isOwner() ? [yes, no] : h("span", { class: "dim", text: "(the owner decides themes)" }));
  }
  // under a waiting upload's cards
  function uploadRows(postId, post) {
    const rows = list.filter((t) => t.post === postId);
    return rows.length ? h("div", { class: "wz-gl-thlist", style: { gap: "4px", margin: "4px 0" } }, rows.map((t) => h("div", { class: "wz-gl-throw" }, post && post.parts.length > 1 ? h("b", { text: (post.parts[t.part] || {}).name || "" }) : null, controls(t)))) : null;
  }
  // The owner takes an approved one down (the card stays).
  async function takeDown({ post, part, card }) {
    try { stopTheme(); await reviewThemeDown(ctx.adminKey(), post.id, part); delete card.theme; ctx.say(`Took down the theme of "${card.name}". It's gone for everyone within a few minutes.`); } catch (e) { ctx.say(`Couldn't do that: ${ctx.errText(e)}`); }
    ctx.render();
  }
  function liveList(posts) {
    const live = posts.flatMap((post) => post.parts.map((card, part) => ({ post, part, card }))).filter((x) => x.card.theme);
    return live.length ? h("div", { style: { marginTop: "16px" } }, h("b", { text: `In the gallery: ${live.length}` }), live.map((x) => h("div", { class: "wz-gl-throw", style: { padding: "4px 0" } },
      playButton("live" + x.card.theme.url, () => x.card.theme), h("span", { class: "nm", text: x.card.name }), h("span", { class: "dim", text: `by ${x.post.author} · #${x.post.id} · ${x.card.theme.seconds} s` }),
      removeButton({}, x, { label: "Take down", confirm: "Take it down?", title: "The card stays, its theme goes", run: takeDown })))) : null;
  }
  // postOf(id): the post (approved, or a loaded upload), or null
  function view(postOf, refresh, approved) {
    const head = h("div", { class: "wz-gl-bar" }, h("b", { text: `${list.length} theme${list.length === 1 ? "" : "s"} waiting` }), h("span", { class: "wz-gl-grow" }), button("↻ Refresh", refresh, { title: "Look for new themes" }));
    const note = h("p", { class: "wz-gl-note", text: list.length ? "Listen to each one before approving it: everyone hears it in Browse and in Deltacards matches. A card is approved separately, in Uploads." : "No themes to check. New ones show here and under their upload." });
    return h("div", {}, head, note, h("div", { class: "wz-gl-thlist" }, list.map((t) => {
      const post = postOf(t.post), c = post && post.parts[t.part];
      return h("div", { class: "wz-gl-thone" }, c ? h("div", { class: "wz-gl-zoom" }, tile({ ...c, theme: null }, post.parts)) : null, h("div", { class: "info" },
        h("div", {}, h("b", { text: (c && c.name) || t.title }), h("span", { class: "dim", text: ` · by ${t.author} · #${t.post}${t.inGallery ? "" : " · its card is still in Uploads"}` }), t.replaces ? h("div", { class: "dim", text: "This card has a theme already; approving this one replaces it." }) : null),
        controls(t),
        ctx.isOwner() ? h("input", { type: "text", maxLength: 300, placeholder: "Reason, if you refuse it (optional; sent to them as a note)", value: reasons[t.id] || "", oninput: (e) => { reasons[t.id] = e.target.value; } }) : null));
    })), ctx.isOwner() ? liveList(approved) : null);
  }
  return { draftRow, ownButton, uploadRows, view, setWaiting(l) { list = Array.isArray(l) ? l : []; }, cardApproved(id) { list.forEach((t) => { if (t.post === id) t.inGallery = true; }); }, count: () => list.length, stop: stopTheme };
}

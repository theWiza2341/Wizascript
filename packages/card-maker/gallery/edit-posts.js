// packages/card-maker/gallery/edit-posts.js
//
// Review → Edit cards (owner only, 1.10.0; Worker 1.21: POST /v1/admin/edit).
// Changes cards that are already in the gallery, two ways:
//   - find a post and change it (the same form as an upload's Change…);
//   - load a changes file: { kind: "wizascript-gallery-changes", format: 1, title,
//     posts: [{ id, parts: [null | { was, type, ...changes }] }] }. was / type say which
//     card the change is for: if that place holds another card now, it's left alone.
// Pictures in a change are PNG data URLs. A card that was only a picture becomes a
// normal card once it gets art, so it can also go in the Boss pool.
// Nobody is told unless a reason is written.

import { h, button } from "./dom.js";
import { tile, fitText } from "./render.js";
import { getKept, reviewEdit, reviewRemove } from "./api.js";
import { removeButton } from "./browse.js";

export const EDIT_POSTS_CSS = `
.wz-gl-ep { display: flex; flex-direction: column; gap: 10px; }
.wz-gl-ep-cards { display: flex; flex-wrap: wrap; gap: 8px; }
.wz-gl-ep-box { max-height: 520px; overflow: auto; border: 1px solid #333; padding: 8px; }
.wz-gl-ep input[type=text].find { width: 220px; }
`;
const KIND = "wizascript-gallery-changes";
const MAX_POSTS = 10, MAX_PICS = 36, MAX_BYTES = 1.4 * 1024 * 1024; // per request
const SHOWN = 12;
const same = (a, b) => String(a || "").trim().toLowerCase() === String(b || "").trim().toLowerCase();
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

// The card with a change on it, as the gallery will draw it.
export function changed(c, e) {
  if (!e) return c;
  const { was, type, ...rest } = e;
  const out = { ...c, ...rest };
  if (e.art || (e.picture === null && c.type === "Enchantment")) delete out.picture;
  return out;
}

// A changes file + the gallery as it is → { title, posts: [{ post, parts }], cards, skipped: [text], already }
export function readChanges(text, approved) {
  let f = null;
  try { f = JSON.parse(text); } catch (e) { /* below */ }
  if (!f || f.kind !== KIND || !Array.isArray(f.posts)) throw new Error("That isn't a gallery changes file.");
  if (f.format !== 1) throw new Error("That file is for a newer version of Wizascript.");
  const byId = new Map(approved.map((p) => [p.id, p]));
  const out = { title: String(f.title || ""), posts: [], cards: 0, skipped: [], already: 0 };
  for (const x of f.posts) {
    const post = byId.get(x.id);
    if (!post) { out.skipped.push(`#${x.id} isn't in the gallery any more.`); continue; }
    const parts = (x.parts || []).map((e, i) => {
      if (!e) return null;
      const c = post.parts[i];
      if (!c || c.type !== e.type || !(same(c.name, e.was) || same(c.name, e.name))) { out.skipped.push(`#${x.id} card ${i + 1} isn't "${e.was}" any more.`); return null; }
      // Applied before: its text is there and it's no picture any more.
      if (!c.picture && (c.desc || "") === (e.desc ?? c.desc ?? "") && same(c.name, e.name ?? c.name)) { out.already++; return null; }
      out.cards++;
      return e;
    });
    if (parts.some(Boolean)) out.posts.push({ post, parts });
  }
  return out;
}

const bytes = (parts) => JSON.stringify(parts).length;
const pics = (parts) => parts.reduce((n, e) => n + (e ? [e.art, e.picture, ...(e.tribes || []).map((t) => t.icon)].filter((v) => typeof v === "string" && v.startsWith("data:")).length : 0), 0);
export function batches(posts) {
  const out = [];
  let cur = [], n = 0, b = 0;
  for (const p of posts) {
    const pn = pics(p.parts), pb = bytes(p.parts);
    if (cur.length && (cur.length >= MAX_POSTS || n + pn > MAX_PICS || b + pb > MAX_BYTES)) { out.push(cur); cur = []; n = 0; b = 0; }
    cur.push(p); n += pn; b += pb;
  }
  if (cur.length) out.push(cur);
  return out;
}

export function createEditPosts(ctx) {
  // ctx: { adminKey(), approved(), ensureGallery(), changedGallery(), render(), say(text), errText(e),
  //        editBox(ed, post, opts), editsFrom(ed, post), editedPart(card, edit) }
  const st = { find: "", only: false, file: null, busy: "", edit: {}, reason: {}, kept: null };
  // What was just changed: GitHub hands out the old list for a few minutes, so it's put on top of it until then.
  const sent = new Map(); // post id -> { parts, at }
  const keep = (id, parts) => sent.set(id, { at: Date.now(), parts: parts.map((e, i) => (e ? { ...((sent.get(id) || { parts: [] }).parts[i] || {}), ...e } : (sent.get(id) || { parts: [] }).parts[i] || null)) });
  function fresh(approved) {
    for (const [id, x] of sent) if (Date.now() - x.at > 15 * 60e3) sent.delete(id);
    if (!sent.size) return approved;
    return approved.map((p) => (sent.has(p.id) ? { ...p, parts: p.parts.map((c, i) => changed(c, sent.get(p.id).parts[i])) } : p));
  }
  const why = (e) => (e && (e.code === "not_found" || e.status === 404 && !e.code) ? "the gallery server needs its update first (Worker 1.21)" : ctx.errText(e));

  async function send(posts) {
    const r = await reviewEdit(ctx.adminKey(), posts);
    if (!r) throw Object.assign(new Error("old server"), { code: "not_found" });
    return r;
  }
  async function applyFile() {
    const f = st.file;
    if (!f || st.busy) return;
    const groups = batches(f.posts);
    let done = 0;
    try {
      for (const g of groups) {
        st.busy = `Changing cards… ${done} of ${f.cards}`;
        ctx.render();
        await send(g.map((p) => ({ id: p.post.id, edits: { parts: p.parts.map((e) => { if (!e) return null; const { was, type, ...x } = e; return x; }) } })));
        for (const p of g) keep(p.post.id, p.parts);
        done += g.reduce((n, p) => n + p.parts.filter(Boolean).length, 0);
        f.posts = f.posts.filter((p) => !g.includes(p)); // sent: a retry goes on from here
      }
      st.file = null;
      ctx.say(`Changed ${plural(done, "card")}. The gallery can take a few minutes to show it everywhere.`);
    } catch (e) {
      f.cards = f.posts.reduce((n, p) => n + p.parts.filter(Boolean).length, 0);
      ctx.say(`${done ? `Changed ${plural(done, "card")}, then it stopped` : "Nothing was changed"}: ${why(e)}.`);
    }
    st.busy = "";
    if (done) ctx.changedGallery();
    ctx.render();
  }
  async function save(post) {
    const edits = ctx.editsFrom(st.edit[post.id], post);
    if (!edits || st.busy) return;
    st.busy = "Saving…";
    ctx.render();
    try {
      await send([{ id: post.id, edits, reason: st.reason[post.id] || "" }]);
      keep(post.id, edits.parts || []);
      delete st.edit[post.id]; delete st.reason[post.id];
      ctx.say(`Changed "${post.title}". The gallery can take a few minutes to show it everywhere.`);
      ctx.changedGallery();
    } catch (e) { ctx.say(`Couldn't change it: ${why(e)}.`); }
    st.busy = "";
    ctx.render();
  }
  function load(file) {
    const fr = new FileReader();
    fr.onload = () => {
      try {
        st.file = readChanges(String(fr.result), ctx.approved());
        ctx.say("");
      } catch (e) { st.file = null; ctx.say(e.message); }
      ctx.render();
    };
    fr.readAsText(file);
  }

  function fileView() {
    const f = st.file;
    if (!f) return null;
    const go = button(st.busy || `Change ${plural(f.cards, "card")}`, applyFile, { primary: true, title: "Write these changes to the gallery" });
    go.disabled = !!st.busy || !f.cards;
    return h("div", { class: "wz-gl-revpost" },
      h("div", {}, h("b", { text: f.title || "Changes" }), h("span", { class: "dim", text: ` · ${plural(f.cards, "card")} in ${plural(f.posts.length, "post")}${f.already ? ` · ${f.already} already changed` : ""}` })),
      f.skipped.length ? h("div", { class: "wz-gl-issues", text: `Left alone: ${f.skipped.join(" ")}` }) : null,
      f.posts.length ? h("p", { class: "wz-gl-note", text: "How they'll look:" }) : null,
      f.posts.length ? h("div", { class: "wz-gl-ep-box wz-gl-ep-cards" }, f.posts.map(({ post, parts }) => {
        const all = post.parts.map((c, i) => changed(c, parts[i]));
        return parts.map((e, i) => (e ? h("div", { class: "wz-gl-zoom", title: `#${post.id} by ${post.author}` }, tile(all[i], all)) : null));
      })) : null,
      h("div", { class: "wz-gl-bar" }, go, button("Cancel", () => { st.file = null; ctx.render(); })));
  }
  // Posts their author deleted, whose cards players may have added (Worker 1.32): only the owner can end that.
  function keptView() {
    if (!st.kept) { st.kept = []; getKept().then((x) => { st.kept = x; if (x.length) ctx.render(); }, () => {}); }
    if (!st.kept.length) return null;
    const gone = async (post) => { try { await reviewRemove(ctx.adminKey(), post.id); st.kept = st.kept.filter((p) => p !== post); ctx.say(`Nobody can use "${post.title}" any more.`); } catch (e) { ctx.say(`Couldn't remove it: ${why(e)}.`); } ctx.render(); };
    return h("div", {}, h("p", { class: "wz-gl-note", text: "Deleted by their author. Players who added them can still use them:" }), st.kept.map((p) => h("div", { class: "wz-gl-bar" }, h("b", { text: p.title }), h("span", { class: "dim", text: `#${p.id} · ${p.parts.map((c) => c.name).join(", ")}` }),
      removeButton({}, p, { label: "Take down", confirm: "For everyone?", title: "Nobody can use these cards any more", run: gone }))));
  }
  const blankEdit = (post) => { st.edit[post.id] = { parts: post.parts.map(() => ({})), title: "" }; ctx.render(); };
  function postView(post) {
    const ed = st.edit[post.id];
    const saveBtn = ed ? button(st.busy || "Save changes", () => save(post), { primary: true }) : null;
    const cards = h("div", { class: "wz-gl-ep-cards" });
    const live = () => {
      if (ed) { saveBtn.disabled = !!st.busy || !ctx.editsFrom(ed, post); return; }
      const now = post.parts;
      cards.replaceChildren(...now.map((c) => h("div", { class: "wz-gl-zoom" }, tile(c, now)))); requestAnimationFrame(() => fitText(cards));
    };
    live();
    return h("div", { class: "wz-gl-revpost" },
      h("div", { class: "wz-gl-revmeta" }, h("b", { text: post.title || "(no name)" }), h("span", { class: "dim", text: ` · by ${post.author} · #${post.id}` })),
      ed ? null : cards,
      ed ? ctx.editBox(ed, post, { artOnly: true, live, reset: () => blankEdit(post), close: () => { delete st.edit[post.id]; ctx.render(); }, note: "Click any part of a card to change it. The author only gets a note if you write a reason." }) : null,
      ed ? null : ctx.play.row(post),
      h("div", { class: "wz-gl-bar wz-gl-revactions" },
        ed ? [saveBtn, button("Cancel", () => { delete st.edit[post.id]; ctx.render(); }),
          h("input", { type: "text", placeholder: "Reason (optional; sent to the author as a note)", maxLength: 300, value: st.reason[post.id] || "", oninput: (e) => { st.reason[post.id] = e.target.value; } })]
          : button("Change…", () => { st.edit[post.id] = { parts: post.parts.map(() => ({})), title: "" }; ctx.render(); })));
  }

  function view() {
    ctx.ensureGallery();
    const posts = ctx.approved();
    const cards = posts.flatMap((p) => p.parts || []);
    const flat = cards.filter((c) => c.picture).length;
    const q = st.find.trim().toLowerCase();
    const hit = posts.filter((p) => st.edit[p.id] || ((q || st.only)
      && (!st.only || p.parts.some((c) => c.picture))
      && (!q || p.id === q || `${p.title} ${p.author} ${p.parts.map((c) => `${c.name} ${c.desc || ""}`).join(" ")}`.toLowerCase().includes(q))));
    const pick = h("input", { type: "file", accept: ".json,application/json", style: { display: "none" }, onchange: (e) => { if (e.target.files[0]) load(e.target.files[0]); e.target.value = ""; } });
    const find = h("input", { type: "text", class: "find", placeholder: "Search name, author, text", value: st.find, onkeydown: (e) => { if (e.key === "Enter") { st.find = e.target.value; ctx.render(); } } });
    return h("div", { class: "wz-gl-ep" },
      h("p", { class: "wz-gl-note", text: `${plural(cards.length, "card")} in the gallery, ${flat ? `${flat} of them only a picture (no text or stats to read)` : "all with their text and stats"}.` }),
      h("div", { class: "wz-gl-bar" }, find, button("Search", () => { st.find = find.value; ctx.render(); }),
        button(`Picture only (${flat})`, () => { st.only = !st.only; st.find = find.value; ctx.render(); }, { primary: st.only }),
        h("span", { class: "wz-gl-grow" }), pick, button("Load a changes file…", () => pick.click(), { title: "Change many cards at once from a file" })),
      fileView(),
      keptView(),
      hit.slice(0, SHOWN).map(postView),
      hit.length > SHOWN ? h("p", { class: "wz-gl-note", text: `…and ${hit.length - SHOWN} more. Search to narrow it down.` }) : null,
      (q || st.only) && !hit.length ? h("p", { class: "wz-gl-note", text: "Nothing found." }) : null);
  }
  return { view, fresh, keep };
}

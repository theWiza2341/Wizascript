// packages/card-maker/gallery/own-edits.js
//
// Edit post (1.10.0, Worker 1.30 src/changes.js): authors change their own posts, the owner accepts it or not.
//   - Browse: ✎ on your own posts opens its cards, to change on the cards themselves (card-editor.js).
//   - Review → Post edits (owner): the card now and the card after, side by side, to accept, adjust or refuse.
//   - Submit: "Edit card" does the same for a card in the draft.
// Until it's accepted the post stays as it is, with its votes.

import { h, button } from "./dom.js";
import { tile, fitText, CARD_FONT } from "./render.js";
import { canHaveTheme } from "../../deltacards/theme.js";
import { ownEditGet, ownEditSend, ownEditCancel, reviewChange, reviewChangeDecide, getBossRegistry, bossSig } from "./api.js";

export const OWN_EDITS_CSS = `
.wz-gl-thbox.wide { --wz-gl-z: .85; width: max-content; min-width: min(480px, 94vw); max-width: min(900px, 94vw); box-sizing: border-box; font-family: ${CARD_FONT}; }
.wz-gl-thbox.wide .wz-gl-edit { border: 0; margin: 0; padding: 6px 0 0; text-align: center; }
.wz-gl-thbox.wide .wz-gl-revactions { display: flex; gap: 6px; }
.wz-gl-thbox.wide .wz-gl-revactions input { background: #000; color: #fff; border: 1px solid #777; padding: 0 6px; font: 12px ${CARD_FONT}; min-width: 0; }
.wz-gl-pair { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 8px 0; border-top: 1px solid #333; }
.wz-gl-pair .side { display: flex; flex-direction: column; gap: 3px; align-items: center; font-size: 12px; color: #aaa; }
.wz-gl-pair .arrow { font-size: 22px; color: #888; }
.wz-gl-pair .what { flex: 1 1 220px; font-size: 13px; }
.wz-gl-pair .what del { color: #ff9c9c; text-decoration: none; }
.wz-gl-pair .what ins { color: #9cff9c; text-decoration: none; }
.wz-gl-pair .what div { overflow-wrap: anywhere; white-space: pre-wrap; }
.wz-gl-blockwarn { color: #ffd84a; }
`;
const LABEL = { name: "Name", desc: "Text", cost: "Cost", atk: "ATK", hp: "HP", rarity: "Rarity", soul: "Soul" };
const blank = (post) => ({ parts: post.parts.map(() => ({})), title: "" });
const toForm = (post, edits) => ({ parts: post.parts.map((_, i) => ({ ...((edits.parts || [])[i] || {}) })), title: edits.title || "" });

// keep(): there's something to lose, so only its own buttons close it (a click next to a card just ends the typing)
function dialog(title, onClose, keep = () => false) {
  const box = h("div", { class: "wz-gl-thbox wide", role: "dialog", "aria-label": title });
  const back = h("div", { class: "wz-gl-thback" }, box); let from = null;
  const esc = (e) => { if (e.key === "Escape" && !keep()) close(); };
  const close = () => { document.removeEventListener("keydown", esc); back.remove(); if (onClose) onClose(); };
  document.addEventListener("keydown", esc); // (when nothing in it has the focus)
  // (only a press that starts and ends outside closes it: selecting text can end outside)
  back.addEventListener("mousedown", (e) => { from = e.target; }); back.addEventListener("click", (e) => { if (e.target === back && from === back && !keep()) close(); });
  for (const ev of ["keydown", "keyup", "keypress"]) back.addEventListener(ev, (x) => { if (ev === "keydown") esc(x); x.stopPropagation(); });
  document.body.appendChild(back);
  return { box, close };
}

export function createOwnEdits(ctx) {
  // ctx: { acct, adminKey(), isOwner(), render(), say(text), errText(e), editBox, editsFrom, editedPart, onCards, changedGallery(), accepted(id, parts), noteOn(post) }
  const mine = (id) => (ctx.acct.changes || []).find((c) => c.post === id) || null;

  // ---- Browse: your own post ----
  function ownButton(e) {
    if (!ctx.acct.changes || !e.mine || e.status !== "approved") return null;
    const c = mine(e.id);
    return h("button", { type: "button", class: `wz-nt-btn wz-gl-ownedit${c ? " unread" : ""}`, text: "✎",
      title: !c ? "Edit this post" : c.status === "pending" ? "Your edit is waiting for approval" : "Your edit wasn't accepted", onclick: () => ownBox(e) });
  }
  async function ownBox(e) {
    const { box, close } = dialog("Edit post", null, () => !!ctx.editsFrom(ed, post)); const post = { ...e, title: e.title || e.parts[0].name };
    let ed = blank(post), note = "", problem = "", working = "";
    const run = async (text, f) => { working = text; problem = ""; draw(); try { await f(); } catch (err) { problem = ctx.errText(err); } working = ""; if (box.isConnected) draw(); };
    const got = (r) => { if (r && r.changes) ctx.acct.changes = r.changes; ctx.render(); };
    function draw() {
      const c = mine(e.id), waiting = c && c.status === "pending", at = box.scrollTop;
      const send = button(working || (waiting ? "Send again" : "Send for approval"), () => run("Sending…", async () => { got(await ownEditSend(e.id, ctx.editsFrom(ed, post), note)); ctx.say(`Sent your edit of "${post.title}". It shows once it's accepted.`); close(); }), { primary: true });
      const live = () => { send.disabled = !!working || !ctx.editsFrom(ed, post); };
      live();
      box.replaceChildren(...[
        h("div", { class: "wz-gl-bar" }, h("b", { text: `Edit: ${post.title}` }), h("span", { class: "wz-gl-grow" }), button("Close", close)),
        c && !waiting ? h("div", { class: "wz-gl-issues", text: `Your last edit wasn't accepted${c.reason ? `: ${c.reason}` : "."}` }) : null,
        c ? h("div", { class: "wz-gl-bar" }, waiting ? h("span", { class: "wait", text: `Waiting for approval: ${c.what}` }) : null,
          button(waiting ? "Take it back" : "Clear", () => run("Removing…", async () => { got(await ownEditCancel(e.id)); ed = blank(post); note = ""; }), { title: waiting ? "Keep the post as it is" : "Clear this message" })) : null,
        problem ? h("div", { class: "wz-gl-issues", text: problem }) : null,
        ctx.editBox(ed, post, { artOnly: true, live, zoom: e.parts.length > 3 ? 1.15 : 1.5, note: "Click any part of a card to change it. Your edit is checked first: until then the post stays as it is, and it keeps its votes.", reset: () => { ed = blank(post); draw(); }, close: false }),
        h("div", { class: "wz-gl-bar wz-gl-revactions", style: { marginTop: "8px" } }, send,
          h("input", { type: "text", maxLength: 300, placeholder: "What did you change, and why? (optional)", value: note, oninput: (x) => { note = x.target.value; } }))].filter(Boolean));
      if (working) box.querySelectorAll("button, input, textarea, select").forEach((b) => { b.disabled = true; });
      box.scrollTop = at; requestAnimationFrame(() => fitText(box));
    }
    draw(); box.querySelector("button").focus();
    const c = mine(e.id);
    if (c && c.status === "pending") run("Loading…", async () => { const r = await ownEditGet(e.id); ed = toForm(post, r.edits); note = r.note; });
  }

  // ---- Submit: a card in the draft ----
  function draftCard(p, parts, done) {
    const { box, close } = dialog("Edit card", done), was = { ...p }, i = parts.indexOf(p), post = { parts: parts.map((x) => (x === p ? was : x)) }, ed = blank(post);
    const live = () => { for (const k of ["name", "desc", "cost", "atk", "hp", "rarity", "soul", "art"]) p[k] = k in ed.parts[i] ? ed.parts[i][k] : was[k]; p.rarityIcon = ed.parts[i].rarity ? null : was.rarityIcon; if (was.theme) p.theme = canHaveTheme(p.type, p.rarity) ? was.theme : null; };
    box.append(h("div", { class: "wz-gl-bar" }, h("b", { text: "Edit card" }), h("span", { class: "wz-gl-grow" }), button("Done", close, { primary: true })),
      h("div", { class: "wz-gl-edit" }, h("div", { class: "wz-gl-note", text: "Click any part of the card to change it." }), h("div", { class: "wz-gl-oncards" }, ctx.onCards(ed, post, { artOnly: true, live, zoom: 1.5 })[i])));
    box.querySelector("button").focus();
  }

  // ---- Review → Post edits ----
  let list = []; const got = {}, busy = {}, reason = {}, adjust = {}; let blocks = null;
  const loadBlocks = () => { if (!blocks) { blocks = new Set(); getBossRegistry().then((r) => { blocks = new Set(r.cards.map((c) => c.key)); ctx.render(); }, () => {}); } };
  function load(x) {
    if (got[x.id] && got[x.id].at === x.at) return;
    got[x.id] = { at: x.at };
    reviewChange(ctx.adminKey(), x.id).then((r) => { got[x.id] = { at: x.at, r }; if (r.at !== x.at) x.at = got[x.id].at = r.at; return Promise.all(r.post.parts.map(async (c, i) => (r.edits.parts[i] && (await bossSig(c)) !== (await bossSig(ctx.editedPart(c, r.edits.parts[i])))))); })
      .then((s) => { got[x.id].sigs = s; ctx.render(); }, (e) => { got[x.id].error = ctx.errText(e); ctx.render(); });
  }
  async function act(x, approve) {
    const { r } = got[x.id]; const own = approve && adjust[x.id] ? ctx.editsFrom(adjust[x.id], r.post) : null;
    if (approve && adjust[x.id] && !own) return ctx.say("Nothing is different from the post any more. Press Don't accept instead.");
    busy[x.id] = approve ? "Accepting…" : "Refusing…"; ctx.render();
    try {
      await reviewChangeDecide(ctx.adminKey(), x.id, approve, r.at, reason[x.id], own && JSON.stringify(own) !== JSON.stringify(ctx.editsFrom(toForm(r.post, r.edits), r.post)) ? own : null);
      if (approve) ctx.accepted(x.id, (own || r.edits).parts || []);
      list = list.filter((y) => y !== x); delete got[x.id]; delete adjust[x.id]; delete reason[x.id];
      ctx.say(approve ? `Changed "${x.title}". The gallery can take a few minutes to show it everywhere.` : `"${x.title}" stays as it was.`);
      if (approve) ctx.changedGallery();
    } catch (e) { if (e.code === "changed") { delete got[x.id]; delete adjust[x.id]; } ctx.say(`Couldn't do that: ${ctx.errText(e)}`); }
    delete busy[x.id]; ctx.render();
  }
  const diff = (a, b) => Object.keys(LABEL).filter((k) => (a[k] ?? "") !== (b[k] ?? "")).map((k) => h("div", {}, h("b", { text: `${LABEL[k]}: ` }), h("del", { text: String(a[k] ?? "") || "(none)" }), " → ", h("ins", { text: String(b[k] ?? "") || "(none)" })));
  function one(x) {
    load(x); const g = got[x.id] || {}; const { r } = g;
    const head = h("div", { class: "wz-gl-revmeta" }, h("b", { text: x.title }), h("span", { class: "dim", text: ` · by ${x.author} · #${x.id} · ${new Date(x.at).toLocaleString()} · changes: ${x.what}` }));
    if (!r) return h("div", { class: "wz-gl-revpost" }, head, h("p", { class: "wz-gl-note", text: g.error ? `Couldn't load it: ${g.error}` : "Loading…" }));
    const ed = adjust[x.id];
    const pairs = h("div", {});
    const accept = button("", () => act(x, true), { primary: true }), refuse = button("Don't accept", () => act(x, false), { title: "The post stays as it was" });
    accept.textContent = busy[x.id] || (ed ? "Accept my version" : "Accept");
    const edits = () => (ed ? ctx.editsFrom(ed, r.post) || { parts: [] } : r.edits), title = h("div", {}), whats = r.post.parts.map(() => h("div", { class: "what" }));
    // While you adjust it, "After" is the card itself, to change; only what's written next to it is drawn again.
    const live = () => {
      const now = edits();
      title.replaceChildren(...(now.title && now.title !== r.post.title && r.post.kind === "set" ? [h("div", { class: "wz-gl-pair" }, h("div", { class: "what" }, h("b", { text: "Set name: " }), h("del", { text: r.post.title }), " → ", h("ins", { text: now.title })))] : []));
      r.post.parts.forEach((c, i) => whats[i].replaceChildren(...(!now.parts[i] ? [h("span", { class: "dim", text: "No change" })] : [...diff(c, ctx.editedPart(c, now.parts[i])), now.parts[i].art ? h("div", {}, h("b", { text: "New art" })) : null,
        c.dc && c.dc.id && (now.parts[i].desc !== undefined) ? h("div", { class: "wz-gl-blockwarn", text: "⚠ This card is played with its own blocks. A new text doesn't change what it does." }) : blocks && blocks.has(`${x.id}:${i}`) && (ed || (g.sigs && g.sigs[i])) ? h("div", { class: "wz-gl-blockwarn", text: "⚠ This card is played in matches. Its name, text and numbers change there too. What it does only changes when it's made again." }) : null].filter(Boolean))));
    };
    const draw = () => {
      const now = edits(), after = r.post.parts.map((c, i) => ctx.editedPart(c, now.parts[i])), cards = ed ? ctx.onCards(ed, r.post, { artOnly: true, live, zoom: 1.1 }) : after.map((c) => h("div", { class: "wz-gl-zoom" }, tile(c, after)));
      pairs.replaceChildren(title, ...r.post.parts.map((c, i) => (!ed && !now.parts[i] ? null : h("div", { class: "wz-gl-pair" },
        h("div", { class: "side" }, h("div", { class: "wz-gl-zoom" }, tile(c, r.post.parts)), "Now"), h("span", { class: "arrow", text: "→" }),
        h("div", { class: "side" }, cards[i], ed ? "After (click it to change it)" : "After"), whats[i]))).filter(Boolean));
      live(); requestAnimationFrame(() => fitText(pairs));
    };
    draw(); accept.disabled = refuse.disabled = !!busy[x.id];
    return h("div", { class: "wz-gl-revpost" }, head, r.note ? h("p", { class: "wz-gl-note", text: `${x.author} says: ${r.note}` }) : null,
      r.stale ? h("p", { class: "wz-gl-note", text: "You changed this post after they sent this. Only what they changed is replaced." }) : null, pairs,
      ed ? ctx.editBox(ed, r.post, { cards: false, live, note: "Your version of their edit. They get a note saying what changed.", reset: () => { adjust[x.id] = toForm(r.post, r.edits); ctx.render(); }, resetLabel: "Back to theirs", close: () => { delete adjust[x.id]; ctx.render(); } }) : null,
      h("div", { class: "wz-gl-bar wz-gl-revactions" }, accept, refuse,
        h("input", { type: "text", maxLength: 300, placeholder: "Reason (optional; sent to them as a note)", value: reason[x.id] || "", oninput: (e) => { reason[x.id] = e.target.value; } }),
        button("Note…", () => ctx.noteOn({ id: x.id, title: x.title }), { title: "Ask the author something before deciding" }),
        ed ? null : button("Adjust…", () => { adjust[x.id] = toForm(r.post, r.edits); ctx.render(); }, { title: "Change their edit before accepting it" })));
  }
  function view(refresh) {
    loadBlocks();
    return h("div", {}, h("div", { class: "wz-gl-bar" }, h("b", { text: `${list.length} edit${list.length === 1 ? "" : "s"} waiting` }), h("span", { class: "wz-gl-grow" }), button("↻ Refresh", refresh)),
      h("p", { class: "wz-gl-note", text: "Edits authors want on posts that are in the gallery. Nothing changes until you accept." }),
      h("div", { class: "wz-gl-revposts" }, list.map(one)));
  }
  return { ownButton, draftCard, view, count: () => list.length, setWaiting(l) { list = Array.isArray(l) ? l : []; } };
}

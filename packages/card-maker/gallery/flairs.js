// packages/card-maker/gallery/flairs.js (1.10.0, Worker 1.35)
//
// Flairs: why you voted the way you did. After a vote six of them show over the card; pick up to 3, or none (the vote
// counts either way). A vote that changes sides or is taken back loses them, and your own posts have none.
// The post's author, reviewers and the owner have an icon next to the score: the 3 most picked of each side, never who.
//
// The keys are the server's (src/flairs.js there): a new one goes there first.
import { h } from "./dom.js";
import { postFlairs } from "./api.js";

export const FLAIR_MAX = 3;
export const FLAIRS = {
  up: [["fun", "Looks fun"], ["flavor", "Great flavor"], ["balanced", "Well balanced"], ["fresh", "Fresh idea"], ["combos", "Opens combos"], ["design", "Good design"]],
  down: [["unfun", "Unfun to face"], ["offtheme", "Off-theme"], ["strong", "Too strong"], ["weak", "Too weak"], ["confusing", "Confusing"], ["similar", "Too similar"]]
};
const NAMES = new Map([...FLAIRS.up, ...FLAIRS.down]);

export const FLAIR_CSS = `
.wz-gl-flbtn { background: none; border: 0; padding: 0 2px; height: 16px; line-height: 0; color: #777; cursor: pointer; }
.wz-gl-flbtn:hover { color: #fff; }
.wz-gl-flbtn.on { color: var(--wz-gl-accent); }
.wz-gl-flbtn svg { width: 13px; height: 13px; fill: currentColor; vertical-align: top; margin-top: 1px; }
.wz-gl-flair { position: absolute; left: 50%; bottom: 24px; transform: translateX(-50%); z-index: 5; box-sizing: border-box; width: 226px; background: #000; border: 2px solid #fff; padding: 7px 8px 8px; font: 12px/16px Arial, sans-serif; color: #ddd; text-align: left; cursor: default; }
/* over the cards next to it, also while this one is hovered (which makes a layer of its own) */
.wz-gl-item:has(> .wz-gl-flair) { z-index: 6; }
.wz-gl-flair .t { display: flex; justify-content: space-between; margin-bottom: 6px; color: #fff; }
.wz-gl-flair .t i { font-style: normal; color: #999; }
.wz-gl-flair .g { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
.wz-gl-flair .g button { background: #111; border: 1px solid #777; color: #ddd; padding: 4px 2px; font: 12px/15px Arial, sans-serif; cursor: pointer; white-space: nowrap; }
.wz-gl-flair .g button:hover:not(:disabled) { border-color: #fff; color: #fff; }
.wz-gl-flair .g button:disabled { opacity: .4; cursor: default; }
.wz-gl-flair.up .g button.on { background: #0f3a18; border-color: #3ee05a; color: #b9f5c3; }
.wz-gl-flair.down .g button.on { background: #431313; border-color: #ff4d4d; color: #f5b9b9; }
.wz-gl-flair .r { display: flex; justify-content: space-between; gap: 6px; }
.wz-gl-flair .c.up { color: #b9f5c3; } .wz-gl-flair .c.down { color: #f5b9b9; }
.wz-gl-flair .c b { display: block; font-weight: normal; color: #999; }
.wz-gl-flair .g.res { gap: 12px; }
`;

const NS = "http://www.w3.org/2000/svg";
function icon(d) { const s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path"); s.setAttribute("viewBox", "0 0 13 13"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", d); p.setAttribute("fill-rule", "evenodd"); s.append(p); return s; }
const TAG = "M1 1h5.5L12.5 7 7 12.5 1 6.5zM3.8 2.6a1.2 1.2 0 1 0 .01 0z", BARS = "M1 1.5h11v2.4H1zM1 5.3h7.5v2.4H1zM1 9.1h4.5v2.4H1z";

// ctx: { votes() { id: 1 | -1 }, flairs() { id: [key] }, set(id, v, keys), staffKey(): a reviewer's or the owner's key, or null,
//        render(), hideHover(), errText(e) }
export function createFlairs(ctx) {
  let open = null;                // { id, kind: "pick" | "why" }
  const results = new Map();      // post -> { at, data | error }
  const side = (id) => (ctx.votes()[id] === 1 ? "up" : ctx.votes()[id] === -1 ? "down" : null);
  const inside = (t) => t && t.closest && t.closest(".wz-gl-flair, .wz-gl-flbtn, .wz-gl-vote");
  const outside = (ev) => { const t = ev.composedPath ? ev.composedPath()[0] : ev.target; if (!inside(t)) close(true); };
  const esc = (ev) => { if (ev.key === "Escape" && open) { ev.stopPropagation(); close(true); } };
  function show(id, kind) {
    open = { id, kind }; ctx.hideHover();
    document.addEventListener("pointerdown", outside, true); document.addEventListener("keydown", esc, true);
  }
  function close(redraw) {
    if (!open) return; open = null;
    document.removeEventListener("pointerdown", outside, true); document.removeEventListener("keydown", esc, true);
    if (redraw) document.querySelectorAll(".wz-gl-flair").forEach((x) => x.remove());   // (not a whole render: the click goes on to what it hit)
  }
  // It's wider than a small card: moved so that the list (which cuts off what sticks out) shows all of it.
  function fit(box) {
    queueMicrotask(() => {
      if (!box.isConnected) return; let c = box.parentElement;
      while (c && c !== document.body && getComputedStyle(c).overflowX === "visible") c = c.parentElement;
      const b = box.getBoundingClientRect(), o = (c || document.body).getBoundingClientRect(), scale = b.width / box.offsetWidth || 1;
      const left = Math.max(o.left, 0) + 2, right = Math.min(o.right, innerWidth) - 2, top = Math.max(o.top, 0) + 2;
      const x = b.left < left ? left - b.left : b.right > right ? right - b.right : 0, y = b.top < top ? top - b.top : 0;
      if (x || y) box.style.transform = `translate(calc(-50% + ${x / scale}px), ${y / scale}px)`;
    });
    return box;
  }
  const is = (e, kind) => !!open && open.id === e.id && open.kind === kind;
  const picks = (e) => e.status === "approved" && !e.mine && !!side(e.id);
  const sees = (e) => e.status === "approved" && (e.mine || !!ctx.staffKey());

  async function load(e) {
    const had = results.get(e.id); if (had && had.data && Date.now() - had.at < 30e3) return;
    try { results.set(e.id, { at: Date.now(), data: await postFlairs(e.id, e.mine ? null : ctx.staffKey()) }); } catch (x) { results.set(e.id, { at: 0, error: ctx.errText(x) }); }
    if (is(e, "why")) ctx.render();
  }

  function picker(e) {
    const s = side(e.id), mine = ctx.flairs()[e.id] || [];
    return h("div", { class: `wz-gl-flair ${s}`, role: "group", "aria-label": "Flairs" },
      h("div", { class: "t" }, h("span", { text: s === "up" ? "What do you like?" : "What's wrong with it?" }), h("i", { text: mine.length ? `${mine.length} of ${FLAIR_MAX}` : "optional" })),
      h("div", { class: "g" }, FLAIRS[s].map(([k, name]) => {
        const on = mine.includes(k);
        return h("button", { type: "button", class: on ? "on" : "", "aria-pressed": String(on), disabled: !on && mine.length >= FLAIR_MAX, text: name,
          onclick: () => { ctx.set(e.id, ctx.votes()[e.id], FLAIRS[s].map((x) => x[0]).filter((x) => (x === k ? !on : mine.includes(x)))); ctx.render(); } });
      })));
  }
  function why(e) {
    const r = results.get(e.id), d = r && r.data;
    const col = (s, title) => h("div", { class: `c ${s}` }, h("b", { text: title }), d[s].length ? d[s].map(([k, n]) => h("div", { class: "r" }, h("span", { text: NAMES.get(k) || k }), h("span", { text: String(n) }))) : h("div", { text: "-" }));
    return h("div", { class: "wz-gl-flair why", role: "group", "aria-label": "Why people voted" },
      h("div", { class: "t" }, h("span", { text: "Why people voted" })),
      d ? (d.up.length || d.down.length ? h("div", { class: "g res" }, col("up", "▲ Top 3"), col("down", "▼ Top 3")) : h("div", { text: "Nobody picked a flair yet." })) : h("div", { text: r ? r.error : "Loading…" }));
  }

  return {
    // After a click on ▲ or ▼: v is the vote now (0: taken back).
    voted(e, v) { close(false); if (v && !e.mine) show(e.id, "pick"); },
    closed: () => close(false),
    // In the votes row, right of the arrows.
    buttons(e) {
      const mine = ctx.flairs()[e.id] || [];
      const toggle = (kind) => () => { const was = is(e, kind); close(false); if (!was) { show(e.id, kind); if (kind === "why") load(e); } ctx.render(); };
      return [
        picks(e) ? h("button", { type: "button", class: `wz-gl-flbtn${mine.length ? " on" : ""}`, title: mine.length ? `Your flairs: ${mine.map((k) => NAMES.get(k) || k).join(", ")}` : "Say why you voted that way (optional)", "aria-label": "Your flairs", onclick: toggle("pick") }, icon(TAG)) : null,
        sees(e) ? h("button", { type: "button", class: "wz-gl-flbtn why", title: "Why people voted: the top 3 flairs of each side", "aria-label": "Why people voted", onclick: toggle("why") }, icon(BARS)) : null
      ];
    },
    box: (e) => (is(e, "pick") && picks(e) ? fit(picker(e)) : is(e, "why") && sees(e) ? fit(why(e)) : null)
  };
}

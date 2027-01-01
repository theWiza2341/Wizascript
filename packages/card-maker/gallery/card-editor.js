// packages/card-maker/gallery/card-editor.js
//
// Changing a card on the card itself (1.10.0), the way sernon158's UC Editor works: click its name, cost, text, ATK or HP
// and type right there; what you typed gets its look when you leave it. A small bubble next to the card holds what goes
// with that part: the soul with a spell's name, the marks for the text, the rarities, the picture. Our own code.
// Used by Edit post, Submit → Edit card, and the owner's Change… / Edit cards / Adjust….

import { h } from "./dom.js";
import { tile, fitText, formatText, rarityImage, rarityColor, isSwitchSoul, SPECIAL, CARD_FONT } from "./render.js";
import { unmarkedNames } from "./markup.js";

export const CARD_EDITOR_CSS = `
.wz-gl-oncards { display: flex; flex-wrap: wrap; justify-content: center; gap: 14px; padding: 8px 0; }
.wz-gl-oncard { flex: none; user-select: none; position: relative; }
.wz-gl-oncard .wz-gl-bg, .wz-gl-oncard .wz-gl-shade, .wz-gl-oncard .wz-gl-frame, .wz-gl-oncard i, .wz-gl-oncard .wz-gl-powers, .wz-gl-oncard .wz-gl-tribes, .wz-gl-oncard .wz-gl-theme { pointer-events: none; }
.wz-gl-oncard [data-spot] { cursor: text; }
.wz-gl-oncard [data-spot=art], .wz-gl-oncard [data-spot=rarity] { cursor: pointer; }
.wz-gl-oncard [data-spot]:hover, .wz-gl-oncard [data-spot]:focus-visible { outline: 1px solid rgba(255, 255, 255, .65); outline-offset: -1px; }
.wz-gl-oncard .wz-gl-rar[data-spot]:hover { outline: none; filter: drop-shadow(0 0 3px #fff); }
.wz-gl-oncard .wz-gl-noart { background: #000; color: #888; display: flex; align-items: center; justify-content: center; font-size: 11px; }
.wz-gl-oncard .t-enchant .wz-gl-noart { top: 54px; height: 18px; background: none; }
.wz-gl-oncard .wz-gl-plus { right: 10px; top: 56px; width: 18px; height: 18px; z-index: 7; border-radius: 9px; background: #999; border: 1px solid #fff; color: #fff; font: bold 15px/15px Arial, sans-serif; }
.wz-gl-oncard .wz-gl-plus:hover { filter: drop-shadow(0 0 4px #fff); }
.wz-gl-rarbox:empty:after { content: "?"; color: #888; font-size: 16px; }
.wz-gl-rarbox img { width: 24px; height: 24px; display: block; }
.wz-gl-bub [data-pick]:empty:after { content: attr(title); font-size: 9px; }
.wz-gl-oncard .wz-gl-text:empty, .wz-gl-oncard .wz-gl-dim { color: #777; }
.wz-gl-oncard .wz-gl-artname, .wz-gl-oncard .wz-gl-arttext { position: relative; }
.wz-gl-card .wz-gl-in, .wz-gl-artifact .wz-gl-in { position: absolute !important; inset: 0; width: 100% !important; height: 100% !important; box-sizing: border-box; margin: 0; padding: 0 4px; border: 1px solid #fff; border-radius: 0; outline: none; background: #000 !important; color: inherit; font: inherit; text-align: inherit; box-shadow: none; resize: none; user-select: text; -moz-appearance: textfield; appearance: textfield; }
.wz-gl-in::placeholder { color: inherit; opacity: .45; }
.wz-gl-in::-webkit-inner-spin-button, .wz-gl-in::-webkit-outer-spin-button { -webkit-appearance: none; margin: 0; }
.wz-gl-card textarea.wz-gl-in, .wz-gl-artifact textarea.wz-gl-in { border: 0; padding: 1px 3px; font-size: 12px; line-height: 1.4; white-space: pre-wrap; overflow: auto; }
.wz-gl-bub { position: fixed; z-index: 2147481100; box-sizing: border-box; max-width: min(290px, 94vw); background: #333; color: #fff; border-radius: 4px; padding: 7px 10px; font: 12px/1.45 ${CARD_FONT}; text-align: center; user-select: none; }
.wz-gl-bub:before { content: ""; position: absolute; border: 7px solid transparent; }
.wz-gl-bub.right:before { left: -14px; top: var(--arrow, 12px); border-right-color: #333; }
.wz-gl-bub.left:before { right: -14px; top: var(--arrow, 12px); border-left-color: #333; }
.wz-gl-bub hr { border: 0; border-top: 1px solid #ccc; margin: 6px 0; }
.wz-gl-bub .row { display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 6px; }
.wz-gl-bub .row + .row { margin-top: 5px; }
.wz-gl-bub .row img { position: static; width: 24px; height: 24px; image-rendering: pixelated; }
.wz-gl-bub [data-pick] { cursor: pointer; }
.wz-gl-bub [data-pick]:hover { filter: drop-shadow(0 0 2px #fff); }
.wz-gl-bub [data-pick].on { text-decoration: underline; }
.wz-gl-bub [data-pick].on img { filter: drop-shadow(0 0 5px yellow); }
.wz-gl-bub .how { display: grid; grid-template-columns: auto auto auto; gap: 5px 8px; text-align: left; justify-content: center; }
.wz-gl-bub .bad { color: #ffb4b4; }
.wz-gl-settitle { align-self: center; cursor: text; color: #ffd84a; font: 17px/24px ${CARD_FONT}; min-height: 24px; text-align: center; }
.wz-gl-settitle:hover { outline: 1px solid rgba(255, 255, 255, .5); }
.wz-gl-settitle input { background: #000 !important; color: #ffd84a !important; border: 1px solid #fff; font: inherit; text-align: center; width: 320px; max-width: 80vw; height: 24px; box-sizing: border-box; }
`;
const SOULS = ["KINDNESS", "DETERMINATION", "PATIENCE", "BRAVERY", "INTEGRITY", "PERSEVERANCE", "JUSTICE", "SWITCH"];
const LEVELS = ["TOKEN", "BASE", "COMMON", "RARE", "EPIC", "LEGENDARY", "DETERMINATION"];
const SETS = ["BASE", "DELTARUNE", "UTY"];
const MAX_ART = 150 * 1024;
const CLASS = { name: ".wz-gl-name", cost: ".wz-gl-cost", atk: ".wz-gl-atk", hp: ".wz-gl-hp", desc: ".wz-gl-text", art: ".wz-gl-art", rarity: ".wz-gl-rar" };
const ARTIFACT = { name: ".wz-gl-artname", desc: ".wz-gl-arttext", art: ".wz-gl-icon", rarity: ".wz-gl-rarity" };
const LABEL = { name: "Name", cost: "Cost", atk: "ATK", hp: "HP", desc: "Text", art: "Art", rarity: "Rarity" };
const switchName = () => h("b", { class: "wz-gl-switch", text: "SWITCH" });

// ---- the bubble: one at a time, next to a card ----
let bub = null;
function hideBubble() { if (!bub) return; clearInterval(bub.watch); removeEventListener("scroll", bub.place, true); removeEventListener("resize", bub.place); bub.el.remove(); bub = null; }
function showBubble(owner, spot, near, content) {
  hideBubble();
  const el = h("div", { class: "wz-gl-bub", onmousedown: (e) => e.preventDefault() }, content); // (a click in it never takes the focus from the card)
  const place = () => {
    const card = owner.getBoundingClientRect(), at = near().getBoundingClientRect(), W = el.offsetWidth, H = el.offsetHeight;
    const mid = at.top + at.height / 2; let side = "right", x = card.right + 10, y = Math.max(6, Math.min(mid - 22, innerHeight - H - 6));
    if (x + W > innerWidth - 4) { side = "left"; x = card.left - W - 10; }
    if (x < 4) { side = "below"; x = Math.max(4, Math.min(card.left + card.width / 2 - W / 2, innerWidth - W - 4)); y = at.bottom + 8 + H > innerHeight ? Math.max(4, at.top - H - 8) : at.bottom + 8; }
    el.className = `wz-gl-bub ${side}`; el.style.left = `${x}px`; el.style.top = `${y}px`; el.style.setProperty("--arrow", `${Math.max(6, Math.min(mid - y - 7, H - 20))}px`);
  };
  document.body.appendChild(el); place();
  addEventListener("scroll", place, true); addEventListener("resize", place);
  bub = { el, spot, owner, place, watch: setInterval(() => { if (!owner.isConnected) hideBubble(); }, 300) };
  return el;
}

// The cards of a post, each to be changed on the card. ed: { title, parts: [{ changed fields }] }, filled in as you type.
// opts: editedPart(card, edit), live() (something changed: update what's around the cards), names() for the text's bubble,
//   artOnly (a picture-only card gets art and becomes a normal card, instead of a new picture), zoom
// -> [an element for each card]
export function cardEditors(ed, post, opts) {
  const now = (i) => opts.editedPart(post.parts[i], ed.parts[i]);
  const all = () => post.parts.map((_, i) => now(i));
  const list = post.parts.map((_, i) => one(i));
  function set(i, k, v) {
    const e = ed.parts[i], was = post.parts[i][k];
    if (v === was || ((v === null || v === "") && (was === undefined || was === null || was === ""))) delete e[k]; else e[k] = v;
    if (opts.live) opts.live();
  }
  function one(i) {
    const type = post.parts[i].type, el = h("div", { class: "wz-gl-oncard", style: { zoom: String(opts.zoom || 1.35) } });
    let active = null, timer = null, problem = "";
    const spot = (k) => el.querySelector(`[data-spot="${k}"]`);
    function draw() {
      const parts = all(), c = parts[i], t = tile(c, parts), isPic = !!c.picture;
      el.replaceChildren(t); el.querySelectorAll(".wz-gl-theme").forEach((x) => x.remove());
      const mark = (x, k) => { x.dataset.spot = k; x.tabIndex = 0; x.setAttribute("role", "button"); x.setAttribute("aria-label", `Change ${LABEL[k]}`); };
      if (isPic) return mark(t, "art");
      const map = type === "Artifact" ? ARTIFACT : CLASS;
      if (type !== "Artifact") {
        if (!c.art) t.append(h("div", { class: "wz-gl-art wz-gl-noart", text: "Click to add art" }));
        else if (type === "Enchantment") { t.append(h("div", { class: "wz-gl-plus", text: "+", "data-plus": "1" })); }
        // (its own box: the icon takes itself away when it doesn't load)
        if (type !== "Enchantment") { const img = t.querySelector(".wz-gl-rar"), r = h("div", { class: "wz-gl-rar wz-gl-rarbox" }); if (img) { img.className = ""; r.append(img); } t.append(r); }
      } else t.querySelector(".wz-gl-icon").style.visibility = "";
      for (const [k, css] of Object.entries(map)) {
        const x = k === "art" ? t.querySelector("[data-plus]") || t.querySelector(".wz-gl-noart") || t.querySelector(css) : t.querySelector(css);
        if (x && !(type === "Enchantment" && (k === "cost" || k === "rarity"))) mark(x, k);
      }
      if (!c.desc) { const d = spot("desc"); if (d) { d.classList.add("wz-gl-dim"); (d.firstElementChild || d).textContent = "Click to write its text"; } }
      requestAnimationFrame(() => fitText(el));
    }
    // ---- typing on the card ----
    function commit() {
      if (!active) return;
      active = null; hideBubble();
      // (the other cards may name this one)
      list.forEach((x) => { if (x === el || !x.querySelector(".wz-gl-in")) x.wzDraw(); });
    }
    function open(k) {
      const c = now(i); problem = "";
      if (k === "art") return choose();
      if (k === "rarity") return menu(k);
      const box = spot(k); if (!box) return;
      const before = ed.parts[i][k], num = k === "cost" || k === "atk" || k === "hp", has = k in ed.parts[i], base = num ? c[k] : null;
      const typed = (v) => {
        if (num) { const n = parseInt(v, 10); set(i, k, Number.isInteger(n) ? Math.max(0, Math.min(99, n)) : base); }
        else if (k === "name") set(i, k, v.trim() || (post.parts[i].name || ""));
        else set(i, k, v.trim());
      };
      const field = h(k === "desc" ? "textarea" : "input", { class: "wz-gl-in", "aria-label": LABEL[k], ...(num ? { type: "number", min: 0, max: 99, placeholder: String(c[k] ?? "") } : k === "name" ? { type: "text", maxLength: 40, value: c.name || "" } : { maxLength: 600, text: c.desc || "" }),
        oninput: () => { typed(field.value); if (k === "desc") textBubble(field); }, onblur: () => { if (active && active.field === field) commit(); },
        onkeydown: (e) => {
          e.stopPropagation();
          if (e.key === "Escape") { if (has) ed.parts[i][k] = before; else delete ed.parts[i][k]; if (opts.live) opts.live(); commit(); }
          else if (e.key === "Enter" && k !== "desc") { e.preventDefault(); commit(); }
          else if (e.key === "Tab") { const order = ["name", "cost", "desc", "atk", "hp"].filter(spot), to = order[order.indexOf(k) + (e.shiftKey ? -1 : 1)]; if (to) { e.preventDefault(); commit(); open(to); } }
        } });
      for (const ev of ["keyup", "keypress"]) field.addEventListener(ev, (e) => e.stopPropagation());
      if (k === "name" && c.type === "Spell") field.style.color = isSwitchSoul(c.soul) ? "#fff" : SPECIAL[c.soul] || "";
      if (!box.classList.contains("wz-gl-text")) box.style.fontSize = k === "name" ? "12px" : ""; else box.style.fontSize = "12px";
      box.classList.remove("wz-gl-dim"); box.replaceChildren(field); box.removeAttribute("tabindex");
      active = { field, k }; field.focus();
      if (k === "name") { field.select(); if (c.type === "Spell") soulBubble(field); }
      if (k === "desc") { field.setSelectionRange(field.value.length, field.value.length); textBubble(field); if (opts.names) wait(field, 0); }
    }
    // (opened straight on Submit, the gallery's names are still on their way)
    const wait = (field, n) => { if (n < 9 && active && active.field === field) { if (opts.names().length) textBubble(field); else setTimeout(() => wait(field, n + 1), 700); } };
    function textBubble(field) {
      const auto = post.parts.filter((_, j) => j !== i).map((_, j) => now(j < i ? j : j + 1).name);
      const found = opts.names ? unmarkedNames(field.value, opts.names(), auto).slice(0, 8) : [];
      const how = (code, looks) => [h("span", { text: code }), "→", h("span", { html: formatText(looks || code) })];
      const put = (f) => {
        const [a, b] = f.underline ? ["_", "_"] : ["{", "}"], v = field.value;
        if (v.length + 2 > 600) return;
        field.value = v.slice(0, f.at) + a + f.text + b + v.slice(f.at + f.text.length); field.focus(); set(i, "desc", field.value.trim()); textBubble(field);
      };
      showBubble(el, "desc", () => field, [
        h("div", { text: "Information" }), h("hr"),
        found.length ? [h("div", { class: "row" }, "Mark as a name:", found.map((f) => h("span", { "data-pick": f.text, style: f.underline ? { textDecoration: "underline" } : { color: SPECIAL.PATIENCE }, text: f.text, title: f.underline ? `_${f.text}_` : `{${f.text}}`, onclick: () => put(f) }))), h("hr")] : null,
        h("div", { class: "how" }, how("{Card Name}"), how("_Quest Name_"), how("[[Left]] [[Right]]"), how("{red;text}"), how("\\Magic")), h("hr"),
        h("div", { html: formatText("Keywords, tribes, souls and stats get their look by themselves: Magic, Taunt, PATIENCE, DMG, +1/+1") })]);
    }
    function soulBubble(field) {
      const cur = () => String(now(i).soul || "").toUpperCase();
      const items = [["", h("span", { text: "NONE" })], ...SOULS.map((s) => [s, s === "SWITCH" ? switchName() : h("span", { style: { color: SPECIAL[s] }, text: s })])];
      const row = h("div", { class: "row" }, items.map(([s, x]) => h("span", { "data-pick": s || "NONE", class: cur() === s ? "on" : "", onclick: () => { set(i, "soul", s || null); field.style.color = s === "SWITCH" ? "#fff" : SPECIAL[s] || ""; field.focus(); soulBubble(field); } }, x)));
      showBubble(el, "name", () => field, [h("div", { text: "Choose a Soul:" }), h("hr"), row]);
    }
    // ---- rarity and picture: a bubble on hover or click ----
    function menu(k) {
      const c = now(i); if (bub && bub.owner === el && bub.spot === k && !problem) return;
      if (k === "rarity") {
        const cur = String(c.rarity || "").toUpperCase(), pick = (r) => { set(i, "rarity", r); hideBubble(); draw(); };
        const rows = type === "Artifact" ? [["COMMON", "RARE", "EPIC", "LEGENDARY"]] : SETS.map((s) => LEVELS.map((l) => `${s}_${l}`));
        showBubble(el, k, () => spot(k) || el, [h("div", { text: "Choose a Rarity:" }), h("hr"), rows.map((r) => h("div", { class: "row" }, r.map((x) => {
          const icon = type === "Artifact" ? h("span", { style: { color: rarityColor(x) }, text: x }) : rarityImage(x) || x;
          return h("span", { "data-pick": x, class: cur === x || (type === "Artifact" && cur.split("_").pop() === x) ? "on" : "", title: x.replace("_", " "), onclick: () => pick(x) }, icon);
        })))]);
      } else {
        const changed = ed.parts[i].art || ed.parts[i].picture;
        showBubble(el, k, () => spot(k) || el, [
          c.picture && opts.artOnly ? h("div", { text: "This one is only a picture. Click it to add its art, and it becomes a card you can change." }) : h("div", { text: c.picture ? "Click to change the picture" : type === "Artifact" ? "Click to change the icon" : "Click to change the art" }),
          h("div", { style: { color: "#bbb" }, text: `PNG, up to 150 KB${type === "Monster" || type === "Spell" ? ", 160x90" : ""}` }),
          problem ? h("div", { class: "bad", text: problem }) : null,
          changed ? [h("hr"), h("span", { "data-pick": "back", text: "Put the old one back", onclick: () => { delete ed.parts[i].art; delete ed.parts[i].picture; if (opts.live) opts.live(); hideBubble(); draw(); } })] : null]);
      }
    }
    function choose() {
      const input = h("input", { type: "file", accept: "image/png", style: { display: "none" }, onchange: async () => {
        const f = input.files[0]; input.remove(); if (!f) return;
        problem = f.type !== "image/png" ? "The picture must be a PNG." : f.size > MAX_ART ? "That picture is over 150 KB." : "";
        if (problem) return menu("art");
        const data = await new Promise((ok, no) => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.onerror = no; fr.readAsDataURL(f); });
        const flat = post.parts[i].picture && !opts.artOnly; delete ed.parts[i].art; delete ed.parts[i].picture;
        ed.parts[i][flat ? "picture" : "art"] = data; if (opts.live) opts.live(); hideBubble(); draw();
      } });
      document.body.append(input); input.click(); menu("art");
    }
    el.addEventListener("mousedown", (e) => {
      const s = e.target.closest("[data-spot]");
      if (e.button || !s || (active && active.field.contains(e.target))) return;
      e.preventDefault(); const k = s.dataset.spot; // (drawing the card again would drop a click in progress, so it starts here)
      if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
      commit(); open(k);
    });
    el.addEventListener("keydown", (e) => { const k = !active && e.target.dataset && e.target.dataset.spot; if (k && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(k); } });
    const away = () => { clearTimeout(timer); timer = setTimeout(() => { if (bub && bub.owner === el && !active && !bub.el.matches(":hover") && !el.querySelector(`[data-spot="${bub.spot}"]:hover`)) hideBubble(); else if (bub && bub.owner === el && !active) away(); }, 250); };
    el.addEventListener("mouseover", (e) => { const s = e.target.closest("[data-spot]"), k = s && s.dataset.spot; if ((k === "art" || k === "rarity") && !document.querySelector(".wz-gl-in")) { problem = ""; menu(k); away(); } });
    el.wzDraw = draw; draw();
    return el;
  }
  return list;
}

// A set's name, changed in place too.
export function setTitle(ed, post, live) {
  const el = h("div", { class: "wz-gl-settitle", title: "Click to change the set's name", tabIndex: 0 });
  const draw = () => { el.textContent = ed.title || post.title; };
  const open = () => {
    if (el.firstElementChild) return; const before = ed.title;
    const f = h("input", { type: "text", maxLength: 40, value: ed.title || post.title, "aria-label": "Set name", oninput: () => { const v = f.value.trim(); ed.title = v === post.title ? "" : v; live && live(); }, onblur: draw,
      onkeydown: (e) => { e.stopPropagation(); if (e.key === "Escape") { ed.title = before; live && live(); } if (e.key === "Escape" || e.key === "Enter") { e.preventDefault(); f.blur(); } } });
    el.replaceChildren(f); f.focus(); f.select();
  };
  el.addEventListener("click", open); el.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === el) { e.preventDefault(); open(); } });
  draw(); return el;
}

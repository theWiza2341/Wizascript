// packages/card-maker/gallery/share.js
//
// Sharing gallery cards (1.9.1). Right-click a card of an approved post: "Share card" (and, on a
// set, "Share set") copies a link. Pasted in Discord (or anywhere that shows link previews), it
// shows the card or set as a picture; clicked, it opens that post on the Card Gallery website.
// There's no discussion inside Wizascript on purpose (nothing to moderate): the talk happens
// wherever the link is posted.
//
// How the link works, without the gallery server:
//  - A GitHub Action in the Wizascript repo (tools/gallery-share/) opens the website's post view
//    (#post=<id> / #post=<id>-<n>, postView() below) for every approved post, saves a PNG of it,
//    and writes a tiny page with that PNG as its preview picture to the `gallery-share` branch,
//    which GitHub Pages serves at SHARE_BASE. New posts get theirs on the Action's next run.
//  - The page sends people on to the website's post view.
import { h } from "./dom.js";
import { tile, fitText, checkFrameImages } from "./render.js";
import { getIndex } from "./api.js";

export const SHARE_BASE = "https://thewiza2341.github.io/Wizascript/s/";
export const SHARE_RAW = "https://raw.githubusercontent.com/theWiza2341/Wizascript/gallery-share/";
export const SITE_URL = "https://thewiza2341.github.io/Wizascript-Gallery/";

const ID_RE = /^[0-9a-z]{3,8}$/;
// "abc" (the whole post) or "abc-2" (its 3rd card). A single card's post is just "abc".
export function shareSpec(e, n = null) {
  if (!e || !ID_RE.test(e.id || "")) return null;
  const multi = (e.parts || []).length > 1;
  return multi && n !== null ? `${e.id}-${n}` : e.id;
}
export const shareUrl = (spec) => `${SHARE_BASE}${spec}.html`;
export function parseSpec(spec) {
  const m = /^([0-9a-z]{3,8})(?:-(\d{1,2}))?$/.exec(spec || "");
  return m ? { id: m[1], n: m[2] === undefined ? null : Number(m[2]) } : null;
}

let styled = false;
function addStyle() {
  if (styled) return;
  styled = true;
  const s = document.createElement("style");
  s.textContent = `
.wz-sh-menu { position: fixed; z-index: 2147483000; min-width: 150px; background: #000; border: 2px solid #fff; padding: 3px 0; font: 14px/1.3 "DTM-Mono", "WZ DTM Mono", monospace; color: #fff; box-shadow: 0 2px 10px rgba(0,0,0,.6); }
.wz-sh-menu button { display: block; width: 100%; padding: 5px 12px; background: none; border: 0; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.wz-sh-menu button:hover, .wz-sh-menu button:focus { background: #333; outline: none; }
.wz-sh-menu .wz-sh-msg { padding: 5px 12px; color: #9f9; max-width: 260px; white-space: normal; }
.wz-sh-menu .wz-sh-msg.later { color: #ffd34d; }
.wz-pv { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.wz-pv-shot { display: inline-flex; flex-direction: column; align-items: center; gap: 8px; padding: 14px 16px 16px; background: #000; color: #fff; font-family: "DTM-Mono", "WZ DTM Mono", monospace; }
.wz-pv-title { font-size: 20px; text-align: center; max-width: 900px; }
.wz-pv-by { font-size: 13px; color: #aaa; }
.wz-pv-row { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; zoom: 1.5; max-width: 760px; }
.wz-pv-foot { display: flex; gap: 10px; }
.wz-pv-missing { color: #ccc; font-size: 15px; padding: 30px; }
`;
  document.head.appendChild(s);
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) { /* fall back */ }
  try {
    const ta = h("textarea", { style: { position: "fixed", left: "-9999px" } });
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  } catch (e) { return false; }
}

// Is the picture there yet? (raw.githubusercontent answers simple CORS GETs.)
async function ready(spec) {
  try {
    const r = await fetch(`${SHARE_RAW}img/${spec}.png`, { method: "GET", cache: "no-store" });
    return r.ok;
  } catch (e) { return null; }
}

let openMenu = null;
function closeMenu() { if (openMenu) { openMenu.remove(); openMenu = null; } }

function showMenu(x, y, items) {
  closeMenu();
  addStyle();
  const menu = h("div", { class: "wz-sh-menu", role: "menu" });
  const msg = (text, later) => {
    menu.replaceChildren(h("div", { class: `wz-sh-msg${later ? " later" : ""}`, text }));
    setTimeout(() => { if (openMenu === menu) closeMenu(); }, later ? 4500 : 1400);
  };
  for (const it of items) {
    menu.append(h("button", { type: "button", role: "menuitem", text: it.label, onclick: async (ev) => {
      ev.stopPropagation();
      const ok = await copy(shareUrl(it.spec));
      if (!ok) { msg(`Couldn't copy. The link: ${shareUrl(it.spec)}`, true); return; }
      const isReady = await ready(it.spec);
      msg(isReady === false ? "Link copied. Its picture shows up within about half an hour (new posts)." : "Link copied!", isReady === false);
    } }));
  }
  document.body.appendChild(menu);
  const r = menu.getBoundingClientRect();
  menu.style.left = `${Math.max(4, Math.min(x, innerWidth - r.width - 4))}px`;
  menu.style.top = `${Math.max(4, Math.min(y, innerHeight - r.height - 4))}px`;
  openMenu = menu;
  menu.querySelector("button").focus();
}
if (typeof document !== "undefined") {
  document.addEventListener("mousedown", (e) => { if (openMenu && !openMenu.contains(e.target)) closeMenu(); }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); }, true);
  addEventListener("blur", closeMenu);
  addEventListener("scroll", closeMenu, true);
}

// Right-click on card n of post e (approved posts only; samples and pending ones have no link).
export function attachShare(el, e, n) {
  if (!e || e.status !== "approved" || e.sample || !ID_RE.test(e.id || "")) return el;
  el.addEventListener("contextmenu", (ev) => {
    ev.preventDefault();
    const multi = (e.parts || []).length > 1;
    const items = [{ label: "Share card", spec: shareSpec(e, n) }];
    if (multi) items.push({ label: e.kind === "set" ? "Share set" : "Share post", spec: shareSpec(e) });
    showMenu(ev.clientX, ev.clientY, items);
  });
  return el;
}

// The website's post view (#post=<spec>): the post's title / card name, its author and its
// card(s), larger. The share Action saves .wz-pv-shot as the PNG; the element gets
// data-wz-ready once its pictures and text are in place.
// opts.posts: the approved posts (getIndex()) if already loaded; opts.foot: extra elements below.
export async function postView(spec, opts = {}) {
  addStyle();
  const root = h("div", { class: "wz-pv" });
  const p = parseSpec(spec);
  const posts = opts.posts || await getIndex().catch(() => []);
  const post = p && posts.find((x) => x.id === p.id);
  const parts = post ? (p.n === null ? post.parts : post.parts.filter((_, i) => i === p.n)) : [];
  if (!post || !parts.length) {
    root.append(h("div", { class: "wz-pv-missing", text: "* This post isn't in the gallery (any more)." }), opts.foot || null);
    root.dataset.wzReady = "missing";
    return root;
  }
  await checkFrameImages();
  const one = parts.length === 1;
  const title = one ? (parts[0].name || post.title || "") : (post.title || "(no name)");
  const shot = h("div", { class: "wz-pv-shot" },
    one && p.n === null ? null : h("div", { class: "wz-pv-title", text: title }),
    h("div", { class: "wz-pv-row" }, parts.map((c) => tile(c, post.parts))),
    h("div", { class: "wz-pv-by", text: `by ${post.author || "?"} · Wizascript Card Gallery` }));
  root.append(shot, opts.foot || null);
  // Ready once it's on screen, the text fits, and the pictures have loaded (or failed).
  root.whenShown = async () => {
    requestAnimationFrame(() => fitText(shot));
    try { await document.fonts.ready; } catch (e) { /* ignore */ }
    await Promise.all([...shot.querySelectorAll("img")].map((img) => (img.complete ? null : new Promise((ok) => { img.onload = img.onerror = ok; setTimeout(ok, 8000); }))));
    await new Promise((ok) => requestAnimationFrame(() => { fitText(shot); requestAnimationFrame(ok); }));
    root.dataset.wzReady = "1";
  };
  root.meta = { title, author: post.author || "", kind: post.kind, count: parts.length };
  return root;
}

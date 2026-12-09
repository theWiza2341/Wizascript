// tools/gallery-share/render.mjs (Wizascript 1.9.1)
//
// Builds the Card Gallery's share pictures and pages into a checkout of the `gallery-share`
// branch (see .github/workflows/gallery-share.yml).
//   node render.mjs <out>          render what's missing or changed, drop what's gone
//   node render.mjs <out> --check  only say whether there's anything to do (todo=yes|no)
// Options for testing: --index <file or URL> (default: the gallery branch's index.json),
//   --site <URL> (default: the Card Gallery website), --max <n> (pictures per run, default 400).
//
// Files written:
//   img/<spec>.png      the picture (the website's post view, #post=<spec>&shot=1, at 2x)
//   s/<spec>.html       the share page: preview tags for Discord & co., then on to the website
//   manifest.json       { version, done: { <spec>: <signature of the post> } }
//   index.html, .nojekyll
// <spec> is "<post id>" (the whole post; a single card's post) or "<post id>-<n>" (card n of a set).
import fs from "fs";
import path from "path";
import crypto from "crypto";

const VERSION = 1; // bump to redraw every picture (a change to how cards look)
const args = process.argv.slice(2);
const OUT = path.resolve(args.find((a) => !a.startsWith("--") && !isOptValue(a)) || "out");
const opt = (name, dflt) => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : dflt; };
function isOptValue(a) { const i = args.indexOf(a); return i > 0 && /^--(index|site|max|routes)$/.test(args[i - 1]); }
const INDEX = opt("index", "https://raw.githubusercontent.com/theWiza2341/Wizascript/gallery/index.json");
const SITE = opt("site", "https://thewiza2341.github.io/Wizascript-Gallery/");
const PAGES = "https://thewiza2341.github.io/Wizascript/";
const MAX = Number(opt("max", 400));
const CHECK = args.includes("--check");

const ID_RE = /^[0-9a-z]{3,8}$/;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const sig = (post) => crypto.createHash("sha1").update(`${VERSION}:${JSON.stringify(post)}`).digest("hex").slice(0, 12);

async function readIndex() {
  const text = /^https?:/.test(INDEX) ? await (await fetch(`${INDEX}?t=${Date.now()}`)).text() : fs.readFileSync(INDEX, "utf8");
  const idx = JSON.parse(text);
  return (Array.isArray(idx.posts) ? idx.posts : []).filter((p) => p && ID_RE.test(p.id) && Array.isArray(p.parts) && p.parts.length);
}

// Every share link a post has: the whole post, and each card of a post with several.
function specsOf(post) {
  const out = [{ spec: post.id, n: null }];
  if (post.parts.length > 1) post.parts.forEach((_, n) => out.push({ spec: `${post.id}-${n}`, n }));
  return out;
}

function sharePage({ spec, title, desc, img, w, h2 }) {
  const site = `${SITE}#post=${spec}`;
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>${esc(title)} · Wizascript Card Gallery</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Wizascript Card Gallery">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${PAGES}s/${spec}.html">
<meta property="og:image" content="${img}">
<meta property="og:image:width" content="${w}">
<meta property="og:image:height" content="${h2}">
<meta property="og:image:alt" content="${esc(title)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="${img}">
<meta name="theme-color" content="#000000">
<meta http-equiv="refresh" content="0; url=${esc(site)}">
<style>body{background:#000;color:#fff;font-family:monospace;text-align:center;padding:30px}a{color:#41fcff}img{max-width:100%}</style>
</head><body>
<p><img src="${img}" alt="${esc(title)}"></p>
<p><a href="${esc(site)}">Open it in the Wizascript Card Gallery</a></p>
</body></html>
`;
}

function readManifest() {
  try { return JSON.parse(fs.readFileSync(path.join(OUT, "manifest.json"), "utf8")); } catch (e) { return { version: VERSION, done: {} }; }
}

async function main() {
  const posts = await readIndex();
  const manifest = readManifest();
  const done = manifest.done || {};
  const wanted = new Map(); // spec -> { post, n, sig }
  for (const post of posts) {
    const s = sig(post);
    for (const { spec, n } of specsOf(post)) wanted.set(spec, { post, n, sig: s });
  }
  const todo = [...wanted].filter(([spec, w]) => done[spec] !== w.sig);
  const gone = Object.keys(done).filter((spec) => !wanted.has(spec));
  if (CHECK) {
    const any = todo.length || gone.length || !fs.existsSync(path.join(OUT, "index.html"));
    console.log(`${posts.length} posts; ${todo.length} to draw, ${gone.length} to remove.`);
    if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `todo=${any ? "yes" : "no"}\n`);
    return;
  }

  fs.mkdirSync(path.join(OUT, "img"), { recursive: true });
  fs.mkdirSync(path.join(OUT, "s"), { recursive: true });
  fs.writeFileSync(path.join(OUT, ".nojekyll"), "");
  fs.writeFileSync(path.join(OUT, "index.html"), `<!doctype html><meta charset="utf-8"><title>Wizascript Card Gallery</title><meta http-equiv="refresh" content="0; url=${SITE}"><a href="${SITE}">Wizascript Card Gallery</a>\n`);

  for (const spec of gone) {
    for (const f of [`img/${spec}.png`, `s/${spec}.html`]) fs.rmSync(path.join(OUT, f), { force: true });
    delete done[spec];
  }

  if (todo.length) {
    const { chromium } = await import("playwright");
    const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
    const context = await browser.newContext({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: 2 });
    // Tests only: --routes <module> exports default async (context) => { ...context.route(...) }.
    if (opt("routes")) await (await import(path.resolve(opt("routes")))).default(context);
    const page = await context.newPage();
    let drawn = 0, failed = 0;
    for (const [spec, w] of todo.slice(0, MAX)) {
      try {
        // A fresh page each time (only the #hash changes between posts).
        await page.goto("about:blank");
        await page.goto(`${SITE}#post=${spec}&shot=1`, { waitUntil: "load" });
        await page.waitForSelector("[data-wz-ready]", { timeout: 30000 });
        const state = await page.getAttribute("[data-wz-ready]", "data-wz-ready");
        if (state !== "1") { console.log(`skip ${spec}: ${state}`); failed++; continue; }
        const shot = await page.$(".wz-site-post .wz-pv-shot");
        const box = await shot.boundingBox();
        await shot.screenshot({ path: path.join(OUT, "img", `${spec}.png`) });
        const post = w.post;
        const parts = w.n === null ? post.parts : [post.parts[w.n]];
        const title = parts.length === 1 ? (parts[0].name || post.title || "A gallery card") : (post.title || "A gallery set");
        const what = parts.length === 1 ? (parts[0].type || "Card") : `Set of ${parts.length}`;
        const img = `${PAGES}img/${spec}.png?v=${w.sig}`;
        fs.writeFileSync(path.join(OUT, "s", `${spec}.html`), sharePage({ spec, title, desc: `${what} by ${post.author || "?"} · Wizascript Card Gallery`, img, w: Math.round(box.width * 2), h2: Math.round(box.height * 2) }));
        done[spec] = w.sig;
        drawn++;
      } catch (e) {
        console.log(`failed ${spec}: ${e.message.split("\n")[0]}`);
        failed++;
      }
    }
    await browser.close();
    console.log(`Drew ${drawn}, failed ${failed}, left for the next run ${Math.max(0, todo.length - MAX)}.`);
  }
  fs.writeFileSync(path.join(OUT, "manifest.json"), JSON.stringify({ version: VERSION, done }, null, 0) + "\n");
  console.log(`Removed ${gone.length}.`);
}

main().catch((e) => { console.error(e); process.exit(1); });

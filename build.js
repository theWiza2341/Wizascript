const esbuild = require("esbuild");
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const pkg = require("./package.json");

// Version comes from package.json - the only place a release needs editing.
const HEADER = `// ==UserScript==
// @name         Wizascript
// @namespace    https://github.com/theWiza2341/Wizascript
// @version      ${pkg.version}
// @description  All-in-one UnderScript plugin suite for Undercards.
// @author       TheWiza2341
// @match        https://undercards.net/*
// @match        https://*.undercards.net/*
// @match        https://undercard.feildmaster.com/*
// @match        https://sernon158.github.io/uc-editor/*
// @run-at      document-start
// @icon         https://i.imgur.com/FOIUHej.png
// @updateURL    https://raw.githubusercontent.com/theWiza2341/Wizascript/refs/heads/main/wizascript.user.js
// @downloadURL  https://raw.githubusercontent.com/theWiza2341/Wizascript/refs/heads/main/wizascript.user.js
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_deleteValue
// @grant        GM_listValues
// @grant        GM_xmlhttpRequest
// @connect      raw.githubusercontent.com
// @connect      wizascript-gallery.thewiza2341.workers.dev
// ==/UserScript==

`;

// The match's own code, as a number (1.10.0). Two players' browsers have to run a match with the same one, so it's what they compare
// (deltacards/duel/net.js matchRules, boss-mode/runtime.js), not the script's version: an update that changes nothing here doesn't
// keep players apart. A new file that can change how a match goes belongs in this list.
const MATCH_FILES = [...fs.readdirSync(path.join(__dirname, "packages/boss-mode/py")).filter((f) => /\.(py|json)$/.test(f)).sort().map((f) => `packages/boss-mode/py/${f}`),
  ...["runtime", "saved-engine", "bosses"].map((f) => `packages/boss-mode/${f}.js`), ...["content", "collection", "engine", "submit", "text-pieces", "duel/net", "duel/bosses"].map((f) => `packages/deltacards/${f}.js`)];
const MATCH_ID = crypto.createHash("sha256").update(MATCH_FILES.map((f) => fs.readFileSync(path.join(__dirname, f), "utf8").replace(/\r\n/g, "\n")).join("\n")).digest("hex").slice(0, 12);
const DEFINE = { __WIZASCRIPT_VERSION__: JSON.stringify(pkg.version), __WZ_MATCH_ID__: JSON.stringify(MATCH_ID) };

// The two card editors (Card Maker, 1.7.0): only the small part in
// packages/card-maker/frame.js runs there, and only while an editor is
// shown inside the Card Maker. The rest of Wizascript never runs on them.
const ON_EDITOR = 'location.hostname === "undercard.feildmaster.com" || (location.hostname === "sernon158.github.io" && location.pathname.startsWith("/uc-editor"))';

async function bundle(options) {
  const result = await esbuild.build({
    bundle: true,
    format: "iife",
    target: "es2019",
    write: false,
    logLevel: "info",
    loader: { ".md": "text", ".png": "dataurl", ".gif": "dataurl", ".py": "text", ".txt": "text" },
    define: DEFINE,
    ...options
  });
  return result.outputFiles[0].text;
}

async function build() {
  const frame = await bundle({
    stdin: {
      contents: 'import { runInsideEditor } from "./packages/card-maker/frame.js"; runInsideEditor();',
      resolveDir: __dirname,
      sourcefile: "card-maker-frame.js"
    }
  });
  const result = await esbuild.build({
    entryPoints: [path.join(__dirname, "manifest.js")],
    bundle: true,
    format: "iife",
    target: "es2019",
    write: false,
    logLevel: "info",
    // CHANGELOG.md is imported as a plain string, and assets/logo.png as
    // an embedded data: URL (both used by packages/core/about.js), so the
    // installed script needs no network request for either. (1.10.0: .txt is
    // the Deltacards Editor, packages/deltacards/editor/dc-editor.txt, run in the page as text.)
    loader: { ".md": "text", ".png": "dataurl", ".gif": "dataurl", ".py": "text", ".txt": "text" },
    define: DEFINE
  });

  const main = result.outputFiles[0].text;
  // Boss Mode (1.9.0): its match page has to take over the game socket before game.js connects
  // (at window load), so the script now runs at document-start. Only that small early part runs
  // right away; everything else still waits for the page, as it did at document-idle.
  const early = await bundle({
    stdin: {
      contents: 'import { earlyBossMode } from "./packages/boss-mode/early.js"; earlyBossMode();',
      resolveDir: __dirname,
      sourcefile: "boss-mode-early.js"
    }
  });
  const WHEN_READY = '(function (f) { if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", f, { once: true }); else f(); })';
  // WZ_SHARED: what one part may use of the other, so it isn't in the file twice (1.10.0: boss-mode/ahead.js uses the
  // early one's, deltacards/duel/faced.js the later one's).
  const bundled = `if (${ON_EDITOR}) {\n${WHEN_READY}(function () {\n${frame}});\n} else {\nvar WZ_SHARED = {};\n${early}${WHEN_READY}(function () {\n${main}});\n}\n`;
  const outPath = path.join(__dirname, "wizascript.user.js");
  const header = HEADER;
  fs.writeFileSync(outPath, header + bundled, "utf-8");
  console.log(`Built ${outPath} (${(header + bundled).length} bytes)`);
}

build().catch(err => {
  console.error(err);
  process.exit(1);
});

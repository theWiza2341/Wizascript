// packages/core/about.js
//
// The "Wizascript" section at the bottom of the main settings tab
// (version + changelog), plus the one-time popup shown after a fresh
// install or an update.
//
// The changelog text is CHANGELOG.md from the repo root, baked into the
// bundle at build time (esbuild's text loader - see build.js), so the
// installed script always carries the notes for exactly its own version
// with no network request.

import changelogMarkdown from "../../CHANGELOG.md";
// Shown on the right of the Wizascript section. Replace assets/logo.png
// with any square PNG (192x192 recommended - shown at LOGO_SIZE_PX, so
// 2x keeps it sharp on high-DPI screens and when zoomed).
import logoUrl from "../../assets/logo.png";
import { SUITE_VERSION } from "./version.js";
import { getPageWindow } from "./page-window.js";
import { registerSettingWidget, asButton, asInfo } from "./setting-widgets.js";
import { HEADER, canOpenVoid, openVoid } from "./uc-report.js";
import { showInfoDialog } from "./share-code.js";
import { toastClick } from "./toast.js";
import { http } from "./http.js";

const LAST_SEEN_KEY = "wizascript.lastSeenVersion";
const CATEGORY = "Wizascript";
const LOGO_SIZE_PX = 96;

// Puts the logo on the right-hand side of the Wizascript section,
// vertically centred. pointer-events:none so it can never block a click.
function addLogo(anyRowInput) {
  const set = anyRowInput.closest("fieldset");
  if (!set || set.querySelector(".wizascript-logo")) return;
  set.style.position = "relative";
  set.style.minHeight = `${LOGO_SIZE_PX + 24}px`;
  const img = document.createElement("img");
  img.className = "wizascript-logo";
  img.src = logoUrl;
  img.alt = "Wizascript";
  img.draggable = false;
  Object.assign(img.style, {
    position: "absolute",
    right: "24px",
    top: "50%",
    transform: "translateY(-50%)",
    width: `${LOGO_SIZE_PX}px`,
    height: `${LOGO_SIZE_PX}px`,
    objectFit: "contain",
    pointerEvents: "none"
  });
  set.appendChild(img);
}

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function markdownToHtml(md) {
  const lib = getPageWindow().underscript && getPageWindow().underscript.lib;
  if (lib && lib.showdown && lib.showdown.Converter) {
    return new lib.showdown.Converter({ noHeaderId: true, strikethrough: true }).makeHtml(md);
  }
  return `<pre style="white-space:pre-wrap">${escapeHtml(md)}</pre>`;
}

export function openChangelog() {
  const BootstrapDialog = getPageWindow().BootstrapDialog;
  const html = markdownToHtml(changelogMarkdown);
  if (!BootstrapDialog || typeof BootstrapDialog.show !== "function") {
    console.warn("[Wizascript] BootstrapDialog unavailable - cannot show the changelog here.");
    return;
  }
  BootstrapDialog.show({
    title: "Wizascript Changelog",
    message: `<div class="wizascript-changelog" style="white-space:normal">${html}</div>`,
    cssClass: "mono",
    buttons: [{ label: "Close", cssClass: "btn-primary", action: (d) => d.close() }]
  });
}

export function registerAboutSection(plugin) {
  const settingsApi = plugin.settings();

  settingsApi.add({
    key: "about.version",
    name: "Version",
    type: "text",
    default: SUITE_VERSION,
    category: CATEGORY
  });
  const asVersionInfo = asInfo(SUITE_VERSION);
  registerSettingWidget("about.version", (el) => { asVersionInfo(el); addLogo(el); });

  settingsApi.add({
    key: "about.changelog",
    name: "Changelog",
    note: "See what's changed in each Wizascript update.",
    type: "text",
    default: "View",
    category: CATEGORY
  });
  registerSettingWidget("about.changelog", asButton("View", () => openChangelog()));

  settingsApi.add({
    key: "about.knownIssues",
    name: "Known Issues",
    note: "Bugs that are already known. Look here before you report one.",
    type: "text",
    default: "View",
    category: CATEGORY
  });
  registerSettingWidget("about.knownIssues", asButton("View", () => openKnownIssues()));

  // Report a Bug: opens room 0 (the "void" room) with "#WZ1 v1.6.0: <describe
  // the bug here>" typed in and the prompt selected; the player writes over it
  // and presses Enter. The UC Report Hub collects it (core/uc-report.js).
  settingsApi.add({
    key: "about.reportBug",
    name: "Report a Bug",
    note: "Opens the chat with a bug report started. Describe it, press Enter.",
    type: "text",
    default: "Report",
    category: CATEGORY
  });
  registerSettingWidget("about.reportBug", asButton("Report", () => openBugReport()));
}

// Known Issues: KNOWN-ISSUES.md on the `sounds` branch (plain Markdown, only the maintainer edits it), read each time the
// button is pressed, so it changes without an update of Wizascript. The last copy is kept for when GitHub doesn't answer.
const ISSUES_URL = "https://raw.githubusercontent.com/theWiza2341/Wizascript/sounds/KNOWN-ISSUES.md";
const ISSUES_KEY = "wizascript.knownIssues";

export async function openKnownIssues() {
  const BootstrapDialog = getPageWindow().BootstrapDialog;
  if (!BootstrapDialog || typeof BootstrapDialog.show !== "function") return;
  const box = document.createElement("div");
  box.className = "wizascript-changelog";
  box.style.whiteSpace = "normal";
  box.textContent = "Loading…";
  BootstrapDialog.show({
    title: "Known Issues",
    message: box,
    cssClass: "mono",
    buttons: [
      { label: "Report a Bug", action: (d) => { d.close(); openBugReport(); } },
      { label: "Close", cssClass: "btn-primary", action: (d) => d.close() }
    ]
  });
  let text = "";
  try {
    const r = await http("GET", `${ISSUES_URL}?t=${Math.floor(Date.now() / 60000)}`, { timeout: 10000 });
    if (r.status === 200) text = String(r.text || "").trim();
    if (text) GM_setValue(ISSUES_KEY, text);
  } catch (e) { /* the last copy, below */ }
  if (!text) text = String(GM_getValue(ISSUES_KEY, "") || "");
  if (!text) { box.textContent = "The list couldn't be loaded. Try again in a moment."; return; }
  box.innerHTML = markdownToHtml(text.replace(/^#\s.*(\r?\n)+/, "").replace(/&/g, "&amp;").replace(/</g, "&lt;")); // (Markdown only, no HTML; the window has the title already)
  box.querySelectorAll("a").forEach((a) => { if (!/^https:/i.test(a.href)) a.removeAttribute("href"); a.target = "_blank"; a.rel = "noopener"; });
}

const BUG_PROMPT = "<describe the bug here>";

export function openBugReport() {
  if (!canOpenVoid()) {
    showInfoDialog({ title: "Report a Bug", message: "Open Wizascript's settings on a page with chat (like Home) to report a bug." });
    return;
  }
  openVoid(`${HEADER}v${SUITE_VERSION}: ${BUG_PROMPT}`, BUG_PROMPT);
}

// installState: "fresh" | "upgrade" | "done" (from runMigrations()).
export function showWhatsNew(plugin, installState) {
  const lastSeen = GM_getValue(LAST_SEEN_KEY, null);
  if (lastSeen === SUITE_VERSION) return;

  const markSeen = () => GM_setValue(LAST_SEEN_KEY, SUITE_VERSION);
  const isFresh = installState === "fresh";

  const toast = isFresh
    ? {
      title: "Welcome to Wizascript!",
      text: "Wizascript's features start switched off. Turn on the ones you want in the Plugins list.",
      buttons: [{ text: "Open Wizascript settings", className: "dismiss", ...toastClick(() => plugin.settings().open()) }]
    }
    : {
      title: `Wizascript updated to v${SUITE_VERSION}`,
      text: "See what's new in this version.",
      buttons: [{ text: "View changelog", className: "dismiss", ...toastClick(() => openChangelog()) }]
    };

  plugin.toast({
    ...toast,
    className: "dismissable",
    onClose: () => { markSeen(); }
  });
}

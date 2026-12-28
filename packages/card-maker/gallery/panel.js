// packages/card-maker/gallery/panel.js
//
// The Card Gallery inside the Card Maker's window: a panel over the
// editor (which stays loaded underneath), opened with Browse / Submit in
// the title bar (nav.js). Two views:
//   Submit  - Read from this editor (lists every group and card made in
//             the editor that's open, to tick what to add), or add files
//             (.uceditor, PNG). Added parts go in a tray: click to select,
//             link them into sets (A, B, C...), rename, remove, then
//             Review upload -> Upload to Gallery (needs the Card Gallery
//             Username setting). Uploads leave the draft as posts.
//   Browse  - the gallery's lists, a page at a time (browse.js), with My
//             posts / Liked filters, and your uploads awaiting approval.
//   Contest - the running contest and the archive (contest.js).
//   Review  - for keys the owner gave out: uploads, judging, the log, and
//             (owner) contests and reviewers.
// A size control (Small / Medium / Large) zooms the cards on both views.

import { PRIVACY_URL } from "../../core/privacy.js";
import { h, button, esc } from "./dom.js";
import { tile, fitText, checkFrameImages, whenFontsReady, onFontsChange, onArtPicsChange, TILE_CSS } from "./render.js";
import { partFromRaw, readUcEditorFile, readFeildmasterFile, isFeildmasterExport, picturesFromPng, readFile } from "./parts.js";
import { getDraft, saveDraft, nextId, makeSet, tidySets, entries, markUploaded, pruneUploads, SET_CAP } from "./draft.js";
import { createNotes, NOTES_CSS } from "./notes.js";
import { getMe, linkStart, linkCheck, getIndex, getTotals, uploadEntries, uploadProblems, createVoteQueue, ApiError, reviewPending, reviewPost, reviewDecide, reviewRemove, deleteOwnPost, reviewWhoami, reviewLog, reviewUndo, reviewContext, withArt, reviewersList, pauseGet, pauseSet, duelsGet, duelClose, reviewerAdd, reviewerRevoke, reviewerAddJudge, getHealth, getGuidelines, parseGuidelines, DEFAULT_GUIDELINES } from "./api.js";
import { openVoid, canOpenVoid } from "../../core/uc-report.js";
import { accountChanged, onAccountChange } from "../../core/account.js";
import { browseView, allEntries, BROWSE_CSS, removeButton } from "./browse.js";
import { createContests, CONTEST_CSS } from "./contest.js";
import { KEYBOX_CSS } from "./keybox.js";
import { createBossPool, BOSS_POOL_CSS } from "./boss-pool.js";
import { createThemes, THEMES_CSS } from "./themes.js";
import { createEditPosts, EDIT_POSTS_CSS } from "./edit-posts.js";
import { createOwnEdits, OWN_EDITS_CSS } from "./own-edits.js";
import { markupBox, MARKUP_CSS } from "./markup.js";

const STYLE_ID = "wizascript-cardgallery-style";
const TYPES = ["Monster", "Spell", "Enchantment", "Artifact"];
const COLORS = ["#e6b422", "#4aa3df", "#e05a5a", "#5cc46a", "#b07de0", "#e08a3c", "#3cc8c0", "#d65ca8"];
const TYPE_COLOR = { Monster: "#f0003c", Spell: "#41fcff", Enchantment: "#fca500", Artifact: "gold" };
const SOURCE_LABEL = { feildmaster: "feildmaster's editor", sernon: "UC Editor", picture: "picture" };
// Card sizes. Large picks how many cards fit at full size, then stretches
// them so each row reaches the panel's edge.
const SIZES = [["small", "Small", .75, "Small cards"], ["medium", "Medium", 1, "Full-size cards"], ["large", "Large", 0, "Zoom cards to fill the width"]];

const GAP = 10;

const CSS = `
.wz-gl-panel { --wz-gl-z: .6; position: absolute; inset: 0; z-index: 7; overflow: auto; background: #0d0d0d; padding: 10px; display: none; user-select: text; font: 12px Arial, sans-serif; color: #fff; }
.wz-gl-panel.on { display: block; }
.wz-gl-panel.on.browse { display: flex; flex-direction: column; overflow: hidden; }
.wz-gl-panel.browse > .wz-gl-content { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }
.wz-gl-panel.browse > .wz-gl-content > .wz-gl-browse { flex: 1 1 auto; height: auto; }
.wz-gl-panel.browse > .wz-gl-content > .wz-gl-cv { flex: 1 1 auto; min-height: 0; }
.wz-gl-preview-as { background: #3a1f5a; border: 1px solid #b07de0; color: #e6d4ff; padding: 1px 4px 1px 8px; font-size: 11px; display: inline-flex; align-items: center; gap: 4px; }
.wz-gl-tokenwarn { border: 2px solid #e07a7a; background: #241010; padding: 8px 12px; margin: 0 0 12px; font-size: 14px; }
.wz-gl-viewas { margin: 0; font-weight: normal; display: flex; align-items: center; gap: 6px; }
.wz-gl-viewas select { height: 22px !important; flex: 1; }
/* Review: roomy, with a side menu (dev16) */
.wz-gl-rv { font-size: 14px; line-height: 1.45; }
.wz-gl-rv .wz-cm-btn { height: 28px; font-size: 13px; padding: 0 12px; }
.wz-gl-rv .wz-gl-note { font-size: 13px; }
.wz-gl-rv input[type="text"], .wz-gl-rv select { height: 28px !important; font-size: 13px !important; }
.wz-gl-rv .wz-gl-revpost { padding: 12px 14px; border-width: 2px; }
.wz-gl-rv .wz-gl-revmeta { font-size: 15px; margin-bottom: 10px; }
.wz-gl-rv .wz-gl-revactions .wz-cm-btn { height: 34px; padding: 0 22px; font-size: 14px; }
.wz-gl-rv .wz-gl-revlog { gap: 8px; font-size: 14px; }
.wz-gl-rv .wz-gl-scorebtn { width: 26px; height: 24px; font-size: 13px; }
.wz-gl-rside { display: grid; grid-template-columns: 190px minmax(0, 1fr); gap: 18px; align-items: start; }
.wz-gl-rmenu { position: sticky; top: 0; display: flex; flex-direction: column; border: 2px solid #fff; background: #000; }
.wz-gl-rmenu button { display: flex; justify-content: space-between; align-items: center; background: none; border: 0; color: #bbb; padding: 10px 12px; text-align: left; font: 15px "DTM-Mono", "DTM Mono", "WZ DTM Mono", monospace; cursor: pointer; }
.wz-gl-rmenu button + button { border-top: 1px solid #333; }
.wz-gl-rmenu button:hover { color: #fff; background: #151515; }
.wz-gl-rmenu button.on { background: #ffd84a; color: #000; }
.wz-gl-rmenu .n { background: #e05a5a; color: #fff; border-radius: 9px; padding: 0 6px; font: 11px/16px Arial, sans-serif; }
.wz-gl-rmenu .who { padding: 10px 12px; border-top: 2px solid #fff; font-size: 12px; opacity: .8; }
/* phones (the gallery website): the Review menu goes on top as a row of buttons */
@media (max-width: 640px) {
  .wz-gl-rside { grid-template-columns: minmax(0, 1fr); gap: 10px; }
  .wz-gl-rmenu { position: static; flex-direction: row; flex-wrap: wrap; }
  .wz-gl-rmenu button { flex: 1 1 auto; padding: 8px 10px; font-size: 14px; }
  .wz-gl-rmenu button + button { border-top: 0; border-left: 1px solid #333; }
  .wz-gl-rmenu .who { width: 100%; }
}
.wz-gl-ctag { display: inline-block; background: #3a2f0a; border: 1px solid #ffd84a; color: #ffd84a; font-size: 10px; padding: 0 4px; margin-left: 6px; }
.wz-gl-target { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 0 0 8px; }
.wz-gl-tabs { flex: none; }
.wz-gl-part:has(.wz-gl-wide) { width: calc(355px * var(--wz-gl-z) + 14px); }
.wz-gl-toggle.on, .wz-cm-btn.wz-gl-on { background: #4464bd; border-color: #8ea6e8; }
.wz-cm-btn.wz-gl-primary { background: #2f6b3a; border-color: #6fbf7e; }
.wz-cm-btn:disabled { opacity: .4; cursor: default; }
.wz-gl-panel input[type="text"], .wz-gl-panel select { color: #fff !important; background: #222 !important; border: 1px solid #666 !important; border-radius: 3px; font: 11px Arial, sans-serif; height: 22px; padding: 0 4px; box-shadow: none; }
.wz-gl-panel input[type="text"]::placeholder { color: #999; opacity: 1; }
.wz-gl-panel input[type="text"]:focus, .wz-gl-panel select:focus { border-color: #8ea6e8 !important; outline: none; }
.wz-gl-bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 8px; }
.wz-gl-tabs { border-bottom: 1px solid #444; padding-bottom: 8px; margin-bottom: 10px; }
.wz-gl-status { opacity: .85; margin-left: 6px; }
.wz-gl-sizes { display: inline-flex; gap: 2px; align-items: center; }
.wz-gl-sizes .wz-cm-btn { min-width: 0; padding: 0 6px; }
.wz-gl-note { opacity: .7; margin: 0 0 8px; }
.wz-gl-grow { flex: 1 1 auto; }
.wz-gl-picker { border: 1px solid #444; background: #151515; padding: 6px 8px; margin: 8px 0; }
.wz-gl-picker label { cursor: pointer; font-weight: normal; }
.wz-gl-pgroup { margin: 5px 0; }
.wz-gl-pparts { display: flex; flex-wrap: wrap; gap: 2px 14px; margin: 2px 0 0 18px; }
.wz-gl-pparts .done { opacity: .5; }
.wz-gl-type { font-size: 10px; text-transform: uppercase; }
.wz-gl-sets { margin: 4px 0; }
.wz-gl-set { display: inline-flex; align-items: center; gap: 4px; margin: 2px 8px 2px 0; padding: 2px 6px; border-left: 6px solid; }
.wz-gl-tray { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.wz-gl-part { width: calc(176px * var(--wz-gl-z) + 14px); border: 2px solid #444; padding: 4px; position: relative; background: #111; }
.wz-gl-part.sel { border-color: #fff; background: #223; }
.wz-gl-part input, .wz-gl-part select { width: 100%; margin-bottom: 2px; }
.wz-gl-zoom { zoom: var(--wz-gl-z); cursor: pointer; margin: 0 auto 4px; width: max-content; }
.wz-gl-badge { position: absolute; top: -8px; left: -8px; width: 22px; height: 22px; border-radius: 11px; color: #000; font-weight: bold; text-align: center; line-height: 22px; z-index: 9; }
.wz-gl-x { position: absolute; top: 2px; right: 2px; z-index: 9; min-width: 0 !important; padding: 0 5px !important; height: 18px !important; line-height: 16px !important; }
.wz-gl-from { display: block; opacity: .55; font-size: 10px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.wz-gl-preview { white-space: pre-wrap; max-height: 260px; overflow: auto; background: #151515 !important; color: #ddd !important; border: 1px solid #444 !important; border-radius: 3px; padding: 6px; margin-top: 10px; font: 12px monospace; }
.wz-gl-acct { display: inline-flex; align-items: center; gap: 4px; margin-right: 6px; white-space: nowrap; }
.wz-gl-acct b { color: #ffd84a; }
.wz-gl-acct-err { color: #ffb4b4; }
.wz-gl-panel .dim { opacity: .7; }
.wz-cm-btn.wz-gl-small { height: 18px; line-height: 16px; padding: 0 5px; font-size: 10px; }
.wz-gl-link { margin: 0 0 10px; padding: 8px 10px; border: 2px solid #ffd84a; background: #17150c; }
.wz-gl-link ol { margin: 6px 0; padding-left: 20px; }
.wz-gl-link li { margin: 4px 0; }
.wz-gl-line { background: #000 !important; color: #fff !important; border: 1px solid #666; padding: 1px 6px; font: 13px monospace; user-select: all; }
.wz-gl-revposts { display: flex; flex-direction: column; gap: 12px; }
.wz-gl-revpost { border: 1px solid #444; background: #111; padding: 8px; }
.wz-gl-revmeta { margin-bottom: 6px; }
.wz-gl-revpost .wz-gl-item { align-items: flex-start; display: inline-flex; }
.wz-gl-revactions { margin: 8px 0 0; }
.wz-gl-revactions input { flex: 1 1 240px; }
.wz-gl-edit { margin-top: 8px; padding: 8px; border: 1px dashed #666; display: flex; flex-direction: column; gap: 8px; }
.wz-gl-edcard { display: flex; flex-direction: column; gap: 4px; padding-top: 6px; border-top: 1px solid #333; }
.wz-gl-edrow { display: flex; flex-wrap: wrap; gap: 8px; }
.wz-gl-edf { display: flex; flex-direction: column; gap: 2px; font-size: 12px; color: #bbb; }
.wz-gl-edf input[type=number] { width: 56px; }
.wz-gl-edpair { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-start; border-top: 1px solid #333; padding-top: 8px; }
.wz-gl-edpair > .wz-gl-edcard { flex: 1 1 320px; border-top: 0; padding-top: 0; }
.wz-gl-was { margin: 4px 0 6px 14px; padding-left: 8px; border-left: 2px solid #555; font-size: 13px; }
.wz-gl-wastext { color: #ccc; white-space: pre-wrap; }
.wz-gl-hreason { color: #ffb4b4; }
.wz-gl-done.failed { border-color: #e07a7a; background: #241010; }
.wz-gl-upload { display: flex; align-items: center; gap: 8px; margin: 0 0 10px; padding: 8px 10px; border: 2px solid #2f6b3a; background: #0f1a11; }
.wz-gl-upload.open { display: block; }
.wz-gl-revlist { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0; max-height: 360px; overflow: auto; }
.wz-gl-rev { border: 1px solid #444; background: #111; padding: 4px 6px; }
.wz-gl-revtabs { margin-bottom: 8px; }
.wz-gl-ctx { margin-top: 10px; padding-top: 8px; border-top: 1px dashed #444; font-size: 13px; }
.wz-gl-ctxhead { display: block; background: none; border: 0; color: #ddd; cursor: pointer; font: 13px Arial, sans-serif; padding: 0; text-align: left; }
.wz-gl-ctxhead:hover b { text-decoration: underline; }
.wz-gl-ctxsame { color: #ffb44a; font-weight: bold; }
.wz-gl-ctxlist { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; }
.wz-gl-ctxitem { border: 1px solid #333; background: #0b0b0b; padding: 6px; max-width: 100%; }
.wz-gl-ctxitem.same { border-color: #ffb44a; }
.wz-gl-ctxitem.gone .wz-gl-revcards { opacity: .75; }
.wz-gl-ctxmeta { font-size: 12px; margin-bottom: 4px; }
.wz-gl-loglist .undone { opacity: .55; }
.wz-gl-loglist .wz-gl-remove { margin-left: 8px; }
.wz-gl-guide { margin: 0 0 10px; padding: 8px 12px; border: 2px solid #4aa3df; background: #0c1620; font-size: 13px; line-height: 1.45; max-width: 980px; }
.wz-gl-guide ul { margin: 4px 0 0; padding-left: 20px; }
.wz-gl-guide li { margin: 3px 0; }
.wz-gl-guide .head { display: flex; align-items: center; gap: 8px; }
.wz-gl-revlog { display: flex; flex-direction: column; gap: 4px; margin-top: 6px; }
.wz-gl-newkey { margin: 8px 0; display: flex; flex-direction: column; gap: 6px; border-color: #ff0; }
.wz-gl-key { flex: 1; min-width: 0; font-family: monospace; }
.wz-gl-revhead { margin-bottom: 3px; }
.wz-gl-revcards { display: flex; gap: 3px; --wz-gl-z: .45; }
.wz-gl-revcards .wz-gl-zoom { margin: 0; cursor: default; }
.wz-gl-issues { color: #ffb4b4; margin: 4px 0; }
.wz-gl-revfoot { margin: 6px 0 0; }
.wz-gl-by { opacity: .8; }
.wz-gl-done { margin: 8px 0; padding: 8px 10px; border: 2px solid #6fbf7e; background: #102414; }
.wz-gl-done ul { margin: 4px 0 6px 18px; padding: 0; }
.wz-gl-grid { display: flex; flex-wrap: wrap; gap: 12px 10px; align-items: flex-end; }
.wz-gl-item { max-width: 100%; box-sizing: border-box; display: flex; flex-direction: column; align-items: center; gap: 3px; }
.wz-gl-item.set { padding: 3px 4px 2px; border: 1px solid #444; border-radius: 4px; background: #141414; }
.wz-gl-setname { font-size: 11px; max-width: 100%; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.wz-gl-row { display: flex; flex-wrap: wrap; justify-content: center; gap: 3px; align-items: flex-end; }
.wz-gl-row > .wz-gl-zoom { margin: 0; cursor: default; }
.wz-gl-votes { display: flex; gap: 4px; align-items: center; }
.wz-gl-votes .wz-cm-btn { height: 18px; min-width: 20px; padding: 0 4px; font-size: 10px; line-height: 16px; }
.wz-gl-score { display: inline-block; min-width: 24px; text-align: center; font-weight: bold; }
.wz-gl-hover { position: fixed; z-index: 50; pointer-events: none; background: #000; border: 2px solid #fff; border-radius: 4px; padding: 6px; display: none; box-shadow: 0 6px 24px rgba(0,0,0,.8); color: #fff; font: 12px Arial, sans-serif; }
.wz-gl-hover.on { display: block; }
.wz-gl-hcard { zoom: 1.1; }
.wz-gl-hinfo { margin-top: 5px; line-height: 1.45; max-width: 200px; }
.wz-gl-hinfo b { font-size: 13px; }
.wz-gl-hinfo .dim { opacity: .7; }
${TILE_CSS}
${BROWSE_CSS}
${CONTEST_CSS}
${KEYBOX_CSS}
${BOSS_POOL_CSS}${THEMES_CSS + EDIT_POSTS_CSS + MARKUP_CSS + OWN_EDITS_CSS}
${NOTES_CSS}
`;

function injectStyle() {
  if (document.getElementById(STYLE_ID)) return;
  const s = document.createElement("style");
  s.id = STYLE_ID;
  s.textContent = CSS;
  (document.head || document.documentElement).appendChild(s);
}

const setColor = (set) => COLORS[(set.letter.charCodeAt(0) - 65) % COLORS.length];
const sameCard = (p, source, group, raw) => p.source === source && p.editorGroup === group && p.name === (raw.name || "") && p.type === raw.type;

// requestRead(): asks the editor in the Card Maker for its cards, or
// returns a message saying why it can't. The answer comes back through
// receiveCards().
// For hosts other than the Card Maker (the Card Gallery website):
//   linkSteps({ line, say }): the <li> steps for sending the link line,
//     instead of "Open void with it typed in" (the website has no chat);
//   watchLink: check for the line every 5 s while linking (3 min at most);
//   submitNote: Submit's note while the draft is empty.
// 1.8.0: one line saying what's kept, with the privacy notice.
const privacyLine = (text) => h("div", { class: "dim wz-gl-privacy", style: { margin: "4px 0 0", fontSize: "12px" } }, text + " ",
  h("a", { href: PRIVACY_URL, target: "_blank", rel: "noopener", text: "Privacy" }));

export function buildGalleryPanel({ requestRead, editorLabel, wheelPages, reviewerKey = () => "", onKeyRejected = () => {}, linkSteps = null, watchLink = false, submitNote = null, tools = [] }) {
  injectStyle();
  const draft = getDraft();
  let tab = draft.parts.length ? "browse" : "submit";
  let open = false;
  if (draft.browseProto) { delete draft.browseProto; saveDraft(); } // the old sample-entries switch
  const browse = { list: "new", page: 0, dir: null, mineOnly: false, likedOnly: false, find: "" };
  if (draft.proto) { delete draft.proto; saveDraft(); } // dev16/17's layout prototypes
  // Posts deleted here (by their author or a reviewer), hidden until GitHub's copy catches up.
  draft.gone = Object.fromEntries(Object.entries(draft.gone || {}).filter(([, at]) => Date.now() - at < 30 * 60e3));
  let viewAs = ""; // the owner's View as (Review's side menu); "" = themselves
  const listeners = [];
  const notify = () => listeners.forEach((f) => f());
  let browseCtl = null;
  let read = null; // { source, label, groups: [{ name, parts: [raw + pick] }] }
  let readTimer = null;
  let reviewing = false;   // the Upload step is open
  let lastUpload = null;   // { posts, error } after an upload, until the draft changes
  let uploading = false;
  let submitTo = null;     // a contest id: Submit uploads into that contest

  // ---- the gallery server: this player's account, the gallery, votes ----
  const acct = { loaded: false, loading: false, account: null, cooldownUntil: null, votes: {}, posts: [], themes: null, changes: null, contest: null, error: "", at: 0 };
  let linking = null;      // { code, line, expiresAt } while linking
  const gal = { approved: [], totals: {}, base: {}, at: 0, loading: false, error: "" };
  const voteQueue = createVoteQueue({
    onSent(part) { Object.entries(part).forEach(([id, v]) => { if (v) acct.votes[id] = v; else delete acct.votes[id]; }); },
    onError(e) { say(`Your votes couldn't be sent yet (${e.message}). They'll be tried again.`); }
  });
  const author = () => acct.account || "";
  // Review → Boss pool (owner only, 1.9.0)
  const bossPool = createBossPool({ adminKey: () => reviewerKey(), approved: () => gal.approved, ensureGallery: () => { if (!gal.at && !gal.loading) refreshGallery(); }, render: () => render(), say: (t) => say(t), errText: (e) => errText(e) });

  // Review → Edit cards (owner only, 1.10.0)
  const editPosts = createEditPosts({ adminKey: () => reviewerKey(), approved: () => gal.approved, ensureGallery: () => { if (!gal.at && !gal.loading) refreshGallery(); }, changedGallery: () => refreshGallery(true),
    render: () => render(), say: (t) => say(t), errText: (e) => errText(e), editBox: (...a) => editBox(...a), editsFrom: (...a) => editsFrom(...a), editedPart: (...a) => editedPart(...a) });

  // Edit post (1.10.0): your own posts, Submit's text, and Review → Post edits
  const ownEdits = createOwnEdits({ acct, adminKey: () => reviewerKey(), render: () => render(), say: (t) => say(t), errText: (e) => errText(e), editBox: (...a) => editBox(...a), editsFrom: (...a) => editsFrom(...a), editedPart: (...a) => editedPart(...a),
    names: () => galleryNames(), changedGallery: () => refreshGallery(true), accepted: (id, parts) => editPosts.keep(id, parts), noteOn: (p) => noteOn(p) });

  // Card themes (1.10.0): Submit, your posts, and Review → Themes
  const themes = createThemes({ adminKey: () => reviewerKey(), isOwner: () => isOwner(), acct, render: () => render(), say: (t) => say(t), errText: (e) => errText(e), changed: () => { gal.at = 0; notify(); } });

  // ---- review (turned on with the console command; the key is the owner's or a reviewer's) ----
  const blankRev = () => ({ list: [], posts: {}, at: 0, loading: false, error: "", busy: {}, reasons: {},
    who: null, section: "uploads", log: null, logOnly: "", reviewers: null, pause: null, pauseNote: "", pausing: false, newKey: null, newName: "", newRole: "reviewer", adding: false, sectionError: "",
    ctx: {}, ctxOpen: {}, edit: {}, wasOpen: {} });
  let rev = blankRev();
  // View as (owner only, dev16): try the other roles' screens. Only what's
  // shown changes; the server still treats the key as the owner's.
  const realRole = () => (rev.who ? rev.who.role : null);
  const role = () => (realRole() === "owner" && viewAs ? viewAs : realRole());
  const isOwner = () => role() === "owner";
  const isJudge = () => role() === "judge";
  async function refreshReview(force) {
    const key = reviewerKey();
    if (!key || rev.loading || (!force && rev.at && Date.now() - rev.at < 30e3)) return;
    rev.loading = true;
    try {
      if (!rev.who) rev.who = await reviewWhoami(key);
      if (force) rev.ctx = {}; // their other posts may have changed too
      // A judge key only scores its contest.
      if (realRole() === "judge") { rev.at = Date.now(); rev.error = ""; contests.loadJudging(force); return; }
      contests.refresh();
      notes.refreshStaff(force);
      if (realRole() === "owner" && !rev.health) rev.health = await getHealth().catch(() => null);
      const r = await reviewPending(key);
      rev.list = (r && r.posts) || [];
      themes.setWaiting(r && r.themes);
      ownEdits.setWaiting(r && r.changes);
      rev.error = "";
      rev.at = Date.now();
      for (const p of rev.list) {
        if (!rev.posts[p.id]) rev.posts[p.id] = await reviewPost(key, p.id).catch(() => null);
      }
    } catch (e) {
      // Revoked or expired: Wizascript forgets the key (Review disappears).
      if (e.code === "not_admin" || e.code === "key_expired") { rev.loading = false; onKeyRejected(e.code); return; }
      rev.error = errText(e);
    } finally {
      rev.loading = false;
      notify();
      if (open && tab === "review") render();
    }
  }
  async function decide(id, approve) {
    const edits = approve ? editsFor(id) : null;
    rev.busy[id] = approve ? "Approving…" : "Rejecting…";
    render();
    try {
      const r = await reviewDecide(reviewerKey(), id, approve, rev.reasons[id], edits);
      rev.list = rev.list.filter((p) => p.id !== id);
      delete rev.posts[id];
      delete rev.edit[id];
      say(approve && r && r.changed ? `Approved ${id} with your changes. The author got a note saying what changed.` : approve ? `Approved ${id}. It's in the gallery now.` : rev.reasons[id] ? `Rejected ${id}. The reason went to them as a note (Review → Notes).` : `Rejected ${id}.`);
      notes.refreshStaff(true);
      if (approve) themes.cardApproved(id);
      if (approve) gal.at = 0; // Browse loads it fresh
    } catch (e) {
      say(`Couldn't ${approve ? "approve" : "reject"} ${id}: ${errText(e)}`);
    }
    delete rev.busy[id];
    notify();
    render();
  }
  // ---- changing an upload before approving it (owner, Worker 1.18) ----
  // e.g. to make a card Undertale/Deltarune related. Only what differs is sent;
  // the author gets a note saying what changed.
  const editedPart = (c, e) => {
    if (!e) return c;
    const out = { ...c, ...e };
    if (e.art) delete out.picture;
    if (e.picture) delete out.art;
    return out;
  };
  const editsFor = (id) => editsFrom(rev.edit[id], rev.posts[id]);
  function editsFrom(ed, post) {
    if (!ed || !post) return null;
    const parts = post.parts.map((c, i) => {
      const d = {};
      for (const [k, v] of Object.entries(ed.parts[i] || {})) if (v !== c[k]) d[k] = v;
      return Object.keys(d).length ? d : null;
    });
    const title = post.kind === "set" && ed.title && ed.title !== post.title ? ed.title : "";
    return parts.some(Boolean) || title ? { parts, ...(title ? { title } : {}) } : null;
  }
  const readPng = (file) => new Promise((res, rej) => { const fr = new FileReader(); fr.onload = () => res(fr.result); fr.onerror = rej; fr.readAsDataURL(file); });
  const RARITIES = ["COMMON", "RARE", "EPIC", "LEGENDARY", "DETERMINATION", "TOKEN"];
  // Cards: "<set>_<rarity>" (BASE_LEGENDARY), keeping the card's own set; artifacts: the rarity alone.
  const rarityList = (c) => {
    if (c.type === "Artifact") return RARITIES.filter((r) => r !== "TOKEN" && r !== "DETERMINATION");
    const set = /^([A-Z0-9]+)_/.exec(c.rarity || "");
    return RARITIES.map((r) => `${set ? set[1] : "BASE"}_${r}`);
  };
  const SOULS = ["DETERMINATION", "BRAVERY", "INTEGRITY", "JUSTICE", "KINDNESS", "PATIENCE", "PERSEVERANCE", "SWITCH"];
  // Names a card's text may mention, for the text box's hints: the gallery's one-word names and its artifacts.
  const galleryNames = () => { if (!gal.at && !gal.loading && !gal.error) refreshGallery(); return gal.approved.flatMap((p) => (p.parts || []).filter((c) => c.name).map((c) => ({ name: c.name, underline: c.type === "Artifact" }))); };
  // opts: live() (something changed: update what's drawn outside this form), note (what the top line says), artOnly (a
  // picture-only card gets art, not a new picture), tiles (show each card next to its fields), reset, resetLabel, close (false: no button)
  function editBox(ed, post, opts = {}) {
    const cur = (i) => editedPart(post.parts[i], ed.parts[i]);
    const tiles = post.parts.map(() => (opts.tiles ? h("div", { class: "wz-gl-zoom" }) : null));
    const show = () => { const all = post.parts.map((_, i) => cur(i)); tiles.forEach((t, i) => { if (t) { t.replaceChildren(tile(all[i], all)); requestAnimationFrame(() => fitText(t)); } }); };
    const changedNow = () => { show(); if (opts.live) opts.live(); };
    const set = (i, k, v) => { const e = ed.parts[i]; if (v === undefined || v === post.parts[i][k] || (v === "" && !post.parts[i][k])) delete e[k]; else e[k] = v; changedNow(); };
    const field = (label, input) => h("label", { class: "wz-gl-edf" }, h("span", { text: label }), input);
    const text = (i, k, max) => h("input", { type: "text", maxLength: max, value: cur(i)[k] || "", oninput: (ev) => set(i, k, ev.target.value.trim() || undefined) });
    const num = (i, k) => h("input", { type: "number", min: 0, max: 99, step: 1, value: cur(i)[k] ?? "", oninput: (ev) => { const n = parseInt(ev.target.value, 10); set(i, k, Number.isInteger(n) ? Math.max(0, Math.min(99, n)) : undefined); } });
    const pick = (i, k, list) => h("select", { onchange: (ev) => set(i, k, ev.target.value || undefined) },
      [...new Set(["", ...list, cur(i)[k] || ""])].map((v) => h("option", { value: v, text: v || "(none)", selected: (cur(i)[k] || "") === v })));
    const cards = post.parts.map((c, i) => {
      const stats = c.type === "Monster" || c.type === "Spell";
      const flat = c.picture && !opts.artOnly;
      const pic = h("input", { type: "file", accept: "image/png", onchange: async (ev) => {
        const f = ev.target.files[0];
        if (!f) return;
        if (f.type !== "image/png") return say("The picture must be a PNG.");
        if (f.size > 150 * 1024) return say("That picture is over 150 KB.");
        const e = ed.parts[i], data = await readPng(f);
        delete e.art; delete e.picture;
        e[flat ? "picture" : "art"] = data;
        changedNow();
      } });
      const box = h("div", { class: "wz-gl-edcard" },
        h("b", { text: `${post.parts.length > 1 ? `Card ${i + 1}: ` : ""}${c.type}` }),
        c.picture && opts.artOnly ? h("div", { class: "wz-gl-note", text: "This one is only a picture. Add its art, and it's drawn as a card with the text and stats you give it here." }) : null,
        h("div", { class: "wz-gl-edrow" },
          field("Name", text(i, "name", 40)),
          stats ? field("Cost", num(i, "cost")) : null,
          c.type === "Monster" ? [field("ATK", num(i, "atk")), field("HP", num(i, "hp"))] : null,
          field("Rarity", pick(i, "rarity", rarityList(c))),
          field("Soul", pick(i, "soul", SOULS))),
        h("div", { class: "wz-gl-edf" }, h("span", { text: "Text" }), markupBox({ value: cur(i).desc, names: galleryNames, auto: () => post.parts.filter((x) => x !== c).map((x) => x.name), onInput: (t) => set(i, "desc", t.trim()) })),
        field(flat ? "Picture (full card PNG)" : "Art (PNG)", pic));
      return tiles[i] ? h("div", { class: "wz-gl-edpair" }, tiles[i], box) : box;
    });
    show();
    return h("div", { class: "wz-gl-edit" },
      h("div", { class: "wz-gl-note", text: opts.note || "Your changes show above. Approving sends the author a note saying what changed (and your reason, if you wrote one)." }),
      post.kind === "set" ? field("Set name", h("input", { type: "text", maxLength: 40, value: ed.title || post.title, oninput: (ev) => { ed.title = ev.target.value.trim(); changedNow(); } })) : null,
      cards,
      h("div", { class: "wz-gl-bar" },
        button(opts.resetLabel || "Undo my changes", opts.reset || (() => { rev.edit[post.id] = { parts: post.parts.map(() => ({})), title: "" }; render(); })),
        opts.close === false ? null : button("Close", opts.close || (() => { delete rev.edit[post.id]; render(); }), { title: "Stop changing it (your changes are dropped)" })));
  }
  const uploadList = () => rev.list;
  const uploadPost = (p) => rev.posts[p.id];
  function uploadsView() {
    const list = uploadList();
    const head = h("div", { class: "wz-gl-bar" },
      h("b", { text: rev.loading && !rev.at ? "Loading uploads…" : `${list.length} upload${list.length === 1 ? "" : "s"} waiting` }),
      h("span", { class: "wz-gl-grow" }),
      button("↻ Refresh", () => refreshReview(true), { title: "Look for new uploads" }));
    if (rev.error) return h("div", {}, head, h("div", { class: "wz-gl-issues", text: rev.error }));
    if (!list.length && rev.at) return h("div", {}, head, h("p", { class: "wz-gl-note", text: "Nothing to review. New uploads appear here." }));
    const one = (p) => {
      const raw = uploadPost(p);
      const ed = rev.edit[p.id];
      const asEdited = () => (raw && ed ? { ...raw, title: (raw.kind === "set" && ed.title) || raw.title, parts: raw.parts.map((c, i) => editedPart(c, ed.parts[i])) } : raw);
      const post = asEdited();
      const reason = h("input", { type: "text", placeholder: "Reason (optional; sent to them as a note they can answer)", maxLength: 300, value: rev.reasons[p.id] || "", oninput: (e) => { rev.reasons[p.id] = e.target.value; } });
      const approveBtn = button("", () => decide(p.id, true), { primary: true, title: p.contest ? "Accept it into the contest" : "Add it to the gallery (one commit on the gallery branch)" });
      const rejectBtn = button("Reject", () => decide(p.id, false), { title: "Don't add it; the author sees it as not approved" });
      approveBtn.disabled = rejectBtn.disabled = !!rev.busy[p.id] || !post;
      const shown = post ? h("div", { class: `wz-gl-item${p.kind === "set" ? " set" : ""}` }) : null;
      const live = () => {
        const x = asEdited();
        approveBtn.textContent = rev.busy[p.id] || (editsFor(p.id) ? "Approve with changes" : "Approve");
        if (!shown) return;
        shown.replaceChildren(...[p.kind === "set" ? h("div", { class: "wz-gl-sethead" }, h("div", { class: "wz-gl-setname", text: x.title })) : null,
          h("div", { class: "wz-gl-row" }, x.parts.map((c) => hoverable(h("div", { class: "wz-gl-zoom" }, tile(c, x.parts)), c, null)))].filter(Boolean));
        requestAnimationFrame(() => fitText(shown));
      };
      live();
      return h("div", { class: "wz-gl-revpost" },
        h("div", { class: "wz-gl-revmeta" },
          h("b", { text: p.title || "(no name)" }),
          p.contest ? h("span", { class: "wz-gl-ctag", text: `Contest: ${p.contestTitle || p.contest}`, title: "Entered in this contest: check it follows the theme and rules" }) : null,
          h("span", { class: "dim", text: ` ${p.kind === "set" ? `set of ${post ? post.parts.length : "?"}` : post ? post.parts[0].type : ""} · by ` }), h("b", { text: p.author }),
          h("span", { class: "dim", text: ` · ${new Date(p.postedAt).toLocaleString()} · #${p.id}` })),
        shown || h("p", { class: "wz-gl-note", text: "Loading its cards…" }),
        h("div", { class: "wz-gl-bar wz-gl-revactions" }, approveBtn, rejectBtn, reason,
          button("Note…", () => noteOn({ id: p.id, title: p.title }), { title: "Ask the author something before deciding (they can answer)" }),
          isOwner() && raw && !ed ? button("Change…", () => { rev.edit[p.id] = { parts: raw.parts.map(() => ({})), title: "" }; render(); }, { title: "Change its name, text, picture or stats before approving" }) : null),
        themes.uploadRows(p.id, post),
        isOwner() && raw && ed ? editBox(ed, raw, { live }) : null,
        contextBox(p, post));
    };
    const note = h("p", { class: "wz-gl-note", text: "Each upload is shown exactly as it will look in Browse. Approving adds it to the gallery for everyone (contest entries: to the contest)." });
    return h("div", {}, head, note, h("div", { class: "wz-gl-revposts" }, list.map(one)));
  }
  // ---- what else the uploader has posted (reposts, near copies) ----
  // Every account in their voter group (alts that shared an install); for a
  // contest entry, their other entries in that contest. Posts no longer in the
  // gallery show as text only. Opens by itself when a card name matches.
  const CTX_LABEL = { approved: "in the gallery", pending: "waiting", rejected: "rejected", removed: "taken down" };
  const CTX_WAS = { approved: "it was in the gallery", pending: "it was waiting", rejected: "it was rejected", removed: "it was taken down" };
  const daysAgo = (t) => (t ? Math.max(0, Math.floor((Date.now() - t) / 864e5)) : 0);
  const nameKey = (x) => String(x || "").trim().toLowerCase();
  function loadContext(id) {
    if (rev.ctx[id]) return;
    rev.ctx[id] = { loading: true };
    reviewContext(reviewerKey(), id).then((d) => { rev.ctx[id] = { data: d || { posts: [] } }; }, (e) => { rev.ctx[id] = { error: errText(e) }; })
      .then(() => { if (open && tab === "review") render(); });
  }
  function contextBox(p, post) {
    loadContext(p.id);
    const c = rev.ctx[p.id];
    if (!c || c.loading) return h("div", { class: "wz-gl-ctx dim", text: "Looking for their other posts…" });
    if (c.error) return h("div", { class: "wz-gl-ctx wz-gl-issues", text: `Their other posts couldn't be loaded: ${c.error}` });
    const d = c.data;
    const list = d.posts || [];
    const where = d.contest ? `in ${d.contest.title || "this contest"}` : "in the gallery";
    const alts = d.accounts && d.accounts.length > 1 ? ` Accounts: ${d.accounts.join(", ")}.` : "";
    if (!list.length) return h("div", { class: "wz-gl-ctx dim", text: `No other posts ${where}.${alts}` });
    const names = new Set([nameKey(p.title), ...((post && post.parts) || []).map((x) => nameKey(x.name))].filter(Boolean));
    const same = (o) => names.has(nameKey(o.title)) || (o.parts || []).some((x) => names.has(nameKey(x.name)));
    const nSame = list.filter(same).length;
    const counts = {};
    list.forEach((o) => { counts[o.status] = (counts[o.status] || 0) + 1; });
    const summary = Object.entries(counts).map(([k, n]) => `${n} ${k === "deleted" ? "deleted" : CTX_LABEL[k] || k}`).join(", ");
    const isOpen = rev.ctxOpen[p.id] !== undefined ? rev.ctxOpen[p.id] : nSame > 0;
    const head = h("button", { type: "button", class: "wz-gl-ctxhead", title: "Everything this player (and any alt that shared their install) has posted here", onclick: () => { rev.ctxOpen[p.id] = !isOpen; render(); } },
      h("b", { text: `${isOpen ? "▾" : "▸"} Their other posts ${where}: ${list.length}` }),
      nSame ? h("span", { class: "wz-gl-ctxsame", text: ` · ${nSame} with a matching name` }) : null,
      h("span", { class: "dim", text: ` (${summary}).${alts}` }));
    if (!isOpen) return h("div", { class: "wz-gl-ctx" }, head);
    const items = list.map((o) => {
      const shown = o.status === "approved" && o.parts ? withArt(o) : o;
      const label = o.status === "deleted" ? `deleted by them (${CTX_WAS[o.deletedFrom] || "earlier"})` : CTX_LABEL[o.status] || o.status;
      const info = { author: o.author, days: daysAgo(o.postedAt), status: o.status === "rejected" ? "rejected" : "approved", reason: o.reason };
      return h("div", { class: `wz-gl-ctxitem${same(o) ? " same" : ""}${o.status === "approved" ? "" : " gone"}` },
        h("div", { class: "wz-gl-ctxmeta" }, h("b", { text: o.title || "(no name)" }),
          h("span", { class: "dim", text: ` · ${label}${o.reason ? `: ${o.reason}` : ""} · #${o.id}${o.author !== d.author ? ` · ${o.author}` : ""}` })),
        shown.parts ? h("div", { class: "wz-gl-revcards" }, shown.parts.map((x) => hoverable(h("div", { class: "wz-gl-zoom" }, tile(x, shown.parts)), x, info)))
          : h("div", { class: "dim", text: "Its cards weren't kept." }));
    });
    return h("div", { class: "wz-gl-ctx open" }, head, h("div", { class: "wz-gl-ctxlist" }, items));
  }

  // (a theme's card: an upload that's waiting, or a post in the gallery)
  const themePost = (id) => { if (!gal.at && !gal.loading) refreshGallery(); return rev.posts[id] || gal.approved.find((p) => p.id === id) || null; };
  // Review's sections: Uploads, Themes, Judging, Log, and (owner) Contests and Reviewers.
  // Laid out with a side menu (chosen 2026-10-28 from three prototypes).
  function reviewView() {
    if (!reviewerKey()) return h("p", { class: "wz-gl-note", text: "Review is off." });
    const running = contests.active();
    const nUp = uploadList().length, nJudge = contests.unscored();
    const judging = ["judging", "Judging", nJudge];
    const sections = isJudge() ? [judging] : [["uploads", "Uploads", nUp], ["themes", "Themes", themes.count()]];
    if (!isJudge()) {
      if (running) sections.push(judging);
      if (staffNotes()) sections.push(["notes", "Notes", notes.staffUnread()]);
      sections.push(["log", "Log", 0]);
    }
    if (isOwner()) sections.push(["changes", "Post edits", ownEdits.count()], ["contests", "Contests", 0], ["reviewers", "Reviewers", 0], ["switches", "Kill switches", 0], ["boss", "Boss pool", 0], ["edit", "Edit cards", 0]);
    if (!sections.some(([k]) => k === rev.section)) { rev.section = sections[0][0]; if (rev.section === "judging") contests.loadJudging(true); }
    const who = rev.who ? `${isJudge() ? "Judging" : "Reviewing"} as ${rev.who.name}${realRole() === "owner" ? " (owner)" : ""}${viewAs ? `, previewing ${viewAs}` : ""}` : "";
    const body = rev.section === "themes" ? themes.view(themePost, () => { refreshReview(true); refreshGallery(true); }, gal.approved) : rev.section === "changes" ? ownEdits.view(() => refreshReview(true)) : rev.section === "edit" ? editPosts.view() : rev.section === "boss" ? bossPool.view() : rev.section === "notes" ? notes.staffView() : rev.section === "log" ? logView() : rev.section === "reviewers" ? reviewersView() : rev.section === "switches" ? switchesView() : rev.section === "judging" ? contests.judgingView()
      : rev.section === "contests" ? contests.manageView() : uploadsView();
    const count = (n) => (n ? h("span", { class: "n", text: String(n) }) : null);
    const menu = h("div", { class: "wz-gl-rmenu wz-gl-revtabs" },
      sections.map(([k, label, n]) => h("button", { type: "button", class: rev.section === k ? "on" : "", onclick: () => openSection(k) }, h("span", { text: label }), count(n))),
      h("div", { class: "who wz-gl-rwho", text: who }),
      realRole() === "owner" ? h("div", { class: "who" }, viewAsControl()) : null);
    return h("div", { class: "wz-gl-rv" }, h("div", { class: "wz-gl-rside" }, menu, h("div", {}, tokenWarning(), body)));
  }
  // Owner only: the Worker's GitHub key lasts a year at most. Without it,
  // approvals and contest results can't be published.
  function tokenWarning() {
    const d = realRole() === "owner" && rev.health ? rev.health.tokenDaysLeft : null;
    if (d === null || d === undefined || d >= 30) return null;
    const when = rev.health.tokenExpires ? ` (${new Date(rev.health.tokenExpires.replace(" UTC", "Z").replace(" ", "T")).toLocaleDateString()})` : "";
    return h("div", { class: "wz-gl-issues wz-gl-tokenwarn" }, d <= 0
      ? `The gallery server's GitHub key has run out${when}. Approvals and contest results can't be published until you make a new one: see "Once a year" in the Worker's README.`
      : `The gallery server's GitHub key runs out in ${d} day${d === 1 ? "" : "s"}${when}. Make a new one before then: see "Once a year" in the Worker's README.`);
  }
  function openSection(k) {
    rev.section = k;
    rev.sectionError = "";
    if (k !== "reviewers") rev.newKey = null; // a new key is shown once, then gone
    if (k === "themes") refreshGallery();
    if (k === "log") loadLog();
    if (k === "notes") { notes.reset(); notes.refreshStaff(true); }
    if (k === "reviewers") { loadReviewers(); contests.refresh(); }
    if (k === "switches") { loadPause(); loadDuels(); }
    if (k === "boss") bossPool.load(true);
    if (k === "judging") contests.loadJudging(true);
    if (k === "contests") contests.refresh(true);
    render();
  }
  const ago = (t) => {
    if (!t) return "never";
    const m = Math.max(0, Math.round((Date.now() - t) / 60000));
    return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 48 * 60 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`;
  };
  async function loadLog() {
    try { rev.log = (await reviewLog(reviewerKey(), realRole() === "owner" ? rev.logOnly : "")).log; rev.sectionError = ""; } catch (e) { rev.sectionError = errText(e); }
    if (open && tab === "review") render();
  }
  // The owner undoes a decision or a score (two clicks), straight from the log.
  async function undoEntry(l) {
    try {
      const r = await reviewUndo(reviewerKey(), l.n);
      say(l.action === "score" ? `Undid ${l.who}'s score on "${l.title || ""}".` : `Undid "${l.title || ""}" (${ACTIONS[l.action] || l.action} by ${l.who}). It's ${r && r.status === "approved" ? "back in the gallery" : "waiting for review again"}.`);
      if (l.post) delete draft.gone[l.post];
      gal.at = 0;
      if (l.action === "score") contests.loadJudging(true); else { refreshReview(true); contests.refresh(true); }
    } catch (err) { say(`Couldn't undo it: ${errText(err)}`); }
    loadLog();
  }
  async function loadReviewers() {
    try { rev.reviewers = (await reviewersList(reviewerKey())).reviewers; rev.sectionError = ""; } catch (e) { rev.sectionError = errText(e); }
    if (open && tab === "review") render();
  }
  const ACTIONS = { approve: "approved", edit: "changed", reject: "rejected", remove: "removed", add_reviewer: "added reviewer", add_judge: "added judge", revoke_reviewer: "revoked key of", close_room: "closed",
    contest_create: "started contest", contest_edit: "edited contest", contest_archive: "published the results of", contest_delete: "deleted contest",
    undo: "undid", undo_score: "undid a score on", theme_approve: "approved a theme on", theme_reject: "refused a theme on", theme_remove: "took down a theme on", change_accept: "accepted an edit of", change_reject: "didn't accept an edit of", score: "scored", note_open: "started a note on", note_close: "closed the note on", pause: "set" };
  // One log line. A score reads "Judy scored "X" #10j 4.5 (was 3)"; a cleared one "cleared their score on".
  // 1.18: what a rejected or removed post was (text only), under its log line.
  const statLine = (c) => [c.type, c.cost !== undefined ? `${c.cost} cost` : "", c.atk !== undefined ? `${c.atk}/${c.hp}` : "", c.rarity || "", c.soul || ""].filter(Boolean).join(" · ");
  function wasBox(l) {
    const w = l.was;
    return h("div", { class: "wz-gl-was" },
      h("div", { class: "dim", text: `${w.kind === "set" ? `Set "${w.title}", ` : ""}by ${w.author}` }),
      w.parts.map((c) => h("div", {}, h("b", { text: c.name || "(no name)" }), h("span", { class: "dim", text: ` · ${statLine(c)}` }), c.desc ? h("div", { class: "wz-gl-wastext", text: c.desc }) : null)));
  }
  function logLine(l) {
    const canUndo = realRole() === "owner" && !viewAs && l.undo && l.undo.ok;
    const what = l.action === "score" && !l.detail ? "cleared their score on" : ACTIONS[l.action] || l.action;
    return h("div", { class: l.undoneAt ? "undone" : "" },
      h("b", { text: l.who }), ` ${what} `,
      l.post ? h("span", { text: `"${l.title || ""}" #${l.post}` }) : h("b", { text: l.detail || "" }),
      l.action === "score" && l.detail ? [" ", h("b", { text: l.detail })] : null,
      l.action === "score" && l.prev ? h("span", { class: "dim", text: ` (was ${l.prev})` }) : null,
      l.post && l.detail && l.action !== "score" && !/^note_/.test(l.action) ? h("span", { class: "dim", text: ` (${l.detail})` }) : null,
      /^note_/.test(l.action) && l.detail && staffNotes() ? [" ", h("button", { type: "button", class: "wz-nt-btn", text: "View", title: "Read this note", onclick: () => { rev.section = "notes"; notes.openThread(l.detail, "staff"); } })] : null,
      l.post && !/^note_/.test(l.action) && staffNotes() ? [" ", h("button", { type: "button", class: "wz-nt-btn", text: "✉", title: "Start a note with the post's author", onclick: () => noteOn({ id: l.post, title: l.title }) })] : null,
      h("span", { class: "dim", text: ` · ${ago(l.at)}` }),
      l.undoneAt ? h("span", { class: "dim", text: ` · undone by ${l.undoneBy || "the owner"}` }) : null,
      canUndo ? removeButton({ rerender: render }, l, { label: "Undo", confirm: "Undo it?", title: l.action === "approve" ? "Take it out of the gallery and put it back in Uploads" : l.action === "reject" ? "Put it back in Uploads" : l.action === "remove" ? "Put it back where it was" : "Give back the judge's score before this", run: undoEntry }) : null,
      l.was ? [" ", h("button", { type: "button", class: "wz-nt-btn", text: rev.wasOpen[l.n] ? "▾ What it was" : "▸ What it was", title: "Its names, stats and text (pictures aren't kept)", onclick: () => { rev.wasOpen[l.n] = !rev.wasOpen[l.n]; render(); } })] : null,
      l.was && rev.wasOpen[l.n] ? wasBox(l) : null);
  }
  function logView() {
    const owner = realRole() === "owner" && !viewAs;
    const pick = (k) => { rev.logOnly = k; rev.log = null; render(); loadLog(); };
    const filters = owner ? h("span", { class: "wz-gl-sizes" }, [["", "All"], ["decisions", "Decisions"], ["scores", "Judge scores"]].map(([k, label]) =>
      button(label, () => pick(k), { cls: (rev.logOnly || "") === k ? "wz-gl-on" : "", title: k === "scores" ? "Every score judges gave (only you see these)" : "" }))) : null;
    const head = h("div", { class: "wz-gl-bar" }, h("b", { text: "Recent review actions" }), filters, h("span", { class: "wz-gl-grow" }), button("↻ Refresh", loadLog));
    const note = owner ? h("p", { class: "wz-gl-note", text: "You can undo approvals, rejections, removals and judge scores: only the latest one for each post, and not after its author deleted it." }) : null;
    if (rev.sectionError) return h("div", {}, head, h("div", { class: "wz-gl-issues", text: rev.sectionError }));
    if (!rev.log) return h("div", {}, head, h("p", { class: "wz-gl-note", text: "Loading…" }));
    if (!rev.log.length) return h("div", {}, head, h("p", { class: "wz-gl-note", text: "Nothing yet." }));
    return h("div", {}, head, note, h("div", { class: "wz-gl-revlog wz-gl-loglist" }, rev.log.map(logLine)));
  }
  async function addReviewer() {
    const name = rev.newName.trim();
    if (!name) return say("Type the reviewer's name first.");
    rev.adding = true; render();
    try {
      const judge = rev.newRole === "judge" && contests.active();
      const r = judge ? await reviewerAddJudge(reviewerKey(), name) : await reviewerAdd(reviewerKey(), name);
      rev.newKey = { name: r.name, key: r.key, role: r.role };
      rev.newName = "";
      await loadReviewers();
    } catch (e) { say(`Couldn't add ${name}: ${errText(e)}`); }
    rev.adding = false;
    render();
  }
  async function revokeReviewer(r) {
    try {
      await reviewerRevoke(reviewerKey(), r.id);
      say(`Revoked ${r.name}'s key. It stops working now.`);
      await loadReviewers();
    } catch (e) { say(`Couldn't revoke ${r.name}: ${errText(e)}`); render(); }
  }
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(text).then(() => true, () => false);
    return Promise.resolve(false);
  }
  function reviewersView() {
    const nameBox = h("input", { type: "text", placeholder: "Their name", maxLength: 30, value: rev.newName, oninput: (e) => { rev.newName = e.target.value; }, onkeydown: (e) => { if (e.key === "Enter") addReviewer(); } });
    const running = contests.active();
    if (!running) rev.newRole = "reviewer";
    const judge = rev.newRole === "judge";
    const addBtn = button(rev.adding ? "Adding…" : judge ? "Add judge" : "Add reviewer", addReviewer, { primary: true, title: judge ? `Make a judge key for "${running.title}"` : "Make a new review key for them" });
    addBtn.disabled = rev.adding;
    const roleBtns = running ? [
      button("Reviewer", () => { rev.newRole = "reviewer"; render(); }, { cls: !judge ? "wz-gl-on" : "", title: "Reviews uploads and can remove posts. Can also score contests." }),
      button(`Judge: ${running.title}`, () => { rev.newRole = "judge"; render(); }, { cls: judge ? "wz-gl-on" : "", title: "Only scores this contest's entries; stops working when its results are published" })
    ] : null;
    const parts = [h("p", { class: "wz-gl-note", text: "Each person gets their own key. Reviewers approve, reject and remove posts, and score contests. Judges only score the running contest, and their key stops working when its results are published. Only your key can add or revoke keys." }),
      h("div", { class: "wz-gl-bar" }, roleBtns, nameBox, addBtn)];
    if (rev.newKey) {
      const keyBox = h("input", { type: "text", readOnly: true, value: rev.newKey.key, class: "wz-gl-key", onfocus: (e) => e.target.select() });
      parts.push(h("div", { class: "wz-gl-rev wz-gl-newkey" },
        h("div", {}, h("b", { text: `${rev.newKey.name}'s ${rev.newKey.role === "judge" ? "judge " : ""}key` }), h("span", { class: "dim", text: " (shown once: it isn't stored anywhere, so copy it now)" })),
        h("div", { class: "wz-gl-bar" }, keyBox,
          button("Copy", () => copyText(rev.newKey.key).then((ok) => { if (ok) say("Copied."); else { keyBox.focus(); say("Press Ctrl+C to copy."); } })),
          button("Done", () => { rev.newKey = null; render(); })),
        h("div", { class: "dim", text: "Send it to them privately (a DM, not a channel). They enter it with the key button (⚿) at the top right of the gallery, in the Card Maker or on the gallery website." })));
    }
    if (rev.sectionError) parts.push(h("div", { class: "wz-gl-issues", text: rev.sectionError }));
    else if (!rev.reviewers) parts.push(h("p", { class: "wz-gl-note", text: "Loading…" }));
    else if (!rev.reviewers.length) parts.push(h("p", { class: "wz-gl-note", text: "No reviewers yet." }));
    else parts.push(h("div", { class: "wz-gl-revlog" }, rev.reviewers.map((r) => h("div", { class: "wz-gl-bar" },
      h("b", { text: r.name }),
      h("span", { class: "dim", text: `${r.role === "judge" ? `judge${running && running.id === r.contest ? ` (${running.title})` : ""}` : "reviewer"} · added ${ago(r.addedAt)} · last used ${ago(r.lastUsedAt)}` }),
      h("span", { class: "wz-gl-grow" }),
      removeButton({ rerender: render }, r, { label: "Revoke", confirm: "Revoke?", title: `Stop ${r.name}'s key working`, run: revokeReviewer })))));
    return h("div", {}, ...parts);
  }
  // 1.8.0: the kill switches (owner only). A paused area answers players "paused"
  // at once (your key still works); made for a phone: two big buttons.
  async function loadPause() {
    try { rev.pause = await pauseGet(reviewerKey()); rev.pauseNote = rev.pause.note || ""; rev.sectionError = ""; } catch (e) { rev.sectionError = errText(e); }
    if (open && tab === "review") render();
  }
  async function setPause(change) {
    if (rev.pausing) return;
    rev.pausing = true; render();
    try { rev.pause = await pauseSet(reviewerKey(), { ...change, note: rev.pauseNote.trim() }); say("Saved. Every player sees it within about 15 seconds."); loadDuels(); }
    catch (e) { say(`Couldn't change it: ${errText(e)}`); }
    rev.pausing = false; render();
  }
  // 1.10.0: Deltacards rooms and matches, under the switches
  async function loadDuels() { try { rev.duels = (await duelsGet(reviewerKey())).games; rev.duelsError = ""; } catch (e) { rev.duelsError = errText(e); } if (open && tab === "review") render(); }
  async function closeRoom(g) { try { rev.duels = (await duelClose(reviewerKey(), g.id)).games; rev.duelsError = ""; say("Closed. Both players were told."); } catch (e) { say(`Couldn't close it: ${errText(e)}`); } render(); }
  function duelsView() {
    const list = rev.duels || []; const line = (g) => h("div", { class: "wz-gl-bar" }, h("b", { text: g.title || "Match by link" }), h("span", { class: "dim", text: `${g.names.join(" vs ")} · ${g.live ? "playing" : g.names.length > 1 ? "in the room" : "waiting"} · ${ago(g.at)}` }), h("span", { class: "wz-gl-grow" }),
      removeButton({ rerender: render }, g, { label: "Close", confirm: "Close it?", title: "Close this for both players", run: closeRoom }));
    return h("div", { class: "wz-gl-rev", style: { padding: "10px" } }, h("div", { class: "wz-gl-bar" }, h("b", { text: "Rooms and matches" }), h("span", { class: "wz-gl-grow" }), button("Refresh", loadDuels)),
      rev.duelsError ? h("div", { class: "wz-gl-issues", text: rev.duelsError }) : !rev.duels ? h("p", { class: "wz-gl-note", text: "Loading…" }) : list.length ? h("div", { class: "wz-gl-revlog" }, list.map(line)) : h("p", { class: "wz-gl-note", text: "Nobody is playing right now." }));
  }
  function switchesView() {
    if (rev.sectionError) return h("div", { class: "wz-gl-issues", text: rev.sectionError });
    if (!rev.pause) return h("p", { class: "wz-gl-note", text: "Loading…" });
    const row = (k, label, what) => {
      const on = !!rev.pause[k];
      // Pausing takes two taps (3 s apart at most), so a stray tap on a phone does nothing.
      const armed = rev.pauseArmed === k;
      const b = button(rev.pausing ? "…" : on ? `Turn ${label} back on` : armed ? `Tap again to pause ${label}` : `Pause ${label}`, () => {
        if (on) return setPause({ [k]: false });
        if (!armed) { rev.pauseArmed = k; render(); setTimeout(() => { if (rev.pauseArmed === k) { rev.pauseArmed = null; render(); } }, 3000); return; }
        rev.pauseArmed = null; setPause({ [k]: true });
      }, { primary: on, title: what });
      if (!on) { b.style.background = armed ? "#c0392b" : "#6b1d1d"; b.style.borderColor = "#e55"; b.style.color = "#fff"; }
      b.disabled = rev.pausing;
      Object.assign(b.style, { minHeight: "44px", height: "auto", width: "100%", maxWidth: "360px", fontSize: "15px", whiteSpace: "normal" });
      return h("div", { class: "wz-gl-rev", style: { padding: "10px" } },
        h("div", {}, h("b", { text: label }), " ", h("span", { class: on ? "red" : "green", style: { color: on ? "#f77" : "#7f7" }, text: on ? "PAUSED" : "running" })),
        h("div", { class: "dim", text: what }), h("div", { style: { marginTop: "6px" } }, b));
    };
    const note = h("input", { type: "text", maxLength: 200, value: rev.pauseNote, placeholder: "Optional message for players (e.g. Back tomorrow.)", style: { width: "100%", maxWidth: "420px" }, oninput: (e) => { rev.pauseNote = e.target.value; } });
    return h("div", {},
      h("p", { class: "wz-gl-note", text: "Stop the server answering players, one area at a time. Your key keeps working, so you can switch it back from here. Browsing approved posts still works (they're on GitHub)." }),
      row("gallery", "Card Gallery", "Uploads, votes, totals, notes, contests, and review for every key but yours."),
      row("stats", "Usage Statistics", "Statistics, sending games, Profile and History extras. Games wait on players' devices; Download / Delete My Data still work."),
      row("watch", "Live matches", "Watching matches (Boss Mode and Deltacards): the home page list and watching. Boss rooms are closed; two-player matches go on."),
      row("duel", "Multiplayer", "Deltacards matches between players: new rooms, joining, the list. Open rooms and running matches are closed."),
      duelsView(),
      h("div", { class: "wz-gl-bar", style: { marginTop: "8px" } }, note),
      h("p", { class: "dim", text: rev.pause.at ? `Last changed ${ago(rev.pause.at)}${rev.pause.by ? ` by ${rev.pause.by}` : ""}. A flood of traffic needs Cloudflare's own switch (see the handbook).` : "A flood of traffic needs Cloudflare's own switch (see the handbook)." }));
  }

  // Your own post, taken back (Browse: Cancel / Delete; Contest: Withdraw).
  async function deleteMine(e) {
    try {
      const r = await deleteOwnPost(e.id);
      const was = (r && r.was) || e.status;
      const wasEntry = acct.posts.some((p) => p.id === e.id && p.contest && (p.status === "pending" || p.status === "approved"));
      delete draft.uploads[e.id];
      // GitHub's copy of the gallery lags a few minutes: keep it hidden here meanwhile.
      if (was === "approved") { draft.gone[e.id] = Date.now(); gal.approved = gal.approved.filter((p) => p.id !== e.id); }
      saveDraft();
      acct.posts = acct.posts.filter((p) => p.id !== e.id);
      say(wasEntry ? `Withdrew "${e.title}". Its slot is free again.` : was === "pending" ? `Cancelled "${e.title}".` : was === "approved" ? `Deleted "${e.title}" from the gallery.` : `Deleted "${e.title}".`);
      if (wasEntry) { refreshMe(true); contests.refresh(true); }
      render();
    } catch (err) { say(`Couldn't take it back: ${errText(err)}`); render(); }
  }
  async function removePost(e) {
    try {
      await reviewRemove(reviewerKey(), e.id);
      say(`Removed ${e.id} from the gallery.`);
      draft.gone[e.id] = Date.now(); saveDraft();
      gal.approved = gal.approved.filter((p) => p.id !== e.id);
      render();
      refreshGallery(true);
    } catch (err) { say(`Couldn't remove ${e.id}: ${errText(err)}`); }
  }
  const currentVotes = () => {
    const cur = { ...acct.votes };
    Object.entries(voteQueue.pending()).forEach(([id, v]) => { if (v) cur[id] = v; else delete cur[id]; });
    return cur;
  };
  const errText = (e) => (e instanceof ApiError ? e.message : "Something went wrong.");

  // Linked (or switched) on the Wizascript tab: show it here too.
  onAccountChange((name) => { if (name !== acct.account) { linking = null; refreshMe(true); } });

  // ---- contests (contest.js) ----
  const contests = createContests({
    say: (t) => say(t),
    render: () => render(),
    changed: () => { notify(); if (open && (tab === "contest" || tab === "review" || tab === "submit")) render(); },
    errText,
    hoverable: (el, p, e) => hoverable(el, p, e),
    acct,
    draft,
    reviewerKey,
    who: () => (rev.who ? { ...rev.who, role: role() } : null),
    wheelPages: () => !wheelPages || wheelPages(),
    hideHover: () => hideHover(),
    keyRejected: (code) => onKeyRejected(code),
    refreshMe: (f) => refreshMe(f),
    deleteMine: (e) => deleteMine(e),
    startEntry(id) { submitTo = id; setView("submit"); say("Add the cards to enter, then Review upload."); }
  });

  // ---- post notes (notes.js) ----
  const notes = createNotes({
    reviewerKey,
    isStaff: () => !!reviewerKey() && (realRole() === "owner" || realRole() === "reviewer"),
    say: (t) => say(t),
    render: () => { if (open) render(); },
    errText,
    changed: () => { notify(); if (open && (tab === "notes" || tab === "review" || tab === "browse")) render(); }
  });
  const staffNotes = () => !!reviewerKey() && !isJudge() && role() !== "player" && (realRole() === "owner" || realRole() === "reviewer");
  function noteOn(post) { tab = "review"; rev.section = "notes"; notes.startNote(post); setView("review"); }

  async function refreshMe(force) {
    if (acct.loading || (!force && acct.loaded && Date.now() - acct.at < 30e3)) return;
    acct.loading = true;
    try {
      const me = await getMe();
      Object.assign(acct, { loaded: true, account: me.account || null, cooldownUntil: me.cooldownUntil || null, votes: me.votes || {}, posts: me.posts || [], themes: Array.isArray(me.themes) ? me.themes : null, changes: Array.isArray(me.changes) ? me.changes : null, contest: me.contest || null, error: "", at: Date.now() });
      accountChanged(acct.account, acct.cooldownUntil);
      if (acct.account) notes.refreshMine(force);
      pruneUploads(Object.fromEntries(acct.posts.map((p) => [p.id, p.status])), new Set(gal.approved.map((p) => p.id)));
    } catch (e) {
      acct.error = errText(e);
    } finally {
      acct.loading = false;
      if (open) render();
    }
  }
  async function refreshGallery(force) {
    if (gal.loading || (!force && gal.at && Date.now() - gal.at < 60e3)) return;
    gal.loading = true;
    if (open && tab === "browse") render();
    try {
      const [approved, totals] = await Promise.all([getIndex(), getTotals()]);
      gal.approved = editPosts.fresh(approved);
      gal.totals = (totals && totals.totals) || {};
      gal.base = { ...acct.votes };
      gal.error = "";
      gal.at = Date.now();
    } catch (e) {
      gal.error = errText(e);
    } finally {
      gal.loading = false;
      if (open) render();
    }
  }

  // ---- linking: prove which Undercards account this is, once ----
  let linkWatch = null;
  function stopWatch() { clearInterval(linkWatch); linkWatch = null; }
  async function startLink() {
    say("Getting a link code…");
    try {
      linking = await linkStart();
      say("");
      if (watchLink) {
        stopWatch();
        const until = Math.min(Date.now() + 180e3, linking.expiresAt || Infinity);
        linkWatch = setInterval(() => {
          if (!linking || Date.now() > until) return stopWatch();
          checkLink(true);
        }, 5000);
      }
    } catch (e) { say(errText(e)); }
    render();
  }
  // quiet: the automatic check (watchLink) says nothing unless it worked.
  let checking = false;
  async function checkLink(quiet) {
    if (checking) return;
    checking = true;
    if (!quiet) say("Looking for your line in void…");
    try {
      const r = await linkCheck();
      if (r.linked) {
        linking = null;
        stopWatch();
        acct.account = r.account;
        acct.cooldownUntil = r.cooldownUntil || null;
        accountChanged(r.account, r.cooldownUntil, true);
        say(`Linked as ${r.account}.`);
        refreshMe(true);
        refreshGallery(true);
      } else if (!quiet) say(r.message || "Not seen yet. Send the line in void, then check again.");
      else { checking = false; return; } // nothing new: no redraw
    } catch (e) {
      if (e.code === "cooldown") { stopWatch(); say(`This install switched accounts less than 24 hours ago. You can switch again ${new Date(e.extra.cooldownUntil).toLocaleString()}.`); }
      else if (e.code === "code_expired") { linking = null; stopWatch(); say("That code expired. Press Link my account again."); }
      else if (!quiet) say(errText(e));
    }
    checking = false;
    render();
  }
  function accountBox() {
    if (acct.error && !acct.loaded) {
      return h("span", { class: "wz-gl-acct" }, h("span", { class: "wz-gl-acct-err", text: "Gallery server unreachable" }), " ", button("Retry", () => { acct.error = ""; refreshMe(true); }));
    }
    if (!acct.loaded) return h("span", { class: "wz-gl-acct dim", text: "Checking your account…" });
    if (acct.account) {
      return h("span", { class: "wz-gl-acct", title: "Your posts and votes count as this Undercards account" },
        "Linked as ", h("b", { text: acct.account }), " ",
        linking ? null : button("Switch", () => startLink(), { title: "Link this install to a different Undercards account (once a day at most)", cls: "wz-gl-small" }));
    }
    return h("span", { class: "wz-gl-acct" }, linking ? h("span", { class: "dim", text: "Linking…" }) : button("Link my account", () => startLink(), { primary: true, title: "Prove which Undercards account you are, once, to post and vote" }));
  }
  function linkBox() {
    if (!linking) return null;
    const mins = Math.max(0, Math.round((linking.expiresAt - Date.now()) / 60e3));
    const line = h("code", { class: "wz-gl-line", text: linking.line });
    const sendBtn = button("Open void with it typed in", () => {
      if (!openVoid(linking.line)) say("This page has no chat. Copy the line and send it in void from another page.");
    }, { primary: true, title: "Opens chat room 0 with the line filled in. You press Enter." });
    sendBtn.disabled = !canOpenVoid();
    const steps = linkSteps ? linkSteps({ line: linking.line, say })
      : [h("li", {}, "Send this line in void (chat room 0) from the account you want to post and vote as: ", line, " ", sendBtn,
        canOpenVoid() ? null : h("span", { class: "dim", text: " (no chat on this page: send it from another page)" }))];
    return h("div", { class: "wz-gl-link" },
      h("b", { text: "Link your Undercards account" }),
      h("ol", {}, ...steps,
        h("li", {}, linkWatch ? "Then come back here: this page notices by itself, or press " : "Then: ", button("Check link", () => checkLink(), { primary: true }), h("span", { class: "dim", text: ` The code works for ${mins} more minute${mins === 1 ? "" : "s"}.` }))),
      acct.account ? h("div", { class: "dim", text: `Switching from ${acct.account}: an install can switch accounts once a day, and accounts that share an install count as one voter.` }) : null,
      privacyLine("Linking keeps your account name, its Undercards id and this device on the Wizascript server."),
      button("Cancel", () => { linking = null; stopWatch(); say(""); render(); }, { cls: "wz-gl-small" }));
  }

  const status = h("span", { class: "wz-gl-status" });
  const say = (t) => { status.textContent = t; };
  const tabs = h("div", { class: "wz-gl-bar wz-gl-tabs" });
  const content = h("div", { class: "wz-gl-content" });
  const hover = h("div", { class: "wz-gl-hover" });
  const panel = h("div", { class: "wz-gl-panel" }, tabs, content, hover);
  const fileInput = h("input", { type: "file", accept: ".uceditor,.json,application/json,image/png", multiple: true, style: { display: "none" } });
  panel.appendChild(fileInput);

  // ---- Card size ----
  const sizeOf = () => SIZES.find((x) => x[0] === draft.cardSize) || SIZES[1];
  function applyZoom() {
    let z = sizeOf()[2];
    if (!z) {
      const w = content.clientWidth || panel.clientWidth - 20;
      const pad = tab === "submit" ? 14 + 4 : 0; // a tray part's border and padding
      const cols = Math.max(1, Math.floor((w + GAP) / (176 + pad + GAP)));
      z = Math.max(.5, Math.min(2.5, ((w + GAP) / cols - GAP - pad) / 176));
    }
    z = Math.round(z * 100) / 100;
    if (panel.style.getPropertyValue("--wz-gl-z") === String(z)) return false;
    panel.style.setProperty("--wz-gl-z", String(z));
    return true;
  }
  let fitTimer = null, lastBox = "";
  new ResizeObserver(() => {
    if (!open) return;
    const box = panel.clientWidth + "x" + panel.clientHeight;
    if (box === lastBox) return;
    lastBox = box;
    const zoomed = !sizeOf()[2] && applyZoom();
    if (!zoomed && tab !== "browse" && tab !== "contest") return;
    clearTimeout(fitTimer);
    fitTimer = setTimeout(() => { if (tab === "browse" && browseCtl) browseCtl.layout(); else if (tab === "contest") contests.layout(); else refit(); }, 120);
  }).observe(panel);
  function sizeButtons() {
    return h("span", { class: "wz-gl-sizes", title: "Card size" },
      h("small", { text: "Size ", style: { opacity: ".7" } }),
      SIZES.map(([key, label, , title]) => button(label, () => { draft.cardSize = key; browse.page = 0; saveDraft(); render(); }, { title, cls: sizeOf()[0] === key ? "wz-gl-on" : "" })));
  }
  // Names and text shrink to fit at 100%; redo it when the frame art or size changes.
  function refit() {
    content.querySelectorAll(".wz-gl-name, .wz-gl-text > div, .wz-gl-arttext").forEach((el) => { el.style.fontSize = ""; });
    fitText(content);
  }

  // ---- Hover card: the card bigger, with its details ----
  let hoverFor = null;
  function showHover(anchor, p, e) {
    hoverFor = anchor;
    const info = e ? h("div", { class: "wz-gl-hinfo" },
      h("span", { class: "dim", text: "By " }), h("b", { text: e.author || "you" }),
      h("br"), h("span", { class: "dim", text: (e.status === "pending" ? "Uploaded " : "Posted ") + (e.days ? `${e.days} day${e.days === 1 ? "" : "s"} ago` : "today") }),
      e.status === "pending" ? [h("br"), h("span", { class: "dim", text: "Awaiting approval" })] : null,
      e.status === "rejected" ? [h("br"), h("span", { class: "wz-gl-hreason", text: e.reason ? `Not approved: ${e.reason}` : "Not approved" })] : null) : null;
    const card = h("div", { class: "wz-gl-hcard" }, tile(p, e && e.parts));
    hover.replaceChildren(...[card, info].filter(Boolean));
    hover.classList.add("on");
    requestAnimationFrame(() => {
      if (hoverFor !== anchor) return;
      fitText(hover);
      const r = anchor.getBoundingClientRect(), box = panel.getBoundingClientRect(), hr = hover.getBoundingClientRect();
      let x = r.right + 8;
      if (x + hr.width > box.right - 4) x = r.left - hr.width - 8;
      if (x < box.left + 4) x = Math.max(box.left + 4, Math.min(box.right - hr.width - 4, r.left));
      const y = Math.max(box.top + 4, Math.min(box.bottom - hr.height - 4, r.top + r.height / 2 - hr.height / 2));
      hover.style.left = x + "px"; hover.style.top = y + "px";
    });
  }
  function hideHover() { hoverFor = null; hover.classList.remove("on"); }
  const hoverable = (el, p, e) => {
    el.addEventListener("mouseenter", () => showHover(el, p, e));
    el.addEventListener("mouseleave", () => { if (hoverFor === el) hideHover(); });
    return el;
  };
  panel.addEventListener("scroll", hideHover, { passive: true });

  // View as (owner only, for checking what each role sees): a small select
  // under Review's side menu, and a badge to stop it from anywhere.
  function setViewAs(v) { viewAs = v === "owner" ? "" : v; rev.section = ""; notify(); render(); }
  function viewAsControl() {
    if (realRole() !== "owner") return null;
    return h("label", { class: "wz-gl-viewas", title: "See the gallery as another role would. Only the screens change: the server still treats your key as the owner's." }, "View as ",
      h("select", { onchange: (e) => setViewAs(e.target.value) },
        [["owner", "Owner"], ["reviewer", "Reviewer"], ["judge", "Judge"], ["player", "Player"]].map(([v, l]) => h("option", { value: v, text: l, selected: (viewAs || "owner") === v }))));
  }
  const viewAsBadge = () => (viewAs ? h("span", { class: "wz-gl-preview-as" }, `Viewing as ${viewAs} `, button("Stop", () => setViewAs("owner"), { cls: "wz-gl-small", title: "Back to your own view" })) : null);
  function render() {
    hideHover();
    browseCtl = null;
    if (!open) return;
    if (tab === "review" && !(reviewerKey() && role() !== "player")) { tab = "browse"; notify(); }
    tabs.replaceChildren(...[accountBox(), notesButton(), viewAsBadge(), status, h("span", { class: "wz-gl-grow" }), sizeButtons(), tools.length ? h("span", { class: "wz-gl-tools" }, tools) : null].filter(Boolean));
    // Browse and Contest fill the panel and turn pages instead of scrolling.
    panel.classList.toggle("browse", tab === "browse" || tab === "contest");
    applyZoom();
    if (tab === "browse") {
      const ctl = browseCtl = browseTab();
      content.replaceChildren(...[linkBox(), ctl.el].filter(Boolean));
      ctl.layout();
      // Again once the window has settled (a nav style or size just changed).
      requestAnimationFrame(() => { if (browseCtl === ctl) ctl.layout(); });
    } else if (tab === "review") {
      content.replaceChildren(reviewView());
      requestAnimationFrame(refit);
    } else if (tab === "notes") {
      content.replaceChildren(...[linkBox(), notes.mineView()].filter(Boolean));
      requestAnimationFrame(refit);
    } else if (tab === "contest") {
      content.replaceChildren(...[linkBox(), contests.view()].filter(Boolean));
      contests.layout();
      requestAnimationFrame(() => { if (open && tab === "contest") contests.layout(); });
    } else {
      content.replaceChildren(...[linkBox(), submitView()].filter(Boolean));
      requestAnimationFrame(refit);
    }
  }
  // Authors: Notes (with the unread count) once the staff have written to them.
  function notesButton() {
    if (!acct.account || !notes.hasMine()) return null;
    const n = notes.mineUnread();
    return button(n ? `Notes (${n} new)` : "Notes", () => { notes.reset(); setView("notes"); }, { cls: `${tab === "notes" ? "wz-gl-on" : ""}${n ? " wz-gl-primary" : ""}`, title: "Notes from the gallery staff about your posts" });
  }
  function setView(v) {
    if (tab === "browse" && v !== "browse") voteQueue.flush();
    themes.stop();
    if (v === "editor") { open = false; panel.classList.remove("on"); hideHover(); }
    else {
      tab = v; open = true; panel.classList.add("on"); render();
      refreshMe();
      if (v === "browse") refreshGallery();
      if (v === "review") refreshReview(true);
      if (v === "notes") notes.refreshMine(true);
      if (v === "contest" || v === "submit") contests.refresh();
    }
    notify();
  }
  checkFrameImages().then(() => { if (open) render(); });
  whenFontsReady().then(() => { if (open) render(); });
  let fontTimer = null;
  onFontsChange(() => { clearTimeout(fontTimer); fontTimer = setTimeout(() => { if (open) render(); }, 50); });
  // An artifact picture was redrawn (artpic.js) and changed size: lay the pages
  // out again without redrawing (keeps anything typed, e.g. a reject reason).
  onArtPicsChange(() => { if (!open) return; if (tab === "browse" && browseCtl) browseCtl.layout(); else if (tab === "contest") contests.layout(); });
  const changed = () => { tidySets(); saveDraft(); lastUpload = null; render(); };

  // ---- Guidelines: what's accepted (text from the sounds branch, api.js) ----
  const guide = { text: null, loading: false };
  function loadGuide() {
    if (guide.text || guide.loading) return;
    guide.loading = true;
    getGuidelines().then((t) => { guide.text = t; guide.loading = false; if (open && tab === "submit") render(); });
  }
  const rich = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  const setGuide = (show) => { draft.hideGuide = !show; saveDraft(); render(); };
  function guideBox() {
    loadGuide();
    if (draft.hideGuide) return null;
    const g = parseGuidelines(guide.text || DEFAULT_GUIDELINES);
    return h("div", { class: "wz-gl-guide" },
      h("div", { class: "head" }, h("b", { text: g.title || "Gallery guidelines" }), h("span", { class: "wz-gl-grow" }),
        button("Hide", () => setGuide(false), { cls: "wz-gl-small", title: "Hide the guidelines (Guidelines, above, shows them again)" })),
      g.intro.map((t) => h("div", { html: rich(t) })),
      h("ul", {}, g.rules.map((t) => h("li", { html: rich(t) }))));
  }

  // ---- Submit ----
  function submitView() {
    const sel = draft.parts.filter((p) => p.sel);
    const bar = h("div", { class: "wz-gl-bar" },
      button("Read from this editor", () => {
        const problem = requestRead();
        if (problem) return say(problem);
        clearTimeout(readTimer);
        readTimer = setTimeout(() => say("No answer from the editor. Wait for it to finish loading, then try again."), 4000);
        say(`Reading ${editorLabel()}…`);
      }, { primary: true, title: "List the cards you've made in the editor open here" }),
      button("Add files…", () => fileInput.click(), { title: "UC Editor's group file (.uceditor), feildmaster's editor's Export file (.json), or card PNGs" }),
      button("Link selected", () => { makeSet(draft.parts.filter((p) => p.sel)); changed(); }, { title: "Make the selected parts one set" }),
      button("Unlink selected", () => { draft.parts.filter((p) => p.sel).forEach((p) => { p.group = null; p.sel = false; }); changed(); }),
      draft.hideGuide ? button("Guidelines", () => setGuide(true), { title: "What gets accepted into the gallery" }) : null,
      h("span", { class: "wz-gl-grow" }),
      removeAllButton());
    bar.children[2].disabled = sel.length < 2 || sel.length > SET_CAP;
    if (sel.length > SET_CAP) bar.children[2].title = `Sets can have up to ${SET_CAP} cards`;
    bar.children[3].disabled = !sel.some((p) => p.group);
    const note = h("p", { class: "wz-gl-note", text: draft.parts.length
      ? "Click parts to select them, then Link selected to make a set. Anything not in a set is submitted on its own."
      : submitNote || "Make cards in the editor, then Read from this editor and tick the ones to add. Files work too." });
    return h("div", {}, guideBox(), bar, note, lastUpload ? uploadedBox() : null, draft.parts.length ? uploadBox() : null, read && !reviewing ? picker() : null, setsRow(), tray());
  }

  // Asks once more on the button itself instead of a browser pop-up.
  let removeArmed = false;
  function removeAllButton() {
    const b = button(removeArmed ? "Click again to remove all" : "Remove all", () => {
      if (!draft.parts.length) return;
      if (!removeArmed) { removeArmed = true; render(); setTimeout(() => { if (removeArmed) { removeArmed = false; render(); } }, 3000); return; }
      removeArmed = false;
      draft.parts.length = 0; draft.groups.length = 0; reviewing = false; changed();
    }, { title: "Empty your gallery draft" });
    b.disabled = !draft.parts.length;
    return b;
  }

  function picker() {
    const n = read.groups.reduce((s, g) => s + g.parts.length, 0);
    const added = (g, raw) => draft.parts.some((p) => sameCard(p, read.source, g.name, raw));
    const free = (g) => g.parts.filter((raw) => !added(g, raw));
    const box = h("div", { class: "wz-gl-picker" },
      h("div", { class: "wz-gl-bar" },
        h("b", { text: `In ${read.label}: ${n} card${n === 1 ? "" : "s"} in ${read.groups.length} group${read.groups.length === 1 ? "" : "s"}` }),
        button("Add ticked", () => addTicked(false), { primary: true }),
        button("Add ticked as one set", () => addTicked(true)),
        h("span", { class: "wz-gl-grow" }),
        button("Close list", () => { read = null; render(); })));
    if (!n) box.appendChild(h("p", { class: "wz-gl-note", text: "Nothing saved in this editor yet." }));
    read.groups.forEach((g) => {
      const open = free(g);
      const all = h("input", { type: "checkbox", checked: open.length > 0 && open.every((r) => r.pick), disabled: !open.length,
        onchange: (e) => { open.forEach((r) => { r.pick = e.target.checked; }); render(); } });
      box.appendChild(h("div", { class: "wz-gl-pgroup" },
        h("label", {}, all, " ", h("b", { text: g.name }), h("small", { text: ` (${g.parts.length})` })),
        open.length > 1 ? [" ", ((b) => { if (open.length > SET_CAP) { b.disabled = true; b.title = `Sets can have up to ${SET_CAP} cards. Tick some and use Add ticked as one set.`; } return b; })(button("Add this group as a set", () => {
          read.groups.forEach((x) => x.parts.forEach((r) => { r.pick = x === g && !added(g, r); }));
          addTicked(g.name);
        }))] : null,
        h("div", { class: "wz-gl-pparts" }, g.parts.map((raw) => {
          const done = added(g, raw);
          return h("label", { class: done ? "done" : "" },
            h("input", { type: "checkbox", checked: !!raw.pick && !done, disabled: done, onchange: (e) => { raw.pick = e.target.checked; render(); } }),
            " ", h("span", { class: "wz-gl-type", text: raw.type, style: { color: TYPE_COLOR[raw.type] || "#fff" } }),
            " ", raw.name || "(no name)", done ? h("i", { text: " added" }) : null);
        }))));
    });
    return box;
  }

  async function addTicked(asSet) {
    const picked = [];
    read.groups.forEach((g) => g.parts.forEach((raw) => {
      if (raw.pick && !draft.parts.some((p) => sameCard(p, read.source, g.name, raw))) picked.push({ raw, group: g.name });
    }));
    if (!picked.length) return say("Tick some cards first.");
    if (asSet && picked.length > SET_CAP) return say(`Sets can have up to ${SET_CAP} cards. Untick some, or add them on their own.`);
    say(`Adding ${picked.length}…`);
    const added = [];
    for (const { raw, group } of picked) {
      const part = await partFromRaw(raw, { source: read.source, from: read.label, editorGroup: group });
      part.id = nextId();
      draft.parts.push(part);
      added.push(part);
    }
    if (asSet && added.length > 1) makeSet(added, typeof asSet === "string" ? asSet : "");
    read.groups.forEach((g) => g.parts.forEach((r) => { r.pick = false; }));
    say(`Added ${added.length} part${added.length === 1 ? "" : "s"}${asSet && added.length > 1 ? " as a set" : ""}.`);
    changed();
  }

  function setsRow() {
    if (!draft.groups.length) return null;
    return h("div", { class: "wz-gl-sets" }, draft.groups.map((set) => h("span", { class: "wz-gl-set", style: { borderColor: setColor(set) } },
      h("b", { text: set.letter }),
      h("input", { type: "text", placeholder: "Set name", maxLength: 40, value: set.name, oninput: (e) => { set.name = e.target.value; saveDraft(); } }),
      `${draft.parts.filter((p) => p.group === set.id).length} parts`)));
  }

  function tray() {
    return h("div", { class: "wz-gl-tray" }, draft.parts.map((p) => {
      const set = draft.groups.find((g) => g.id === p.group);
      const sameSet = () => draft.parts.filter((x) => x.group === p.group);
      const zoom = h("div", { class: "wz-gl-zoom", title: "Click to select", onclick: () => { p.sel = !p.sel; render(); } }, tile(p, sameSet()));
      const name = h("input", { type: "text", placeholder: "Name", maxLength: 40, value: p.name, oninput: (e) => {
        p.name = e.target.value; saveDraft();
        if (!p.picture) { zoom.replaceChildren(tile(p, sameSet())); requestAnimationFrame(() => fitText(zoom)); }
      } });
      const type = p.source === "picture"
        ? h("select", { onchange: (e) => { p.type = e.target.value; changed(); } }, TYPES.map((t) => h("option", { selected: t === p.type }, t)))
        : h("div", { style: { fontSize: "11px" }, text: p.type });
      return h("div", { class: `wz-gl-part${p.sel ? " sel" : ""}` },
        set ? h("span", { class: "wz-gl-badge", text: set.letter, style: { background: setColor(set) } }) : null,
        button("×", () => { draft.parts.splice(draft.parts.indexOf(p), 1); changed(); }, { title: "Remove this part", cls: "wz-gl-x" }),
        zoom, type, name, p.picture ? null : button("Edit text", () => ownEdits.draftText(p, sameSet(), changed), { title: "Change its text, with colours and card names" }), themes.draftRow(p, changed),
        h("small", { class: "wz-gl-from", text: `${SOURCE_LABEL[p.source] || p.source} · ${p.editorGroup}${p.note ? " · " + p.note : ""}`, title: `${p.from} · ${p.editorGroup}${p.artFrom ? " · art from " + p.artFrom : ""}${p.note ? " · " + p.note : ""}` }));
    }));
  }

  // ---- Upload ----
  // Step 1: "Review upload" lists exactly what will be sent (each set and
  // single, with its cards). Step 2: "Upload to Gallery" sends it and the
  // draft empties; a box says what went.
  function problems() {
    const out = [];
    if (!acct.loaded) out.push(acct.error ? `Unable to Submit: the gallery server can't be reached (${acct.error})` : "Checking your account…");
    else if (!author()) out.push("Unable to Submit: link your Undercards account first (Link my account, at the top).");
    const s = targetSlots();
    if (submitTo && !s) out.push("That contest isn't taking entries any more. Upload to the gallery instead.");
    if (s && entries().length > s.left) out.push(s.left ? `This contest takes ${s.left} more entr${s.left === 1 ? "y" : "ies"} from you (${s.used} of ${s.max} used). A set counts as one.` : `You've used all ${s.max} entries in this contest. Withdraw one in the Contest tab to free a slot.`);
    const unnamed = draft.parts.filter((p) => !p.name).length;
    const unnamedSets = draft.groups.filter((g) => !g.name).length;
    if (unnamed) out.push(`${unnamed} card${unnamed === 1 ? " has" : "s have"} no name yet.`);
    if (unnamedSets) out.push(`${unnamedSets} set${unnamedSets === 1 ? " has" : "s have"} no name yet.`);
    return out.concat(uploadProblems(entries()));
  }
  // Where Submit uploads to: the gallery, or the open contest.
  function targetSlots() {
    const s = contests.slots();
    if (!submitTo) return null;
    return s && s.contest.id === submitTo ? s : null;
  }
  function targetPicker() {
    const s = contests.slots();
    if (!s && !submitTo) return null;
    if (!s) { submitTo = null; return null; }
    return h("div", { class: "wz-gl-target" },
      h("span", { text: "Upload to:" }),
      button("Gallery", () => { submitTo = null; render(); }, { cls: !submitTo ? "wz-gl-on" : "", title: "The main gallery, voted on by everyone" }),
      button(`Contest: ${s.contest.title} (${s.left} of ${s.max} left)`, () => { submitTo = s.contest.id; render(); }, { cls: submitTo ? "wz-gl-on" : "", title: `Enter these in the contest. Entries close ${new Date(s.contest.closesAt).toLocaleString()}.` }));
  }
  function uploadBox() {
    const list = entries();
    const nCards = draft.parts.length;
    const summary = `${list.length} entr${list.length === 1 ? "y" : "ies"} (${nCards} card${nCards === 1 ? "" : "s"})`;
    if (!reviewing) {
      const s = targetSlots();
      return h("div", { class: "wz-gl-upload" },
        h("span", { text: `Ready to upload: ${summary}${s ? `, into ${s.contest.title}` : ""}.` }), h("span", { class: "wz-gl-grow" }),
        button("Review upload", () => { reviewing = true; render(); panel.scrollTop = 0; }, { primary: true, title: "See exactly what will be sent before uploading" }));
    }
    const issues = problems();
    const rows = list.map((e) => h("div", { class: "wz-gl-rev" },
      h("div", { class: "wz-gl-revhead" },
        h("b", { text: e.kind === "set" ? `Set ${e.label}: ${e.title || "(no name)"}` : e.title || "(no name)" }),
        h("small", { text: e.kind === "set" ? ` ${e.parts.length} cards` : ` ${e.parts[0].type}` })),
      h("div", { class: "wz-gl-revcards" }, e.parts.map((p) => h("div", { class: "wz-gl-zoom" }, tile(p, e.parts))))));
    const into = targetSlots();
    const go = button(uploading ? "Uploading…" : into ? "Enter in Contest" : "Upload to Gallery", () => doUpload(), { primary: true, title: issues.length ? issues[0] : "Send these for approval" });
    go.disabled = issues.length > 0 || uploading;
    return h("div", { class: "wz-gl-upload open" },
      targetPicker(),
      h("div", { class: "wz-gl-bar" }, h("b", { text: into ? `Enter ${summary} in ${into.contest.title}` : `Upload ${summary}` }), h("span", { class: "wz-gl-grow" }),
        h("span", { class: "wz-gl-by", text: author() ? `Posting as ${author()}` : "" })),
      h("div", { class: "wz-gl-revlist" }, rows),
      issues.length ? h("div", { class: "wz-gl-issues" }, issues.map((t) => h("div", { text: t }))) : null,
      privacyLine("Your posts are public, with your account name, until you delete them."),
      h("div", { class: "wz-gl-note", style: { margin: "6px 0 0" } }, "Before uploading, check it follows the guidelines. ",
        draft.hideGuide ? button("Show guidelines", () => { setGuide(true); panel.scrollTop = 0; }, { cls: "wz-gl-small" }) : h("span", { text: "(They're at the top of this page.)" })),
      h("div", { class: "wz-gl-bar wz-gl-revfoot" },
        h("span", { class: "wz-gl-note", style: { margin: 0 }, text: into ? "Each set and single card is one entry, checked against the contest's rules. Approved entries show in the Contest tab, and join the gallery when the results are out." : "Each set and single card is sent as its own entry, for approval. Approved ones show in Browse for everyone." }),
        h("span", { class: "wz-gl-grow" }),
        button("Back", () => { reviewing = false; render(); }), go));
  }
  async function doUpload() {
    if (problems().length || uploading) return render();
    uploading = true;
    render();
    let sent = [], error = "";
    try {
      sent = await uploadEntries(entries(), (i, n) => { if (n > 1 && i < n) say(`Uploading part ${i + 1} of ${n}…`); }, targetSlots() ? submitTo : null);
    } catch (e) {
      sent = (e.extra && e.extra.sent) || [];
      error = errText(e);
    }
    uploading = false;
    if (sent.length) markUploaded(sent);
    reviewing = !!error && !sent.length;
    read = null;
    lastUpload = sent.length || error ? { posts: sent, error, contest: sent.length && sent[0].contest ? contests.active() : null } : null;
    say(error ? (sent.length ? `Uploaded ${sent.length}; the rest didn't go: ${error}` : `Upload failed: ${error}`) : `Uploaded ${sent.length} entr${sent.length === 1 ? "y" : "ies"}.`);
    if (sent.length) { refreshMe(true); if (lastUpload.contest) { submitTo = null; contests.refresh(true); } }
    render();
  }
  function uploadedBox() {
    const posts = lastUpload.posts;
    if (!posts.length) {
      return h("div", { class: "wz-gl-done failed" }, h("b", { text: "Nothing was uploaded." }), " ", lastUpload.error, " ", button("Dismiss", () => { lastUpload = null; render(); }));
    }
    const cards = posts.reduce((n, e) => n + e.local.parts.length, 0);
    return h("div", { class: `wz-gl-done${lastUpload.error ? " failed" : ""}` },
      h("div", {}, h("b", { text: `✓ ${lastUpload.contest ? `Entered in ${lastUpload.contest.title}` : "Sent for approval"}: ${posts.length} entr${posts.length === 1 ? "y" : "ies"} (${cards} card${cards === 1 ? "" : "s"})` })),
      h("ul", {}, posts.map((e) => h("li", { text: e.kind === "set" ? `${e.title} (set of ${e.local.parts.length})` : `${e.title} (${e.local.parts[0].type})` }))),
      lastUpload.error ? h("div", { class: "wz-gl-issues", text: `The rest weren't sent: ${lastUpload.error} They're still in your draft below.` }) : null,
      h("div", { class: "wz-gl-note", style: { margin: "0 0 6px" }, text: lastUpload.contest ? "They're checked against the contest's rules first. See them under Your entries in the Contest tab." : "They show under My posts as awaiting approval, and in Browse for everyone once approved." }),
      lastUpload.contest ? button("See the contest", () => { lastUpload = null; setView("contest"); }, { primary: true })
        : button("See my posts", () => { browse.mineOnly = true; browse.likedOnly = false; browse.find = ""; browse.list = "new"; browse.page = 0; lastUpload = null; setView("browse"); }, { primary: true }),
      " ", button("Dismiss", () => { lastUpload = null; render(); }));
  }

  fileInput.addEventListener("change", async () => {
    const files = [...fileInput.files];
    fileInput.value = "";
    for (const f of files) {
      try {
        const isJson = /\.json$/i.test(f.name) || f.type === "application/json";
        const text = isJson ? await readFile(f, "readAsText") : null;
        if (isJson && !isFeildmasterExport(text)) { say(`${f.name} isn't an Export file from feildmaster's editor.`); continue; }
        if (isJson) {
          say(`Reading ${f.name}…`);
          const fx = await readFeildmasterFile(text);
          const groups = fx.groups.map((g) => {
            const fresh = g.parts.filter((r) => !draft.parts.some((p) => sameCard(p, "feildmaster", g.name, r)));
            return { name: g.name, parts: g.parts.map((r) => ({ ...r, pick: fresh.includes(r) })) };
          });
          const n = groups.reduce((k, g) => k + g.parts.length, 0), nNew = groups.reduce((k, g) => k + g.parts.filter((r) => r.pick).length, 0);
          const noArt = groups.reduce((k, g) => k + g.parts.filter((r) => r.artNote).length, 0);
          read = { source: "feildmaster", label: `${f.name} (feildmaster's editor file)`, groups };
          say(!n ? `${f.name}: no cards or artifacts in it.`
            : nNew ? `${f.name}: ${nNew} new card(s), ticked.${noArt ? ` ${noArt} use his built-in art, which couldn't be loaded yet: add them as PNG pictures instead.` : ""} Untick any you don't want, then Add ticked.`
            : `${f.name}: all ${n} card(s) are in your draft already.`);
        } else if (/\.uceditor$/i.test(f.name)) {
          const g = readUcEditorFile(await readFile(f, "readAsText"));
          const fresh = g.parts.filter((r) => !draft.parts.some((p) => sameCard(p, "sernon", g.name, r)));
          read = { source: "sernon", label: `${f.name} (UC Editor file)`, groups: [{ name: g.name, parts: g.parts.map((r) => ({ ...r, pick: fresh.includes(r) })) }] };
          say(fresh.length
            ? `${f.name}: ${fresh.length} new card(s), ticked. Untick any you don't want, then Add ticked.`
            : `${f.name}: all ${g.parts.length} card(s) are in your draft already.`);
        } else {
          const stem = f.name.replace(/\.[^.]+$/, "").replace(/\s*\(\d+\)$/, "").trim();
          const pics = await picturesFromPng(await readFile(f, "readAsDataURL"), { from: f.name, editorGroup: stem });
          pics.forEach((p) => { p.id = nextId(); draft.parts.push(p); });
          say(`${f.name}: ${pics.length} picture part(s) added. Pictures need their names typed.`);
        }
      } catch (e) {
        say(`Couldn't read ${f.name}.`);
      }
    }
    changed();
  });

  // ---- Browse (preview) ----
  function browseTab() {
    // Contest entries show in the Contest tab, and join Browse with the results.
    const own = acct.posts
      .filter((p) => !p.contest && (p.status === "pending" || p.status === "rejected") && draft.uploads[p.id])
      .map((p) => ({ id: p.id, status: p.status, reason: p.reason, postedAt: p.postedAt, kind: draft.uploads[p.id].kind, title: draft.uploads[p.id].title, parts: draft.uploads[p.id].parts }));
    // Just approved, but not in the gallery's index yet: still show its copy.
    acct.posts.filter((p) => !p.contest && p.status === "approved" && draft.uploads[p.id] && !gal.approved.some((a) => a.id === p.id))
      .forEach((p) => own.push({ id: p.id, status: "pending", postedAt: p.postedAt, kind: draft.uploads[p.id].kind, title: draft.uploads[p.id].title, parts: draft.uploads[p.id].parts }));
    const list = allEntries({ approved: gal.approved.filter((p) => !draft.gone[p.id]), own, totals: gal.totals, baseVotes: gal.base, current: currentVotes(), account: acct.account });
    return browseView({
      state: browse,
      wheelPages: () => !wheelPages || wheelPages(),
      onPage: hideHover,
      entries: list,
      note: gal.error ? `Couldn't load the gallery: ${gal.error}` : acct.account ? "" : "Link your account to vote.",
      emptyText: gal.loading && !gal.at ? "* Loading the gallery…" : gal.error && !gal.at ? "* Couldn't load the gallery. Try again in a moment." : "",
      hoverable,
      rerender: render,
      onRefresh: () => { voteQueue.flush(); refreshMe(true); refreshGallery(true); },
      onRemove: reviewerKey() && (role() === "owner" || role() === "reviewer") ? removePost : null,
      onDelete: deleteMine,
      themeButton: (e) => themes.ownButton(e),
      editButton: (e) => ownEdits.ownButton(e),
      // ✉: staff start a note on a post; authors open the note on theirs.
      onNote: staffNotes() ? (e) => noteOn({ id: e.id, title: e.title }) : null,
      noteFor: (e) => (e.mine ? notes.mineFor(e.id) : null),
      openNote: (t) => { notes.reset(); setView("notes"); notes.openThread(t.id, "author"); },
      vote(e, dir) {
        if (!acct.account) { say("Link your Undercards account to vote: press Link my account at the top."); return; }
        const cur = currentVotes()[e.id] || 0;
        voteQueue.add(e.id, cur === dir ? 0 : dir);
        render();
      }
    });
  }

  return {
    el: panel,
    isOpen: () => open,
    isReviewer: () => !!reviewerKey() && role() !== "player",
    pendingCount: () => (!reviewerKey() ? 0 : isJudge() ? contests.unscored() : rev.list.length + (role() === "owner" ? themes.count() + ownEdits.count() : 0) + (staffNotes() ? notes.staffUnread() : 0)),
    // A "new message" popup was clicked: open that note.
    openNote(id) { notes.reset(); setView("notes"); notes.openThread(id, "author"); },
    // The Card Maker opened: the reviewer's count of uploads waiting.
    opened() { if (reviewerKey()) refreshReview(); },
    // ___ucReviewList turned review on or off.
    reviewerChanged() {
      rev = blankRev();
      if (reviewerKey()) refreshReview(true);
      else if (open && tab === "review") { setView("browse"); return; }
      notify();
      if (open) render();
    },
    setOpen(on) { setView(on ? tab : "editor"); },
    view: () => (open ? tab : "editor"),
    setView,
    onChange(f) { listeners.push(f); },
    // Send queued votes now (the Card Maker is closing or being minimised).
    flush: () => voteQueue.flush(),
    receiveCards(data) {
      clearTimeout(readTimer);
      read = { source: data.source, label: editorLabel(data.source), groups: (data.groups || []).map((g) => ({ name: g.name, parts: (g.parts || []).map((p) => ({ ...p, pick: false })) })) };
      const n = read.groups.reduce((s, g) => s + g.parts.length, 0);
      say(`Found ${n} card${n === 1 ? "" : "s"}. Tick what to add.`);
      tab = "submit";
      if (open) render();
    }
  };
}

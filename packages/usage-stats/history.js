// packages/usage-stats/history.js
//
// Your History page. With "Wizascript Games on Page 1" (1.9.0, default on), every page,
// page 1 included, is one list: this season's PvP games that Wizascript recorded (Elo
// column, opponent in their soul's colour), plus the site's own rows that Wizascript
// didn't record (other modes, games from another device without the plugin), newest
// first, 20 a page. A site row and a recorded game are the same game when the result
// matches and the times are within a few minutes (the site only shows minutes); the
// site's row is shown, with the recorded Elo in it (1.10.2: since the Ranked and Standard
// modes came, those weren't seen as PvP, and each game was there twice).
// With the setting off, page 1 is the site's own 20 rows, untouched, and pages 2+
// are the older recorded games (as in 1.8). Opponents' names from recorded games
// only show on the device that recorded them (names never leave it, 1.8.0). The pager sits above
// the table (True Hub Bridge's style); the mouse wheel over the table turns
// pages (setting).

import { myGames, opponentOf, defaultPlayer } from "./api.js";
import { DIV_NAMES, t, esc, soulHtml, seasonOf, log, loggedInName } from "./common.js";

const PER_PAGE = 20;
const STYLE_ID = "wz-us-history-style";
const CSS = `
.wz-hist-row .wz-div-cell img, .wz-hist-row .wz-div-cell .divisionIcon { height:16px !important; width:auto !important; max-height:16px !important; margin:0 4px 0 0 !important; vertical-align:middle; }
.wz-hist-row .wz-div-cell { white-space:nowrap; }
#wz-hist-pager { display:flex; align-items:center; justify-content:flex-end; gap:6px; margin:8px 0; }
#wz-hist-pager select, #wz-hist-pager option { color:#fff; background:#222; border:1px solid #fff; }
#wz-hist-pager .wz-note { margin-right:auto; color:#aaa; font-size:13px; }
#wz-hist-pager .wz-player { margin-left:12px; }
`;

export function findHistoryTable() {
  return [...document.querySelectorAll("table.table")].find((tb) => tb.querySelector('[data-i18n*="history-result"]')) || null;
}

// A row's age in minutes (the site prints days, hours, minutes).
const ageOf = (row) => {
  const d = row.querySelector("[data-i18n-args]");
  if (!d) return 0;
  const [dd, hh, mm] = d.getAttribute("data-i18n-args").split(",").map((n) => parseInt(n, 10) || 0);
  return dd * 1440 + hh * 60 + mm;
};

export function startHistory({ wheelPaging, mergePageOne = () => false }) {
  const table = findHistoryTable();
  if (!table) return null;
  if (!document.getElementById(STYLE_ID)) {
    const st = document.createElement("style"); st.id = STYLE_ID; st.textContent = CSS; document.head.appendChild(st);
  }
  const allRows = [...table.querySelectorAll("tr")];
  const header = allRows[0];
  const siteRows = allRows.slice(1);
  const eloHead = document.createElement(header.children[0] ? header.children[0].tagName : "td");
  eloHead.textContent = "Elo";
  // Games already on page 1: everything since the site's oldest row (a minute's slack).
  // With fewer than 20 rows the site shows every game there is.
  const boundary = siteRows.length >= PER_PAGE ? Date.now() - (Math.max(0, ...siteRows.map(ageOf)) + 1) * 60e3 : Infinity;
  let games = [];
  // 1.8.3: which account (main or an alt). The site's own rows (page 1) are the logged-in
  // account's; for another account every page is Wizascript's recorded games.
  const self = loggedInName();
  let player = null, players = [], main = true;
  const own = () => (self ? !!player && player.toLowerCase() === self.toLowerCase() : main);

  // What a site row says: a game against another player or not, won or lost, when.
  const siteInfo = (row) => {
    const cells = row.children;
    const html = (i) => (cells[i] ? cells[i].outerHTML : "");
    return {
      row,
      pvp: /game-type-(pvp|standard|fun|ranked)/i.test(html(3)) || /^\s*(PvP|Standard|Ranked)\s*$/i.test(cells[3] ? cells[3].textContent : ""),
      win: /history-victory/i.test(html(0)) || (cells[0] && cells[0].classList.contains("green")),
      at: Date.now() - ageOf(row) * 60e3
    };
  };
  const siteList = siteRows.map(siteInfo);
  const MATCH_MS = 3 * 60e3;
  const timeText = (at) => {
    const min = Math.max(0, Math.floor((Date.now() - at) / 60e3));
    const d = Math.floor(min / 1440), hh = Math.floor((min % 1440) / 60), m = min % 60;
    return t("history-time", `${d} days ${hh} hours ${m} minutes`, d, hh, m);
  };
  const divIcon = (d) => t(`{{DIVISION:${d}}}`, "");
  const isRanked = (g) => !!g.rankedUnlocked && g.oldElo !== null && g.oldElo !== undefined;
  const rowFor = (g) => {
    const tr = document.createElement("tr"); tr.className = "wz-hist-row";
    const ranked = isRanked(g);
    tr.innerHTML = `
      <td class="${g.win ? "green" : "red"}">${g.win ? t("history-victory", "VICTORY") : t("history-defeat", "DEFEAT")}</td>
      <td>${soulHtml(g.soul)}</td>
      <td>${(() => { const n = opponentOf(g.gameId); return n ? `<span class="${esc(g.enemySoul || "")}">${esc(n)}</span>` : `<span style="color:#888" title="Opponents' names stay on the device that recorded the game">${g.enemySoul ? `<span class="${esc(g.enemySoul)}">?</span>` : "—"}</span>`; })()}</td>
      <td>${ranked ? t("game-type-ranked", "RANKED") : t("game-type-standard", "STANDARD")}</td>
      <td>${timeText(g.at)}</td>
      ${eloCell(g)}`;
    return tr;
  };
  const eloCell = (g) => {
    const ranked = isRanked(g); const delta = ranked ? g.newElo - g.oldElo : 0;
    const moved = ranked && g.oldDivision !== g.newDivision;
    return `${!ranked ? `<td class="wz-div-cell">${t("pvp-unranked", "Unranked")}</td>`
        : `<td class="wz-div-cell" title="${esc(DIV_NAMES[g.oldDivision] || g.oldDivision)}${moved ? " → " + esc(DIV_NAMES[g.newDivision] || g.newDivision) : ""}">${divIcon(g.oldDivision)}<span>${g.oldElo} → ${g.newElo}</span> <span class="${delta >= 0 ? "green" : "red"}">(${delta >= 0 ? "+" : ""}${delta})</span></td>`}`;
  };

  const pager = document.createElement("div"); pager.id = "wz-hist-pager";
  pager.innerHTML = '<span class="wz-note"></span><button type="button" class="btn btn-primary" data-d="-1">&#10094;</button><select></select><span>/</span><span class="wz-max"></span><button type="button" class="btn btn-primary" data-d="1">&#10095;</button><select class="wz-player" title="Which of your accounts" style="display:none"></select>';
  table.before(pager);
  const note = pager.querySelector(".wz-note");
  const sel = pager.querySelector("select");
  const [prevBtn, nextBtn] = pager.querySelectorAll("button");
  const playerSel = pager.querySelector(".wz-player");
  let page = 1, added = [], status = ""; // page 1 only shows a note when something went wrong
  let allGames = [], merged = null; // merged: [{ game, site } | { site }] newest first, when page 1 is merged
  const merging = () => own() && mergePageOne();
  const pages = () => (merging() ? Math.max(1, Math.ceil((merged || []).length / PER_PAGE))
    : own() ? 1 + Math.ceil(games.length / PER_PAGE) : Math.max(1, Math.ceil(games.length / PER_PAGE)));
  // Recorded games + the site rows Wizascript didn't record, newest first.
  function buildMerged() {
    const left = new Set(allGames);
    const list = [];
    for (const s of siteList) {
      // The closest recorded game in time with the same result (a few minutes either way).
      let g = null;
      if (s.pvp) for (const x of left) if (!!x.win === !!s.win && Math.abs(x.at - s.at) <= MATCH_MS && (!g || Math.abs(x.at - s.at) < Math.abs(g.at - s.at))) g = x;
      if (g) { left.delete(g); list.push({ game: g, site: s, at: s.at }); } else list.push({ site: s, at: s.at });
    }
    for (const g of left) list.push({ game: g, at: g.at });
    return list.sort((a, b) => b.at - a.at);
  }
  const body = table.tBodies[0] || table;
  // The Elo cell of the site's own rows in the merged list: what Wizascript recorded of that game, or empty.
  const eloCells = new Map();
  const addElo = (row, g) => {
    const x = document.createElement("tr"); x.innerHTML = g ? eloCell(g) : '<td class="wz-elo-empty"></td>';
    eloCells.set(row, x.firstElementChild); row.classList.toggle("wz-hist-row", !!g); row.append(x.firstElementChild);
  };

  function render() {
    added.forEach((r) => r.remove()); added = [];
    eloCells.forEach((td, row) => { td.remove(); row.classList.remove("wz-hist-row"); }); eloCells.clear();
    if (merging()) {
      merged = merged || buildMerged();
      header.appendChild(eloHead);
      siteRows.forEach((r) => { r.style.display = "none"; });
      const slice = merged.slice((page - 1) * PER_PAGE, page * PER_PAGE);
      for (const e of slice) {
        if (e.site) { e.site.row.style.display = ""; addElo(e.site.row, e.game); body.append(e.site.row); }
        else { const tr = rowFor(e.game); added.push(tr); body.append(tr); }
      }
    } else {
      // The site's own order back (rows may have been moved while merged).
      siteRows.forEach((r) => body.append(r));
      const site = own() && page === 1;
      siteRows.forEach((r) => { r.style.display = site ? "" : "none"; });
      if (site) eloHead.remove(); else header.appendChild(eloHead);
      if (!site) {
        const first = own() ? (page - 2) * PER_PAGE : (page - 1) * PER_PAGE;
        added = games.slice(first, first + PER_PAGE).map((g) => rowFor(g));
        body.append(...added);
      }
    }
    playerSel.style.display = players.length > 1 ? "" : "none";
    const n = pages();
    sel.innerHTML = Array.from({ length: n }, (_, i) => `<option value="${i + 1}"${i + 1 === page ? " selected" : ""}>${i + 1}</option>`).join("");
    pager.querySelector(".wz-max").textContent = n;
    prevBtn.disabled = page <= 1; nextBtn.disabled = page >= n;
    const site = !merging() && own() && page === 1;
    note.textContent = status || (merging() ? "With PvP games recorded by Wizascript" : !site ? (own() ? "Older PvP games this season, recorded by Wizascript" : `${player}'s PvP games this season, recorded by Wizascript`) : "");
  }
  const go = (p) => { const n = Math.min(pages(), Math.max(1, p)); if (n !== page) { page = n; render(); } };
  pager.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => go(page + Number(b.dataset.d))));
  sel.addEventListener("change", () => go(Number(sel.value)));
  // One page per wheel gesture (a 250 ms lock, so trackpads don't race through pages).
  let wheelLock = 0;
  table.addEventListener("wheel", (e) => {
    if (!wheelPaging() || !e.deltaY || pages() <= 1) return;
    const next = Math.min(pages(), Math.max(1, page + (e.deltaY > 0 ? 1 : -1)));
    if (next === page) return; // at the first/last page the page scrolls as usual
    e.preventDefault();
    const now = Date.now(); if (now < wheelLock) return; wheelLock = now + 250;
    go(next);
  }, { passive: false });
  render();

  async function load() {
    try {
      let d = await myGames(seasonOf(Date.now()), { player: player || "" });
      if (!player) { const want = defaultPlayer(d.players, self); if (want && want !== d.player) d = await myGames(seasonOf(Date.now()), { player: want }); }
      player = d.player || player; main = d.main !== false; players = d.players || players;
      playerSel.innerHTML = players.map((p) => `<option value="${esc(p.name)}">${esc(p.name)}${p.main ? " (main)" : " (alt)"}</option>`).join("");
      if (player) playerSel.value = player;
      // On your own account page 1 is the site's rows, so recorded pages start after them.
      allGames = (d.games || []).slice().sort((a, b) => b.at - a.at);
      games = allGames.filter((g) => !own() || g.at < boundary);
      merged = null;
      status = "";
    } catch (e) { status = `Wizascript: ${e.message || "couldn't load recorded games"}`; log("history:", e); }
    page = Math.min(page, pages()); render();
  }
  playerSel.addEventListener("change", () => { player = playerSel.value; page = 1; load(); });
  load();
  return { render };
}

// packages/boss-mode/watch-host.js (1.9.2)
//
// Spectating, the player's end: while a boss match runs, other Wizascript players can watch it from the
// home page (watch-home.js) on the normal Spectate page (watch-view.js). The match still runs only in this
// browser; the gallery server (Worker) holds a "room" (a Durable Object) that passes messages on.
//
// - Starts with the match, if "Let Others Watch My Boss Matches" is on and this install is linked to an
//   account (the server checks; without a link nothing is listed or sent).
// - Sends nothing while no one watches. The room says how many watch each side; only those sides are
//   sent (the boss's side is rendered by the engine only then, py/match.py wz_watch_sides).
// - The player's side is the engine's own output (what game.js gets, before Boss Mode's pacing), so a
//   full view taken by the engine for someone who joins (wz_snapshot) lines up with it exactly.
// - At most one message every MIN_GAP ms (everything since the last one goes together).
// - Player-only messages (what you can play, choice menus, the mulligan) are left out.

import { authed, server, hasInstall } from "../core/account.js";

const LS = "underscript.plugin.Wizascript.bossMode.";
const MIN_GAP = 250;            // ms between two messages to the room
const MAX_FRAME = 200_000;      // characters; a bigger batch is split
const RETRIES = [2000, 5000, 10000];
// Never shown to someone watching: they belong to the player's own controls.
export const VIEWER_DROP = new Set(["getPlayableCards", "getShowMulligan", "getHideMulligan", "getSpellTemp", "getMonsterTemp",
  "getTempCancel", "getPlayCardRejected", "getAttackDelock", "wzPoints", "ping", "pong"]);
const actionOf = (text) => { const m = /"action"\s*:\s*"([^"]+)"/.exec(String(text).slice(0, 80)); return m ? m[1] : "?"; };

export function watchAllowed() {
  const v = localStorage.getItem(LS + "allowWatch");
  return v === null || v === "1" || v === "true"; // on by default
}

// opts: { W, RealWebSocket, info: { boss, mode, soul, level, avatar, rarity, banner }, content: () => object,
//         snapshot: (side) => Promise<string[]>, bossSide: (on) => void, note }
export function createWatchHost(opts) {
  const { W, RealWebSocket, note = () => {} } = opts;
  const counts = { p: 0, b: 0 };
  const buf = { p: [], b: [] };
  let ws = null, room = null, token = null, base = null;
  let stopped = false, ended = false, tries = 0, timer = null, lastSent = 0, pingTimer = null;
  const snapping = new Set();
  let badge = null;

  const open = (ws) => ws && ws.readyState === 1;
  function sendRaw(obj) {
    if (!open(ws)) return false;
    try { ws.send(JSON.stringify(obj)); lastSent = Date.now(); return true; } catch (e) { return false; }
  }

  function flush() {
    clearTimeout(timer); timer = null;
    if (!buf.p.length && !buf.b.length) return;
    if (!open(ws)) { buf.p.length = 0; buf.b.length = 0; return; }
    // Split very large batches (a long boss turn), keeping order within each side.
    while (buf.p.length || buf.b.length) {
      const frame = { t: "f" };
      let size = 0;
      for (const s of ["p", "b"]) {
        const out = [];
        while (buf[s].length && (size + buf[s][0].length < MAX_FRAME || !out.length)) { size += buf[s][0].length; out.push(buf[s].shift()); }
        if (out.length) frame[s] = out;
      }
      sendRaw(frame);
    }
  }
  function schedule() {
    if (timer) return;
    timer = setTimeout(flush, Math.max(0, MIN_GAP - (Date.now() - lastSent)));
  }
  function push(side, text) {
    if (stopped || !counts[side]) return;
    const a = actionOf(text);
    if (VIEWER_DROP.has(a)) return;
    buf[side].push(text);
    schedule();
  }

  function showBadge() {
    const n = counts.p + counts.b;
    if (!n) { if (badge) badge.style.display = "none"; return; }
    if (!badge) {
      badge = document.createElement("div");
      badge.id = "wzb-watching";
      badge.title = "Wizascript players watching this match (Boss Mode tab: Let Others Watch)";
      badge.style.cssText = "position:fixed;left:8px;top:8px;z-index:1000;padding:2px 8px;background:rgba(0,0,0,.65);color:#fff;border:1px solid #ff4b4b;border-radius:10px;font:12px/1.5 sans-serif;pointer-events:none";
      document.body.append(badge);
    }
    badge.textContent = `\u{1F441} ${n} watching`;
    badge.style.display = "";
  }

  async function snap(side) {
    if (snapping.has(side)) return;
    snapping.add(side);
    try {
      const msgs = await opts.snapshot(side === "b" ? "boss" : "player");
      flush(); // what the engine sent before the snapshot was taken goes first
      sendRaw({ t: "snap", s: side, c: opts.content(), m: msgs.map((m) => (typeof m === "string" ? m : JSON.stringify(m))) });
    } catch (e) { note("watch: snapshot failed", String(e)); }
    finally { snapping.delete(side); }
  }

  function setCounts(v) {
    const was = counts.b;
    counts.p = Math.max(0, v && v.p | 0);
    counts.b = Math.max(0, v && v.b | 0);
    if (!counts.p) buf.p.length = 0;
    if (!counts.b) buf.b.length = 0;
    if (!!was !== !!counts.b) { try { opts.bossSide(counts.b > 0); } catch (e) { note("watch: boss side failed", String(e)); } }
    showBadge();
  }

  function connect() {
    if (stopped) return;
    const url = `${base.replace(/^http/, "ws")}/v1/watch/room/${encodeURIComponent(room)}/host?token=${encodeURIComponent(token)}`;
    try { ws = new RealWebSocket(url); } catch (e) { note("watch: socket failed", String(e)); return; }
    ws.onopen = () => {
      tries = 0;
      clearInterval(pingTimer);
      pingTimer = setInterval(() => { if (open(ws)) ws.send("ping"); }, 45000); // the room answers by itself
    };
    ws.onmessage = (ev) => {
      if (ev.data === "pong") return;
      let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (m.t === "hi" || m.t === "v") setCounts(m.v);
      else if (m.t === "snap?") snap(m.s === "b" ? "b" : "p");
      else if (m.t === "stop") { note("watch: stopped by the server", m.why); stop(); }
    };
    ws.onclose = (ev) => {
      clearInterval(pingTimer);
      if (stopped || ended) return;
      setCounts({ p: 0, b: 0 });
      // 4000+: the room refused or closed this match for good.
      if (ev.code >= 4000 || tries >= RETRIES.length) { note("watch: closed", ev.code); stop(); return; }
      setTimeout(connect, RETRIES[tries++]);
    };
  }

  function stop() {
    stopped = true;
    clearTimeout(timer); clearInterval(pingTimer);
    try { if (ws) ws.close(1000); } catch (e) { /* gone */ }
    setCounts({ p: 0, b: 0 });
  }

  return {
    async start() {
      if (!watchAllowed() || !hasInstall()) return false;
      try {
        base = (await server()).replace(/\/+$/, "");
        const r = await authed("POST", "/v1/watch/open", opts.info);
        if (!r || !r.room || !r.token) return false;
        room = r.room; token = r.token;
      } catch (e) {
        // not linked, paused, full, or the server is unreachable: the match just isn't watchable
        note("watch: not listed", (e && (e.code || e.message)) || String(e));
        return false;
      }
      note("watch: listed", room);
      connect();
      W.addEventListener("pagehide", () => { if (!ended) { flush(); sendRaw({ t: "end", r: "left" }); } });
      return true;
    },
    player(text) { push("p", text); if (/^(getVictory|getDefeat|getResult)$/.test(actionOf(text))) this.end(); },
    boss(events) { for (const e of events) push("b", typeof e === "string" ? e : JSON.stringify(e)); },
    end() {
      if (ended || stopped) return;
      ended = true;
      // the boss side's result comes in the same engine step: send both, then close
      setTimeout(() => { flush(); sendRaw({ t: "end" }); setTimeout(stop, 1500); }, 50);
    },
    counts: () => ({ ...counts }),
    room: () => room,
    stop,
  };
}

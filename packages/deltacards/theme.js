// packages/deltacards/theme.js
//
// Card themes (1.10.0): the short sound the game plays when a Legendary or DETERMINATION monster is played, for custom
// cards. This file has the crop window (any audio or video file -> at most 10 seconds), and the preview player.
//
// What the game does (checked live with a console test, 2026-12-25): game.js calls playJingle(<card name>) itself, which
// pauses the match's music, plays /musics/cards/<Name>.ogg on the 'game-jingle' track and starts the music again when it
// ends. A file from another site is silent there (the game plays through Web Audio without asking for CORS), so a theme
// always plays from a blob: address made here.
//
// A theme = { data: 'data:audio/ogg;base64,…', name, seconds }. In the editor's database it's on the card's record
// (record.wzTheme), not in its definition: the engine never sees it, and deck codes and share codes don't carry it, because
// nobody has checked it. Other players only get themes that were approved in the Card Gallery.

export const THEME_SECONDS = 10;
const MIN_SECONDS = 0.5;
const MAX_FILE = 80 * 1024 * 1024;
const MAX_SOURCE_SECONDS = 20 * 60;
const RATE = 48000;

// (the editor says "monster" and "LEGENDARY", the gallery "Monster" and "BASE_LEGENDARY")
export const canHaveTheme = (kind, rarity) => String(kind).toLowerCase() === "monster" && /(^|_)(LEGENDARY|DETERMINATION)$/.test(rarity || "");
export const isTheme = (t) => !!(t && typeof t.data === "string" && t.data.length < 2400000 && /^data:audio\/(ogg|wav);base64,[A-Za-z0-9+/]+=*$/.test(t.data));

export function themeBlob(theme) {
  const [head, body] = theme.data.split(",");
  return new Blob([Uint8Array.from(atob(body), (c) => c.charCodeAt(0))], { type: head.slice(5, head.indexOf(";")) });
}
const toData = (bytes, type) => { let t = ""; for (let i = 0; i < bytes.length; i += 8192) t += String.fromCharCode(...bytes.subarray(i, i + 8192)); return `data:${type};base64,${btoa(t)}`; };

// ------------------------------------------------------------------ the gallery's themes
// Approved ones are files on the `sounds` branch, listed in themes/index.json { format: 1, themes: { "<post>-<part>": { f, s } } }.
export const THEMES_RAW = "https://raw.githubusercontent.com/theWiza2341/Wizascript/sounds/themes/";
// -> { "<post>-<part>": { url, seconds } }; anything that isn't a name the Worker gives a file is left out.
export const readThemes = (index) => Object.fromEntries(Object.entries((index && index.themes) || {}).filter(([k, t]) => /^[0-9a-z]{3,8}-\d{1,2}$/.test(k) && t && /^[0-9a-z-]{8,40}\.(ogg|wav)$/.test(t.f)).map(([k, t]) => [k, { url: THEMES_RAW + t.f, seconds: Number(t.s) || 0 }]));
// One of them, downloaded once per page: a blob: address.
const fetched = new Map();
function hostedSound(url) {
  if (!fetched.has(url)) fetched.set(url, fetch(url, { cache: "force-cache" }).then(async (r) => { if (!r.ok) throw new Error(String(r.status)); return URL.createObjectURL(await r.blob()); }).catch((e) => { fetched.delete(url); throw e; }));
  return fetched.get(url);
}
// Themes that aren't on a gallery post: files in the boss branch's gallery-boss/themes/, named in view.json (a card's "theme").
export const POOL_THEMES_RAW = "https://raw.githubusercontent.com/theWiza2341/Wizascript/boss/gallery-boss/themes/";
export const poolTheme = (t) => (t && /^[0-9a-z-]{8,40}\.ogg$/.test(t.f) ? { url: POOL_THEMES_RAW + t.f, seconds: Number(t.s) || 0 } : null);
const isHosted = (t) => !!(t && typeof t.url === "string" && (t.url.startsWith(THEMES_RAW) || t.url.startsWith(POOL_THEMES_RAW)));

// ------------------------------------------------------------------ files
// Opus packets in an Ogg file, which every browser the game works in can play.
const CRC = Array.from({ length: 256 }, (_, i) => { let r = i << 24; for (let k = 0; k < 8; k++) r = r & 0x80000000 ? (r << 1) ^ 0x04c11db7 : r << 1; return r >>> 0; });
export function oggOpus(packets, channels, preSkip, frames) {
  const serial = 0x575a; const pages = []; let seq = 0;
  const page = (list, granule, flags) => {
    const lacing = []; for (const p of list) { let n = p.length; while (n >= 255) { lacing.push(255); n -= 255; } lacing.push(n); }
    const head = 27 + lacing.length; const out = new Uint8Array(head + list.reduce((n, p) => n + p.length, 0)); const d = new DataView(out.buffer);
    out.set([0x4f, 0x67, 0x67, 0x53, 0, flags]); d.setUint32(6, granule >>> 0, true); d.setUint32(10, Math.floor(granule / 2 ** 32), true);
    d.setUint32(14, serial, true); d.setUint32(18, seq++, true); out[26] = lacing.length; out.set(lacing, 27);
    let at = head; for (const p of list) { out.set(p, at); at += p.length; }
    let c = 0; for (const b of out) c = ((c << 8) ^ CRC[((c >>> 24) ^ b) & 255]) >>> 0; d.setUint32(22, c, true); pages.push(out);
  };
  const id = new Uint8Array(19); const v = new DataView(id.buffer); id.set(new TextEncoder().encode("OpusHead")); id[8] = 1; id[9] = channels; v.setUint16(10, preSkip, true); v.setUint32(12, RATE, true);
  const tags = new Uint8Array(26); tags.set(new TextEncoder().encode("OpusTags")); tags[8] = 10; tags.set(new TextEncoder().encode("Wizascript"), 12);
  page([id], 0, 2); page([tags], 0, 0);
  let list = [], segments = 0, granule = 0;
  packets.forEach((p, i) => {
    const s = Math.floor(p.bytes.length / 255) + 1;
    if (segments + s > 255 || list.length >= 50) { page(list, granule, 0); list = []; segments = 0; }
    list.push(p.bytes); segments += s; granule += p.frames;
    if (i === packets.length - 1) page(list, Math.min(granule, preSkip + frames), 4);   // (the last page's position cuts off the encoder's padding)
  });
  const out = new Uint8Array(pages.reduce((n, p) => n + p.length, 0)); let at = 0; for (const p of pages) { out.set(p, at); at += p.length; }
  return out;
}
async function encodeOpus(buf) {
  const Enc = window.AudioEncoder, Data = window.AudioData; if (!Enc || !Data) return null;
  const ch = buf.numberOfChannels; const config = { codec: "opus", sampleRate: RATE, numberOfChannels: ch, bitrate: ch === 2 ? 128000 : 80000 };
  if (!(await Enc.isConfigSupported(config)).supported) return null;
  const packets = []; let head = null, failed = null;
  const enc = new Enc({ error: (e) => { failed = e; }, output: (c, meta) => {
    const bytes = new Uint8Array(c.byteLength); c.copyTo(bytes); packets.push({ bytes, frames: Math.round((c.duration || 20000) * RATE / 1e6) });
    const d = meta && meta.decoderConfig && meta.decoderConfig.description; if (d && !head) head = new Uint8Array(ArrayBuffer.isView(d) ? d.buffer.slice(d.byteOffset, d.byteOffset + d.byteLength) : d.slice(0));
  } });
  enc.configure(config);
  const total = Math.ceil((buf.length + 1920) / 960) * 960;   // room for what the encoder holds back, in whole packets
  for (let at = 0; at < total; at += 9600) {
    const n = Math.min(9600, total - at); const data = new Float32Array(n * ch);
    for (let c = 0; c < ch; c++) data.set(buf.getChannelData(c).subarray(at, Math.min(buf.length, at + n)), c * n);
    const a = new Data({ format: "f32-planar", sampleRate: RATE, numberOfFrames: n, numberOfChannels: ch, timestamp: Math.round(at / RATE * 1e6), data }); enc.encode(a); a.close();
  }
  await enc.flush(); enc.close(); if (failed || !packets.length) return null;
  const preSkip = head && head.length >= 12 ? head[10] | (head[11] << 8) : 312;
  return oggOpus(packets, ch, preSkip, buf.length);
}
function wav(buf) {
  const n = buf.length, x = buf.getChannelData(0); const out = new Uint8Array(44 + n * 2), d = new DataView(out.buffer); const word = (o, s) => out.set(new TextEncoder().encode(s), o);
  word(0, "RIFF"); d.setUint32(4, 36 + n * 2, true); word(8, "WAVEfmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
  d.setUint32(24, buf.sampleRate, true); d.setUint32(28, buf.sampleRate * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); word(36, "data"); d.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) d.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x[i])) * 32767, true);
  return out;
}
// A piece of the audio, with short fades so it doesn't click (longer at the end when the song goes on).
async function piece(buf, start, seconds, rate, channels) {
  const c = new OfflineAudioContext(channels, Math.max(1, Math.round(seconds * rate)), rate); const s = c.createBufferSource(); s.buffer = buf; const g = c.createGain();
  const out = start + seconds < buf.duration - 0.05 ? Math.min(0.35, seconds / 4) : 0.01;
  g.gain.setValueAtTime(start > 0.05 ? 0 : 1, 0); g.gain.linearRampToValueAtTime(1, 0.01); g.gain.setValueAtTime(1, seconds - out); g.gain.linearRampToValueAtTime(0, seconds);
  s.connect(g); g.connect(c.destination); s.start(0, start, seconds); return c.startRendering();
}
export async function makeTheme(buf, start, seconds, name) {
  seconds = Math.min(THEME_SECONDS, seconds, buf.duration - start);
  let bytes = null; try { bytes = await encodeOpus(await piece(buf, start, seconds, RATE, Math.min(2, buf.numberOfChannels))); } catch (e) { console.warn("[Wizascript] No Opus here, the theme is saved as WAV.", e); }
  const type = bytes ? "audio/ogg" : "audio/wav"; if (!bytes) bytes = wav(await piece(buf, start, seconds, 24000, 1));
  return { data: toData(bytes, type), name: String(name || "theme").slice(0, 80), seconds: Math.round(seconds * 10) / 10 };
}
async function decode(file) {
  if (file.size > MAX_FILE) throw new Error("That file is over 80 MB. Use a shorter one.");
  const url = URL.createObjectURL(file);
  const long = await new Promise((ok) => { const a = document.createElement("video"); a.preload = "metadata"; a.onloadedmetadata = () => ok(a.duration); a.onerror = () => ok(0); setTimeout(() => ok(0), 5000); a.src = url; });
  URL.revokeObjectURL(url); if (Number.isFinite(long) && long > MAX_SOURCE_SECONDS) throw new Error("That's over 20 minutes long. Use a shorter file.");
  try { return await new OfflineAudioContext(2, 1, RATE).decodeAudioData(await file.arrayBuffer()); } catch (e) { throw new Error("Your browser can't read the sound in that file. Try an MP3, OGG, WAV or MP4."); }
}

// ------------------------------------------------------------------ preview player: one theme at a time
let playing = null;
export const playingTheme = () => (playing ? playing.key : null);
export function stopTheme() { const p = playing; playing = null; if (p) { p.audio.pause(); if (p.url) URL.revokeObjectURL(p.url); if (p.done) p.done(); } }
// theme: one with its sound, or one of the gallery's ({ url }). key: the same one again stops it. done: called when it stops, however that happens. Returns whether it now plays.
export function playTheme(theme, key, done) {
  const again = playing && playing.key === key; stopTheme(); if (again || !(isTheme(theme) || isHosted(theme))) return false;
  const audio = new Audio(); audio.volume = previewVolume(); const me = { key, audio, done }; playing = me; const end = () => { if (playing === me) stopTheme(); };
  audio.addEventListener("ended", end);
  const start = (url) => { if (playing !== me) return; audio.src = url; audio.play().catch(end); };
  if (isTheme(theme)) { me.url = URL.createObjectURL(themeBlob(theme)); start(me.url); } else hostedSound(theme.url).then(start, end);
  return true;
}
// as loud as in a match: the game's 50%, times the player's own setting (UnderScript's page has none outside matches)
function previewVolume() { const W = typeof unsafeWindow !== "undefined" ? unsafeWindow : window; try { const v = W.UCAudio && W.UCAudio.getJingleVolume(); if (typeof v === "number" && v >= 0 && v <= 1) return v * 0.5; } catch (e) { /* not on this page */ } return 0.3; }

// ------------------------------------------------------------------ the crop window
const CSS = `
.wz-th-back { position: fixed; inset: 0; z-index: 2147482000; background: rgba(0,0,0,.72); display: flex; align-items: center; justify-content: center; }
.wz-th-box { width: min(680px, 94vw); background: #171923; color: #e9e9ef; border: 1px solid #3a3e50; border-radius: 12px; padding: 16px 18px; font: 14px/1.45 system-ui, sans-serif; text-align: left; box-shadow: 0 14px 50px rgba(0,0,0,.6); }
.wz-th-box * { box-sizing: border-box; }
.wz-th-box b.t { font-size: 17px; display: block; margin-bottom: 2px; }
.wz-th-box .note { color: #b4b8c9; font-size: 13px; }
.wz-th-wave { position: relative; height: 110px; margin: 12px 0 6px; background: #0b0c11; border: 1px solid #2a2d3a; border-radius: 8px; overflow: hidden; touch-action: none; cursor: pointer; user-select: none; }
.wz-th-wave canvas { width: 100%; height: 100%; display: block; }
.wz-th-win { position: absolute; top: 0; bottom: 0; background: rgba(255,204,51,.2); border: 2px solid #ffcc33; border-radius: 4px; cursor: grab; min-width: 6px; }
.wz-th-win.drag { cursor: grabbing; }
.wz-th-win i { position: absolute; top: 0; bottom: 0; width: 10px; cursor: ew-resize; }
.wz-th-win i.l { left: -6px; } .wz-th-win i.r { right: -6px; }
.wz-th-head { position: absolute; top: 0; bottom: 0; width: 2px; background: #fff; pointer-events: none; display: none; }
.wz-th-row { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; margin-top: 10px; }
.wz-th-row label { margin: 0; font-weight: 400; display: flex; gap: 6px; align-items: center; }
.wz-th-row input { width: 76px; background: #0b0c11; color: #e9e9ef; border: 1px solid #3a3e50; border-radius: 6px; padding: 4px 6px; font: inherit; }
.wz-th-box button { background: #23263a; color: #e9e9ef; border: 1px solid #3a3e50; border-radius: 8px; padding: 6px 12px; font: 700 14px system-ui, sans-serif; cursor: pointer; }
.wz-th-box button:hover { border-color: #8a90ad; }
.wz-th-box button.go { background: #ffcc33; border-color: #ffcc33; color: #1a1300; margin-left: auto; }
.wz-th-box button:disabled { opacity: .5; cursor: default; }`;
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const clock = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;

// Asks for a file, then for the 10 seconds to keep. Gives a theme, or null when the player closes it.
export function pickTheme() {
  return new Promise((ok) => {
    const input = el("input", { type: "file", accept: "audio/*,video/mp4,video/webm,.mp3,.ogg,.opus,.wav,.m4a,.flac" });
    input.addEventListener("change", () => { const f = input.files && input.files[0]; ok(f ? cropTheme(f) : null); });
    input.addEventListener("cancel", () => ok(null)); input.click();
  });
}
export async function cropTheme(file) {
  if (!document.getElementById("wz-th-css")) document.head.append(el("style", { id: "wz-th-css", textContent: CSS }));
  stopTheme();
  const box = el("div", { className: "wz-th-box" }, el("b", { className: "t", textContent: "Card theme" }), el("div", { className: "note", textContent: "Reading the file…" }));
  const back = el("div", { className: "wz-th-back", id: "wz-theme-crop" }, box); document.body.append(back);
  for (const ev of ["keydown", "keyup", "keypress"]) back.addEventListener(ev, (e) => e.stopPropagation());   // not for the page's own shortcuts
  let finish; const result = new Promise((r) => { finish = r; });
  let ctx = null, src = null, timer = 0;
  const silence = () => { clearInterval(timer); if (src) { src.onended = null; try { src.stop(); } catch (e) { /* ended */ } src = null; } };
  const close = (theme) => { silence(); if (ctx) ctx.close().catch(() => {}); back.remove(); finish(theme || null); };
  const esc = (e) => { if (e.key !== "Escape") return; if (!back.isConnected) { window.removeEventListener("keydown", esc, true); return; } e.stopPropagation(); window.removeEventListener("keydown", esc, true); close(null); };
  window.addEventListener("keydown", esc, true);
  const fail = (text) => { box.replaceChildren(el("b", { className: "t", textContent: "Card theme" }), el("div", { className: "note", id: "wz-th-error", textContent: text }), el("div", { className: "wz-th-row" }, el("button", { textContent: "Close", onclick: () => close(null) }))); };
  let buf; try { buf = await decode(file); if (buf.duration < MIN_SECONDS) throw new Error("That sound is too short."); } catch (e) { fail(e.message); return result; }
  if (!back.isConnected) return result;

  const D = buf.duration; let start = 0, len = Math.min(THEME_SECONDS, D);
  const canvas = el("canvas", {}); const win = el("div", { className: "wz-th-win", title: "Drag to move, or drag an edge" }, el("i", { className: "l" }), el("i", { className: "r" })); const head = el("div", { className: "wz-th-head" });
  const wave = el("div", { className: "wz-th-wave" }, canvas, win, head);
  const num = (id, label) => el("input", { id, type: "number", step: "0.1", min: "0", ariaLabel: label }); const from = num("wz-th-from", "Start in seconds"), size = num("wz-th-len", "Length in seconds"); const said = el("span", { className: "note" });
  const play = el("button", { id: "wz-th-play", textContent: "▶ Listen" }); const use = el("button", { className: "go", id: "wz-th-use", textContent: "Use this part" });
  box.replaceChildren(el("b", { className: "t", textContent: "Card theme" }),
    el("div", { className: "note", textContent: D > THEME_SECONDS ? `A theme can be up to ${THEME_SECONDS} seconds. Drag the yellow window over the part you want.` : "Drag the edges if you want it shorter." }),
    wave, el("div", { className: "wz-th-row" }, el("label", {}, "Start", from, "s"), el("label", {}, "Length", size, "s"), said),
    el("div", { className: "wz-th-row" }, play, el("button", { textContent: "Cancel", id: "wz-th-cancel", onclick: () => close(null) }), use));

  const draw = () => {
    win.style.left = `${start / D * 100}%`; win.style.width = `${len / D * 100}%`; said.textContent = `${clock(start)} to ${clock(start + len)} of ${clock(D)}`;
    if (document.activeElement !== from) from.value = start.toFixed(1); if (document.activeElement !== size) size.value = len.toFixed(1);
  };
  const set = (s, l) => { len = Math.max(Math.min(MIN_SECONDS, D), Math.min(THEME_SECONDS, D, l)); start = Math.max(0, Math.min(D - len, s)); draw(); };
  { const w = canvas.width = 1280, hh = canvas.height = 220, g = canvas.getContext("2d"), x = buf.getChannelData(0), k = x.length / w; g.fillStyle = "#7f88b8"; const tops = [];
    for (let i = 0; i < w; i++) { let m = 0; const a = Math.floor(i * k), b = Math.floor((i + 1) * k), step = Math.max(1, Math.floor((b - a) / 60)); for (let j = a; j < b; j += step) m = Math.max(m, Math.abs(x[j])); tops.push(m); }
    const max = Math.max(...tops) || 1; tops.forEach((m, i) => { const y = Math.max(2, m / max * hh * 0.92); g.fillRect(i, (hh - y) / 2, 1, y); }); }
  const stop = () => { silence(); play.textContent = "▶ Listen"; head.style.display = "none"; };
  const listen = async () => {
    silence(); ctx = ctx || new AudioContext(); await ctx.resume(); const cut = await piece(buf, start, len, ctx.sampleRate, Math.min(2, buf.numberOfChannels)); if (!back.isConnected) return;
    silence(); src = ctx.createBufferSource(); src.buffer = cut; const g = ctx.createGain(); g.gain.value = previewVolume(); src.connect(g); g.connect(ctx.destination); src.onended = stop; src.start();
    const t0 = ctx.currentTime, s0 = start; play.textContent = "■ Stop"; head.style.display = "block"; timer = setInterval(() => { head.style.left = `${(s0 + ctx.currentTime - t0) / D * 100}%`; }, 40);
  };
  play.addEventListener("click", () => { if (src) stop(); else listen(); });
  from.addEventListener("input", () => { stop(); if (from.value !== "") set(Number(from.value), len); }); size.addEventListener("input", () => { stop(); if (size.value !== "") set(start, Number(size.value)); });
  for (const i of [from, size]) i.addEventListener("blur", draw);
  wave.addEventListener("pointerdown", (e) => {
    e.preventDefault(); stop(); const r = wave.getBoundingClientRect(); const at = (ev) => (ev.clientX - r.left) / r.width * D; const mode = e.target.className === "l" ? "l" : e.target.className === "r" ? "r" : "m";
    if (e.target !== win && mode === "m") set(at(e) - len / 2, len);   // a click elsewhere puts the window there
    const p0 = at(e), s0 = start, l0 = len; wave.setPointerCapture(e.pointerId); win.classList.add("drag");
    const move = (ev) => { const d = at(ev) - p0;
      if (mode === "m") set(s0 + d, l0); else if (mode === "r") set(s0, Math.min(l0 + d, D - s0)); else { const s = Math.max(0, s0 + l0 - THEME_SECONDS, Math.min(s0 + l0 - MIN_SECONDS, s0 + d)); set(s, s0 + l0 - s); } };
    const up = () => { wave.removeEventListener("pointermove", move); win.classList.remove("drag"); };
    wave.addEventListener("pointermove", move); wave.addEventListener("pointerup", up, { once: true }); wave.addEventListener("pointercancel", up, { once: true });
  });
  use.addEventListener("click", async () => { stop(); use.disabled = true; use.textContent = "Saving…"; try { close(await makeTheme(buf, start, len, String(file.name || "").replace(/\.[a-z0-9]+$/i, ""))); } catch (e) { fail("That didn't work: " + (e.message || e)); } });
  draw(); return result;
}

// ------------------------------------------------------------------ in a match
// Plays a theme the way the game plays its own: its playJingle runs as always (player's setting, volume, music paused and
// started again), only the file it asks for is ours. orig: the game's playJingle; url: a blob: address.
export function playInMatch(W, orig, self, args, url) {
  const A = W.UCAudio; if (!A || typeof A.playTrack !== "function") return;
  const real = A.playTrack;
  A.playTrack = function (track, src, ...rest) { return real.call(this, track, /^\/?musics\/cards\//.test(String(src)) ? url : src, ...rest); };
  try { return orig.apply(self, args); } finally { A.playTrack = real; }
}
// The same for one of the gallery's: downloaded the first time it's needed (played straight from GitHub it's silent). If
// that takes over 3 seconds the moment has passed: it stays quiet, and is ready for the next time.
export async function playHosted(W, orig, self, args, theme) {
  if (!isHosted(theme)) return;
  const asked = Date.now();
  try { const url = await hostedSound(theme.url); if (Date.now() - asked < 3000) playInMatch(W, orig, self, args, url); } catch (e) { /* not reachable: quiet */ }
}

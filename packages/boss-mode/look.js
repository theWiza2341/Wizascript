// packages/boss-mode/look.js
//
// How each boss match looks (background, music, the boss's avatar and profile skin), shared by the match
// itself (runtime.js) and by people watching it (watch-view.js, 1.9.2). Moved here from runtime.js.
//
// Each boss's look: UC background (number or name) and music (theme name; default: the background's own),
// enemy avatar (images/avatars/<image>.png) and profile skin (images/profiles/<image>.png).
// Picked by the user with wz-look-review.js (2026-12-03). UC names: background = images/backgrounds/<name>.png,
// music = musics/themes/<name>.ogg. "Vaporwave" backgrounds and music "1" are placeholders: the final ones are
// custom files in the GitHub art folder (customBackground / customMusic, paths under the art folder). When a
// custom file is there it's used; when it isn't (yet), the placeholder plays.
export const BOSS_LOOK = {
  sans: {
    background: '9', // Judgement Hall (locked)
    music: '1', customMusic: 'musics/themes/Boss_Sans.ogg', // placeholder music
    avatar: { image: 'Ketchup_Sans', rarity: 'LEGENDARY' },
    profileSkin: { name: 'Ketchup Sans', image: 'Ketchup_Sans' },
  },
  asgore: {
    background: 'Vaporwave', customBackground: 'images/backgrounds/Boss_Asgore.png', // placeholder background
    music: '9', customMusic: 'musics/themes/Boss_Asgore.ogg', // his own track (user, 2026-12-07); UC 9 only if the file is missing
    avatar: { image: 'Souls_Collection', rarity: 'LEGENDARY' },
    profileSkin: { name: 'Souls Collection', image: 'Souls_Collection' },
  },
  toriel: {
    background: '1', music: 'Fight5', // locked
    avatar: { image: 'Young_Toriel', rarity: 'LEGENDARY' },
    profileSkin: { name: 'Young Toriel', image: 'Young_Toriel' },
  },
  jevil: {
    background: '17', music: '17', // Jevil's Staircase (locked)
    avatar: { image: 'Little_Devil', rarity: 'LEGENDARY' },
    profileSkin: { name: 'Little Devil', image: 'Little_Devil' },
  },
  muffet: {
    background: 'Spider_Party', music: 'Spider_Party', // locked
    avatar: { image: 'Golden_Muffet', rarity: 'LEGENDARY' },
    profileSkin: { name: 'Golden Muffet', image: 'Golden_Muffet' },
  },
  omega: {
    background: 'Vaporwave', customBackground: 'images/backgrounds/Boss_Omega_Flowey.png', // placeholder
    music: '1', customMusic: 'musics/themes/Boss_Omega_Flowey.ogg', // placeholder
    avatar: { image: 'Flower_God', rarity: 'LEGENDARY' },
    profileSkin: { name: 'Flower God', image: 'Flower_God' },
  },
  gallery: {
    background: 'Vaporwave', customBackground: 'images/backgrounds/Boss_Gallery.png', // Vaporwave until the file is up
    music: '26', // UC theme 26 (user, 2026-12-07)
    // The user's own icon (assets/), served at these names by serveCustomArt.
    avatar: { image: 'Wz_Wiza', rarity: 'DETERMINATION' },
    profileSkin: { name: 'Wiza', image: 'Wz_Wiza' },
    fitSkin: true,
  },
};

export const DEFAULT_ART_BASE = 'https://raw.githubusercontent.com/theWiza2341/Wizascript/boss/';
export const HIDE_BOSS_ARTIFACTS = true; // until the artifacts have their own sprites
// Which boss artifacts to hide: all of them, or (bosses whose artifacts have art) only these ids.
export const HIDDEN_ARTIFACTS = { gallery: [7100901] };
// What the page hides of the boss's artifacts in this match: false, true (all) or a list of ids.
export const hiddenBossArtifacts = (bossId) => (bossId === 'gallerytest' ? false : (HIDDEN_ARTIFACTS[bossId] || HIDE_BOSS_ARTIFACTS));
export const BOSS_SOULS = ['SANS', 'ASGORE', 'TORIEL', 'JEVIL', 'MUFFET', 'OMEGA_FLOWEY', 'GALLERY']; // they show UC's MONSTER soul icon
// Bosses show LV 999 everywhere (Wiza: LV ???), like py/match.py's WZ_BOSS_LEVEL.
export const bossLevel = (bossId) => (bossId === 'gallery' ? '???' : 999);

// Custom files found at match start: { background: url | null, music: url | null }.
// UC's audio player routes music through Web Audio: a file from another site (GitHub) plays as silence
// ("MediaElementAudioSource outputs zeroes due to CORS"). A blob: URL of a downloaded copy counts as
// this page's own, so the music is fetched once here and played from that.
// Most bosses have no picture or music of their own: a "not there" is remembered for a day, so each match doesn't put
// the same two 404s in the console.
const NONE_KEY = 'underscript.plugin.Wizascript.bossMode.noLook';
const readNone = () => { try { return JSON.parse(localStorage.getItem(NONE_KEY)) || {}; } catch { return {}; } };
function rememberNone(url) {
  const now = Date.now(); const m = Object.fromEntries(Object.entries(readNone()).filter(([, t]) => t > now)); m[url] = now + 86400000;
  try { localStorage.setItem(NONE_KEY, JSON.stringify(m)); } catch { /* no space */ }
}
export async function resolveCustomLook(look, artBase, note = () => {}) {
  const out = { background: null, music: null };
  if (!look) return out;
  const base = (artBase || DEFAULT_ART_BASE).replace(/\/?$/, '/');
  const check = async (path) => {
    if (!path) return null;
    const u = /^https?:/.test(path) ? path : base + path.replace(/^\.?\/+/, '');
    if (readNone()[u] > Date.now()) return null;
    try { const r = await fetch(u, { method: 'HEAD', cache: 'no-cache' }); if (r.status === 404) rememberNone(u); return r.ok && !/text\/html/i.test(r.headers.get('content-type') || '') ? u : null; } catch { return null; }
  };
  [out.background, out.music] = await Promise.all([check(look.customBackground), check(look.customMusic)]);
  if (out.music) {
    try {
      const r = await fetch(out.music, { cache: 'no-cache' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      out.music = URL.createObjectURL(await r.blob());
    } catch (e) { note('custom music download failed', String(e)); out.music = null; }
  }
  note('custom look', { background: out.background || 'placeholder', music: out.music ? 'custom' : 'placeholder' });
  return out;
}

// Hide (some of) the boss's artifacts in a connect / getPlayersStats message. `bossIsYou`: the message is
// seen from the boss's side (someone watching the boss), so the boss's artifacts are "yours" / player 2's.
export function stripBossArtifacts(action, text, hide, bossIsYou = false) {
  if (!hide) return text;
  const keep = (list) => (Array.isArray(hide) ? (list || []).filter((x) => !(x && hide.includes(x.id))) : []);
  try {
    const m = JSON.parse(text);
    const key = bossIsYou ? 'yourArtifacts' : 'enemyArtifacts';
    if (action === 'connect' && m[key]) m[key] = JSON.stringify(keep(JSON.parse(m[key])));
    if (action === 'getPlayersStats' && m.artifacts) {
      const a = JSON.parse(m.artifacts);
      for (const k of Object.keys(a)) if (String(k) === '2') a[k] = keep(a[k]);
      m.artifacts = JSON.stringify(a);
    }
    return JSON.stringify(m);
  } catch { return text; }
}

// Only this match's theme plays, whatever game.js asks for (music = a theme's name; url = a custom file, played the same way,
// so the page's music switch and volume work). Returns { played() }.
export function oneTheme(W, music, url, note = () => {}) {
  let n = 0; const orig = W.playBackgroundMusic;
  if (typeof orig === 'function') W.playBackgroundMusic = function (name, volume = 0.5) {
    n++; if (!url) return orig.call(this, music, volume);
    if (!W.musicEnabled) return undefined;
    try {
      if (W.UCAudio !== undefined) { W.UCAudio.playTrack('game-music', url, { volume, loop: true, muted: !W.musicEnabled, queueUntilInteraction: true }); return undefined; }
      const m = W.music; m.pause(); m.src = url; m.volume = Math.min(1, volume * (W.musicVolumePercent ?? 100) / 100); m.loop = true; m.load();
      const p = m.play(); if (p && p.catch) p.catch(() => {});
    } catch (e) { note('custom music failed', String(e)); }
    return undefined;
  };
  return { played: () => n > 0 };
}

// The "Spectate link" in the game's settings window: game.js builds it from its own match number, which a match of ours
// doesn't have. url() gives the link other Wizascript players can open, or null when this match can't be watched.
export function spectateLink(W, url) {
  const open = W.openSettings; if (typeof open !== "function" || open.__wzLink) return;
  W.openSettings = function (...a) {
    const out = open.apply(this, a); let tries = 0;
    const put = () => {
      const box = W.document.getElementById("gameLink"); if (!box) { if (tries++ < 20) setTimeout(put, 50); return; }
      const link = url(); box.value = link || "This match can't be watched."; box.setAttribute("value", box.value);
      const copy = box.parentElement && box.parentElement.querySelector('[onclick*="copyLink"]'); if (copy) copy.disabled = !link;
    };
    put(); return out;
  };
  W.openSettings.__wzLink = true;
}

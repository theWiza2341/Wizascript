// Match pacing (1.10.0): when each step of a Deltacards match is shown.
//
// Undercards' page plays the match's messages one after another and waits each one's `waitTime`. Only a few have one (a
// spell 1.5 s, an effect 0.5 s, a fight 0.5 s): damage, deaths, summons, draws, stat changes and enchantments have none, so
// everything between two waits lands in one frame, while a row of effects takes many seconds. The pacer gives each thing
// you can see a short beat (things that happen together share one), and shortens the waits while a chain gets long.
//
//   const pacer = createPacer({ now });  pacer.feed(message text) -> [texts to hand to the page, in order]
//
// It only adds pauses (`getBotDelay`, the page's own pause message) and changes waitTimes: no message is dropped, held back
// or moved, and nothing about the match itself changes. So each player of a match can have their own pace.

// seconds each kind of change stays before the next thing starts
// (from a recorded Undercards match, frame by frame: a hit's number is up about 0.3 s before the card shatters, the shatter
// takes 0.4 s, the next card is shown as it ends)
const BEAT = { hit: 0.3, heal: 0.35, death: 0.4, summon: 0.4, play: 0.35, draw: 0.3, change: 0.4, slot: 0.3, status: 0.4, turn: 0.55 };
const SAME_AGAIN = 0.22;   // the same card or player again (three hits on one monster)
const BEFORE_WAIT = 0.9;   // before an effect that has a wait of its own
const FIXED = new Set(['BLACK_OUT', 'BARRIER_BREAK', 'SAVE', 'LOAD']);   // shows with their own length
const CPU = new Set(['getMonsterPlayed', 'getSpellPlayed', 'getFight', 'getFightPlayer', 'getTurnEnd']);
// A chain keeps the game's full pace for this long, then speeds up bit by bit, as Undercards does: about 1.5x after 12 s,
// 2x after 14 s, and never past 3x. (A 19 s Hyper Goner in the recording: 1.5 s a step for 9 s, about 0.6 s at 17 s.)
const CALM = 9; const RAMP = 1.7; const MIN = 1 / 3;
const STATS = new Set(['ATTACK_BUFF', 'HP_BUFF', 'ATTACK_DEBUFF', 'HP_DEBUFF', 'ATTACK_STAT', 'COST_STAT']);

const parse = (x) => { if (typeof x !== 'string') return x; try { return JSON.parse(x); } catch { return null; } };
const look = (c) => [c.attack, c.hp, c.maxHp, c.cost, (c.statuses || []).map((s) => `${s.name}${s.counter}`).join()].join('|');

export function createPacer({ now = () => performance.now() / 1000, think = [0.7, 1.5], cpu = 2, random = Math.random } = {}) {
  const cards = new Map();   // card id -> what it looked like last
  let board = null; let hand = null;
  let free = 0;              // when the page will be done with everything handed over so far (seconds, estimated)
  let group = null;          // what's showing: { kind, ids, at, need }
  let chain = 0;             // seconds since a player last did something
  let buff = null;           // the last buff's number
  let turnOf = null;   // whose turn it is

  const speed = () => (chain <= CALM ? 1 : Math.max(MIN, CALM / (CALM + RAMP * (chain - CALM))));
  const spend = (s) => { free = Math.max(free, now()) + s; chain += s; };
  const pause = (s) => (s > 0.02 ? [JSON.stringify({ action: 'getBotDelay', waitTime: Math.round(s * 100) / 100 })] : []);

  // what a message changes on the screen: { kind, ids } or null
  function seen(m) {
    const a = m.action;
    if (a === 'getAnimation') {
      if (m.animation === 'HP_STAT') return { kind: Number(m.value) > 0 ? 'heal' : 'hit', ids: [`${m.target}${m.idTarget}`] };
      // one buff is several messages (arrows, numbers): they share a number (match.py) and belong together
      if (STATS.has(m.animation)) { const same = m.wzBuff != null && m.wzBuff === buff; buff = m.wzBuff; return { kind: 'change', ids: [`MONSTER${m.idTarget}`], with: same }; }
      if (m.animation === 'HEAL') return { kind: 'heal', ids: [], with: true };
      if (['SILENCE', 'FREEZE', 'POISON'].includes(m.animation)) return { kind: 'status', ids: [`MONSTER${m.idTarget}`] };
      return null;
    }
    if (a === 'updateCard') {
      const c = parse(m.card); if (!c) return null; const is = look(c); const was = cards.get(c.id); cards.set(c.id, is);
      if (was === undefined || was === is) return null;
      return { kind: 'change', ids: [`MONSTER${c.id}`], with: true };
    }
    if (a === 'getUpdatePlayerHp') return m.animation ? { kind: m.isDamage ? 'hit' : 'heal', ids: [`PLAYER${m.playerId}`], with: true } : null;
    if (a === 'getMonsterDestroyed') return { kind: 'death', ids: [`MONSTER${m.monsterId}`] };
    if (a === 'getUpdateBoard') {
      const list = (parse(m.board) || []).filter(Boolean); const ids = new Set(list.map((c) => c.id)); const before = board; board = ids;
      const changed = list.filter((c) => { const is = look(c); const was = cards.get(c.id); cards.set(c.id, is); return was !== undefined && was !== is; });
      if (!before) return null;
      const added = list.filter((c) => !before.has(c.id));
      if (added.length) return { kind: 'summon', ids: added.map((c) => `MONSTER${c.id}`) };
      return changed.length ? { kind: 'change', ids: changed.map((c) => `MONSTER${c.id}`), with: true } : null;
    }
    if (a === 'getUpdateHand') {
      const list = (parse(m.hand) || []).filter(Boolean); const ids = new Set(list.map((c) => c.id)); const before = hand; hand = ids;
      for (const c of list) cards.set(c.id, look(c));
      const added = before ? list.filter((c) => !before.has(c.id)) : [];
      return added.length ? { kind: 'draw', ids: added.map((c) => `HAND${c.id}`) } : null;
    }
    if (a === 'getUpdateSlot') return { kind: 'slot', ids: [`SLOT${typeof m.slot === 'string' ? (parse(m.slot) || {}).id ?? m.slot.slice(0, 40) : ''}`] };
    if (a === 'getMonsterPlayed') { const c = parse(m.card); if (c) { cards.set(c.id, look(c)); if (board) board.add(c.id); if (hand) hand.delete(c.id); return { kind: 'play', ids: [`MONSTER${c.id}`] }; } return null; }
    if (a === 'getTurnStart') return { kind: 'turn', ids: [] };
    return null;
  }
  // time still owed to what's showing
  function owed(factor) {
    if (!group) return 0;
    const shown = Math.max(free, now()) - group.at; const left = group.need * factor * speed() - shown; group = null; return Math.max(0, left);
  }

  function feed(text) {
    let m; try { m = JSON.parse(text); } catch { return [text]; }
    const a = m.action; const out = [];
    if (a === 'connect') { board = new Set((parse(m.board) || []).filter(Boolean).map((c) => c.id)); hand = new Set((parse(m.hand) || []).filter(Boolean).map((c) => c.id)); return [text]; }
    if (a === 'getTurnStart') { turnOf = m.idPlayer; chain = 0; }
    if (CPU.has(a) && a !== 'getTurnEnd') chain = 0;   // a card played or an attack: a new chain, whoever it is
    // the CPU "thinks" before each of its moves; the time the page already stood idle counts
    if (turnOf === cpu && CPU.has(a) && (m.idPlayer == null || m.idPlayer === cpu)) {
      const rest = owed(1); const idle = Math.max(0, now() - free); const want = (think ? think[0] + random() * (think[1] - think[0]) : 0) - idle;
      const s = Math.max(rest, want); out.push(...pause(s)); if (s > 0.02) spend(s); chain = 0; if (a === 'getTurnEnd') turnOf = null;
    }
    const what = seen(m); const wait = Number(m.waitTime) || 0;
    if (wait > 0 && a !== 'getBotDelay') {
      const s = owed(BEFORE_WAIT); out.push(...pause(s)); if (s > 0.02) spend(s);
      const w = FIXED.has(m.animation) ? wait : Math.round(wait * speed() * 100) / 100;
      if (w !== wait) { m.waitTime = w; text = JSON.stringify(m); }
      out.push(text); spend(w);
      if (what) group = { kind: what.kind, ids: new Set(what.ids), at: free - w, need: BEAT[what.kind] };
      return out;
    }
    if (what) {
      const again = group && what.ids.some((id) => group.ids.has(id));
      // together: the same kind on another card, or what belongs to it (a card's new HP after its number)
      const joins = group && ((what.kind === group.kind && (!again || what.with)) || (what.with && (what.kind !== 'change' || again || group.kind === 'summon' || group.kind === 'draw')) || (group.kind === 'turn' && what.kind === 'draw'));
      if (joins) { what.ids.forEach((id) => group.ids.add(id)); if (!what.with) group.need = Math.max(group.need, BEAT[what.kind]); } else {
        if (group && again && what.kind === group.kind) group.need = Math.min(group.need, SAME_AGAIN);
        const s = owed(1); out.push(...pause(s)); if (s > 0.02) spend(s);
        group = { kind: what.kind, ids: new Set(what.ids), at: Math.max(free, now()), need: BEAT[what.kind] };
      }
    }
    out.push(text); return out;
  }
  // you did something: a new chain starts
  return { feed, acted() { chain = 0; } };
}

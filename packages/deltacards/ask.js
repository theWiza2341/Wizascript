// packages/deltacards/ask.js (1.10.0)
//
// Goes to another page and has it open something by itself when it's there: its own script asks with askedFor. (Both parts of the
// script use this: Deltacards' first message, and the links after a match.)
//   deck       the Deltacards deck (Decks)                    bosses     the boss list (Play)
//   pvp        the window of Deltacards PvP (Play)            pvp-again  the same search as last time (Play)
const ASK = "wizascript.deltacards.open";
export const askFor = (what, page) => { try { sessionStorage.setItem(ASK, what); } catch (e) { /* they press the button themselves */ } location.href = page; };
export function askedFor(what) {
  try { if (sessionStorage.getItem(ASK) !== what) return false; sessionStorage.removeItem(ASK); return true; } catch (e) { return false; }
}

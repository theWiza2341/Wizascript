// packages/deltacards/welcome.js (1.10.0)
//
// The first steps of Deltacards. Players found it too much work to get going (several switches on three tabs), so:
//   - ticking Enable Deltacards is all there is to do. Everything on its tab starts turned on (core/plugins.js), and the Card
//     Maker is ticked along, because the Card Gallery is in it. Under the box it says what comes with it, with a refresh button;
//   - after that refresh, once: a message with the ways in.
import { isPluginEnabled, getPluginToggle, onPluginToggled } from "../core/plugins.js";
import { registerSettingWidget } from "../core/setting-widgets.js";
import { isBossPage, isWatchPage } from "../core/boss-page.js";
import { matchesPage } from "../core/page-match.js";
import { toastClick } from "../core/toast.js";

const SHOWN = "wizascript.deltacards.welcome";
// Another page that should open something by itself when it's there (its own script asks with askedFor).
const ASK = "wizascript.deltacards.open";
const askFor = (what, page) => { try { sessionStorage.setItem(ASK, what); } catch (e) { /* they press the button themselves */ } location.href = page; };
export function askedFor(what) {
  try { if (sessionStorage.getItem(ASK) !== what) return false; sessionStorage.removeItem(ASK); return true; } catch (e) { return false; }
}

const list = (words) => (words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`);

// Under "Enable Deltacards" in the settings.
export function initDeltacardsSwitch() {
  const before = isPluginEnabled("deltacards"); let ticked = false; let note = null;   // ticked: the Card Maker was off, and we turned it on
  const draw = (on) => {
    if (!note) return;
    note.style.display = on === before ? "none" : "";
    const with_ = [["dcDecks", "decks"], ["bossMode", "bosses"], ["dcEditor", "the editor"], ["cardMaker", "the Card Gallery"]].filter(([id]) => isPluginEnabled(id)).map(([, name]) => name);
    note.firstChild.textContent = on ? `Refresh to start. Comes with ${list(with_)}.` : "Refresh to turn it off.";
  };
  onPluginToggled("deltacards", (on) => {
    const maker = getPluginToggle("cardMaker");
    if (on && maker && !maker.value()) { ticked = true; maker.set(true); } else if (!on && ticked) { ticked = false; if (maker) maker.set(false); }
    draw(on);
  });
  registerSettingWidget("deltacards.enabled", (el) => {
    const row = el.closest(".flex-start"); if (!row) return;
    note = document.createElement("div"); note.className = "wz-dc-refresh"; note.style.cssText = "flex-basis:100%;display:none;margin:6px 0 2px 22px";
    const go = document.createElement("button"); go.type = "button"; go.textContent = "Refresh now"; go.className = "btn btn-sm btn-success"; go.style.marginLeft = "10px"; go.addEventListener("click", () => location.reload());
    note.append(document.createElement("span"), go); row.append(note); draw(isPluginEnabled("deltacards"));
  });
}

// The message with the ways in: once, on the first page with Deltacards on (not during a match).
// open: { gallery(), editor() }, or null for one that's off
export function initDeltacardsWelcome(plugin, open) {
  if (!isPluginEnabled("deltacards") || window.top !== window.self || GM_getValue(SHOWN, false)) return;
  if (isBossPage() || isWatchPage() || matchesPage(["/Game", { prefix: "/Spectate" }, "/Story", { prefix: "/Tutorial" }])) return;
  const seen = () => GM_setValue(SHOWN, true); const button = (text, fn) => ({ text, className: "dismiss", ...toastClick(() => { seen(); fn(); }) });
  plugin.toast({
    title: "Deltacards is on",
    text: "Where do you want to start? You can also play others on the Custom page.",
    className: "dismissable",
    buttons: [
      isPluginEnabled("dcDecks") && button("Build a deck", () => askFor("deck", "/Decks")),
      isPluginEnabled("bossMode") && button("Fight a boss", () => askFor("bosses", "/Play")),
      open.gallery && button("See the cards", open.gallery),
      open.editor && button("Make a card", open.editor)
    ].filter(Boolean),
    onClose: () => { seen(); }
  });
}

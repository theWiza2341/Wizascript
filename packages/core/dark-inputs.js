// packages/core/dark-inputs.js (1.10.0)
//
// One fallback style for the text boxes, number boxes, dropdowns and file
// pickers in Wizascript's own windows. Undercards' page styles can make text
// light while the browser still draws the box white, so the typed text
// looks invisible (it happened in several features). This gives every such
// box a dark background and light text unless the feature styles it itself:
// the scope is wrapped in :where(), so any rule a feature writes for its own
// boxes (".wz-tl-editor input" and the like) still wins, while the page's
// plain "input { … }" / "body input { … }" rules lose (this style comes last).
// Rule for new features: give text boxes a dark background AND a light text
// colour together, never only one of them (see the handbook, "Text boxes").

const STYLE_ID = "wizascript-dark-inputs";
const SCOPE = ':where([id^="wz"], [class*="wz-"], [class^="wz"], [class*=" wz"], [id^="wizascript"], [class*="wizascript"], [class*="truehub"], [id*="truehub"], [class*="uctv"], [id*="uctv"])';
const TEXTY = ':where(:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]):not([type=color]):not([type=image]):not([type=button]):not([type=submit]):not([type=reset]))';
// "html <scope> input": as strong as the page's own "body input", added later (so it wins over those), and
// weaker than any ".wz-something input" a feature writes (so those win)
const BOXES = [`html ${SCOPE} input${TEXTY}`, `html ${SCOPE} textarea`, `html ${SCOPE} select`];

export const DARK_INPUTS_CSS = `
${BOXES.join(", ")} { background-color: #111; color: #eee; caret-color: #ffcc33; border-color: #555; color-scheme: dark; }
${BOXES.map((b) => b + "::placeholder").join(", ")} { color: #8b8fa3; opacity: 1; }
html ${SCOPE} select option { background-color: #111; color: #eee; }
html ${SCOPE} input[type=file] { color: #bbb; color-scheme: dark; }
`;

export function initDarkInputs() {
  const add = () => {
    if (document.getElementById(STYLE_ID)) return;
    const s = document.createElement("style");
    s.id = STYLE_ID;
    s.textContent = DARK_INPUTS_CSS;
    (document.head || document.documentElement).appendChild(s);
  };
  if (document.head) add();
  else document.addEventListener("DOMContentLoaded", add, { once: true });
}

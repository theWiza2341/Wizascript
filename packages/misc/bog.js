// packages/misc/bog.js
//
// "Click here to Bog" (Miscellaneous, 1.9.0): a joke setting. While it's on, the whole
// screen is tinted green. Ticking or unticking it works at once, no refresh.

import { isPluginEnabled, onPluginToggled } from "../core/plugins.js";

const ID = "wz-bog";

function setBog(on) {
  const old = document.getElementById(ID);
  if (!on) { if (old) old.remove(); return; }
  if (old || !document.body) return;
  const d = document.createElement("div");
  d.id = ID;
  d.setAttribute("aria-hidden", "true");
  d.style.cssText = "position:fixed;inset:0;z-index:2147483647;pointer-events:none;background:rgba(60,160,20,0.45);mix-blend-mode:multiply";
  document.body.appendChild(d);
}

export function initBog() {
  onPluginToggled("bog", (on) => setBog(on));
  if (isPluginEnabled("bog")) setBog(true);
}

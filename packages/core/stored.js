// packages/core/stored.js (1.10.0)
//
// A yes / no setting read straight from UnderScript's storage, for code that runs where core/plugins.js isn't loaded (the early
// bundle) or shouldn't be. UnderScript stores a setting only once the player changed it ("1", "0"), so "never touched" is null:
// then it's what the setting starts as.
const LS = "underscript.plugin.Wizascript.";
export function storedOn(key, startsOn = false) {
  try { const v = localStorage.getItem(LS + key); return v === null ? startsOn : v === "1" || v === "true"; } catch (e) { return startsOn; }
}

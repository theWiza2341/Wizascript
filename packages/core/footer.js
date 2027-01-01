// packages/core/footer.js (1.10.0)
//
// Wizascript's own icons in Undercards' footer bar, all left of Friends. Each one belongs to a plugin that can be off, and they
// come at different moments (the graph waits for the account check). So an icon never looks for a certain neighbour: it takes
// its place from ORDER, whichever of the others are there already or come later.
const ORDER = ["wz-dceditor-btn", "wz-usage-btn", "wz-cardmaker-btn"]; // left to right: Deltacards Editor, Usage Statistics, Card Maker

// -> { list, before }, or null while there's no footer
function spot(id) {
  for (const later of ORDER.slice(ORDER.indexOf(id) + 1)) {
    const icon = document.getElementById(later);
    if (icon) return { list: icon.parentNode, before: icon };
  }
  const friends = document.querySelector("a span.nbFriends");
  const item = friends && friends.closest("li");
  if (item) return { list: item.parentNode, before: item };
  // logged out: there's no Friends, so they start the right half of the bar
  const list = document.querySelector("footer .navbar-right");
  return list ? { list, before: [...list.children].find((n) => !ORDER.includes(n.id)) || null } : null;
}

// make() -> the icon's <li>. It's put in now, or as soon as the footer is there (some pages draw it later than us).
export function addFooterIcon(id, make) {
  const add = () => {
    if (document.getElementById(id)) return true;
    const at = spot(id);
    if (!at) return false;
    const li = make();
    li.id = id;
    at.list.insertBefore(li, at.before);
    return true;
  };
  if (add()) return;
  const watch = new MutationObserver(() => { if (add()) watch.disconnect(); });
  watch.observe(document.documentElement, { childList: true, subtree: true });
  setTimeout(() => watch.disconnect(), 10000);
}

// A footer icon's <li>: a link like the bar's own ones. content: an element, or text.
export function footerIcon(title, content, onClick) {
  const li = document.createElement("li");
  const a = document.createElement("a");
  a.href = "#";
  a.title = title;
  a.setAttribute("aria-label", title);
  a.setAttribute("role", "button");
  a.append(content);
  a.addEventListener("click", (e) => { e.preventDefault(); onClick(); });
  li.append(a);
  return li;
}

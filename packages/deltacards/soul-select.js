// A soul of two colours (Switch) in a soul list. The browser draws an open <select> itself and gives every row one colour,
// so while such a row is in the list, ours opens in its place. The closed box gets its name in both colours on top.
//   dressSoulSelect(select, (option) => [colour, colour] | null)  ->  { refresh }
import { half } from './content.js';

const TWO = (c) => `background:${half(c[0], c[1])};-webkit-background-clip:text;background-clip:text;color:transparent !important;-webkit-text-fill-color:transparent;text-shadow:none`;

export function dressSoulSelect(sel, colorsOf) {
  const doc = sel.ownerDocument; const W = doc.defaultView; let list = null; let rows = []; let at = -1; let name = null;
  const div = (css, text) => { const n = doc.createElement('div'); n.style.cssText = css; if (text != null) n.textContent = text; return n; };
  const needed = () => [...sel.options].some((o) => colorsOf(o));
  const font = (cs) => `font-family:${cs.fontFamily};font-size:${cs.fontSize};font-weight:${cs.fontWeight};letter-spacing:${cs.letterSpacing}`;

  function refresh() {
    const o = sel.selectedOptions[0]; const two = o && colorsOf(o);
    if (!two || !sel.offsetWidth) { if (name) { name.remove(); name = null; } sel.style.removeProperty('-webkit-text-fill-color'); return; }
    // (only the letters are hidden: the arrow keeps the select's colour)
    sel.style.setProperty('-webkit-text-fill-color', 'transparent'); const cs = W.getComputedStyle(sel); const px = (v) => parseFloat(v) || 0;
    if (!name) { name = div(''); name.className = 'wz-soul-name'; name.append(doc.createElement('span')); sel.after(name); }
    const x = px(cs.borderLeftWidth) + px(cs.paddingLeft) + (cs.appearance === 'none' ? 0 : 4);
    name.style.cssText = `position:absolute;pointer-events:none;z-index:1;margin:0;left:0;top:0;height:${sel.offsetHeight}px;line-height:${sel.offsetHeight}px;max-width:${sel.offsetWidth - x - 24}px;overflow:hidden;white-space:nowrap;${font(cs)}`;
    const s = name.firstChild; s.textContent = o.textContent.trim(); s.style.cssText = TWO(two);
    // (measured, since a table cell counts as offsetParent without being what `absolute` goes by)
    const from = name.getBoundingClientRect(); const to = sel.getBoundingClientRect(); name.style.left = `${to.left + x - from.left}px`; name.style.top = `${to.top - from.top}px`;
  }

  function light(i) {
    if (!list) return; at = i;
    rows.forEach((r, n) => { const on = n === i; r.style.background = on ? '#6d6d6d' : 'transparent'; r.setAttribute('aria-selected', on); if (on) r.scrollIntoView({ block: 'nearest' }); });
  }
  function close() { if (!list) return; list.remove(); list = null; rows = []; sel.setAttribute('aria-expanded', 'false'); }
  function pick(i) {
    const o = sel.options[i]; if (!o || o.disabled) return; close();
    if (sel.selectedIndex !== i) { sel.selectedIndex = i; sel.dispatchEvent(new W.Event('input', { bubbles: true })); sel.dispatchEvent(new W.Event('change', { bubbles: true })); }
    refresh();
  }
  function open() {
    const cs = W.getComputedStyle(sel); const r = sel.getBoundingClientRect(); const below = W.innerHeight - r.bottom - 6; const up = below < 160 && r.top > below;
    list = div(`position:fixed;z-index:20000;box-sizing:border-box;left:${r.left}px;min-width:${r.width}px;${up ? `bottom:${W.innerHeight - r.top}px` : `top:${r.bottom}px`};max-height:${Math.max(120, up ? r.top - 6 : below)}px;overflow:auto;background:#000;border:1px solid #888;text-align:left;${font(cs)}`);
    list.className = 'wz-soul-list'; list.setAttribute('role', 'listbox');
    let group = null;
    [...sel.options].forEach((o, i) => {
      const g = o.parentElement !== sel ? o.parentElement : null; if (g && g !== group) list.append(div('padding:5px 8px;line-height:20px;white-space:nowrap;color:#fff;font-weight:bold', g.label)); group = g;
      const two = colorsOf(o); const row = div(`padding:5px ${Math.max(8, parseFloat(cs.paddingLeft) + 4)}px;line-height:20px;white-space:nowrap;cursor:pointer;${o.disabled ? 'opacity:.55;' : ''}`);
      const s = doc.createElement('span'); s.textContent = o.textContent.trim(); s.style.cssText = two ? TWO(two) : `color:${W.getComputedStyle(o).color}`;
      row.setAttribute('role', 'option'); row.append(s); row.addEventListener('mousemove', () => { if (at !== i) light(i); });
      row.addEventListener('mousedown', (e) => e.preventDefault()); row.addEventListener('click', () => pick(i)); list.append(row); rows.push(row);
    });
    doc.body.append(list); sel.setAttribute('aria-expanded', 'true'); light(sel.selectedIndex);
  }

  sel.addEventListener('mousedown', (e) => { if (e.button || sel.disabled || !(list || needed())) return; e.preventDefault(); sel.focus(); if (list) close(); else open(); });
  sel.addEventListener('keydown', (e) => {
    if (!list) { if ((e.key === ' ' || e.key === 'Enter' || e.key === 'F4' || (e.altKey && /^Arrow(Up|Down)$/.test(e.key))) && needed()) { e.preventDefault(); e.stopPropagation(); open(); } return; }
    if (e.key === 'Tab') { close(); return; }
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]; const n = sel.options.length;
    if (step) { let i = at + step; while (sel.options[i] && sel.options[i].disabled) i += step; if (sel.options[i]) light(i); } else if (e.key === 'Home') light(0); else if (e.key === 'End') light(n - 1);
    else if (e.key === 'Enter' || e.key === ' ') pick(at); else if (e.key.length === 1) { const k = e.key.toLowerCase(); for (let j = 1; j <= n; j++) { const i = (at + j) % n; if (sel.options[i].textContent.trim().toLowerCase().startsWith(k)) { light(i); break; } } }
    e.preventDefault(); e.stopPropagation();
  });
  // Esc closes only the list, not the window around it or UnderScript's menu (which opens on key-up)
  let esc = false;
  for (const t of ['keydown', 'keyup']) W.addEventListener(t, (e) => { if (e.key !== 'Escape' || !(list || esc)) return; e.preventDefault(); e.stopImmediatePropagation(); esc = t === 'keydown'; close(); }, true);
  sel.addEventListener('blur', close); sel.addEventListener('change', refresh);
  W.addEventListener('resize', () => { close(); refresh(); });
  W.addEventListener('scroll', (e) => { if (list && e.target !== list) close(); }, true);
  if (W.ResizeObserver) new W.ResizeObserver(refresh).observe(sel);
  refresh();
  return { refresh };
}

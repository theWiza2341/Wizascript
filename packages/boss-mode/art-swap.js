// packages/boss-mode/art-swap.js (1.9.2)
//
// Moved from runtime.js so watch-view.js can use it too: game.js asks for images/<kind>/<name>.png, and
// for content UC's server doesn't have (Boss Mode's custom cards, gallery art) another URL is used instead.
// registerArt(path, url) adds one; hookArt() starts swapping (img.src, inline CSS, HTML strings, jQuery).

export const MISSING_GIF = 'data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=';

export function createArtSwap(W, note = () => {}) {
  const artMap = new Map(); // absolute URL of the image the game asks for → the URL to show instead
  function registerArt(path, url) {
    try { artMap.set(new URL(path, location.origin + '/').href, url); } catch {}
  }
  function swapUrl(u) {
    if (typeof u !== 'string' || !artMap.size) return u;
    try { return artMap.get(new URL(u, location.href).href) || u; } catch { return u; }
  }
  function swapHtml(html) {
    if (typeof html !== 'string' || !artMap.size || !html.includes('images/')) return html;
    return html.replace(/(\bsrc\s*=\s*)(["'])([^"']*)\2/gi, (m, pre, q, u) => { const r = swapUrl(u); return r === u ? m : `${pre}"${r}"`; })
      .replace(/url\(\s*(["']?)([^"')]+)\1\s*\)/gi, (m, q, u) => { const r = swapUrl(u); return r === u ? m : `url("${r}")`; });
  }
  function swapElement(node) {
    if (!(node instanceof Element)) return;
    const els = node.matches('img[src], [style*="images/"]') ? [node] : [];
    els.push(...node.querySelectorAll('img[src], [style*="images/"]'));
    for (const e of els) {
      if (e.tagName === 'IMG') { const s = e.getAttribute('src'), r = swapUrl(s); if (r !== s) e.setAttribute('src', r); }
      const st = e.getAttribute('style');
      if (st && st.includes('images/')) { const r = swapHtml(st); if (r !== st) e.setAttribute('style', r); }
    }
  }
  let artHooked = false;
  function hookArt() {
    if (artHooked || !artMap.size) return;
    artHooked = true;
    // jQuery may not be on the page yet (Wizascript starts at document-start): hook it once it is.
    const hookJq = () => {
      const $ = W.jQuery;
      if (!$ || $.__wzArt || typeof $.htmlPrefilter !== 'function') return false;
      $.__wzArt = true;
      const orig = $.htmlPrefilter;
      $.htmlPrefilter = function (html) { return orig.call(this, swapHtml(html)); };
      if (typeof $.attr === 'function') {
        const origAttr = $.attr;
        $.attr = function (el, name, value, ...rest) {
          if (typeof value === 'string' && String(name).toLowerCase() === 'src') value = swapUrl(value);
          return origAttr.call(this, el, name, value, ...rest);
        };
      }
      // $(…).css('background-image', …), how UC draws every card's picture: Chrome has no setter to replace for style
      // properties, and UC measures the card right after, so the wrong address was asked for before the observer below ran.
      if ($.cssHooks) for (const prop of ['background', 'backgroundImage']) {
        const had = $.cssHooks[prop];
        $.cssHooks[prop] = { ...had, set(el, value, extra) {
          const v = typeof value === 'string' && value.includes('images/') ? swapHtml(value) : value;
          return had && had.set ? had.set.call(this, el, v, extra) : v;
        } };
      }
      return true;
    };
    if (!hookJq()) { const t = setInterval(() => { if (hookJq()) clearInterval(t); }, 50); setTimeout(() => clearInterval(t), 60000); }
    // Catch URLs as they're set (img.src, setAttribute, inline CSS): an <img> starts loading the moment
    // its src is set, before a MutationObserver sees it, which showed up as 404s for custom art.
    try {
      const imgProto = W.HTMLImageElement.prototype;
      const srcDesc = Object.getOwnPropertyDescriptor(imgProto, 'src');
      if (srcDesc && srcDesc.set) {
        Object.defineProperty(imgProto, 'src', { ...srcDesc, set(v) { srcDesc.set.call(this, swapUrl(v)); } });
      }
      const elProto = W.Element.prototype;
      // HTML strings (jQuery's .html()/.append() end up here; game.js draws card art this way).
      for (const prop of ['innerHTML', 'outerHTML']) {
        const d = Object.getOwnPropertyDescriptor(elProto, prop);
        if (!d || !d.set) continue;
        Object.defineProperty(elProto, prop, { ...d, set(v) { d.set.call(this, typeof v === 'string' && v.includes('images/') ? swapHtml(v) : v); } });
      }
      const insAdj = elProto.insertAdjacentHTML;
      elProto.insertAdjacentHTML = function (pos, html) { return insAdj.call(this, pos, typeof html === 'string' && html.includes('images/') ? swapHtml(html) : html); };
      const setAttr = elProto.setAttribute;
      elProto.setAttribute = function (name, value) {
        const n = String(name).toLowerCase();
        if (n === 'src') value = swapUrl(value);
        else if (n === 'style' && typeof value === 'string' && value.includes('images/')) value = swapHtml(value);
        return setAttr.call(this, name, value);
      };
      const cssProto = W.CSSStyleDeclaration.prototype;
      for (const prop of ['background', 'backgroundImage', 'cssText']) {
        const d = Object.getOwnPropertyDescriptor(cssProto, prop);
        if (!d || !d.set) continue;
        Object.defineProperty(cssProto, prop, { ...d, set(v) { d.set.call(this, typeof v === 'string' && v.includes('images/') ? swapHtml(v) : v); } });
      }
      const setProp = cssProto.setProperty;
      cssProto.setProperty = function (name, value, ...rest) {
        return setProp.call(this, name, typeof value === 'string' && value.includes('images/') ? swapHtml(value) : value, ...rest);
      };
    } catch (e) { note('art hooks failed', String(e)); }
    new MutationObserver((recs) => {
      for (const r of recs) {
        if (r.type === 'attributes') swapElement(r.target);
        else for (const n of r.addedNodes) swapElement(n);
      }
    }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ['src', 'style'] });
    swapElement(document.body);
  }
  const has = (path) => { try { return artMap.has(new URL(path, location.origin + '/').href); } catch { return false; } };
  return { registerArt, has, entries: () => [...artMap], hookArt, swapElement, size: () => artMap.size };
}

// packages/deltacards/decks/page.js
//
// Deltacards Decks (1.10.0): the player's own Deltacards Editor cards on three of UC's pages.
//   Decks:     a filter that shows only custom cards, and a "Deltacards deck" (DC) with its own save slots, laid
//              over the real one, which is put back untouched when it's turned off
//   Crafting:  the same filter (Token cards too; nothing custom can be crafted)
//              Custom souls are in its soul list while it's on, each with its own deck and slots
//   Both also have the Card Gallery's cards (collection.js). One on the player's Blacklist is gone from Decks; in Crafting it
//   stays, with the game's Silence icon on it, and clicking a gallery card there puts it on the list or takes it off.
//   Artifacts: a button that adds custom artifacts and quests to the list
// It looks like the page it's on (the user's rule): Undercards' own dialogs, buttons and filter icons, and the saved decks and
// their hover text exactly as UnderScript draws its own (0.65, deckStorage / hover).
// How the page works was read from UC's own scripts (/js/decks.js, craft.js, card.js, helper.js, 2026-12-24).
// Tested first as its own userscript (dc-custom-cards-test 0.1-0.2). It works through the page's own functions and
// lists (deckCollections, applyFilters, addCard…). Nothing custom is sent to Undercards: guardNetwork() stops any
// request that names a custom card, and every deck change while the Deltacards deck is on.
// The page only gets its buttons at first. Cards are read when one is pressed, and a gallery card's picture is downloaded when the
// card is shown (pictures.js), so a page where none of this is used downloads nothing.
// UC's texts show their own code ("card-1234") when a text is empty: a card without text gets one you can't see
const EMPTY = '\u200b';
import { dressSoulSelect } from '../soul-select.js';
import { blendName, SOUL_KEY, addRecords, cleanDef, cleanName, isIcon, isReady, isSoul, noDollar, numericId, poolSouls, readSouls, soulCss, soulSprites, soulsOf } from '../content.js';
import { cardTextFormatter } from '../card-text.js';
import { addKeywordIcons, keywordKey } from '../keywords.js';
import { addTribeIcons, hookTribes, loadTribeTexts, readTribes, tribeCodes } from '../tribes.js';
import { deckCheck, galleryCards, poolPicture, poolSoulPictures, setBlacklisted } from '../collection.js';
import { askedFor } from '../ask.js';
import { loadPicture, pictureBlob, pictureNow } from '../pictures.js';
import { deckCode, readCode } from './codes.js';
import { DECK_SIZE, mine as mineOf, readMine, readStore, writeStore } from './store.js';

export function startDeckPages(W, plugin) {
  const doc = W.document;
  if (W.wzDcCards) return;   // already running (or the test script is)
  const page = (W.location.pathname.replace(/^\/+|\/+$/g, '').split('/')[0] || '').toLowerCase();
  const DECKS = page === 'decks'; const CRAFT = page === 'crafting'; const ARTS = page === 'artifacts';
  if (!DECKS && !CRAFT && !ARTS) return;

  const MARK = 'WZDC_';        // picture names of custom content, swapped for the real picture
  const BLANK = 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
  const MAX_COPIES = { BASE: 3, COMMON: 3, RARE: 3, EPIC: 2, LEGENDARY: 1, DETERMINATION: 1 };
  const warn = (...a) => console.warn('[Wizascript Deltacards Decks]', ...a);
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  const S = { cards: [], artifacts: [], byId: new Map(), artById: new Map(), art: new Map(), souls: [], pics: new Map(), lastSoul: null, filter: false, deck: false, artToggle: false, real: null, pending: 0 };
  const isCustom = (id) => S.byId.has(Number(id));
  const soulBy = (key) => S.souls.find((x) => x.key === key) || null;
  const isCustomArt = (id) => S.artById.has(Number(id));

  // ------------------------------------------------------------------ small DOM helpers
  function el(tag, props = {}, ...kids) {
    const e = doc.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === 'style') e.style.cssText = v; else if (k === 'aria') for (const [a, b] of Object.entries(v)) e.setAttribute('aria-' + a, b);
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e[k] = v;
    }
    e.append(...kids.filter((x) => x != null));
    return e;
  }
  // UnderScript's own messages; and the game's own red dialog when something isn't allowed
  function toast(text) { if (plugin && typeof plugin.toast === 'function') plugin.toast({ title: 'Deltacards Decks', text: esc(text) }); }
  const say = (key, english) => { const t = textOf(key); return t && t !== key ? el('div', { innerHTML: t }).textContent : english; };
  let errorOpen = false;
  function problem(text) {
    if (errorOpen || !W.BootstrapDialog) return; errorOpen = true;
    W.BootstrapDialog.show({ title: say('dialog-error', 'Error'), type: W.BootstrapDialog.TYPE_DANGER, message: () => W.jQuery(el('p', { id: 'wzdc-error', textContent: text })), onhidden: () => { errorOpen = false; }, buttons: [{ label: say('dialog-ok', 'Ok'), cssClass: 'btn-primary', action: (d) => d.close() }] });
  }
  function css() {
    doc.head.append(el('style', { id: 'wzdc-css', textContent: `
      #wzdc-filter { position: absolute; margin: 0; z-index: 5; cursor: pointer; }
      #wzdc-deck { position: absolute; z-index: 5; }
      #wzdc-arts { float: right; margin-top: 4px; }
      .btn-storage.wzdc-slot { margin-top: 5px; margin-right: 6px; width: 30px; padding: 5px 0; }
      #wzdc-win ul { margin: 8px 0; padding-left: 20px; max-height: 40vh; overflow: auto; } #wzdc-win img.pic { display: block; margin: 0 auto; max-width: 100%; max-height: 62vh; } #wzdc-win .err { min-height: 1.4em; margin: 10px 0 0; }
      .wzdc-craft .cardQuantity, .wzdc-craft #quantity, .wzdc-craft .quantity { font-size: 0 !important; }
      .wzdc-craft .cardQuantity::after, .wzdc-craft #quantity::after, .wzdc-craft .quantity::after { content: 'CUSTOM'; font-size: 16px; color: #35d0e0; }
      .wzdc-craft.wzdc-black .cardQuantity::after, .wzdc-craft.wzdc-black #quantity::after, .wzdc-craft.wzdc-black .quantity::after { content: 'BLACKLISTED'; color: #ff5b5b; }
    ` }));
  }

  // ------------------------------------------------------------------ your cards (read only)
  const pascal = (k) => (k === 'KR' ? 'KR' : k.toLowerCase().split('_').map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(''));
  function programAmount(n) {
    if (!n || typeof n !== 'object') return 0;
    if (n.node === 'effect.program' && n.amount && typeof n.amount.value === 'number') return n.amount.value;
    for (const v of Object.values(n)) { const r = programAmount(v); if (r) return r; }
    return 0;
  }
  function statusesOf(d, impl) {
    const out = []; const add = (name, counter, shown) => out.push({ statusType: 'POSITIVE', name, statusBehavior: shown ? 'STACKABLE' : 'UNIQUE', counter, displayCounter: shown });
    for (const k of d.keywords || []) add(pascal(k), 1, false);
    for (const [k, n] of Object.entries(d.statuses || {})) add(pascal(k), n, true);
    const abilities = ((impl && impl.abilities) || []).map((a) => a && a.ability);
    for (const k of ['support', 'shock', 'bullseye']) if (abilities.includes(k)) add(pascal(k), 1, false);
    const p = programAmount(impl); if (p) add('Program', p, true);
    return out;
  }
  const within = (promise, ms) => Promise.race([promise, new Promise((ok) => setTimeout(ok, ms, null))]);
  async function loadContent() {
    const got = await readMine(W); const pool = got.view; const may = (S.may = deckCheck(got)); const records = got.records; const blobs = new Map(got.assets.filter((a) => a && a.blob).map((a) => [a.assetId, a.blob]));
    const picOf = (id) => { if (!S.pics.has(id) && blobs.has(id)) S.pics.set(id, W.URL.createObjectURL(blobs.get(id))); return S.pics.get(id) || got.pics.get(id) || null; };
    // Gallery souls have a small picture (Switch). The page doesn't wait for one that isn't in this browser yet: a heart in their colour, until it's here.
    const poolPics = DECKS ? poolSoulPictures(pool, got.index, may) : Promise.resolve(new Map()); const soulPics = new Map(); const small = await within(poolPics, 250);
    await within(Promise.all(records.filter((r) => r.wzPost && isSoul(r)).map(async (r) => { const im = r.definition.image; const u = im && got.pics.get(im.assetId); const x = u && await pictureBlob(u); if (x) soulPics.set(im.assetId, x); })), 1500);
    const sprites = await soulSprites(records, (id) => blobs.get(id) || soulPics.get(id));
    S.cards = []; S.artifacts = []; S.byId.clear(); S.artById.clear(); S.art.clear(); S.records = records; S.blobs = blobs; const tr = {}; const texts = []; const words = { keywords: new Set(), tribes: new Set() };   // texts: [key, text, its gallery post]
    S.souls = [...poolSouls(pool, small).map((s) => (may(s.key) ? s : { ...s, ready: false })), ...readSouls(records, (id) => sprites.get(id) || picOf(id))]; const ourSouls = new Set(S.souls.map((x) => x.key));
    for (const x of S.souls) { tr[`soul-${x.key.toLowerCase()}`] = esc(x.name); texts.push([`soul-${x.key.toLowerCase()}-desc`, ...typedOf(x)]); }
    let look = doc.getElementById('wzdc-souls'); if (!look) { look = el('style', { id: 'wzdc-souls' }); doc.head.append(look); } look.textContent = soulCss(S.souls);
    S.canBlack = new Set(galleryCards(pool, got.index).map((c) => c.ref));   // what can be on the Blacklist (tokens come with their cards)
    for (const r of records) {
      if (!r || !r.contentId || !r.definition || r.wzHelperOf || r.wzKeyword || isSoul(r)) continue;
      const d = cleanDef(r.definition); const isArt = r.kind === 'artifact'; if (r.wzAuthor) d.wzAuthor = r.wzAuthor;
      if (!isArt && r.kind !== 'monster' && r.kind !== 'spell') continue;
      let id; try { id = numericId(r.contentId); } catch (e) { continue; }
      // an artifact's <img> asks for its picture at once, so its name points at one that exists (Health) until it's swapped
      const mark = MARK + id; let image = isArt ? `Health.png?${mark}` : mark;
      if (d.image && d.image.source === 'existing' && d.image.name) image = d.image.name;
      else if (d.image && d.image.source === 'client' && picOf(d.image.assetId)) S.art.set(mark, picOf(d.image.assetId));
      const name = d.name;
      for (const k of d.wzKeywords || []) { tr[keywordKey(k.name)] = esc(k.name); texts.push([`${keywordKey(k.name)}-desc`, k.text]); words.keywords.add(k.name); }
      for (const t of d.wzCustomTribes || []) if (t.name) words.tribes.add(t.name);
      if (isArt) {
        if (S.artById.has(id)) continue;
        const a = { id, name, image, cost: 0, legendary: d.rarity === 'LEGENDARY', unavailable: false, custom: 0, disabled: false, artifactType: 0, rarity: d.rarity || 'COMMON', wzCustom: r.contentId, wzReady: isReady(r), wzNoDeck: !may(r.contentId), wzBlack: may.black(r.contentId), wzRef: d.wzGallery, wzBy: d.wzAuthor, wzQuest: !!d.questGoal };
        S.artifacts.push(a); S.artById.set(id, a);
        tr[`artifact-name-${id}`] = esc(name); texts.push([`artifact-${id}`, d.description, r.wzPost && {}]);
        continue;
      }
      if (S.byId.has(id)) continue;
      const spell = r.kind === 'spell'; const cost = Number.isInteger(d.cost) ? d.cost : 0;
      const c = { id, fixedId: id, name, image, baseImage: image, extension: d.wzExtension || 'BASE', rarity: d.rarity || 'COMMON', typeCard: spell ? 1 : 0, typeSkin: 0, shiny: false,
        cost, originalCost: cost, ownerId: 0, target: null, frameSkinName: 'undertale',
        tribes: d.tribes || [], statuses: statusesOf(d, r.implementation), quantity: MAX_COPIES[d.rarity || 'COMMON'] || 1, wzCustom: r.contentId, wzReady: isReady(r), wzNoDeck: !may(r.contentId), wzBlack: may.black(r.contentId), wzRef: d.wzGallery };
      if (spell) { const l = soulsOf(d).filter((x) => !SOUL_KEY.test(x) || ourSouls.has(x)); if (l.length) { c.soul = { name: l[0] }; if (l.length > 1) c.wzSouls = l; } } else { c.attack = c.originalAttack = d.attack ?? 0; c.hp = c.maxHp = c.originalHp = d.hp ?? 1; }
      Object.defineProperty(c, 'wzDef', { value: d, enumerable: false });
      S.cards.push(c); S.byId.set(id, c);
      tr[`card-name-${id}`] = esc(name); texts.push([`card-${id}`, d.description, r.wzPost && {}]);
    }
    addPool(pool, tr, texts, got, may);
    if (!small) poolPics.then((x) => { for (const s of S.souls) if (s.pool && x.get(s.art)) s.picture = x.get(s.art); if (soulBy(W.soul)) paintSoul(soulBy(W.soul)); });
    const order = (a, b) => a.cost - b.cost || a.name.localeCompare(b.name);
    S.cards.sort(order); S.artifacts.sort((a, b) => a.name.localeCompare(b.name));
    // names first: the texts look them up
    for (const k of Object.keys(tr)) tr[k] = noDollar(tr[k]); S.tr = tr; loadTexts();
    const tribes = [...new Map(S.cards.flatMap(tribesOf).map((t) => [t.code, t])).values()]; loadTribeTexts(W, tribes);
    // what players typed -> the game's codes (coloured G, underlined keywords…), as the Card Gallery shows it
    const format = cardTextFormatter(W, { cards: S.cards, artifacts: S.artifacts, keywords: [...words.keywords], tribes: [...words.tribes], tribeCodes: tribeCodes(tribes), switchSoul: (S.souls.find((s) => s.pool && s.name === 'SWITCH') || {}).key });
    for (const [k, text, post] of texts) tr[k] = format(text, post) || EMPTY; loadTexts(); tellOthers();
  }
  // For other scripts: once our cards are here they're in allCards, like Deltacards' own are, with their names and texts where the game
  // has its own ($.i18n(`card-name-${card.fixedId}`), $.i18n(`card-${card.fixedId}`)). `custom` tells them apart. The page's own list
  // stays the same array. window.wizascriptCards.load() reads them without a click; "wizascript:cards" says that they're there.
  function tellOthers() {
    const all = W.allCards; if (!Array.isArray(all) || !all.length) return;
    for (let i = all.length - 1; i >= 0; i--) if (all[i] && all[i].custom === true) all.splice(i, 1);
    for (const c of S.cards) if (!c.wzBlack) all.push({ ...c, custom: true });
    doc.dispatchEvent(new W.Event('wizascript:cards'));
  }
  // A gallery card's text as its post has it, or as it was made for the engine when it has none.
  const typedOf = (x) => (x.typed ? [x.typed.text, x.typed] : [x.text, x.pool ? {} : null]);
  // The gallery cards everyone can use: same lists as your own, told apart by their number (7,100,001…) and wzPool.
  function addPool(pool, tr, texts, got, may) {
    if (!pool) return;
    // what can go in a deck, what's on the Blacklist, and tokens and quests (names in card texts show them, and the Artifacts page)
    const at = new Map(got.pool.map((i) => [i.id, i])); const show = (p, extra) => { const i = at.get(p.id); return may(p.id) || may.black(p.id) || (extra && !!i && !(got.index && got.index.gone.has(i.post))); };
    const mark_ = (p) => { const i = at.get(p.id); return { wzRef: i && i.ref, ...(may.black(p.id) ? { wzBlack: true, wzNoDeck: true } : {}) }; };
    for (const [k, t] of Object.entries(pool.text || {})) if (/-desc$/.test(k)) { const x = (pool.notes || {})[k.slice(8, -5).toUpperCase().replace(/-/g, '_')]; texts.push([k, ...typedOf({ typed: x, text: t, pool: true })]); } else tr[k] = t;
    for (const p of pool.cards) {
      if (S.byId.has(p.id) || !show(p, p.rarity === 'TOKEN')) continue;
      const image = MARK + p.id; S.art.set(image, poolPicture(got.index, p.art)); const attack = p.attack; const hp = p.hp;
      const c = { id: p.id, fixedId: p.id, name: p.name, image, baseImage: image, extension: p.extension || 'BASE', rarity: p.rarity, typeCard: p.typeCard, typeSkin: 0, shiny: false, cost: p.cost, originalCost: p.cost,
        ownerId: 0, target: null, frameSkinName: 'undertale', tribes: p.tribes || [], statuses: p.statuses || [], quantity: MAX_COPIES[p.rarity] || 1, wzPool: true, wzReady: true, ...mark_(p) };
      if (p.soul) c.soul = p.soul; if (p.souls) c.wzSouls = p.souls; if (attack != null) { c.attack = c.originalAttack = attack; c.hp = c.maxHp = c.originalHp = hp; }
      Object.defineProperty(c, 'wzDef', { value: { wzAuthor: p.author, wzCustomTribes: p.ownTribes }, enumerable: false });
      S.cards.push(c); S.byId.set(p.id, c); tr[`card-name-${p.id}`] = esc(p.name); texts.push([`card-${p.id}`, ...typedOf({ ...p, pool: true })]);
    }
    for (const p of pool.artifacts) {
      if (S.artById.has(p.id) || !show(p, p.quest || p.rarity === 'TOKEN')) continue;
      const mark = MARK + p.id; S.art.set(mark, poolPicture(got.index, p.art));
      const a = { id: p.id, name: p.name, image: `Health.png?${mark}`, cost: 0, legendary: p.rarity === 'LEGENDARY', unavailable: false, custom: 0, disabled: false, artifactType: 0, rarity: p.rarity, wzPool: true, wzReady: true, wzBy: p.author, wzQuest: !!p.quest, ...mark_(p) };
      S.artifacts.push(a); S.artById.set(p.id, a); tr[`artifact-name-${p.id}`] = esc(p.name); texts.push([`artifact-${p.id}`, ...typedOf({ ...p, pool: true })]);
    }
  }
  function loadTexts() {
    const $ = W.jQuery; if (!$ || !$.i18n || !S.tr) return;
    try { $.i18n().load(Object.fromEntries([...new Set(['en', $.i18n().locale].filter(Boolean))].map((l) => [l, S.tr]))); } catch (e) { warn('texts not loaded', e); }
  }
  const textOf = (key) => { try { return W.jQuery.i18n(key); } catch (e) { return ''; } };

  // ------------------------------------------------------------------ pictures, tribes and keyword icons
  // S.art: a card's mark -> where its picture is. One of the gallery's is downloaded when it's shown the first time (pictures.js),
  // and put on everything that shows that card once it's here.
  const markOf = (s) => { const m = String(s || '').match(/WZDC_\d+/); return m ? m[0] : null; };
  function put(n, u) { if (n.tagName === 'IMG') n.src = u || BLANK; else { n.style.backgroundImage = u ? `url("${u}")` : 'none'; n.style.backgroundRepeat = 'no-repeat'; n.style.backgroundSize = 'cover'; } }
  function paint(n, mark) {
    const at = S.art.get(mark); const u = pictureNow(at); n.dataset.wzart = mark; put(n, u);
    if (at && !u) loadPicture(at).then((got) => { if (got) for (const x of doc.querySelectorAll(`[data-wzart="${mark}"]`)) put(x, got); });
  }
  function fixNode(n) {
    if (n.nodeType !== 1) return;
    if (n.tagName === 'IMG') { const m = markOf(n.getAttribute('src')); if (m) paint(n, m); }
    // drawn before, and its picture came while it wasn't on the page (a window made from text, like the list of a tribe)
    const was = n.dataset.wzart; if (was) { const u = pictureNow(S.art.get(was)); if (u && !(n.tagName === 'IMG' ? n.getAttribute('src') : n.style.backgroundImage || '').includes(u)) put(n, u); return; }
    const st = n.getAttribute('style');
    if (st && st.includes(MARK)) paint(n, markOf(st));
    if (n.classList.contains('card') && isCustom(n.id) && !n.dataset.wzdc) dressCard(n);
  }
  const tribesOf = (c) => { const x = c && S.byId.get(Number(c.id)); return x && x.wzDef ? (x.wzTribes = x.wzTribes || readTribes(x.wzDef.wzCustomTribes)) : []; };   // the ones the game doesn't have
  function dressCard(c) {
    c.dataset.wzdc = '1';
    const card = S.byId.get(Number(c.id)); const d = card.wzDef;
    if (CRAFT) c.classList.add('wzdc-craft');
    if (d.wzAuthor) c.title = `Card Gallery, by ${d.wzAuthor}${CRAFT && card.wzRef && S.canBlack.has(card.wzRef) ? '. Click it to blacklist it' : ''}`;
    const pic = c.querySelector('.cardImage'); if (pic && markOf(card.image)) paint(pic, MARK + card.id);
    if (card.wzBlack) {   // the game's own Silence icon, where it puts it (only monsters come with a place for it)
      c.classList.add('wzdc-black'); c.title = 'On your Blacklist: not in your decks, and random effects don\'t make it';
      let s = c.querySelector('.cardSilence'); if (!s) { s = el('div', { className: 'cardSilence' }); if (pic) pic.after(s); else c.append(s); }
      s.style.background = "transparent url('/images/cardAssets/silence.png') no-repeat";
    }
    // a spell of several souls has its name in all their colours
    const nm = card.wzSouls && c.querySelector('.cardName'); if (nm) { blendName(nm, card.wzSouls.map(colorOf)); nm.title = card.wzSouls.map(soulName).join(' + '); }
    const tribes = c.querySelector('.cardTribes');
    addTribeIcons(tribes, tribesOf(card));
    const powers = c.querySelector('.cardStatus');
    addKeywordIcons(powers, d.wzKeywords);
  }
  const PICS = `img[src*="${MARK}"], [style*="${MARK}"], [data-wzart], .card`;
  const fixAll = (root) => root.querySelectorAll(PICS).forEach(fixNode);
  function watchPictures() {
    new W.MutationObserver((list) => {
      for (const m of list) {
        if (m.type === 'attributes') { fixNode(m.target); continue; }
        for (const n of m.addedNodes) if (n.nodeType === 1) { fixNode(n); fixAll(n); }
      }
    }).observe(doc.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['src', 'style'] });
  }

  // ------------------------------------------------------------------ nothing custom ever reaches Undercards
  function mustBlock(url, body) {
    if (typeof body !== 'string') return false;
    let path; try { path = new URL(url, location.href).pathname; } catch (e) { return false; }
    if (!/\/(DecksConfig|CraftConfig|Artifacts)$/i.test(path)) return false;
    if (S.deck && /\/DecksConfig$/i.test(path)) return true;
    return (body.match(/\d{7,10}/g) || []).some((n) => isCustom(n) || isCustomArt(n));
  }
  function guardNetwork() {
    const P = W.XMLHttpRequest.prototype; const open = P.open; const send = P.send; const urls = new WeakMap();
    P.open = function (method, url, ...rest) { urls.set(this, String(url)); return open.call(this, method, url, ...rest); };
    P.send = function (body) {
      const url = urls.get(this) || '';
      if (mustBlock(url, body)) {
        warn('Kept a request with Deltacards content from being sent.', url);
        setTimeout(() => this.dispatchEvent(new W.ProgressEvent('error')), 0); return undefined;
      }
      if (typeof body === 'string' && /DecksConfig/i.test(url)) { S.pending++; this.addEventListener('loadend', () => { S.pending--; }, { once: true }); }
      return send.call(this, body);
    };
    const fetch0 = W.fetch;
    W.fetch = function (input, init) {
      if (mustBlock(input && input.url ? input.url : input, init && init.body)) { warn('Kept a request with Deltacards content from being sent.'); return Promise.reject(new TypeError('Blocked: Deltacards content')); }
      return fetch0.call(W, input, init);
    };
  }

  // ------------------------------------------------------------------ hovering a card's name (deck rows, names in card texts)
  // UC's own preview: displayCardDeck / displayCardHelp -> showCardHover -> getCard(id) -> appendCard. getCard only knows
  // the game's cards, so it answers for custom ones here; the preview itself is all UC's.
  function wrapCards() {
    W.wizascriptCards = { load: async () => { if (!S.cards.length) await loadContent(); return (W.allCards || []).filter((c) => c && c.custom === true); } };
    hookTribes(W, { of: tribesOf, more: () => S.cards.filter((c) => !c.wzBlack) });
    const get = W.getCard;
    if (typeof get === 'function') W.getCard = function (id, ...a) { return isCustom(id) ? JSON.parse(JSON.stringify(S.byId.get(Number(id)))) : get.call(this, id, ...a); };
    // drawn with a picture that exists, then given its own at once: UC is never asked for one it doesn't have
    const append = W.appendCard;
    if (typeof append === 'function') W.appendCard = function (card, ...a) {
      if (!card || !isCustom(card.id)) return append.call(this, card, ...a);
      const real = (W.allCards || []).find((c) => c && c.image);
      const out = append.call(this, markOf(card.image) && real ? Object.assign({}, card, { image: real.image, baseImage: real.image }) : card, ...a);
      const node = out && (out.jquery ? out[0] : out.nodeType ? out : null); if (node && node.id === String(card.id) && !node.dataset.wzdc) dressCard(node);
      return out;
    };
    // the artifact menu's description line looks the artifact up in allArtifacts, which only has UC's
    const art = W.getArtifact;
    if (typeof art === 'function') W.getArtifact = function (id, ...a) { return isCustomArt(id) ? S.artById.get(Number(id)) : art.call(this, id, ...a); };
  }

  // ------------------------------------------------------------------ the custom cards filter (Decks, Crafting)
  // The page's own filter code runs on a list we choose: only custom cards while the filter is on, only real
  // ones while it's off. Afterwards its list is put back, so nothing else on the page ever sees custom cards.
  // A spell fits a deck of any of its souls, and of a custom soul that lists one of them.
  const fitsSoul = (c, soul) => { if (c.typeCard === 0 || !c.soul) return true; const l = c.wzSouls || [c.soul.name]; return l.includes(soul) || ((soulBy(soul) || {}).spells || []).some((x) => l.includes(x)); };
  // our copy of a custom card for the deck's collection; one that can't be used yet counts as 0 copies, so UnderScript's fill button skips it
  const copyOf = (c) => Object.assign({}, c, c.wzReady && (c.typeCard === 0 || c.soul) ? {} : { quantity: 0 });
  const playable = (c) => c.rarity in MAX_COPIES && !c.wzNoDeck;
  let inView = false;
  function withView(fn) {
    if (inView) return fn();
    const soul = W.soul; const box = DECKS ? W.deckCollections : W; const key = DECKS ? soul : 'collection';
    const base = box && box[key]; if (!Array.isArray(base)) return fn();
    const customs = DECKS ? (S.deck ? base.filter((c) => isCustom(c.id)) : S.cards.filter((c) => playable(c) && fitsSoul(c, soul))) : S.cards;
    const view = S.filter ? customs : base.filter((c) => !isCustom(c.id));
    box[key] = view; inView = true;
    try { return fn(); } finally { inView = false; if (box[key] === view) box[key] = base; if (S.filter) fixAll(doc.body); }   // before anything measures the page, so UC is never asked for them
  }
  function wrapFilters() {
    for (const name of ['applyFilters', 'showPage', 'getMaxPage']) {
      const f = W[name]; if (typeof f !== 'function') continue;
      W[name] = function (...a) { return withView(() => f.apply(this, a)); };
    }
    const removed = W.isRemoved;
    if (CRAFT && typeof removed === 'function') {
      // Crafting hides Base and Token cards until a rarity is picked; custom ones always show.
      W.isRemoved = function (card, ...rest) {
        if (card && isCustom(card.id) && (card.rarity === 'TOKEN' || card.rarity === 'BASE') && !doc.querySelector('.rarityInput:checked')) card = Object.assign({}, card, { rarity: 'COMMON' });
        return removed.call(this, card, ...rest);
      };
    }
  }
  function refreshGrid(toPage = 0) {
    try {
      W.applyFilters();
      const max = typeof W.getMaxPage === 'function' ? W.getMaxPage() : 0;
      const p = Math.max(0, Math.min(toPage, Number.isFinite(max) ? max : 0));
      if ('currentPage' in W) W.currentPage = p;
      W.showPage(p);
      const prev = doc.getElementById('btnPrevious'); const next = doc.getElementById('btnNext');
      if (prev) prev.disabled = p === 0; if (next) next.disabled = p >= max;
    } catch (e) { warn('grid not refreshed', e); }
  }
  // The cards are read when a button is pressed (also ones made since the page opened); the button is faint until they're here.
  // Whoever points at one probably presses it, so the gallery's lists are asked for then.
  async function loadFor(b) { b.style.opacity = '.55'; b.style.cursor = 'progress'; try { await loadContent(); } finally { b.style.opacity = b.style.cursor = ''; } }
  const readEarly = (b) => b.addEventListener('pointerenter', () => { readMine(W).catch(() => {}); }, { once: true });
  async function toggleFilter() {
    S.filter = !S.filter;
    if (S.filter && !S.deck) await loadFor(S.filterBtn);
    S.filterBtn.querySelector('input').checked = S.filter;
    refreshGrid(0);
    if (S.filter && !S.cards.length) toast('The Card Gallery\'s cards can\'t be read right now. Try again in a moment.');
  }
  // One more of the page's own filter icons: a copy of one, so the page's styles draw it like the others, with our picture.
  const FILTER_ICON = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 26 30" width="26" height="30" fill="none" stroke="#fff" stroke-width="2"><path d="M3 2h20v26H3z"/><path d="M3 16h20"/><path d="M13 4.500l1.400 2.900 3.100.4-2.300 2.100.6 3.100L13 11.500l-2.800 1.500.6-3.100-2.300-2.100 3.100-.4z" fill="#fff" stroke="none"/><path d="M7 20h12M7 24h8"/></svg>')}`;
  function filterButton() {
    const inputs = [...doc.querySelectorAll('input[onchange*="applyFilters"]')].filter((i) => i.type === 'checkbox'); const model = inputs.find((i) => !i.classList.contains('rarityInput')) || inputs[0]; const from = model && (model.closest('label') || model.parentElement);
    const box = from && from.querySelector('img') ? from.cloneNode(true) : el('label', {}, el('input', { type: 'checkbox' }), el('img')); const input = box.querySelector('input'); const img = box.querySelector('img'); const size = from && from.querySelector('img') ? from.querySelector('img').getBoundingClientRect().height : 0;
    for (const n of [box, ...box.querySelectorAll('*')]) for (const a of [...n.attributes]) if (/^(on|id$|for$|data-|rarity$|title$|alt$|name$)/.test(a.name)) n.removeAttribute(a.name);
    box.id = 'wzdc-filter'; box.title = 'Only show custom cards'; input.id = 'wzdc-filter-input'; input.classList.remove('rarityInput'); input.checked = false; if (box.tagName === 'LABEL') box.htmlFor = input.id; img.src = FILTER_ICON; img.alt = 'Custom cards'; img.style.height = `${Math.round(size) || 24}px`; img.style.width = 'auto';
    input.addEventListener('change', toggleFilter); return box;
  }
  function placeFilter() {
    const inputs = [...doc.querySelectorAll('input[onchange*="applyFilters"]')].filter((i) => i.type === 'checkbox' && i.parentElement);
    const boxes = inputs.map((i) => i.parentElement.getBoundingClientRect()).filter((r) => r.width);
    const b = S.filterBtn; if (!boxes.length) return false;
    if (!b.isConnected) inputs[0].parentElement.parentElement.append(b);
    const left = Math.min(...boxes.map((r) => r.left)); const top = Math.min(...boxes.map((r) => r.top)); const bottom = Math.max(...boxes.map((r) => r.bottom));
    const search = doc.getElementById('searchInput'); const s = search && search.getBoundingClientRect();
    const me = b.getBoundingClientRect(); let x = left - me.width - 22;
    if (s && s.right < left && x < s.right + 6) x = s.right + Math.max(4, (left - s.right - me.width) / 2);
    putAt(b, x, (top + bottom) / 2 - me.height / 2);
    return true;
  }
  function putAt(b, x, y) {
    const p = b.offsetParent || doc.body; const r = p.getBoundingClientRect();
    b.style.left = `${Math.round(x - r.left - p.clientLeft + p.scrollLeft)}px`; b.style.top = `${Math.round(y - r.top - p.clientTop + p.scrollTop)}px`;
  }

  // ------------------------------------------------------------------ Deltacards decks (Decks)
  // While on: the page's deck, collection and artifact lists are swapped for our own copies, and the five
  // functions that change a deck only change those. Turning it off puts the untouched real ones back.
  const store = readStore;
  const mine = (s) => mineOf(W, s);
  function saveStore(s) { try { writeStore(s); } catch (e) { toast('Your browser is out of space, so this deck wasn\'t saved.'); } }
  const cardKey = (c) => { const o = { id: c.wzCustom || c.id }; if (c.shiny) o.shiny = true; return o; };
  const pack = (soul) => ({ cards: W.decks[soul].map(cardKey), artifacts: W.decksArtifacts[soul].map((a) => a.wzCustom || a.id), full: isFull(soul) });
  const isFull = (soul) => { const a = W.decksArtifacts[soul]; return W.decks[soul].length === DECK_SIZE && (a.length === 2 || (a.length === 1 && !!a[0].legendary)); };
  const sameId = (x, id) => (x.wzCustom || x.id) === id;

  // Why a card can't go in this deck (null = it can).
  function cardProblem(deck, c) {
    if (!c) return 'You don\'t have that card.';
    if (c.wzBlack) return `${c.name} is on your Blacklist.`;
    if (deck.length >= DECK_SIZE) return `Your deck is full (${DECK_SIZE} cards).`;
    if (!playable(c)) return `${c.name} can't be put in a deck.`;
    if (c.wzCustom && !c.wzReady) return `${c.name} isn't finished. Open it in the Deltacards Editor.`;
    if (c.wzCustom && c.typeCard === 1 && !c.soul) return `${c.name} needs a soul first. Pick one in the Deltacards Editor.`;
    if (c.rarity === 'DETERMINATION' && deck.some((x) => x.rarity === 'DETERMINATION')) return 'Only 1 DETERMINATION card per deck.';
    const n = deck.filter((x) => x.id === c.id).length; const max = MAX_COPIES[c.rarity];
    if (n >= max) return `Only ${max} cop${max === 1 ? 'y' : 'ies'} of this card per deck.`;
    if (c.quantity <= 0) return 'You have no more copies of that card.';
    return null;
  }
  function artProblem(list, a) {
    if (!a) return 'You don\'t have that artifact.';
    if (a.wzCustom && !a.wzReady) return `${a.name} isn't finished. Open it in the Deltacards Editor.`;
    if (list.some((x) => x.id === a.id)) return 'That artifact is already in your deck.';
    if (list.some((x) => x.legendary) || (a.legendary && list.length)) return 'A Legendary artifact has to be the only one.';
    if (list.length >= 2) return 'You already have 2 artifacts.';
    return null;
  }
  // Fill our deck for a soul from saved ids; returns the ids that couldn't be used.
  function fill(soul, saved) {
    const missing = [];
    for (const c of W.decks[soul]) { const e = W.deckCollections[soul].find((x) => x.id === c.id && x.shiny === c.shiny); if (e) e.quantity++; }
    const deck = (W.decks[soul] = []); const arts = (W.decksArtifacts[soul] = []);
    for (const { id, shiny } of saved.cards || []) {
      const own = W.deckCollections[soul].filter((x) => sameId(x, id)).sort((a, b) => (!!b.shiny === !!shiny) - (!!a.shiny === !!shiny));
      const e = own.find((x) => !cardProblem(deck, x)); if (!e) { missing.push(id); continue; }
      e.quantity--; deck.push(Object.assign({}, e));
    }
    for (const id of saved.artifacts || []) { const a = W.userArtifacts.find((x) => sameId(x, id)); if (!a || artProblem(arts, a)) missing.push(id); else arts.push(a); }
    return missing;
  }
  function draw() {
    const soul = W.soul; const deck = W.decks[soul];
    deck.sort((a, b) => a.cost - b.cost || a.name.localeCompare(b.name));
    const box = doc.getElementById('deckCards' + soul); if (box) box.replaceChildren();
    for (const f of ['refreshDeckList', 'updateArtifactSlots', 'checkCompletion']) if (typeof W[f] === 'function') { try { W[f](); } catch (e) { warn(f, e); } }
    const nb = doc.getElementById('nbCardDeck' + soul); if (nb) nb.textContent = deck.length;
    refreshGrid(Number(W.currentPage) || 0);
    if (S.events) S.events.emit('Deck:Change', { action: 'wzdc', data: {} });   // UnderScript's average cost
    place();
  }
  function changed(action) {
    const s = store(); mine(s).working[W.soul] = pack(W.soul); saveStore(s);
    draw(); answer(action, true);
  }
  // UnderScript's own queue (the shuffle button) waits for the server's answer to each step: say it's done.
  function answer(action, ok) { if (S.events) setTimeout(() => S.events.emit('Deck:postChange', { action, data: { status: ok ? 'success' : 'error' } }), 0); }
  function refuse(action, why) { problem(why); answer(action, false); }

  function hideHover() { if (typeof W.removeCardHover === 'function') { try { W.removeCardHover(); } catch (e) { /* no hover */ } } }

  const ours = {
    addCard(id, shiny) {
      const c = W.deckCollections[W.soul].find((x) => x.id === Number(id) && !!x.shiny === !!shiny);
      const why = cardProblem(W.decks[W.soul], c); if (why) return refuse('addCard', why);
      c.quantity--; W.decks[W.soul].push(Object.assign({}, c)); changed('addCard');
    },
    removeCard(id, shiny) {
      const deck = W.decks[W.soul]; const i = deck.findIndex((x) => x.id === Number(id) && !!x.shiny === !!shiny); if (i < 0) return;
      deck.splice(i, 1);
      const c = W.deckCollections[W.soul].find((x) => x.id === Number(id) && !!x.shiny === !!shiny); if (c) c.quantity++;
      changed('removeCard'); hideHover();
    },
    removeAllCards() { fill(W.soul, {}); changed('removeAllCards'); },
    addArtifact(id) {
      const a = W.userArtifacts.find((x) => x.id === Number(id)); const why = artProblem(W.decksArtifacts[W.soul], a);
      if (why) return refuse('addArtifact', why);
      W.decksArtifacts[W.soul].push(a);
      if (W.lastOpenedDialog && typeof W.lastOpenedDialog.close === 'function') W.lastOpenedDialog.close();
      changed('addArtifact');
    },
    clearArtifacts() { W.decksArtifacts[W.soul] = []; changed('clearArtifacts'); },
  };
  function wrapDeck() {
    for (const [name, f] of Object.entries(ours)) {
      const real = W[name];
      W[name] = function (...a) {
        if (S.deck) return f(...a);
        if (name === 'addCard' && isCustom(a[0])) { problem('Turn on the Deltacards deck (DC, next to your passive) to add custom cards.'); return undefined; }
        return real.apply(this, a);
      };
    }
    const update = W.updateSoul;
    if (typeof update === 'function') W.updateSoul = function (...a) {
      // a custom soul: UC's part runs as the last real one (it would ask for that soul's sprite), then ours is shown
      const own = soulBy(W.soul); let r; const sel = doc.getElementById('selectSouls');
      if (own) { W.soul = S.lastSoul; try { r = update.apply(this, a); } finally { W.soul = own.key; } paintSoul(own); } else { r = update.apply(this, a); S.lastSoul = W.soul; if (sel && sel.value !== W.soul) sel.value = W.soul; }
      if (S.deck) { draw(); drawSlots(); } else if (S.filter) refreshGrid(0);
      if (S.soulList) S.soulList.refresh(); setTimeout(place, 0); return r;
    };
  }
  function paintSoul(s) {
    const sel = doc.getElementById('selectSouls'); if (sel) { sel.value = s.key; sel.className = `form-control ${s.key}`; }
    const box = doc.getElementById('soulInfo'); if (!box) return; box.setAttribute('data-soul', s.key);
    const img = box.querySelector('img'); if (img) { img.src = s.picture; img.width = img.height = 16; } box.querySelectorAll('span').forEach((x) => { x.className = s.key; });
  }
  // what UC's own soul list does on a change (its handler sets `soul`, then redraws)
  function pickSoul(soul) { const sel = doc.getElementById('selectSouls'); if (sel) sel.value = soul; W.soul = soul; if (sel && W.jQuery) W.jQuery(sel).trigger('change'); else W.updateSoul(); }
  function wrapSoulInfo() {
    const info = W.soulInfo; if (typeof info !== 'function') return;
    W.soulInfo = function (soul, ...a) {
      const s = soulBy(soul); if (!s) return info.call(this, soul, ...a);
      // the same window as UC's own soulInfo (helper.js), with our sprite
      const name = textOf(`soul-${s.key.toLowerCase()}`); const more = s.spells.length ? `<br/><br/><span class="gray">Its decks can also have spells of ${esc(s.spells.map(soulName).join(', '))}.</span>` : '';
      const message = `<p><img src="${s.picture}" width="16" height="16" alt=""/> <span class="${s.key}">${name}</span><br/><br/>${textOf(`soul-${s.key.toLowerCase()}-desc`)}${more}</p>`;
      const ok = textOf('dialog-ok');
      return W.BootstrapDialog.show({ title: name, message, buttons: [{ label: /^dialog-/.test(ok) ? 'Ok' : ok, cssClass: 'btn-primary', action: (d) => d.close() }] });
    };
  }
  // A custom soul in the soul list, with its deck: every monster you own, its own spells, and those of the souls it lists.
  function addSoul(s, saved) {
    const own = S.real.owned; const std = Object.keys(own); const first = own[std[0]] || [];
    W.deckCollections[s.key] = [...first.filter((c) => c.typeCard === 0), ...std.filter((x) => s.spells.includes(x)).flatMap((x) => own[x].filter((c) => c.typeCard !== 0))].map((c) => Object.assign({}, c))
      .concat(S.cards.filter((c) => playable(c) && fitsSoul(c, s.key)).map(copyOf));
    W.decks[s.key] = []; W.decksArtifacts[s.key] = []; S.real.added.push(s.key); fill(s.key, saved || {});
    const sel = doc.getElementById('selectSouls'); if (sel) sel.append(el('option', { className: s.key, value: s.key, textContent: s.name }));
    if (sel && s.color2 && !S.soulList) S.soulList = dressSoulSelect(sel, (o) => { const x = soulBy(o.value); return x && x.color2 ? [x.color, x.color2] : null; });
  }
  function withCustomArtifacts(list) {
    const out = list.slice(); const pick = (r) => S.artifacts.filter((a) => a.rarity === r && !a.wzQuest && !a.wzNoDeck);
    let last = -1; out.forEach((a, i) => { if (!a.legendary) last = i; });
    out.splice(last + 1, 0, ...pick('COMMON')); out.push(...pick('LEGENDARY'));
    return out;
  }
  const startEmpty = () => { const v = W.localStorage.getItem('underscript.plugin.Wizascript.deltacards.decks.startEmpty'); return v === '1' || v === 'true'; };
  async function enterDeck() {
    if (S.pending) { toast('Undercards is still saving your deck. Try again in a moment.'); return; }
    await loadFor(S.deckBtn);
    const souls = Object.keys(W.decks); const real = (S.real = { decks: {}, arts: {}, colls: {}, rows: {}, nb: {}, owned: {}, added: [], userArtifacts: W.userArtifacts });
    const saved = mine(store()).working; let missing = 0; let black = 0;
    S.deck = true; W.userArtifacts = withCustomArtifacts(real.userArtifacts);
    for (const soul of souls) {
      real.decks[soul] = W.decks[soul]; real.arts[soul] = W.decksArtifacts[soul] || []; real.colls[soul] = W.deckCollections[soul] || [];
      const box = doc.getElementById('deckCards' + soul); if (box) { real.rows[soul] = [...box.childNodes]; box.replaceChildren(); }
      const nb = doc.getElementById('nbCardDeck' + soul); if (nb) real.nb[soul] = nb.innerHTML;
      // what you own, with the cards of your real deck counted back in, plus your custom cards
      const coll = real.colls[soul].map((c) => Object.assign({}, c));
      for (const c of real.decks[soul]) {
        const e = coll.find((x) => x.id === c.id && !!x.shiny === !!c.shiny);
        if (e) e.quantity++; else coll.push(Object.assign({}, c, { quantity: 1 }));
      }
      real.owned[soul] = coll.map((c) => Object.assign({}, c));
      W.deckCollections[soul] = [...coll, ...S.cards.filter((c) => playable(c) && fitsSoul(c, soul)).map(copyOf)];
      W.decks[soul] = []; W.decksArtifacts[soul] = [];
      // your Deltacards deck for this soul; the first time a copy of the real one, or empty (setting)
      const w = saved[soul]; const has = w && ((w.cards || []).length || (w.artifacts || []).length);
      const m = fill(soul, has ? w : startEmpty() ? {} : { cards: real.decks[soul].map(cardKey), artifacts: real.arts[soul].map((a) => a.id) });
      if (soul === W.soul) { black = m.filter(S.may.black).length; missing = m.length - black; }
      if (nb) nb.textContent = W.decks[soul].length;
    }
    for (const s of S.souls) if (s.ready) addSoul(s, saved[s.key]);
    deckLook(true); draw(); drawSlots();
    if (missing || black) S.saidOn = false; const out = [black && `${plural(black, 'card')} on your Blacklist`, missing && `${plural(missing, 'saved card')} that ${missing === 1 ? 'is' : 'are'} gone`].filter(Boolean);
    if (!S.saidOn) toast(out.length ? `Deltacards deck on, without ${out.join(' and ')}.` : 'Deltacards deck on. Your real deck stays as it is.');
    S.saidOn = true;   // (once per page: the DC button shows which deck is on)
  }
  function leaveDeck() {
    const real = S.real; if (!real) return;
    S.deck = false; S.real = null; W.userArtifacts = real.userArtifacts;
    for (const soul of Object.keys(real.decks)) {
      W.decks[soul] = real.decks[soul]; W.decksArtifacts[soul] = real.arts[soul]; W.deckCollections[soul] = real.colls[soul];
      const box = doc.getElementById('deckCards' + soul); if (box && real.rows[soul]) box.replaceChildren(...real.rows[soul]);
      const nb = doc.getElementById('nbCardDeck' + soul); if (nb && soul in real.nb) nb.innerHTML = real.nb[soul];
    }
    for (const key of real.added) { delete W.decks[key]; delete W.decksArtifacts[key]; delete W.deckCollections[key]; }
    doc.querySelectorAll('#selectSouls option').forEach((o) => { if (real.added.includes(o.value)) o.remove(); });
    if (real.added.includes(W.soul)) pickSoul(S.lastSoul);
    deckLook(false); hideTip();
    // (UC has one list, #deckCards, drawn from decks[soul])
    for (const f of ['refreshDeckList', 'updateArtifactSlots', 'checkCompletion']) if (typeof W[f] === 'function') { try { W[f](); } catch (e) { warn(f, e); } }
    refreshGrid(Number(W.currentPage) || 0); hideHover();
    if (S.events) S.events.emit('Deck:Change', { action: 'wzdc', data: {} });
    place();
  }
  let switching = false;
  async function toggleDeck() {
    if (switching) return; switching = true;
    try { if (S.deck) leaveDeck(); else await enterDeck(); } catch (e) { warn('deck switch failed', e); if (S.deck) leaveDeck(); toast('Something went wrong, so your real deck is back.'); } finally { switching = false; }
  }
  function deckLook(on) {
    lit(S.deckBtn, on);
    const theirs = doc.querySelector('.btn-storage:not(.wzdc-slot)'); const p = theirs && theirs.parentElement; const canvas = doc.getElementById('deckCardsCanvas');
    if (p) p.style.display = on ? 'none' : '';
    if (on) { if (p) p.after(S.slots); else if (canvas) canvas.before(S.slots); } else S.slots.remove();
  }
  // our switches are the game's buttons: blue when off, green when on
  function lit(b, on) { b.setAttribute('aria-pressed', on); b.classList.toggle('btn-primary', !on); b.classList.toggle('btn-success', on); }
  // UC's picture, share and load-code buttons only know real cards: ours answer instead while the Deltacards deck is on.
  // They're found by the function they call, or as the three before the trash.
  const THEIRS = ['copyDeck', 'saveDeckDialog', 'importDeckDialog'];
  function deckButtons() {
    const named = THEIRS.map((f) => doc.querySelector(`[onclick*="${f}("]`)); if (named.every(Boolean)) return named;
    const trash = doc.querySelector('button[onclick*="removeAllCards"]'); if (!trash) return [];
    const all = [...trash.parentElement.querySelectorAll(':scope > button')].filter((b) => !b.id.startsWith('wzdc') && !/artifact/i.test(b.getAttribute('onclick') || ''));
    return all.slice(Math.max(0, all.indexOf(trash) - 3), all.indexOf(trash));
  }
  function takeButtons() {
    W.addEventListener('click', (e) => {
      if (!S.deck || !e.target.closest) return;
      const i = deckButtons().findIndex((b) => b && b.contains(e.target)); if (i < 0) return;
      e.preventDefault(); e.stopImmediatePropagation(); [pictureWindow, shareWindow, loadWindow][i]();
    }, true);
    THEIRS.forEach((name, i) => { const f = W[name]; if (typeof f === 'function') W[name] = function (...a) { return S.deck ? [pictureWindow, shareWindow, loadWindow][i]() : f.apply(this, a); }; });
  }

  // ------------------------------------------------------------------ the page's own dialog
  // buttons: [text, action, 'btn-success' for the main one]. A dialog stays open until closeWin().
  let dialog = null;
  function win(title, kids, buttons, wide) {
    closeWin(); const box = el('div', { id: 'wzdc-win' }, ...kids);
    dialog = W.BootstrapDialog.show({ title, message: () => W.jQuery(box), size: wide ? W.BootstrapDialog.SIZE_WIDE : W.BootstrapDialog.SIZE_NORMAL, buttons: buttons.map(([label, action, main]) => ({ label, cssClass: main || 'btn-primary', action: (d) => action(d) })),
      onshown: (d) => setTimeout(() => { const m = d.getModal()[0]; const f = box.querySelector('input:not([type=file])') || m; if (!f) return; if (f === m) m.tabIndex = -1; f.focus();   // (Esc only works from inside the dialog)
      }, 0) });
    return box;
  }
  function closeWin() { const d = dialog; dialog = null; if (d) d.close(); }
  const relabel = (d, i, text, back) => { const b = d.getModalFooter().find('button')[i]; if (!b) return; b.textContent = text; setTimeout(() => { b.textContent = back; }, 1500); };
  function saveAs(blob, name) { const a = el('a', { href: W.URL.createObjectURL(blob), download: name }); doc.body.append(a); a.click(); a.remove(); setTimeout(() => W.URL.revokeObjectURL(a.href), 30000); }
  function soulName(soul) { return (soulBy(soul) || {}).name || (SOUL_KEY.test(soul) ? 'CUSTOM SOUL' : soul); }
  const fileName = () => soulName(W.soul).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'custom';
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;

  // ------------------------------------------------------------------ deck codes (codes.js)
  // after cards were added while the deck is on: give every soul's collection the new ones
  async function refreshCustoms() {
    await loadContent();
    for (const s of S.souls) if (s.ready && !W.decks[s.key]) addSoul(s, mine(store()).working[s.key]);
    for (const soul of Object.keys(W.decks)) for (const c of S.cards) if (playable(c) && fitsSoul(c, soul) && !W.deckCollections[soul].some((x) => x.id === c.id)) W.deckCollections[soul].push(copyOf(c));
    W.userArtifacts = withCustomArtifacts(S.real.userArtifacts);
  }
  function nameOf(id, art) {
    const r = S.records.find((x) => x.contentId === id); if (r) return cleanName(r.definition.name);
    const key = `${art ? 'artifact' : 'card'}-name-${id}`; const t = el('div', { innerHTML: textOf(key) }).textContent; return t && t !== key ? t : 'Unknown card';
  }
  async function useCode(got) {
    if (got.records.length) await addRecords(W, got.records, got.assets);
    if (got.records.length || (got.posts || []).length) await refreshCustoms();   // (also gallery cards that came out since the page opened)
    if (got.soul !== W.soul) { if (!W.decks[got.soul]) throw new Error('That deck\'s soul isn\'t finished. Open it in the Deltacards Editor.'); pickSoul(got.soul); if (W.soul !== got.soul) throw new Error(`Switch to ${soulName(got.soul)} first, then load it again.`); }
    const gone = fill(W.soul, got); changed('wzdcLoad'); drawSlots(); closeWin();
    if (!gone.length) { toast('Deck loaded.'); return; }
    const black = gone.some(S.may.black); const count = new Map(); for (const id of gone) { const n = nameOf(id, got.artifacts.includes(id) && !got.cards.some((c) => c.id === id)); count.set(n, (count.get(n) || 0) + 1); }
    win('Deck loaded, with some left out', [el('p', { textContent: `You don't own enough copies of these, or they don't fit the deck limits${black ? ', or they\'re on your Blacklist' : ''}:` }), el('ul', {}, ...[...count].map(([n, k]) => el('li', { textContent: k > 1 ? `${n} x${k}` : n })))], [[say('dialog-ok', 'Ok'), closeWin]]);
  }
  function loadWindow() {
    const area = el('input', { id: 'deckCode', className: 'form-control', type: 'text', autocomplete: 'off', placeholder: 'Paste a deck code', onkeydown: (e) => { if (e.key === 'Enter') { e.preventDefault(); go(); } } }); const err0 = el('p', { className: 'err red' });
    const file = el('input', { type: 'file', accept: '.txt,text/plain', style: 'display:none', onchange: async () => { if (file.files[0]) { area.value = await file.files[0].text(); go(); } } });
    async function go() {
      err0.textContent = '';
      try {
        const got = await readCode(W, area.value, S.records); const shown = got.records.filter((r) => !r.wzHelperOf);
        if (!got.records.length) { await useCode(got); return; }
        const err = el('p', { className: 'err red' });
        win('This deck comes with custom cards', [el('p', { textContent: `${plural(shown.length, 'card')} you don't have yet. They'll be added to your Deltacards Editor cards.` }),
          el('ul', {}, ...shown.map((r) => el('li', { textContent: `${r.definition.name} (${isSoul(r) ? 'soul' : `${r.definition.rarity.toLowerCase()} ${r.definition.questGoal ? 'quest' : r.kind}`})` }))), err],
          [['Add them and load', async () => { try { await useCode(got); } catch (e) { warn(e); err.textContent = String((e && e.message) || e); } }, 'btn-success'], [say('dialog-cancel', 'Cancel'), closeWin]]);
      } catch (e) { err0.textContent = String((e && e.message) || e); }
    }
    win(say('decks-import', 'Import deck'), [el('p', { textContent: 'Undercards codes work too. It replaces the Deltacards deck you\'re on.' }), area, file, err0], [['Load', go, 'btn-success'], ['Open a file…', () => file.click()], [say('dialog-cancel', 'Cancel'), closeWin]]);
  }
  async function shareWindow() {
    if (!W.decks[W.soul].length) { toast('Your deck is empty.'); return; }
    let got; try { got = await deckCode(W, { soul: W.soul, deck: W.decks[W.soul], artifacts: W.decksArtifacts[W.soul], saved: pack(W.soul), records: S.records, blobs: S.blobs }); } catch (e) { warn(e); toast('The code couldn\'t be made.'); return; }
    const area = el('input', { id: 'deckCode', className: 'form-control', type: 'text', value: got.code, readOnly: true, onfocus: () => area.select() }); const long = got.code.length > 2000;
    const copy = async (d) => { try { await W.navigator.clipboard.writeText(got.code); } catch (e) { area.select(); doc.execCommand('copy'); } relabel(d, 0, 'Copied', 'Copy code'); };
    win(say('decks-export', 'Export deck'), [el('p', { textContent: got.custom ? `${plural(got.custom, 'custom card')} travel${got.custom === 1 ? 's' : ''} inside this code. Players need the Deltacards deck on to load it.` : got.pool ? 'Players need the Deltacards deck on to load this code.' : 'No custom cards, so this is a normal Undercards code.' }), area,
      long ? el('p', { style: 'margin-top:10px', textContent: `Too long for one Discord message (${Math.ceil(got.code.length / 1000)} KB). Send the file instead.` }) : null],
      [['Copy code', copy, long ? null : 'btn-success'], ['Save as file', () => saveAs(new W.Blob([got.code], { type: 'text/plain' }), `deltacards-${fileName()}-deck.txt`), long ? 'btn-success' : null], [say('dialog-close', 'Close'), closeWin]]);
  }

  // ------------------------------------------------------------------ the deck as a picture
  const COLORS = { DETERMINATION: '#ff3b3b', BRAVERY: '#fca600', JUSTICE: '#ffff00', KINDNESS: '#00c000', PATIENCE: '#41fcff', INTEGRITY: '#3b6bff', PERSEVERANCE: '#d535d9' };
  function colorOf(soul) { return (soulBy(soul) || {}).color || COLORS[soul] || '#fff'; }
  const loadPic = (src) => new Promise((ok) => { const i = new W.Image(); i.onload = () => ok(i); i.onerror = () => ok(null); if (/^https:/.test(src)) i.crossOrigin = 'anonymous'; i.src = src; });
  async function drawPicture() {
    const soul = W.soul; const rows = [];
    for (const c of W.decks[soul]) { const last = rows.find((r) => r.c.id === c.id && !!r.c.shiny === !!c.shiny); if (last) last.n++; else rows.push({ c, n: 1 }); }
    const arts = W.decksArtifacts[soul]; const w = 420; const rh = 34; const top = 58 + arts.length * 34 + 8; const k = 2;
    const cv = el('canvas', { width: w * k, height: (top + rows.length * rh + 12) * k }); const g = cv.getContext('2d'); g.scale(k, k); g.imageSmoothingEnabled = false;
    const font = (px) => { g.font = `${px}px ${W.getComputedStyle(doc.body).fontFamily || 'monospace'}`; };
    const fit = (t, max) => { let x = t; while (x.length > 1 && g.measureText(x).width > max) x = x.slice(0, -1); return x === t ? t : x.slice(0, -1) + '…'; };
    const src = async (dir, x) => { const m = markOf(x.image); return m ? (await loadPicture(S.art.get(m))) || BLANK : `/images/${dir}/${encodeURIComponent(x.image)}.png`; };
    const [cardPics, artPics] = await Promise.all([Promise.all(rows.map(async (r) => loadPic(await src('cards', r.c)))), Promise.all(arts.map(async (a) => loadPic(await src('artifacts', a))))]);
    g.fillStyle = '#000'; g.fillRect(0, 0, w, cv.height); g.textBaseline = 'middle';
    g.fillStyle = colorOf(soul); font(22); g.fillText(soulName(soul), 14, 30); font(16); g.fillStyle = '#fff'; const count = `${W.decks[soul].length} / ${DECK_SIZE}`; g.fillText(count, w - 14 - g.measureText(count).width, 30);
    arts.forEach((a, i) => { const y = 56 + i * 34; if (artPics[i]) g.drawImage(artPics[i], 14, y, 28, 28); g.fillStyle = a.legendary ? '#ffff00' : '#fff'; font(15); g.fillText(fit(a.name, w - 70), 52, y + 15); });
    rows.forEach(({ c, n }, i) => {
      const y = top + i * rh; const pic = cardPics[i]; g.fillStyle = '#111'; g.fillRect(10, y, w - 20, rh - 4);
      if (pic && pic.width > 1) { const sh = pic.width * ((rh - 4) / 130); g.drawImage(pic, 0, Math.max(0, (pic.height - sh) / 2), pic.width, Math.min(sh, pic.height), w - 180, y, 130, rh - 4); const fade = g.createLinearGradient(w - 180, 0, w - 90, 0); fade.addColorStop(0, '#111'); fade.addColorStop(1, 'rgba(17,17,17,0)'); g.fillStyle = fade; g.fillRect(w - 181, y, 100, rh - 4); }
      font(15); g.fillStyle = '#41c8ff'; g.fillText(String(c.cost), 20, y + 16);
      g.fillStyle = c.typeCard === 1 && c.soul ? colorOf(c.soul.name) : '#fff'; g.fillText(fit((c.shiny ? 'S ' : '') + c.name, 230), 50, y + 16);
      if (n > 1) { g.fillStyle = '#fff'; g.fillText(`x${n}`, w - 38, y + 16); }
    });
    return new Promise((ok) => cv.toBlob(ok, 'image/png'));
  }
  async function pictureWindow() {
    if (!W.decks[W.soul].length) { toast('Your deck is empty.'); return; }
    let blob; try { blob = await drawPicture(); } catch (e) { warn(e); } if (!blob) { toast('The picture couldn\'t be made.'); return; }
    const text = [say('decks-image-copy', 'Copy picture'), say('decks-image-download', 'Save picture')];
    const copy = async (d) => { let ok = true; try { await W.navigator.clipboard.write([new W.ClipboardItem({ 'image/png': blob })]); } catch (e) { ok = false; } relabel(d, 0, ok ? 'Copied' : 'Can\'t copy here', text[0]); };
    win(say('decks-image-title', 'Deck picture'), [el('img', { className: 'pic', alt: 'Your deck', src: W.URL.createObjectURL(blob) })], [[text[0], copy], [text[1], () => saveAs(blob, `deltacards-${fileName()}-deck.png`)], [say('dialog-close', 'Close'), closeWin]]);
  }

  // ---- saved Deltacards decks: works like UnderScript's numbered buttons, kept apart from them
  // The hover text is UnderScript's too: the same box, following the mouse, with the same lines.
  let tip = null; let mouse = [0, 0]; let naming = false;
  const words = (key, english, n) => { try { const t = W.jQuery.i18n(`underscript.general.${key}`, ...(n === undefined ? [] : [n])); return t && !t.includes('underscript.general') && !/\$\d/.test(t) ? t : english; } catch (e) { return english; } };
  function hideTip() { const t = tip; tip = null; if (t) t.remove(); }
  function moveTip() {
    if (!tip) return; const [x, y] = mouse; const { clientWidth: vw, clientHeight: vh } = doc.documentElement; tip.style.left = tip.style.top = 0; const w = tip.offsetWidth; const h = tip.offsetHeight;
    tip.style.left = `${Math.max(5, Math.min(x + 15 + w + 5 <= vw ? x + 15 : x - w - 10, vw - w - 5))}px`; tip.style.top = `${Math.max(5, Math.min(y + 18, vh - h - 5))}px`;
  }
  doc.addEventListener('mousemove', (e) => { mouse = [e.clientX, e.clientY]; moveTip(); });
  function showTip(...kids) {
    hideTip(); tip = el('div', { id: 'wzdc-tip', style: 'position:fixed;background-color:rgba(0,0,0,0.9);padding:2px;z-index:1220;max-width:calc(100vw - 10px);max-height:calc(100vh - 10px);overflow-y:hidden;pointer-events:none' }, ...kids); doc.body.append(tip); moveTip();
  }
  const slotOf = (s, i) => (mine(s).slots[W.soul] || {})[i];
  function artPic(a, style) { const i = el('img', { style }); if (markOf(a.image)) paint(i, markOf(a.image)); else i.src = `images/artifacts/${a.image}.png`; return i; }
  function slotTip(i) {
    const d = slotOf(store(), i); const base = `${soulName(W.soul)}-${i + 1}`;
    if (!d) return showTip(el('div', { textContent: base }), el('div', { innerHTML: esc(words('storage.save', 'Click to Save (Current Deck)')) }));
    const cards = d.cards.map((c) => { const f = W.deckCollections[W.soul].find((x) => sameId(x, c.id)); return el('div', {}, '- ', c.shiny ? el('span', { style: 'color:yellow', textContent: 'S ' }) : null, f ? el('span', { className: f.rarity, textContent: f.name }) : el('span', { style: 'color:orange', textContent: `${nameOf(c.id)} (Missing)` })); });
    const arts = d.artifacts.map((id) => W.userArtifacts.find((x) => sameId(x, id))).filter(Boolean).flatMap((a, k) => [k ? ', ' : null, el('span', { className: a.legendary ? 'yellow' : '' }, artPic(a, 'height:16px'), ` ${a.name}`)]);
    return showTip(el('div', { id: 'wzdc-name', textContent: d.name || base }),
      el('div', {}, el('input', { id: 'wzdc-name-input', maxLength: 28, type: 'text', placeholder: base, value: d.name || '', style: 'border:0;border-bottom:2px solid #00617c;background:#000;width:100%;display:none' })),
      el('div', { style: 'font-size:13px' }, ...arts), el('div', { innerHTML: esc(words('storage.load', `Click to Load (${d.cards.length})`, d.cards.length)) }), el('div', { style: 'font-size:13px' }, ...cards),
      el('div', { style: 'font-style:italic;color:#b3b3b3' }, 'Right Click to name deck', el('br'), 'Shift Click to re-save deck', el('br'), 'CTRL Click to erase deck'));
  }
  function drawSlots() {
    const n = doc.querySelectorAll('.btn-storage:not(.wzdc-slot)').length || 10; const s = store(); S.slots.replaceChildren();
    for (let i = 0; i < n; i++) {
      const b = el('button', { className: 'btn btn-sm btn-storage wzdc-slot', textContent: i + 1, type: 'button' }); const full = (on) => { b.classList.toggle('btn-danger', !on); b.classList.toggle('btn-primary', on); }; full(!!slotOf(s, i));
      const save = (name) => { const t = store(); const m = mine(t); (m.slots[W.soul] = m.slots[W.soul] || {})[i] = Object.assign(pack(W.soul), name ? { name } : {}); saveStore(t); full(true); slotTip(i); };
      b.addEventListener('click', (e) => {
        const d = slotOf(store(), i); const ctrl = e.ctrlKey || e.metaKey;
        if (!d) { if (W.decks[W.soul].length || W.decksArtifacts[W.soul].length) save(); return; }
        if (ctrl && e.shiftKey) return;
        if (ctrl) { const t = store(); delete mine(t).slots[W.soul][i]; saveStore(t); full(false); slotTip(i); } else if (e.shiftKey) save(d.name);
        else { const gone = fill(W.soul, d).length; changed('wzdcLoad'); if (gone) toast(`${gone} card${gone === 1 ? ' is' : 's are'} gone, so left out.`); }
      });
      b.addEventListener('contextmenu', (e) => {
        e.preventDefault(); if (!slotOf(store(), i)) return; if (!doc.getElementById('wzdc-name-input')) slotTip(i);
        const input = doc.getElementById('wzdc-name-input'); doc.getElementById('wzdc-name').style.display = 'none'; input.style.display = ''; naming = true; input.focus(); input.select();
        let over = false; const done = () => { if (over) return; over = true; naming = false; const t = store(); if (slotOf(t, i)) slotOf(t, i).name = input.value.trim(); saveStore(t); if (b.matches(':hover')) slotTip(i); else hideTip(); };
        input.addEventListener('keydown', (k) => { if (k.key === 'Enter' || k.key === 'Escape') { k.preventDefault(); done(); } }); input.addEventListener('blur', done);
      });
      b.addEventListener('mouseenter', (e) => { mouse = [e.clientX, e.clientY]; if (!naming) slotTip(i); });
      b.addEventListener('mouseleave', () => { if (!naming) hideTip(); });
      S.slots.append(b);
    }
  }
  function placeDeckButton() {
    const info = doc.getElementById('soulInfo'); const souls = doc.getElementById('selectSouls'); if (!info || !souls) return false;
    const b = S.deckBtn; if (!b.isConnected) info.parentElement.append(b);
    const range = doc.createRange(); range.selectNodeContents(info); const i = range.getBoundingClientRect(); const r = souls.getBoundingClientRect();
    if (!i.width) putAt(b, r.right - b.offsetWidth, r.top - b.offsetHeight - 6);   // the passive's text isn't there yet
    else putAt(b, Math.max(r.right - b.offsetWidth, i.right + 5), (i.top + i.bottom) / 2 - b.offsetHeight / 2);
    return true;
  }
  function place() { if (S.soulList) S.soulList.refresh(); if (S.filterBtn) placeFilter(); if (S.deckBtn) placeDeckButton(); }

  // ------------------------------------------------------------------ Artifacts page
  function artifactRows() { return [...doc.querySelectorAll('.artifactDesc')].map((d) => d.closest('tr')).filter((r) => r && !r.dataset.wzdc); }
  const rarityCell = (tr) => { const s = tr.querySelector('[data-i18n*="rarity-"]'); return s ? s.closest('td') : null; };
  const rarityOf = (tr) => { const s = tr.querySelector('[data-i18n*="rarity-"]'); const m = s && s.getAttribute('data-i18n').match(/rarity-([a-z]+)/); return m ? m[1].toUpperCase() : ''; };
  function customRow(like, a) {
    const tr = like.cloneNode(true); tr.dataset.wzdc = '1'; tr.removeAttribute('id');
    for (const n of [tr, ...tr.querySelectorAll('*')]) { n.removeAttribute('onclick'); n.removeAttribute('data-id'); }
    const cells = [...tr.children]; const desc = tr.querySelector('.artifactDesc'); const rar = rarityCell(tr); const at = cells.indexOf(rar);
    const pic = cells.find((c) => c.querySelector('img')); const img = pic && pic.querySelector('img');
    if (img) { img.removeAttribute('onerror'); img.alt = a.name; if (a.image.includes(MARK)) paint(img, markOf(a.image)); else img.src = `/images/artifacts/${a.image}.png`; }
    const name = pic && pic !== cells[cells.indexOf(desc) - 1] ? cells[cells.indexOf(desc) - 1] : null;
    if (name) { name.removeAttribute('data-i18n'); name.textContent = a.name; }
    desc.removeAttribute('data-i18n'); desc.innerHTML = textOf(`artifact-${a.id}`);
    const span = rar.querySelector('[data-i18n*="rarity-"]') || rar;
    span.className = a.rarity; span.setAttribute('data-i18n', `[html]rarity-${a.rarity.toLowerCase()}`); span.innerHTML = textOf(`rarity-${a.rarity.toLowerCase()}`);
    cells.slice(at + 1).forEach((c, i, all) => { c.removeAttribute('data-i18n'); c.textContent = i !== all.length - 1 ? '' : a.wzBlack ? 'BLACKLISTED' : 'CUSTOM'; if (a.wzBlack) c.style.color = '#ff5b5b'; });
    const end = cells[cells.length - 1]; if (a.wzRef && S.canBlack.has(a.wzRef)) { end.style.cursor = 'pointer'; end.title = a.wzBlack ? 'Click it to take it off your Blacklist' : 'Click it to blacklist this artifact'; end.addEventListener('click', () => aboutCard(a)); } else if (a.wzPool && (a.wzQuest || a.rarity === 'TOKEN')) end.title = `This ${a.wzQuest ? 'quest' : 'artifact'} comes with its card`;
    return tr;
  }
  async function toggleArtifacts() {
    S.artToggle = !S.artToggle; lit(S.artBtn, S.artToggle);
    doc.querySelectorAll('tr[data-wzdc]').forEach((r) => r.remove());
    if (!S.artToggle) return;
    await loadFor(S.artBtn); if (!S.artToggle) return;
    if (!S.artifacts.length) { toast('The Card Gallery\'s artifacts can\'t be read right now. Try again in a moment.'); return; }
    const rows = artifactRows(); const last = new Map(); for (const r of rows) last.set(rarityOf(r), r);
    const rank = ['BASE', 'COMMON', 'LEGENDARY', 'TOKEN'];
    for (const a of [...S.artifacts].sort((x, y) => rank.indexOf(x.rarity) - rank.indexOf(y.rarity) || Number(x.wzQuest) - Number(y.wzQuest))) {
      const after = last.get(a.rarity) || (a.rarity === 'BASE' && last.get('COMMON')) || rows[rows.length - 1];
      const tr = customRow(rows.find((r) => rarityOf(r) === a.rarity) || rows[0], a);
      if (last.get(a.rarity)) after.after(tr); else { const end = [...doc.querySelectorAll('tr')].filter((r) => r.parentElement === after.parentElement).pop(); end.after(tr); }
      last.set(a.rarity, tr);
    }
  }
  function placeArtifactButton() {
    const main = doc.querySelector('.mainContent') || doc.body;
    const title = [...main.querySelectorAll('h1,h2,h3,h4,.title,[data-i18n*="header-artifacts"],[data-i18n*="artifacts-title"]')].find((h) => h.getBoundingClientRect().width);
    const rows = artifactRows(); if (!rows.length) return false;
    if (title) title.append(S.artBtn); else rows[0].closest('table').before(S.artBtn);
    return true;
  }

  // ------------------------------------------------------------------ report: the page's own code, for fixing this script
  async function report() {
    const parts = [`Wizascript ${__WIZASCRIPT_VERSION__} Deltacards Decks · ${location.pathname} · ${navigator.userAgent}`, `state ${JSON.stringify({ cards: S.cards.length, artifacts: S.artifacts.length, filter: S.filter, deck: S.deck, us: !!W.underscript, pretty: !!W.prettycards })}`];
    for (const s of doc.querySelectorAll('script[src]')) {
      const u = new URL(s.src, location.href); if (u.origin !== location.origin) continue;
      try { const t = await (await fetch(u.href)).text(); if (/deckCollections|applyFilters|artifactsInfo|function appendCard|artifactDesc/.test(t)) parts.push(`\n===== ${u.pathname}\n${t}`); } catch (e) { parts.push(`${u.pathname}: ${e}`); }
    }
    for (const s of doc.querySelectorAll('script:not([src])')) if (/deckCollections|applyFilters|artifactDesc/.test(s.textContent) && s.textContent.length < 200000) parts.push(`\n===== inline\n${s.textContent}`);
    const main = doc.querySelector('.mainContent'); if (main) parts.push(`\n===== page\n${main.outerHTML.slice(0, 60000)}`);
    const a = el('a', { href: W.URL.createObjectURL(new Blob([parts.join('\n')], { type: 'text/plain' })), download: `wzdc-report-${page}.txt` });
    doc.body.append(a); a.click(); a.remove(); return 'Saved wzdc-report-' + page + '.txt';
  }

  // Crafting: a custom card was clicked (Artifacts: a gallery artifact's last cell). There's nothing to craft, but this is where the Blacklist is.
  function aboutCard(c) {
    if (!c.wzRef || !S.canBlack.has(c.wzRef)) { problem(c.wzRef ? 'Tokens come with their cards: there\'s nothing to craft.' : 'Custom cards can\'t be crafted or disenchanted.'); return; }
    const by = c.wzBy || (c.wzDef || {}).wzAuthor;
    const put = async () => { setBlacklisted(c.wzRef, !c.wzBlack); closeWin(); await loadContent(); if (ARTS) { S.artToggle = false; await toggleArtifacts(); } else refreshGrid(Number(W.currentPage) || 0); };
    win(c.name, [el('p', { textContent: `From the Card Gallery${by ? `, by ${by}` : ''}. Everyone has every gallery card, so there's nothing to ${ARTS ? 'buy' : 'craft'}.` }),
      el('p', { textContent: c.wzBlack ? 'It\'s on your Blacklist: not in your decks, and random effects don\'t make it.' : 'Don\'t want to play with it? On your Blacklist it\'s gone from your decks, and random effects don\'t make it.' })],
    [[c.wzBlack ? 'Take it off the Blacklist' : 'Blacklist', put, 'btn-success'], [say('dialog-close', 'Close'), closeWin]]);
  }

  // ------------------------------------------------------------------ start
  function ready() {
    const $ = W.jQuery; if (doc.readyState !== 'complete' || !$ || !$.i18n) return false;
    if (W.translationReady !== true && textOf('rarity-common') === 'rarity-common') return false;
    if (ARTS) return artifactRows().length > 0;
    if (typeof W.applyFilters !== 'function' || typeof W.showPage !== 'function') return false;
    return DECKS ? !!(W.deckCollections && Array.isArray(W.deckCollections[W.soul]) && W.deckCollections[W.soul].length) : !!(Array.isArray(W.collection) && W.collection.length);
  }
  async function start() {
    css(); watchPictures(); guardNetwork(); wrapCards();
    doc.addEventListener('translationReady', loadTexts);
    S.events = plugin && plugin.events;   // UnderScript's own (deck changes)
    if (ARTS) {
      S.artBtn = el('button', { id: 'wzdc-arts', className: 'btn btn-primary', type: 'button', textContent: 'Deltacards', title: 'Show your custom artifacts and quests', aria: { pressed: 'false' }, onclick: toggleArtifacts });
      readEarly(S.artBtn); if (!placeArtifactButton()) warn('no place for the button');
      return;
    }
    wrapFilters();
    S.filterBtn = filterButton(); readEarly(S.filterBtn);
    if (CRAFT) for (const name of ['action', 'craft', 'disenchant']) {
      const f = W[name]; if (typeof f !== 'function') continue;
      W[name] = function (id, ...a) { if (isCustom(id)) { aboutCard(S.byId.get(Number(id))); return undefined; } return f.call(this, id, ...a); };
    }
    if (DECKS) {
      const need = ['addCard', 'removeCard', 'removeAllCards', 'addArtifact', 'clearArtifacts', 'refreshDeckList', 'updateArtifactSlots', 'checkCompletion'].filter((n) => typeof W[n] !== 'function');
      for (const n of ['decks', 'decksArtifacts', 'userArtifacts']) if (!W[n]) need.push(n);
      if (need.length) { warn('missing on this page:', need); toast('The Deltacards deck can\'t start on this page: some of its code has changed.'); } else {
        S.lastSoul = W.soul; wrapDeck(); wrapSoulInfo(); takeButtons();
        S.slots = el('p', { id: 'wzdc-slots' });
        S.deckBtn = el('button', { id: 'wzdc-deck', className: 'btn btn-sm btn-primary', type: 'button', textContent: 'DC', title: 'Deltacards deck: add custom cards. Your real deck stays as it is.', aria: { pressed: 'false', label: 'Deltacards deck' }, onclick: toggleDeck }); readEarly(S.deckBtn);
      }
    }
    place(); setTimeout(place, 600); setTimeout(place, 2500);
    if (S.deckBtn && askedFor('deck')) toggleDeck();   // (from Deltacards' first message)
    W.addEventListener('resize', place); if (W.ResizeObserver) new W.ResizeObserver(place).observe(doc.querySelector('.mainContent') || doc.body);
  }
  W.wzDcCards = { report, state: S };
  let tries = 0; const timer = setInterval(() => {
    if (ready()) { clearInterval(timer); start().catch((e) => warn('start failed', e)); } else if (++tries > 240) { clearInterval(timer); warn('The page never got ready.'); }
  }, 125);
}

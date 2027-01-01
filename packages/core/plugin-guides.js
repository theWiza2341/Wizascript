// packages/core/plugin-guides.js
//
// Short "How to use" guides, so a player who found Wizascript through
// UnderScript's plugin list can discover the parts that aren't obvious
// from the settings alone (right-clicking cards for Card Tags, holding
// Primary for UC TV's channel guide, ...). Each guide says which pages
// the plugin works on, what it does, and its inputs - kept to a few
// lines on purpose.
//
// Shown in two places:
//  - a box at the very bottom of the plugin's own settings tab;
//  - a small "?" next to each toggle in the Plugins / Miscellaneous
//    lists, which opens the same guide in a popup. That's the only way
//    in for Notepad and Card Tags (they have no tab of their own), and
//    it lets players read what a plugin does BEFORE turning it on.
//
// Keyboard shortcuts are shown with the player's CURRENT keys (read
// when the settings screen renders), so a remap is reflected next time
// settings are opened.

import { PRIVACY_URL } from "./privacy.js";
import { PLUGINS, isPluginEnabled } from "./plugins.js";
import { createFeatureSettings } from "./settings.js";
import { registerSettingWidget } from "./setting-widgets.js";
import { describeKeybind, getPrimaryKeyDisplay } from "./keybinds.js";
import { bindingToDisplay } from "../controller/gamepad.js";
import { getBoundButton, getBoundTierListButton } from "../controller/settings.js";
import { getPageWindow } from "./page-window.js";

function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
// Current key for a shortcut, e.g. "Ctrl + O" (or a note if unbound).
function key(bindingKey, defaultCode) {
  const d = describeKeybind(bindingKey, defaultCode);
  return d ? `<b>${esc(d)}</b>` : "<i>(unbound - set it on the Keybinds tab)</i>";
}
const primary = () => `<b>${esc(getPrimaryKeyDisplay())}</b>`;
const pad = (i) => `<b>${esc(bindingToDisplay(i))}</b>`;
// A player's current controller binding (button or key).
const ctl = (binding) => `<b>${esc(bindingToDisplay(binding))}</b>`;
// A boolean setting's current value, straight from UnderScript's storage.
function settingOn(key, fallback) {
  const v = localStorage.getItem(`underscript.plugin.Wizascript.${key}`);
  return v === null ? fallback : v === "1" || v === "true";
}

// tab: the plugin's settings tab, or null if it has none.
const GUIDES = {
  patchMaker: {
    tab: "Patch Maker",
    pages: "the Patch Notes page",
    summary: "Write your own patch notes, formatted like the real ones.",
    points: () => [
      'Click <b>Show Custom Patch Notes</b> at the top of the page, then add balance changes, sections and New Cards (with your own card images).',
      '<b>Switch to Viewer Mode</b> shows the result formatted like an official patch. The <b>Help</b> button lists the formatting codes (e.g. {card names}, [[switch effects]]).',
      `While editing an entry: ${key("cycleCategoryUp", "Comma")} / ${key("cycleCategoryDown", "Period")} changes its balance category, and ${key("moveEntryUp", "ArrowUp")} / ${key("moveEntryDown", "ArrowDown")} moves the selected entry, section or card.`,
      'Everything saves automatically. Double-click <b>Reset Data</b> to start over.'
    ]
  },
  trueHub: {
    tab: "True Hub Bridge",
    pages: "the Hub page",
    summary: "Browse a much bigger library of community decks, collected from the True Hub Discord.",
    points: () => [
      'Use <b>Switch to True Hub</b> / <b>Switch to Classic Hub</b> to swap between deck lists (True Hub opens by itself unless Auto Open is off).',
      'Filter by Soul, or open <b>Card Filter</b> to require (<b>+ Inc</b>) or exclude (<b>− Exc</b>) specific cards.',
      '<b>Info</b> shows the author\'s notes. The preview button opens the deck like any other Hub deck.',
      'Change pages with the arrows, or scroll the mouse wheel over the list (Scroll Paging).'
    ]
  },
  cardTracker: {
    tab: "Card Tracker",
    pages: "your matches and while spectating",
    summary: "On-screen counters you update yourself. Nothing is counted automatically.",
    points: () => [
      'Click the <b>+</b> next to your avatar to add a tracker: a built-in one, or your own with <b>Custom Tracker</b>. The picker\'s <b>Help</b> button explains the icons.',
      'On a tracker: <b>left-click</b> +1, <b>right-click</b> −1, <b>middle-click</b> resets to 0. Drag it to move it, drag its corner to resize, <b>×</b> closes it.',
      'Pick several cards in <b>Custom Tracker</b> and the picture steps through them as you click (like <b>Lost Souls</b>).',
      '<b>♥</b> a tracker in the picker to have it load automatically every match.',
      'Drag the <b>+</b> itself to move it; middle-click it to put it back.'
    ]
  },
  ucTv: {
    tab: "UC TV",
    pages: "spectate pages",
    summary: "Channel-surf between live matches while you spectate.",
    points: () => [
      `${key("previousChannel", "ArrowLeft")} / ${key("nextChannel", "ArrowRight")} jumps to the previous / next live match.`,
      `<b>Hold</b> ${primary()} to open the Channel Guide, then click a player to watch them. Let go to close it.`,
      `Auto-mode (above) moves on to another match by itself when the current one ends. Tap ${primary()} to cancel the countdown.`,
      'Match Filtering (above) limits which matches you surf to, by game mode, player level and rank.'
    ]
  },
  controller: {
    tab: "Controller Support",
    pages: "every page",
    summary: "Play and navigate Undercards with a gamepad.",
    points: () => [
      `Left stick moves a cursor. ${pad(0)} clicks, ${pad(3)} right-clicks, ${pad(1)} goes back. Right stick: left/right changes cursor speed, up/down scrolls.`,
      'The d-pad steps through menus, dialogs, settings and your hand/board. Text boxes open an on-screen keyboard.',
      `Hold Controller Primary for the combos listed above; In-Game Inputs need just one press. In Settings, ${pad(4)} / ${pad(5)} switch tabs.`,
      'To change a binding, click it and press a button (or a key); Esc unbinds. Up to 3 presets. Controller not responding? Try <b>Detect Controller</b> at the top.'
    ]
  },
  notepad: {
    tab: null,
    pages: "every page",
    summary: "A drawing notepad you can keep on screen.",
    points: () => [
      '<b>Draw</b>, <b>Erase</b> or <b>Fill</b>; pick colours on the wheel and apply them to the pen or the paper. Up to 6 layers (the dashed <b>+</b> adds one; double-click the top layer\'s number to remove it).',
      'Drag the title bar to move it. Click the name to rename it. <b>Save PNG</b> uses the name as the filename.',
      `${key("toggleNotepad", "KeyO")} shows/hides it, ${key("undoNotepad", "KeyZ")} / ${key("redoNotepad", "KeyY")} undo/redo, ${key("resetNotepad", "KeyN")} resets it (including its position).`,
      'Your drawing, colours, name and position are saved between visits.'
    ]
  },
  cardTags: {
    tab: null,
    pages: "the Crafting and Decks pages",
    summary: "Your own labels for cards, like \"Wincon\" or \"Draw\".",
    points: () => [
      '<b>Right-click a card</b> to create a tag or switch one on/off for that card.',
      'Tagged cards show coloured dots. Type a tag\'s name into the search bar to show only cards with that tag.',
      '<b>Manage Tags…</b> (in the right-click menu) renames, recolours and deletes tags, and can <b>Share…</b> / <b>Import…</b> tags with friends.'
    ]
  },
  wishlist: {
    tab: "Cosmetic Wishlist",
    pages: "every page (the shop is checked in the background)",
    summary: "Pin avatars, emotes and profile skins you want, and get a message when the Cosmetics Shop has them.",
    points: () => [
      '<b>Right-click</b> an avatar, emote or profile skin (in chat, in matches, or in the Cosmetics Shop) and choose <b>Add to Wishlist</b>. Right-click it again to remove it, or use <b>×</b> on this tab.',
      'When something you pinned is in the shop, a message pops up with <b>Take me there!</b>. Things you buy leave the list by themselves.',
      'The shop is checked after each refresh (see <b>Shop Check Frequency</b>), never during a match. <b>Check Shop Now</b> checks straight away.',
      "Free cosmetics (0 UCP emotes, Common avatars) and ones you own can't be pinned."
    ].concat(isPluginEnabled("controller") ? [
      `Controller: point the cursor at it, press ${pad(3)} to right-click, then ${pad(0)} on the menu. ${pad(1)} closes it.`
    ] : [])
  },
  floweryMode: {
    tab: "Flowery Mode",
    pages: "every page (most lines are in matches and Spectate)",
    summary: "Flowery speaks up now and then: on some cards, attacks and moments in matches, and in a few places around the site.",
    points: () => [
      'The lines are rare on purpose. <b>Frequency</b> sets how often (Normal is about 1-2 lines a match).',
      'With Flowery on the board, the game\'s own lines play as usual and nothing doubles up.',
      'Lines follow the game\'s sound volume. <b>Opponent\'s Cards</b>, <b>While Spectating</b> and <b>Win/Loss Lines</b> turn those parts off; <b>Every :Glue:</b> says "glue" for every Glue emote.',
      '<b>Advanced Settings</b> sets each line\'s exact chance (its default is shown; <b>Restore Defaults</b> undoes it). <b>Flowery Gold Icon</b> turns your gold icon into a Flowery coin.'
    ]
  },
  bossMode: {
    tab: "Boss Mode",
    pages: "the Play page (the Wizascript button above Ranked) or the Boss Mode tab here; the match opens on its own page",
    summary: "Play UC's old monthly bosses (2020) against your own decks, on Normal or Bad Time. Nothing is sent to Undercards.",
    points: () => [
      'Pick a <b>Play deck</b> (a full 25-card deck with artifacts; your Deltacards decks come first), then press <b>Normal</b> or <b>Bad Time</b> next to a boss.',
      'Click a boss\'s name to read its soul passive. Bad Time bosses have extra HP and a Bad Time effect.',
      'The first match downloads the game engine (about 6 MB, then it\'s kept), so later ones start in about a second. Press <b>Play</b> when the bar is done.',
      'Matches use the <a href="https://github.com/rashidsh/deltacards" target="_blank" rel="noopener">Deltacards</a> engine (GPL-3.0) and never count for quests, Elo or rewards.',
      'With a linked account, other Wizascript players can <b>watch</b> your boss matches from their home page. Click a live boss match there to watch it. A deck with custom cards can\'t be watched.'
    ]
  },
  // 1.10.0: the switch on General, and the editor on the Deltacards tab
  deltacards: {
    tab: null,
    pages: "the Deltacards tab, once it's on",
    summary: "Custom UC content, run in your browser by rashidsh's Deltacards engine. One switch turns all of it on.",
    points: () => [
      '<b>Deltacards Decks</b>: press <b>DC</b> on the Decks page and build a deck with every card in the Card Gallery, and with cards you made.',
      '<b>Deltacards PvP</b>: fight random players. The button is on the Play page.',
      '<b>Legacy Boss Mode</b>: fight UC\'s old monthly bosses again, with your own decks.',
      '<b>Deltacards Editor</b>: make your own cards with blocks, then try them in a test match. Not for you? Right-click <b>DCE</b> in the footer to turn it off.',
      '<b>Playing with a friend</b>: on the Custom page, <b>Create game</b> with Game Type <b>DELTACARDS</b>. You need a linked account. With Legacy Boss Mode on, you can host a game as a boss.',
      '<b>Blacklist</b>: for gallery cards you don\'t want to play with. They\'re gone from your Decks page, and random effects don\'t make them. The button is in the gallery\'s <b>Browse</b>, on <b>Crafting</b> (click the card) and <b>Artifacts</b> (click CUSTOM), and on the screen after a match.',
      '<b>Watching</b>: live matches are on the home page. Click a player to watch their side. Only their friends see their hand. <b>Let Others Watch</b> on the Deltacards tab turns it off for your own matches.',
      'Nothing here is sent to Undercards, and nothing counts for quests, Elo or rewards.',
      'It uses the <a href="https://github.com/rashidsh/deltacards" target="_blank" rel="noopener">Deltacards</a> engine (GPL-3.0). The first time downloads about 6 MB, then it\'s kept.'
    ]
  },
  dcEditor: {
    tab: "Deltacards",
    pages: "every page but matches: DCE in the footer, or F8",
    summary: "Make your own cards, artifacts, quests, enchantments and souls with blocks. The Deltacards engine checks them.",
    points: () => [
      'New to it? <b>? Help me</b> at the top has short lessons: make a card, test it, build one from other cards.',
      '<b>New:</b> starts a card. Click its name, numbers, text, picture or rarity to change them. Artifacts and quests use a small sprite (64×64, like the game\'s).',
      '<b>♪ Theme</b> (Legendary and DT monsters): a sound for when the card is played, up to 10 seconds.',
      'Each power is a tab of blocks: drag them in from the menu, or type <b>/</b> to add one by name. <b>Find a card ▸</b> shows any game card as blocks to copy.',
      '<b>✓ Check card</b> asks the engine. <b>▶ Test my Card</b> plays your cards against a CPU in a new tab, and the blocks light up as they run.',
      'Your cards are kept in this browser. <b>☰</b> has share codes, templates and earlier versions, <b>🎨</b> changes the colours. Double-click <b>Delete</b> to delete the open card.'
    ].concat(settingOn("deltacards.editor.advanced", false) ? [
      '<b>Mode: Advanced</b> writes cards in Deltacards Python. Cards that can be blocks become normal cards. The rest can\'t be played in any match.'
    ] : [])
  },
  dcPvp: {
    tab: "Deltacards",
    pages: "the Play page; the search goes on in the background, on every page",
    summary: "Matches against random players with Wizascript, with your real decks or Deltacards decks. No Elo, no quests, no rewards.",
    points: () => [
      'Press <b>Deltacards PvP</b> on the Play page and pick a deck. Decks with cards you made yourself are for the Custom page: here everybody only plays cards from the game and the Card Gallery.',
      'You can do other things while you wait: fight a boss or the CPU, build a deck, watch a match. During matches against other players the search is paused.',
      'You\'re only paired when neither deck has a card from the other player\'s <b>Blacklist</b>. In the search window you can allow a few.',
      'When somebody is found you both have 30 seconds to press <b>Enter Match</b>. It ends by itself after 30 minutes away from the game.',
      'You need a linked Undercards account. The first time, the window shows how.'
    ]
  },
  dcDecks: {
    tab: "Deltacards",
    pages: "Decks, Crafting and Artifacts",
    summary: "Your custom cards on the game's own pages, and decks to play them in. Your real decks are never changed.",
    points: () => [
      'The <b>card icon</b> left of the filters (Decks, Crafting) shows only custom cards: your own and the <b>Card Gallery</b>\'s. Search and the other filters work with it.',
      '<b>DC</b>, next to your passive on Decks, switches to a <b>Deltacards deck</b>. Add custom and real cards (the usual limits), pick artifacts, and use the numbered slots: click saves or loads, Shift saves over, Ctrl deletes, right-click renames.',
      'With DC on, <b>share</b> gives a code that carries your custom cards, so other players can load the deck. <b>Load</b> asks before adding cards to yours.',
      'Don\'t want a gallery card? On Crafting, click it, then <b>Blacklist</b>: it\'s gone from Decks, and shows the Silence icon on Crafting. The gallery\'s <b>Browse</b> has the same button.',
      'Souls you made in the editor are in the soul list while DC is on, each with its own deck and slots. Click the passive to read it.',
      'Play them in <b>Legacy Boss Mode</b>: Deltacards decks come first in its deck list. If a card can\'t be loaded, the match tells you which one.',
      'On Artifacts, the <b>Deltacards</b> button adds custom artifacts and quests to the list.'
    ]
  },
  usageStats: {
    tab: "Usage Statistics",
    pages: "your Profile and History pages, every page's footer, and your matches",
    summary: "An opt-in: your PvP games go to the Wizascript server, for everyone's card stats and your own extra stats.",
    points: () => [
      'Needs your Undercards account linked (Wizascript tab → <b>Undercards Account</b>). Each PvP game sends your soul, result, division, Elo and <b>starting deck</b>. Opponents\' names stay on your device. CPU games never.',
      `<b>📊</b> in the footer (or ${key("toggleUsageStats", "KeyI")}): <b>Community</b> shows what everyone plays (trends this week, soul + artifact combos); <b>My Stats</b> shows your decks, card win rates, matchups and streaks.`,
      '<b>Profile</b>: your stats per division and True Hub (1820+ Elo), earlier seasons with ◀ ▶, the <b>Elo Graph</b>, and a switcher for your alts.',
      '<b>History</b>: every PvP game this season, 20 a page. <b>Download My Data</b> / <b>Delete My Data</b>: everything you\'ve sent. <a href="' + PRIVACY_URL + '" target="_blank" rel="noopener">Privacy</a>'
    ]
  },
  viewers: {
    tab: null,
    pages: "your matches",
    summary: "See when Wizascript players are watching you.",
    points: () => [
      'An <b>eye</b> with a number shows up above the turn timer while somebody watches (or above your avatar, if there\'s no timer). Nobody watching: no eye.',
      'It only counts players with Wizascript, and it never says who they are.',
      'Works in every match: the game\'s own, boss matches and Deltacards matches.',
      'When you watch a match, you\'re counted the same way: no name, no account.'
    ]
  },
  cardHistory: {
    tab: null,
    pages: "the Crafting, Decks and Artifacts pages",
    summary: "See every earlier version of a card or artifact.",
    points: () => [
      '<b>Middle-click</b> a card (Crafting, Decks) or an artifact (Artifacts) to open its history, oldest first.',
      'The number under each version is the patch it came from. <b>*</b> means not certain or has a note: rest the mouse on it.',
      '<b>?</b> means that part isn\'t recorded anywhere. History comes from both Undercards wikis, the patch notes and feildmaster\'s Card-Tracker.',
      'Looks wrong? <b>Right-click</b> that version and report it (⚑). <b>My Reports</b> → <b>Send</b> opens the chat with it typed in: press Enter. <b>⚠</b> = already reported.'
    ].concat(isPluginEnabled("controller") ? [
      `Controller: point the cursor at it and press Primary + ${ctl(getBoundButton("middleClick"))} (Middle Click). ${pad(3)} right-clicks to report.`
    ] : [])
  },
  tierList: {
    tab: "Tier List",
    pages: "every page, including matches",
    summary: "Rank cards, souls and artifacts in your own tier lists.",
    points: () => [
      `${key("toggleTierList", "KeyL")} shows/hides the window. Drag its title bar to move it, its edges to resize it; <b>□</b> fills the screen.`,
      'Pick <b>Cards</b>, <b>Souls</b>, <b>Artifacts</b>, <b>Skins</b> (<b>Owned only</b> for yours) or <b>Text</b> in the bottom panel, then drag items into a tier. With Card Tags on, the card search also finds your tags. You can also drag cards straight from Crafting/Decks, and skins from the Card Skins pages.',
      'Click a tier\'s label (or <b>⚙</b>) to edit it. Drag an item back to the panel to unrank it. Rest the mouse on a card to see it in full.',
      '<b>Lists ▾</b> switches or adds lists, and <b>Share…</b> / <b>Import…</b> swaps them with friends as codes. Saves automatically; <b>↶</b> undoes.'
    ].concat(isPluginEnabled("controller") ? [
      `Controller: Primary + ${ctl(getBoundButton("toggleTierList"))} opens it. The d-pad moves around; ${ctl(getBoundTierListButton("tlSelect"))} picks up / places, ${ctl(getBoundTierListButton("tlQuickSend"))} sends to a tier, ${ctl(getBoundTierListButton("tlJump"))} jumps between tiers and items, ${ctl(getBoundTierListButton("tlBack"))} cancels. Primary + ${ctl(getBoundButton("tierListFillScreen"))} fills the screen.`
    ] : [])
  },
  cardMaker: {
    tab: "Card Maker",
    pages: "every page",
    summary: "Make custom cards in a community card editor, next to chat.",
    points: () => [
      `The <b>Pack</b> button in the footer (left of Friends) or ${key("toggleCardMaker", "KeyK")} shows/hides it. Drag its title bar to move it, its edges to resize it; <b>□</b> fills the screen. Chat stays on top, so you can keep talking.`,
      '<b>_</b> shrinks it to its title bar and keeps the editor open. <b>×</b> closes the editor; it saves your work as you go, so it\'s there next time.',
      'Pick <b>feildmaster\'s Template Editor</b> or <b>UC Editor</b> in its title bar. Both are their authors\' own sites; <b>↗</b> opens the one you\'re using in a new tab.',
      'Cards you make here are saved separately from the editor\'s own site. Use the editor\'s download/upload to move them across.'
    ].concat(settingOn("cardMaker.gallery", true) ? [
      '<b>Browse</b> / <b>Submit</b> (title bar) open the Card Gallery. First press <b>Link my account</b>: it types a one-time line into void (chat room 0) for you to send, so your posts and votes count as your Undercards account.',
      'In Submit, <b>Read from this editor</b> lists the cards you\'ve made; tick the ones to add, link them into sets, then <b>Review upload</b> and <b>Upload to Gallery</b>. Uploads show to everyone once approved. Check the <b>Guidelines</b> there first.',
      'Changed your mind? In Browse, <b>Cancel</b> a waiting upload of yours or <b>Delete</b> one from the gallery.',
      'After a vote you can pick up to 3 <b>flairs</b> that say why (optional). The icon next to the score on your own posts shows the top flairs, never who picked them.',
      'A card with <b>♪</b> has a theme: click its art to hear it. Your own Legendary and DT monsters can have one: add it in Submit, or with <b>♪</b> under your post.',
      'Right-click a card in Browse to <b>Share</b> it: the link shows the card as a picture in Discord and opens it in the gallery.',
      ...(isPluginEnabled("deltacards") ? ['<b>Blacklist</b> under a card: you won\'t play with it. It\'s gone from your Decks page, and random effects don\'t make it. Search or filter first to do many at once.'] : []),
      '<b>Contest</b> shows the running contest (theme, rules, deadline) and past results. <b>Enter cards</b> takes you to Submit, to enter up to 3 designs.',
      'Given a gallery key? Press the <b>⚿</b> button at the top right of the gallery and enter it. The <b>📱</b> next to it links your phone or another browser to the same account.'
    ] : [])
  }
};

function pluginName(id) {
  const p = PLUGINS.find((x) => x.id === id);
  return p ? p.name : id;
}

export function guideHtml(id) {
  const g = GUIDES[id];
  if (!g) return "";
  return `<div style="opacity:.8;margin-bottom:4px">Works on ${esc(g.pages)}.</div>`
    + `<div style="margin-bottom:4px">${g.summary}</div>`
    + `<ul style="margin:0;padding-left:18px">${g.points().map((p) => `<li style="margin:2px 0">${p}</li>`).join("")}</ul>`;
}

const BOX_STYLE = "flex-basis:100%;margin-top:6px;padding:8px 10px;border:1px solid #555;border-radius:4px;"
  + "background:rgba(255,255,255,0.04);font-size:0.95em;line-height:1.4;white-space:normal;";

function openGuideDialog(id) {
  const BootstrapDialog = getPageWindow().BootstrapDialog;
  if (!BootstrapDialog || typeof BootstrapDialog.show !== "function") return;
  const note = isPluginEnabled(id) ? "" : `<div style="margin-top:8px;opacity:.7">Turn it on in the list, then reload the page, to use it.</div>`;
  BootstrapDialog.show({
    title: `How to use ${pluginName(id)}`,
    message: `<div style="white-space:normal">${guideHtml(id)}${note}</div>`,
    buttons: [{ label: "Close", cssClass: "btn-primary", action: (d) => d.close() }]
  });
}

export function registerPluginGuides(plugin) {
  Object.entries(GUIDES).forEach(([id, g]) => {
    // Box at the bottom of the plugin's own tab. The Controller Support
    // tab uses categories, so its guide gets its own last category there.
    if (g.tab) {
      const categorised = g.tab === "Controller Support";
      const settings = createFeatureSettings(plugin, "guide", {
        tab: g.tab,
        visible: () => isPluginEnabled(id),
        categories: categorised
      });
      settings.add(id, {
        name: `How to use ${pluginName(id)}`,
        type: "text",
        default: "",
        category: "About"
      });
      registerSettingWidget(`guide.${id}`, (el) => {
        el.readOnly = true;
        el.tabIndex = -1;
        el.style.display = "none";
        const row = el.closest(".flex-start");
        if (!row) return;
        const label = row.querySelector("label");
        if (label) label.style.fontWeight = "bold";
        const box = document.createElement("div");
        box.className = "wizascript-guide";
        box.style.cssText = BOX_STYLE;
        box.innerHTML = guideHtml(id);
        row.appendChild(box);
      });
    }

    // "?" next to the plugin's toggle on the General tab.
    const toggle = PLUGINS.find((p) => p.id === id);
    if (!toggle) return;
    registerSettingWidget(toggle.key, (el) => {
      const row = el.closest(".flex-start");
      const label = row && row.querySelector("label");
      if (!label || row.querySelector(".wizascript-guide-link")) return;
      const link = document.createElement("a");
      link.href = "#";
      link.className = "wizascript-guide-link";
      link.textContent = "?";
      link.title = `How to use ${pluginName(id)}`;
      link.setAttribute("role", "button");
      link.style.cssText = "margin-left:6px;display:inline-block;width:16px;height:16px;line-height:14px;text-align:center;"
        + "border:1px solid #888;border-radius:50%;font-size:11px;color:#ccc;text-decoration:none;";
      link.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); openGuideDialog(id); });
      label.insertAdjacentElement("afterend", link);
    });
  });
}

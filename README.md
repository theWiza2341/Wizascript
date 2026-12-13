# Wizascript

Wizascript is an all-in-one UnderScript plugin suite for [Undercards](https://undercards.net) — a single Tampermonkey userscript that combines several previously-separate plugins into one download, one plugin registration, and one settings tab.

**Current version:** 1.9.2 (see [CHANGELOG.md](CHANGELOG.md))
**Repository:** [theWiza2341/Wizascript](https://github.com/theWiza2341/Wizascript) (public)

## Compliance note

Wizascript's feature set is intentionally scoped to comply with UC moderation guidelines: no automated gameplay assistance, no hooking into game events to calculate or predict hidden information, and no automation of player inputs. Every feature below is either purely manual (the player does the clicking/typing), purely cosmetic, or entirely outside of active matches. UC TV's auto-channel-switching operates only on the spectator list of other players' already-in-progress matches. It never touches an active match the player is themselves in, and never affects anyone's gameplay. A small number of earlier features (several automated Card Tracker presets, back when it was called Deck Tracker, and a Doom-artifact turn reminder) were removed for exactly this reason and are not coming back in their original form.

## Settings layout

All of Wizascript's settings live under UnderScript's settings menu, in **Plugins → Wizascript**:

- **General** tab: the **Plugins** and **Miscellaneous** lists, one on/off switch per feature (hover each for a short description), plus the version number, a **Changelog** button, **Back up / Restore settings** (all your Wizascript settings and saved data as one code or file, for moving to another browser or after a reinstall), and a single **Debug logging** switch for the whole suite. New installs start with every plugin switched off. Turning a plugin on or off takes effect after a page refresh.
- **One tab per enabled plugin**, holding only that plugin's settings, with a short **How to use** guide at the bottom (pages it works on, what it does, its inputs). The **?** next to each plugin in the lists opens the same guide, including for Notepad, Card Tags and Card History, which have no tab of their own. (Cosmetic Wishlist is the one Miscellaneous plugin with a tab: its list of pinned cosmetics.) Plugins that are switched off don't show a tab at all.
- **Keybinds** tab: appears once you enable a plugin with keyboard shortcuts (Patch Maker, UC TV, Tier List Maker, Card Maker, Notepad), with a General section plus one section per plugin you have on. A warning appears under any shortcut that clashes with another one, with your Primary key, or with UnderScript's Space-to-end-turn hotkey.
- **Controller Support** tab: appears when Controller Support is enabled, split into Setup, General, one section per plugin you have on, and In-Game Inputs. Like the Keybinds tab, it warns under any binding that clashes with another.
- If more tabs are open than fit in one row, they're split into pages, and **◀ ▶** arrows pinned to the right end of the row flip between pages.

## Features

### Patch Maker
Lets players make their own custom changes to the "Patch Notes" page. Entered data persists between page visits, and upon entering a "Viewer" mode, changes are formatted in the same way the page normally does, creating the sense of an "Official" Patch. Some features include the ability to upload custom-made cards as "New Cards", the creation of new balance sections, and a dedicated help button for several shortcuts. Keyboard shortcuts (cycling an entry's balance category, reordering entries/sections/cards) work through the shared Keybinds system below, and are the one place in Wizascript where those shortcuts deliberately keep working while a text field is focused, since that's exactly where they're needed.

### UC TV
A spectator-mode "channel surfer" for browsing other players' live matches. While spectating, holding Primary opens a channel guide overlay listing currently-spectatable matches (filterable by level and rank tier, per game mode); previous/next-channel shortcuts step through them directly. An optional auto mode counts down and switches to another match on its own once the current one ends, with a tap of Primary canceling the countdown. All of it operates purely on which already-in-progress match is being watched — it never sends inputs into, or draws information out of, any match the player is themselves playing.

### True Hub Bridge
Lets players browse published decks from outside of an active match. Deck data is fetched from `bot/decks.json` in this repository, which is kept up to date by a Discord-scraping bot (see `bot/`) and its associated GitHub Actions workflows.

### Card Tracker
*(called Deck Tracker before 1.5.0)*

The core in-match feature. Adds a "+" button during games and while spectating, opening a picker where players can spawn small on-screen tracker widgets:

- **Built-in manual counters** — click-driven trackers for things like Enemy HLBs, Enemy Mines, CJester Procs, Pink Laser ATK, Skris Procs, Noellecoaster and Lost Souls. Every one of these is a plain counter the player updates by clicking; nothing is calculated or inferred automatically. A tracker can have several pictures (Lost Souls has six): the picture follows the count, stepping to the next card on each click.
- **Custom Tracker builder** — lets a player create their own named counter (optionally with one or more card sprites, which it steps through as it counts), and save it as a reusable preset.
- Widgets support drag-to-reposition (position is remembered), favoriting, and optionally retaining an unclosed widget between matches all via settings on the Card Tracker tab.
- The "+" button itself is also drag-to-reposition (middle-click to reset it back to its default spot next to your avatar), so a future UC update repositioning its own UI into that space doesn't strand the button underneath something else again.

### Tier List Maker
A TierMaker-style tier list builder that works on every page, including during matches. Primary + L shows or hides a resizable window (from a minimum size up to full screen). Cards, souls, artifacts, card skins (every skin, or only yours; skins can also be dragged in from the Card Skins pages) and custom text items are dragged from an item panel into tiers that can be renamed, recoloured, reordered, added and removed. The panel stays empty until you search or tick a filter, using the same rarity/type/set icons as the Crafting page; with Card Tags enabled, the search also matches your tags. On Crafting and Decks, cards can be dragged straight in from the page. Lists are saved automatically, any number can be kept, and each can be shared or imported as a code. Card data comes from the game's own card list, so new cards appear without a Wizascript update. Its settings tab covers card size, window opacity, names on tiles, the hover-preview delay, greying out vs hiding ranked items, dragging from Crafting/Decks, and turning it off during your own matches. With Controller Support on, Primary + Touchpad opens it and the d-pad drives it: pick up and place cards, send one straight to a tier, and jump between the tiers and the item panel, all rebindable in the Controller Support tab. It only reads card data and never touches gameplay.

### Card Maker
The community card editors, on undercards.net, in a window that works like Tier List Maker's: the Pack button in the footer (left of Friends) or Primary + K shows or hides it, its title bar moves it, its edges resize it, and it can fill the screen or shrink to its title bar. It sits just under Undercards' chat windows (and above the rest of the page), so chat stays usable even with it filling the screen. Closing it unloads the editor (the editors save as you go); shrinking keeps it loaded. It shows feildmaster's Template Editor (default) or UC Editor by sernon158, each loaded from its author's own site with their permission; Wizascript doesn't read or change what players make in them. Cards made here are saved by the editor, separately from the same editor opened on its own (browsers keep embedded sites' saves apart). The tab has the editor choice.

### Card Gallery
Part of the Card Maker (its **Card Gallery** setting turns it off). **Editor / Browse / Submit** in the Card Maker's title bar switch between the editor and the gallery, a panel over the editor (`gallery/nav.js`).

**Sharing.** Right-clicking a card of an approved post in Browse offers **Share card** (and **Share set** / **Share post** for posts with several cards), which copies `https://thewiza2341.github.io/Wizascript/s/<post>[-<n>].html`. Those pages and their PNGs are built by the **Gallery share pictures** Action (`.github/workflows/gallery-share.yml`, `tools/gallery-share/render.mjs`, every 30 minutes) on the `gallery-share` branch, which GitHub Pages serves: it opens the website's post view (`#post=<id>[-<n>]&shot=1`) for each approved post, saves a 2x PNG and writes a page with Open Graph tags (Discord shows the picture) that forwards people to the website's `#post=` view. Posts removed from the gallery lose their files on the next run.

**Formatting.** Post text uses the Patch Maker's formatting: keyword and tribe underlines, Switch text in blue/red, +X/+Y stats, and names of cards, enchants and the post's other parts highlighted as references (quests and artifacts underlined, cards in blue). Monsters get the game's power icons (Haste, Taunt, KR...) from their text: powers listed before any keyworded effect, plus Support/Shock/Bullseye effects and Determination cards. On phones and touch screens the gallery shows all posts in one scrolling list, larger, with no pages.

**Website.** The same gallery is also a website for players without Wizascript: https://thewiza2341.github.io/Wizascript-Gallery/ (repo `theWiza2341/Wizascript-Gallery`, GitHub Pages). It bundles this repo's `packages/card-maker/gallery/` code, so the two stay identical; `frame.js` also answers "Read from this editor" when the editor is framed by the website.

**Guidelines.** Submit shows what's accepted, read from `gallery-guidelines.md` at the root of the `sounds` branch (a `# title` line, then one `- ` line per rule; `**bold**` works), so the rules can change without an update. A built-in copy is used if it can't be loaded.

**Taking posts back, review context, undo (1.7.3, Worker 1.7.0).** Authors can cancel a waiting upload or delete their approved post (Browse, under the post). Nothing is erased on the server: deleted posts are kept as text, and each upload in Review lists the uploader's other posts (their voter group's), so reposts stand out. The owner can undo approvals, rejections, removals and judge scores from Review's Log.

**Server.** The gallery's server is a Cloudflare Worker in its own repo. It's the only thing that writes to this repo. Approved posts live on the `gallery` branch: `posts/<id>.json`, art in `art/`, and an `index.json` the Worker keeps up to date. Wizascript reads them through raw.githubusercontent and talks to the Worker with GM_xmlhttpRequest (`gallery/api.js`).

**Keys and device codes (1.7.4).** Two buttons sit at the bottom left of the gallery (and of the website). **⚿** redeems a reviewer/judge key; it replaced the Card Maker tab's Redeem Key setting. **📱 Link a Mobile Account** links a phone or another browser to the same account without void: **Generate a code** on a linked install (`WZL-XXXX-XXXX`, 10 minutes, one use), then **Redeem a code** on the other device (`gallery/keybox.js`). The code also brings the maker's gallery key along (a tick box, on by default), encrypted with the code until it's used. The same is in Wizascript tab → Undercards Account.

**Notes (1.7.4).** The staff (owner and reviewers) can start a text-only note with a post's author: **Note…** on an upload, **✉** on a post in Browse, or **✉** in Review → Log for any post. A rejection with a reason starts one too. Authors answer from **Notes** at the top of the gallery or **✉** on their post, and get a "new message" popup when they come back (a toast in Wizascript, a popup on the website). Either side can close a note; approving the post, or the author cancelling, withdrawing or deleting it, closes it too. Open notes are in Review → **Notes**, closed ones in its **Archive**, and opening/closing goes into the Log (`gallery/notes.js`, Worker 1.9 `src/notes.js`).

**Changing an upload, and what it was (1.9.2, Worker 1.18).** The owner's **Change…** on an upload edits a card's name, text, picture (a PNG), cost/ATK/HP, rarity or soul before approving (`POST /v1/admin/decide` with `edits`; only what differs is sent and checked like an upload). Approving then sends the author a note saying what changed, and the Log says "(changed: …)". In Review → Log, rejections and removals have **What it was**: the post's author, card names, stats and text, from the text copy the server already keeps (no pictures).

**Identity.** **Link my account** gets a one-time code from the Worker and opens void (room 0) with `#CG1 L <code>` typed in (`core/uc-report.js`). The player presses Enter; nothing is sent for them. **Check link** has the Worker look for the line in feildmaster's chat-log Discord, through the Report Hub's read-only bot, and tie this install to the sender's Undercards name. That name is the author of the player's posts.
- This install's credentials are in GM `wizascript.cardMaker.galleryAuth`. They're never put in backups.
- Accounts that have shared an install count as one voter, and switching an install to another account waits 24 hours.

**Submit.** **Read from this editor** asks the small part of Wizascript running inside the editor (it runs inside both editors, only while shown in the Card Maker) to list the cards saved there. Players tick what to add, or add UC Editor group files and PNG downloads.
- Parts are redrawn in the game's card layout: DTM-Mono, the game's frames and rarity icons, with names and text shrunk to fit using sernon158's method from UC Editor (with his permission). Artifacts fill a card's space, two spaces wide when their text won't fit at 9px. Enchantments get a drawn outer frame, since the game has no enchantment frame image.
- Parts are linked into sets of up to 15, then **Review upload** (every entry and its cards) and **Upload to Gallery**. Uploading needs a linked account, a name on every card and set, and PNG art of 150 KB or less.
- Uploads are split automatically to fit the Worker's free-plan limits (40 pictures and about 1.4 MB per request). They wait in the Worker's database until the reviewer decides.
- Approved posts are written to `gallery` by the Worker, one commit each. A post that isn't approved shows its reason to the author, who can then delete it (**Delete**, two clicks).
- A copy of each upload is kept until it's in the gallery (`uploads` in the draft), so **My posts** can show it as awaiting approval.

**Browse** (`gallery/browse.js`) shows the gallery's four lists (Newest, This Week, This Month, All Time) a page at a time.
- **My posts** and **Liked** filter any list, together or apart. Each page holds what fits in the window, turned with ‹ › or the scroll wheel (**Gallery: Scroll Wheel Pages**). **↻** reloads posts and votes.
- A set is one row of its cards with only its name. Likes and dislikes sit under each, with a #rank on the ranked lists; a hover card shows the card bigger with its author and date.
- Votes are queued and sent in one request 2 seconds after the last click, or at once when the player leaves Browse or closes or minimises the Card Maker. Totals come from the Worker, cached for 60 seconds.
- **Size** (Small / Medium / Large) zooms the cards; Large stretches them to the width.
- **Sample entries** (Preview bar, off by default) mix in cards from the game's card list, game artifacts and a few invented enchantments, tagged "sample" (`gallery/mock.js`).

The draft is saved in GM storage (`wizascript.cardMaker.gallery`).

### Flowery Mode
Flowery's voice lines, on cards and moments Flowery cares about, even when Flowery isn't on the board. The game itself only plays these lines while Flowery is in play (its server tells the page which line to play); Flowery Mode listens to the same public match events (cards played, attacks, the battle log, animations, the result) plus a few site moments (chat, the home and log out buttons, logging in, the Settings window, True Hub Bridge, Card Tracker, linking your account, the Cosmetics Shop and Cosmetic Wishlist's in-shop message), and plays the game's own sound files or Flowery clips from the Undercards wiki.

**Which clip plays when is data, not code:** the rules live in `flowery/index.json` on the `sounds` branch, next to the wiki clips (non-commercial use only). Each rule names its trigger and its odds ("1 in N"); the plugin (`packages/flowery-mode/lines.js` lists every rule field) reads the index, caches it for 15 minutes, and applies the player's **Frequency** on top: Normal allows at most 2 lines a match, 20 seconds apart (a very rare line or two, like Golden Mascot's, can go over it). A monster summoned by another card's effect counts as no play, like in the game; while the game is playing one of Flowery's own lines, Flowery Mode stays quiet. Its tab also has **Opponent's Cards**, **While Spectating**, **Win/Loss Lines**, **Every :Glue:**, a **Testing Toggle** (an on-screen switch that plays every line every time), **Flowery Gold Icon** (swaps the header's `img.header-profile-gold-icon` for a 64×64 GIF of DELTARUNE's Flowery coin, `assets/flowery-gold.gif`, built into the script) and **Advanced Settings**: hidden rows, one per rule that has a `key` in the index, each a select of `Default (n%)`, Off, or an exact % that ignores Frequency (the per-match limit still applies), plus **Restore Defaults**. A monster card arriving in `getSpellPlayed` is the game showing a Dust effect (or Flowery's quest card), so it never counts as a play. Logging in is spotted without the sign-in button: a page with a sign-in form while logged out leaves a note in GM storage (`wizascript.floweryMode.loginPending`), and the next page that loads logged in plays the line (within 15 minutes). Cosmetic Wishlist tells Flowery Mode about its in-shop message through `core/wz-events.js`. Audio only; it never sends anything to the game.


### Boss Mode
UC's old monthly bosses from 2020 (Sans, Toriel, Asgore, Jevil, Omega Flowey, Muffet) as local matches against the player's own decks, on Normal or Bad Time. Since 1.9.1 a Wizascript button on the **Play** page (in the deck row, above Ranked) opens the same boss list in a window, with the Play page's deck picked first. The **Boss Mode** tab lists the player's complete decks (read with UnderScript's `underscript.user.getDecks()`, needs UnderScript 0.65+) in a `select.form-control.<SOUL>` like UC's own deck picker, then one row per boss (avatar, soul, name; clicking the name shows the soul passive via `$.i18n`) with **Normal** and **Bad Time** buttons, then **Disable Boss Animations** and **Enable Omega Flowey Debug UI**. A button opens `/Spectate?wzBoss=<id>&mode=<normal|badtime>&deck=<SOUL>` (`core/boss-page.js` `isBossPage()`; UC TV and Flowery Mode treat that page as the player's own match).

On that page `packages/boss-mode/early.js` runs at document-start (the reason the script has `@run-at document-start`; the main bundle waits for DOMContentLoaded): `runtime.js` replaces the page's `WebSocket` for `/game` with a fake socket before game.js connects, loads Pyodide from jsDelivr and the [Deltacards](https://github.com/rashidsh/deltacards) engine (GPL-3.0, pinned commit, file list in `py/dc-files.json`) from GitHub, and plays the match in the browser: game.js draws it exactly as a normal match. The bosses are Deltacards content files (`py/<boss>.py`); `py/setup.py` and `py/match.py` are the glue (runtime patches only, Deltacards' own files are never changed). A loading bar ends in a **Play** button. Nothing is sent to Undercards.
### WZ Users

Always on (no plugin toggle; 1.9.2, Worker 1.19, `core/wz-online.js`). Undercards' home line "Online 105 | Games 22 :" gets a part: "Online 105 | **WZ Users 24** | Games 22 :" (in red), the players with a **linked** Wizascript account seen in the last 7 minutes. Each browser pings `/v1/presence` about every 3 minutes (one tab: the last ping time is shared in localStorage `wizascript.wzOnline`); an install that exists sends its credentials (`POST`, its linked account is counted), otherwise only the number is read (`GET`, home page only, no install is made). The Worker keeps one row per account (name + last seen) for 15 minutes. The part is put back whenever the page redraws its line.

### Usage Statistics
An **opt-in** plugin (1.8.0; the mods approved it as an opt-in). Turning it on asks once more, since it sends data, and it does nothing without a linked Undercards account (`core/account.js`). While on, each PvP game (never CPU, never while spectating) is recorded on `/Game` (`packages/usage-stats/recorder.js`): the soul, result, division and Elo before/after from the end message (`getVictory`/`getDefeat`), the opponent's soul from `connect` (their name stays on the device, in GM `wizascript.usageStats.opponents`, for History only; it's never sent), and the player's **starting deck and artifacts** read from their saved deck at match start (`underscript.user.getDecks()`). Games wait in a GM queue and go to the Worker (`/v1/games`, 20 at a time). Alts' games go under the linked account but only count for the statistics.
- **📊 in the footer** (left of the Card Maker's Pack button): which cards, artifacts and souls are played and how they do, by time range (Today, This Week = last 7 days, This Season = this month, All Time) and division (Total, each division, Unranked, True Hub+ = games started at 1820+ Elo), with search, sorting, an Advanced view (games/players, count each player once) and the unused ones. The Worker builds these totals (`/v1/stats`). In Today, This Week and This Season it merges thin divisions and shows a division only once at least 3 different players played in it (Worker 1.14; below that, only counts), so no one's deck can be singled out; All Time is raw, every division on its own (Worker 1.18). Unranked is Standard games (below Master, since the Dec 2026 ranked rework; `recorder.js` records RANKED and STANDARD).
- **Profile**: season stats split by division and True Hub, earlier seasons with ◀ ▶ (a season is a calendar month), and a movable **Elo Graph** window (setting: hide its button). This season's Total stays the site's own numbers.
- **History**: page 1 mixes Wizascript's recorded games into the site's own 20 (setting; off keeps the site's page 1 as it was); pages 2+ are this season's older PvP games Wizascript recorded, with the opponent (named for games this device recorded) and an Elo column. The mouse wheel turns pages (setting).
- **Download My Data** saves everything the server keeps about the linked account (`/v1/me/export`) plus this device's part; **Delete My Data** (and turning the plugin off) deletes everything sent.

### Privacy
What Wizascript keeps (account linking, the Card Gallery, Usage Statistics), why, for how long and how to see or delete it is in **[legal/PRIVACY.md](legal/PRIVACY.md)**; the maintainer's record of processing is [legal/RECORD-OF-PROCESSING.md](legal/RECORD-OF-PROCESSING.md). `packages/core/privacy.js` holds the notice's address for the in-script links. **Kill switches** (owner only, Worker 1.11): Review → **Kill switches** pauses the Card Gallery or Usage Statistics on the server (players get a "paused" answer, the owner's key still works); see `POST /v1/admin/pause`. Everything else Wizascript does stays in the player's browser.

### Cosmetic Wishlist
Pin the avatars, emotes and profile skins you'd like (right-click one in chat, in a match, or in the Cosmetics Shop and choose "Add to Wishlist"; with a controller, △ then ✕), and get a message when the Cosmetics Shop has one of them, with a "Take me there!" button. The shop is read in the background once after each daily and weekly refresh (using the shop's own countdown timers), never during a match; "Shop Check Frequency" can add a 4- or 12-hourly check or turn background checks off ("Only when I visit the shop"), and "Remind Me" chooses between one reminder per refresh and one on every page load. Items the shop shows as owned leave the list by themselves. Free cosmetics (0 UCP emotes and Common avatars) can't be pinned, and nor can ones you already own: anything the shop has shown as owned, plus your own avatar and profile skin in your matches (the menu says "Already Owned"). Its tab lists your pins with when each was last in the shop, a remove button for each, and "Check Shop Now". It only reads the shop page with your own session (one request per refresh), never buys anything, and its messages are only shown to you. Enable it from the Miscellaneous list.

### Notepad
A small freeform drawing canvas, entirely disconnected from match data. Draw, erase, or flood-fill with the pen color, on up to 6 independent layers (start with one, add more from the toolbar up to the limit, remove from the top down). Undo/redo covers the last several actions across every layer (in-memory only, not saved between sessions). An HSL color wheel handles both pen and paper colors, with a row of your most recently used pen colors for quickly switching back and forth. Clear resets the drawing, paper color, pen color, recent colors, and title back to defaults (but leaves the notepad's position alone), same scope as the "Reset Notepad" keybind, just without the position reset, and without closing and reopening the window to do it. The notepad's name is editable in place and doubles as the filename when saving a doodle as a PNG. Position, drawing (all layers), colors, and name all persist between sessions. Enable it from the Miscellaneous list. "Open Notepad on Page Load" (shown under it once enabled) decides whether it opens by itself; the Toggle Notepad shortcut opens/closes it for the current page.

### Card History
Middle-click a card on Crafting or Decks to see every earlier version of it, drawn with the game's own card renderer (cost, stats, rarity, text, tribes and powers per version), or middle-click an artifact on the Artifacts page for a list of its versions with rarity and text. Uncertain versions are marked with a \* (hover for why). The histories are built by a GitHub Action from the Undercards wikis (Fandom's Version History and Previous Versions pages, and the Miraheze wiki), the official patch notes (transcribed from Beta 12.0 onwards) and feildmaster's Card-Tracker, and are stored on the `card-history` branch (see `card-history/README.md` there). Wizascript reads them on demand, so corrections reach players without an update. Players can right-click a version that looks wrong to report it. **My Reports** turns their reports into short chat lines (`#WZ1 CH <data date> <id>@<version> ...`, at most 250 characters), and **Send** opens Undercards' room 0 with a line typed in; the player presses Enter. The UC Report Hub (a separate repo) reads room 0 from feildmaster's chat-log Discord and files every `#WZ1` message; the "Card History reports" Action pulls them into `card-history/reports.json` (a ⚠ once enough different players report a version; the number is set in `card-history/hub.json`) and `card-history/reports.md` (the catalogue) on the data branch. With Controller Support, Primary + ✕ ("Middle Click") opens a history and △ reports a version. Read-only, never touches a match. Enable it from the Miscellaneous list.

### Report a Bug
The General tab's **Report a Bug** button opens room 0 with `#WZ1 v<version>: <describe the bug here>` typed in, prompt selected, so players type over it and press Enter. The UC Report Hub collects it, and written reports appear in `card-history/reports.md` on the data branch. The script never sends a message itself.

### Keybinds
A shared, remappable keybind system used by Patch Maker, UC TV, and Notepad. One "Primary" key (Control by default) combines with a second key to trigger each shortcut: hold Primary and tap the second key, or in a few places just tap or hold Primary alone. Every shortcut, its current key, and which plugin it belongs to are visible and individually remappable on the "Keybinds" settings tab, grouped by plugin. Only shortcuts for enabled plugins are shown. By default, shortcuts don't fire while typing anywhere else on the page (chat, forms, etc.). Patch Maker's own shortcuts are the deliberate exception, since they're built to work while editing its own fields. Double-tapping Primary anywhere (except while typing) opens Wizascript's own settings panel directly, as long as at least one keybind-using plugin (or Controller Support) is enabled.

### Controller Support
Full gamepad navigation, for players who'd rather not reach for a mouse/keyboard, covers Underscript's own settings and dialogs, the in-match hand/board, the on-screen keyboard, and every feature above. Enable it from the Plugins list, then reload, to use it and reveal its "Controller Support" settings tab, where every binding below is shown live and individually remappable. Bindings for plugins you haven't enabled are hidden.

- **Movement & clicking** — the left stick drives a synthetic cursor. The right stick's horizontal axis is a speed dial for it: push it left to speed the cursor up (up to 3x), push it right to slow down for fine positioning (down to 0.3x). The right stick's vertical axis is separate from cursor movement entirely. It free-scrolls whatever list or panel currently has focus (a settings category, the UC TV channel guide, a scrollable dialog), and the d-pad snaps to whatever's now visible the next time you press it, rather than wherever it was pointed before you scrolled. Face buttons click/alt-click/cancel; the d-pad drives structured step-through navigation (menus, dialogs, hand/board) anywhere Wizascript can detect a clear layout to step through.
- **In-Game Inputs** — a fixed set of no-hold-required hardware shortcuts, each individually remappable: Concede, End Turn, opening your/the opponent's dustpile, opening Wizascript's settings, opening Card Tracker's tracker-preset picker, and pausing/resuming the on-screen keyboard while it's open.
- **In Settings** — L1/R1 switch tabs: sidebar categories while the sidebar has focus, or the open plugin's own tabs (e.g. Wizascript's General / Patch Maker / …) while you're in its settings.
- **Presets** — up to 3 independent sets of button bindings, switchable from a dropdown at the top of the tab (handy for sharing one controller between players, or keeping a couple of layouts around). "Restore Settings to Default" (double-click) resets whichever preset is currently selected back to its defaults.

### Card Tags
Custom, user-defined tags for cards in Crafting and Deck-building. That means no preset list, just names you create yourself. Right-click any card to create a tag (with its own color) or toggle it on/off, filter by typing a tag name into the existing search bar, and spot tagged cards at a glance via a small on-card indicator dot. A "Manage Tags…" dialog handles renaming, recoloring, and deleting tags in one place, and can **Share…** some or all of your tags (with the cards they're on) as a code, or **Import…** a friend's code. Imported tags merge into yours by name and never remove anything. Enable it from the Miscellaneous list.


### Click here to Bog
A joke setting in the Miscellaneous list: turning it on tints the whole screen green. No other UI; no refresh needed.

### bot/
A small Node.js bot that scrapes deck codes and metadata from a Discord server and writes them to `bot/decks.json`, which True Hub Bridge reads. Runs both as a one-off full sync (`bot.js`) and an incremental sync (`new-only-sync.js`), automated via GitHub Actions.

## Repository structure

```
packages/
  core/            shared bootstrap, Plugins list + migration, about/changelog/Report a Bug, how-to guides, backup/restore + share codes, debug switch, settings wrapper, page-window access, page matching, keybind registry, UC Report Hub helper
  patch-maker/
  uc-tv/           spectator-mode channel switching + guide overlay
  true-hub-bridge/
  deck-tracker/    Card Tracker (folder and storage keys keep the old name)
  controller/      full gamepad navigation + remappable controller keybinds (see Controller Support above)
  misc/            Notepad, Card Tags, Cosmetic Wishlist and Card History (plus Tier List Maker's files)
    notepad/       freeform drawing canvas (see Notepad above)
    card-tags/     custom card flair tags (see Card Tags above)
    wishlist/      Cosmetic Wishlist (see above)
    card-history/  Card History: the history window, reports and chat codes (see above)
    tier-list/     Tier List Maker (a full plugin; its files live here because it began as a Misc feature)
bot/               deck-scraping bot + decks.json
.github/workflows/ Build Wizascript, the True Hub deck syncs, Card History data (rebuilds the histories) and Card History reports (pulls reports from the UC Report Hub)
assets/logo.png    logo shown in the General tab's Wizascript section (square PNG, 192x192 recommended; embedded into the script at build time)
manifest.js        wires each package's init function together (also flushes the keybind registry once every package has registered its own settings)
CHANGELOG.md        release notes, bundled into the script for the in-game Changelog button
build.js            esbuild bundler + userscript header (version comes from package.json)
wizascript.user.js  the built, installable script
```

Card History's data lives on its own long-lived branch, **`card-history`** (build scripts, patch notes, sprites and the generated histories; see `card-history/README.md` there). It is never merged into `main`: Wizascript reads it straight from that branch.

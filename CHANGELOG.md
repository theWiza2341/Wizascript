# Changelog

All notable changes to Wizascript are recorded here, newest first. The Changelog button in Wizascript's settings shows this file.

## 1.10.0

### New
- **Deltacards PvP:** fight random players who have Wizascript. The button is on the **Play** page, with how many are searching. Pick a deck, press **Find an opponent** and do something else: the search goes on in the background, on every page. When somebody is found, you both have 30 seconds to enter. No rank, gold or XP.
- **Deltacards PvP:** you only meet decks without cards from your **Blacklist** (and they without theirs). The window lets you allow a few. Decks with cards you made yourself are for the Custom page.
- **Deltacards multiplayer:** play other Wizascript players with your Deltacards or real decks, custom cards included. On the **Custom** page, **Create game** has a new Game Type, **DELTACARDS**, and open rooms are in the same list as the game's. Both of you need a linked account. Matches are just for fun: no rank, gold or XP.
- **Deltacards multiplayer:** before you press **Ready**, you can read the cards your opponent made. Their pictures stay hidden until you press **Show pictures**.
- **Deltacards multiplayer:** turns last 1:30, as in the game. If you do nothing on the page for a whole turn, you're AFK: your turns last 10 seconds until you're back. If you leave or refresh, you can come back while your opponent is still there.
- **Deltacards multiplayer:** host a game as a boss! With Legacy Boss Mode on, pick one in Create game, normal or Bad Time, and play its soul, deck and artifacts yourself. Your opponent can bring a deck or a boss of their own (Bad Time only if yours is). Omega Flowey still Saves and Loads by himself.
- **Deltacards multiplayer:** matches can be watched. They're on the home page with the live boss matches: click the player you want to watch. Only friends of that player see their hand. **Let Others Watch My Deltacards Matches** (Deltacards tab) turns that off for yours: both players have to allow it. **Show Live Deltacards Matches on Home** hides the rows.
- **Deltacards multiplayer:** after a match, you see the gallery cards your opponent played, each with a **Blacklist** button.
- **Deltacards (Custom UC Content):** one new switch on the General tab, **Enable Deltacards**, turns on everything built on the Deltacards engine: **Deltacards Decks**, **Legacy Boss Mode** (Boss Mode's new name), the **Deltacards Editor**, and the Card Gallery with the Card Maker. After the refresh, a message shows where to start. Turn off what you don't want on the new **Deltacards** tab.
- **Custom souls:** make your own soul in the Deltacards Editor (**New: Soul**): a sprite or a heart in the colour you pick, a passive made with blocks, and a counter that shows by your name. Turn on the Deltacards deck (DC) on the Decks page and it's in the soul list, with its own deck and save slots. Its decks work in boss matches, and deck codes carry it with its spells.
- **Custom souls:** a soul can also let its decks use other souls' spells. Those still count as their own soul's spells for effects like "another soul's spell".
- **Spells with several souls:** in the editor, a spell's soul is now a list of ticks. A spell with more than one is a spell of each of them, and its name has all their colours.
- **Test my Card:** tick a soul to play your deck as it.
- **Deltacards Editor:** a new Quick block, "it's [your / the enemy's] turn". The game's cards that check this show it too.
- **Deltacards Decks:** your custom cards on the game's own pages. On **Decks** and **Crafting**, the card icon next to the filters shows only your custom cards. On **Artifacts**, the **Deltacards** button adds custom artifacts and quests to the list, also the ones that only come with a card.
- **Deltacards Decks:** **DC**, next to your passive on the Decks page, switches to a **Deltacards deck** with its own save slots. Add custom cards and artifacts next to your own cards, with the usual limits. Your real decks are never changed.
- **Deltacards Decks:** share a deck with a code that carries its custom cards, so other players can load it. You can also save a picture of the deck.
- **Deltacards Decks:** the save slots, buttons and windows look and work like UnderScript's and the game's own.
- **Gallery cards in your decks:** every card in the Card Gallery that can be played is on your Decks page, with nothing to add, also those approved later. When a post is changed, the card in your deck changes too. Hover one to see who made it. In the gallery's Browse, **Playable** shows only these.
- **Blacklist:** don't want to play with a gallery card? Put it on your Blacklist and it's gone from your Decks page, and random effects don't make it. The button is in the gallery's Browse (for one card, a whole set, or everything a search finds), on Crafting (click the card) and Artifacts (click **CUSTOM**), and on the screen after a match. On Crafting, blacklisted cards stay, with the game's Silence icon.
- **Random card effects** in Deltacards matches can make gallery cards, except the ones on your Blacklist or your opponent's. The host can turn that off in Create game.
- **128 more Card Gallery cards** can go in decks (and Wiza can draw them), with the tokens, artifacts and enchantments they use. That makes 182.
- **The Switch soul** (from the Card Gallery) is in the Decks page's soul list, with its 11 spells. Its passive: every 2 turns, the first monster you summon gets +1 ATK on the left or +1 HP on the right.
- **Spells of two souls** from the gallery (Squeme, Grand Meal, Harsh Rain…) fit decks of either soul.
- **Deltacards Decks:** hover a custom card in your deck, or its name in a card's text, to see the full card, as with the game's own cards.
- **Custom card text:** plain words get the game's look, with the same rules as Patch Maker: G, cost, ATK, HP and DMG in colour, keywords and tribes underlined, `{Card name}` for a card, `_text_` to underline, `[[text]]` for Switch, and `\word` to leave a word alone. It works in decks, in matches and in the editor's preview. Gallery cards look the same in the gallery and in the game, also after an edit.
- **Legacy Boss Mode:** the deck list shows each deck in its soul's colour.
- **Legacy Boss Mode:** fight bosses with your Deltacards decks. They come first in the deck list. If a custom card can't be loaded, the match says which one instead of starting.
- **Deltacards Editor:** make your own cards, artifacts, quests and enchantments with blocks, one power per tab, checked by the engine. Open it with **DCE** in the footer, or F8 (right-click **DCE** to turn the editor off). **Find a card** shows any game card as blocks to copy, and **Test my Card** plays your cards against a CPU.
- **Deltacards Editor:** artifacts and quests use a small sprite, like the game's (64×64). Quests use Deltacards' default meter with the quest's sprite.
- **Deltacards Editor:** **Show Advanced Mode** (Deltacards tab) adds Advanced mode, for writing cards in Deltacards Python. **Enable AI Compatibility** adds **Copy AI brief**: paste it to an AI with your idea, paste its code back and turn it into blocks. If something's wrong, **Copy this for the AI** tells it what to fix. Both are off until you turn them on.
- **Deltacards Editor: Help me.** Four short lessons in the editor that light up where to click: what's where, make your first card, test it in a match, and build one card from parts of three others. Each step can also do itself for you.
- **Deltacards Editor: Help me** also has two advanced lessons: make your own keyword (a rule you give to many cards), and make your own soul with a spell that belongs to it.
- **Deltacards Editor:** **Variables** has its own category in the block menu, with buttons to make one and ready blocks for the ones on your card.
- **Deltacards Editor:** five colour themes (🎨 at the top): Midnight, Undercards, Light, High contrast and Gray. The block menu is easier to read in all of them.
- **Deltacards Editor:** double-click the red **Delete** button to delete the card you have open (with an Undo). One click lets you pick several.
- **Deltacards Editor:** new blocks: when a turn ends, when a Program effect is paid, when Candy heals, take N less DMG, a random Magic, and four rules (keywords for your other monsters, paying Programs with HP, no card plays while…, working from the hand).
- **Test my Card:** the Deltacards Editor's **Test my Card** button opens the card test with the cards you ticked. The Card Spawner opens by itself and lists them, with **Add all to my hand**.
- **Test my Card:** while you play, the Deltacards Editor (in its own tab) lights up each of your blocks as it runs and lists them in a log.
- **Enchantments without a picture** now show on their slot. Pick the look on the Deltacards tab: a glow, a tint, a grey tile, an outline, stripes or nothing.
- **Card themes:** a Legendary or DETERMINATION monster you make in the Deltacards Editor can have its own theme, played when the card is, like the game's. Pick a sound or video under the card and drag a window over the part you want (up to 10 seconds). It plays in your own matches and follows the game's jingle setting. Share codes and deck codes don't carry it.
- **Card Gallery: themes.** Legendary and DETERMINATION monsters can have a theme there too. Add one under the card in Submit, or later with **♪** under your post in Browse. Every theme is listened to before it goes public. A card with a **♪** has one: click its art to hear it. It also plays in matches when that card is played. The gallery website has all of this too.
- **The Switch soul:** Alphys now gives its Royal Invention, Royal Switch.

### Changes
- **Boss matches flow better:** the page no longer freezes while a boss plans its turn, and the end of your turn shows right away. Damage, deaths, summons, draws and buffs each get a short moment instead of landing all at once. Buffs, debuffs, cost changes and poison now show Undercards' own arrows and numbers, Dusts show their card first, and spells glow as long as in the game. Long chains gradually speed up, like in Undercards. **Original Match Pacing** (Deltacards tab) turns the extra moments off. The same goes for matches you watch.
- **Matches start faster:** after your first boss or Deltacards match, the next ones are ready in about a second. Wizascript also gets a match ready while the boss list or a Deltacards game room is open.
- **Settings:** the **Miscellaneous** list moved to its own tab, right after General.
- **Card Gallery:** cards that were uploaded as pictures now have real text and stats, like every other card, so they can be searched and read.
- **Card Gallery (owner):** **Review → Edit cards** changes cards that are already in the gallery, one by one or many at once from a file.
- **Deltacards updates:** boss matches, Deltacards matches and the Deltacards Editor now run the same, newest version of the game's cards (Mid Season 125). New card updates arrive by themselves, without a Wizascript update.
- **Submit to Gallery** in the Deltacards Editor: shares a card with its blocks. The engine checks it, then the Card Gallery's Submit opens with the card and any of your cards it uses, as a set. Look it over there and press Upload.
- **Card Gallery: edit your posts.** Press **✎** under your own post in Browse, then click any part of the card and type right on it: name, cost, text, ATK, HP, rarity, soul or art. It works like sernon158's UC Editor. The edit is checked first. Until it's accepted the post stays as it is, and it keeps its votes.
- **Card Gallery: card text.** While you type, a bubble next to the card shows the marks for card names, underline, Switch text and colours, and names you could mark with one click. In Submit, **Edit card** changes a card the same way.
- **Card Gallery: search.** Find posts in Browse by card name, set name, card text, tribe or author.
- **Card Gallery (owner):** **Review → Post edits** shows each edit next to the card as it is now, to accept, adjust or refuse. It says when the card has block code to check.
- **Card Gallery (owner):** uploads with blocks have **▶ Try it**, a match with that post's cards. Once the engine takes them, tick what each card may be used for. It can be changed later in Edit cards.
- **Card Gallery (owner):** built cards in **Review → Boss pool** have the same three ticks. None ticked: only for the Wiza fight. Cards of posts their author deleted stay playable; take one down for good in **Edit cards**.
- **Boss Mode** is now **Legacy Boss Mode**, on the Deltacards tab. If you had it on, Enable Deltacards is turned on for you.
- **Boss Mode (card test):** the **Card Spawner** also has the cards you made in the Deltacards Editor (marked "yours", with your pictures). Click the empty search box to list them.
- **Boss Mode (card test):** cards made with the Deltacards Editor's new blocks play in the card test: Logic & lists, and More mechanics (stop / leave a loop, later, signals, card counters shown on the card, shared numbers, instead of being damaged / healed / drawing, "when … becomes true", lines the card says, cost changes, given powers, steal / take control, deck and board moves, tribe changes, transform keeping buffs, destroying artifacts).

### Fixes
- **Matches:** opening a boss or Deltacards match could end in "Disconnected" until you refreshed. That happened when the page loaded before Wizascript did. The match now starts anyway.
- **Matches:** the music no longer changes at your first click (often the mulligan).
- **Matches:** the **Spectate link** in the settings window now works for Deltacards and boss matches.
- **Watching a match:** **Return Home** next to the settings button, and no more Surrender.
- **Live boss matches:** their rows look like the game's: the same gaps, and the coloured line by the time.
- **Live boss matches:** their rows on the home page no longer blink when the list refreshes.
- **Live boss matches:** everything a watched match sends is checked before your page shows it.
- **Deltacards Editor:** the conditions of "After…" powers read as one line, like "it is yours, has Tribe SNAIL and cost = 1".
- **Card Gallery:** the **⚿** and **📱** buttons moved to the gallery's top row, so they no longer cover cards or buttons in a small window.
- **Card Gallery (owner):** "Undo my changes" and "Close" work again while you change a card.
- **Home page matches:** the name of a player with a two-colour soul (like Switch) is half and half again, whatever their level.
- **Deltacards decks:** your cards that another card adds or summons now come along in matches and deck codes.
- **Deck codes:** gallery cards in a code are only named, not copied, so loading one adds them to your cards.
- **Quests:** "Goal", "Reward" and "Quest" are underlined in custom cards' text and in Patch Maker, like in the game.
- **Custom enchantments:** the picture you upload now shows in matches.
- **Deltacards Editor:** spells keep their tribe (Chaos Weapon, Royal Invention…) when you copy one from **Find a card**.
- **Deltacards Editor:** you can delete all your cards. A new card is only saved once you change something, so a blank "My Monster" no longer turns up in your decks, crafting or matches.
- **Custom cards without text** no longer show their own code (like "card-1234") as their text.
- **Pictures of custom cards:** your browser now keeps the gallery cards' pictures, instead of downloading them again on every page and in every match. A picture stays even if its gallery post is deleted.
- **Deltacards Editor:** share codes no longer leave out big pictures, and a card you load from **Find a card** asks again for a picture that didn't arrive.
- **Boss Mode:** a download that doesn't arrive is asked for again for about 15 seconds before the match gives up.
- **Boss Mode:** pictures of custom cards show right away, and the console stays quiet about files that don't exist.
- **Gallery cards:** The SOUL works in decks against Wiza, and its upgraded SOULs are in: with only odd or only even costs in your deck, your SOUL is swapped for the artifact Frisk would give.
- **Boss Mode:** a card you made can have the same name as another card (the game's, a gallery card or another of yours). It used to be left out of the match.
- **Deltacards Editor:** share codes from other players are cleaned before they're added, so a card's name or text can't slip anything into the page.
- **Card Gallery:** "Program (2): …" and "Shock, Support and Magic: …" show their power icons, "Turn Start" / "Turn End" are underlined like "Turn start", and Switch SOUL spells have their two colours.
- **Card Gallery:** a picture that doesn't arrive is asked for again. After **Edit cards**, the page shows the new cards right away.
- **Gallery cards:** both halves of a Switch have their colours in decks and matches.
- **Watching boss matches:** a gap between the soul and the name on the home page.
- **Text boxes everywhere:** text you type in Wizascript's windows no longer turns invisible (light text on a white box). Every box is dark with light text unless a feature styles it itself.

## 1.9.2

### Changes
- **Boss Mode: watch other players' boss matches.** Live boss matches of Wizascript players show up on the home page, right above Story Mode. Click the player's banner to watch from their side, or the boss's to watch from the boss's side.
- **Boss Mode:** your boss matches can be watched too, if your account is linked (**Let Others Watch My Boss Matches** on the Boss Mode tab turns it off). You'll see "👁 N watching" while someone does.
- **Boss Mode:** matches now show your real LV, avatar and banner (open your Profile once for the banner).
- **WZ Users:** the home page now says how many players with a linked Wizascript account are online ("Online 105 | WZ Users 24 | Games 22"). It refreshes every few minutes.
- **Boss Mode (gallery card test):** you no longer start with every gallery artifact. **+ Custom artifact** (next to + Custom card) adds any of them during the match; **Show UC Artifacts** lists the game's own too.
- **Boss Mode (gallery card test):** a **Card Spawner** (above + Custom card): search any card, change its cost, ATK and HP, and spawn it into your hand. Right-click its button to have it open by itself.
- **Usage Statistics:** after the ranked rework, players below Master play **Standard**. Standard games now count as **Unranked**; Ranked games count in their division as before.
- **Usage Statistics:** **All Time** now shows every division on its own, however few players (no merging, nothing hidden). The other time ranges work as before.
- **Card Gallery (owner):** **Change…** on an upload edits its name, text, picture, stats, rarity or soul before approving. The author gets a note saying what changed.
- **Card Gallery (Review → Log):** rejected and removed posts have **What it was**: their author, names, stats and text.

### Fixes
- **Card History:** old versions of Switch cards (Mister Ruckus, Glitch, Spider Flower, Martlet and others) showed raw code like `{{SWITCH_RIGHT:1|…}}` in their text. Both halves now show with their highlight.
- **Boss Mode:** bosses show **LV 999** instead of LV 1.
- **Boss Mode:** now works in the Undercards app (the game engine loads from Cloudflare's CDN).
- **Boss Mode:** more space between **Play again** and **Return Home** on the result screen.

## 1.9.1

### Changes
- **Card Gallery:** right-click a card in Browse for **Share card** (and **Share set**). The link shows the card as a picture when pasted in Discord, and opens it on the Card Gallery website.
- **Boss Mode:** the bosses are now on the **Play** page too: click the Wizascript button above Ranked. (The Boss Mode tab still works.)

### Fixes
- **Boss Mode:** decks with artifacts whose rarity changed in a recent season (like Seedlings) could no longer start a match ("A deck requires one Legendary Artifact or two non-Legendary Artifacts"). Any deck the game accepts now works.

## 1.9.0

### Boss Mode (new plugin)
- Fight UC's old monthly bosses again: **Sans**, **Toriel**, **Asgore**, **Jevil**, **Omega Flowey** and **Muffet**, each on **Normal** or **Bad Time**.
- The **Boss Mode** tab: pick a **Play deck** (any full deck of yours), click a boss's name to read its soul passive, then press **Normal** or **Bad Time**.
- The match loads on its own page with a progress bar. Press **Play** once it's ready. The first time downloads the game engine (about 30 MB); after that it's cached.
- Matches run in your browser on the [Deltacards](https://github.com/rashidsh/deltacards) engine (GPL-3.0). Nothing is sent to Undercards, and they never count for quests, Elo or rewards.
- Cards Deltacards doesn't have yet (Beta 123: 20 new cards, 25 updated ones) work in Boss Mode matches, and so do the newest quests (The Dragon, the four Prophecy Murals), The Final Tragedy, Gerson's Hammer and Purple Tile.
- **Smarter bosses:** every boss now plays closer to UC's own CPUs. Expect a brief pause while the boss thinks (I'm good at coding I swear).
  - **Lobotomize CPUs** (Boss Mode tab, off by default) puts bosses back on Deltacards' original random AI.

### Community suggestions
- **Usage Statistics:** your History's first page now shows Wizascript's games too (Elo, opponent colours), mixed in with the site's own rows. **History: Wizascript Games on Page 1** turns it off.
- **Card Tracker:** a tracker's picture can step through several cards as you click. New built-in **Lost Souls** preset (Alphys, Papyrus, Undyne, Toriel, Asgore, Sans). In **Custom Tracker**, pick more than one card to make your own.
- **Card Gallery:** card text reads like Patch Maker's: Switch text in blue and red, stats like +1/+1 coloured, tribes underlined, and names of the post's other cards (like an enchantment its cards use) highlighted. Quests and artifacts are underlined, cards blue, never both. Monsters show their power icons (Haste, Taunt, KR...) read from their text.
- **Card Gallery (website):** on phones and touch screens the lists scroll instead of using pages, so large posts are never cut off.
- **Tier List Maker:** a **Skins** tab with every card skin, and **Owned only** for yours. Skins can also be dragged in straight from the Card Skins pages.
- **Miscellaneous:** **Click here to Bog**.

### Other
- Wizascript now starts as the page begins loading (so Boss Mode can set up its match). The rest of Wizascript still waits for the page, as before.
- UC TV and Flowery Mode treat a Boss Mode match as your own match, not spectating.

## 1.8.3

### Usage Statistics
- **My Stats** tab, next to **Community**, for your own games:
  - **Overview:** your record, current and best streaks, your sessions (games played close together) and how you do against each opponent soul.
  - **Decks:** your decks, grouped automatically. Each deck shows its artifacts first, then each version's record and what changed (cards and artifacts), and how its cards compare with what others play in your division (staples, rare picks, off-meta). Click a deck's name to rename it; names stay on your device.
  - **Cards:** your win rate with each card next to the community's.
- **Alts:** Profile, History, the Elo Graph and My Stats now have an account picker, so you can see each account you play on. They start on the account you're logged in to.
- **Monsters** and **Spells** replace the Cards view. Spells has a filter by soul: each soul's own spells, ranked by how many of that soul's decks play them.
- Cards show the game's rarity icon next to their name, and soul spells are named in their soul's colour.
- **Soul + Artifact** view: which artifacts are played with each soul, and how they do, with a gap between souls.
- **This Week** shows how each card changed since the week before (▲ ▼, or "new"), with a **Rising** sort.
- The window says how many players' games the statistics come from this month.
- **Keybind:** Primary + I opens and closes the window (change it under Keybinds).
- **Preview:** the opt-in prompt can preview the window, your Profile or your History with sample data, without turning anything on.
- If Usage Statistics is off, a small reminder appears every 20 PvP games, with **Preview** and **Don't ask again**. The count stays on your device.
- **Count each player once** is now on by default, so one player's many games with one deck don't skew the numbers. Turn it off under **Advanced** to see every game counted.
- **True Hub+** works like the divisions: it shows everything once at least 3 different players have played there.
- Removed the **ID** sort and searching by ID number.

### Fixes
- An artifact the game no longer offers showed only as its number (like "#11"). It now shows its name.

## 1.8.2

### Flowery Mode
- Flowery can now react when a ranked loss **drops you a division** (and, later, when a win moves you up). The lines for it come with Flowery's line list, so they can be added without an update.

### Changes
- **Usage Statistics shows a lot more:** every card and artifact played in a division is shown once at least 3 different players have played there (before, each card needed 3 players of its own, which hid almost everything). Divisions with fewer players are still merged with the next one, and below 3 players only the number of games is shown.

### Fixes
- **Card Gallery:** the **↻** refresh button in Browse sat under the ⚿ / 📱 buttons and couldn't be clicked. It's now next to the page arrows (Card Maker and the gallery website).

## 1.8.1

### Fixes
- **Usage Statistics:** **All Time** is greyed out until the first season is over (1 December). With a single season it only repeated This Season, and it could show a lone player's cards from before the 3-player rule applied everywhere.

## 1.8.0

### New: Usage Statistics
An **opt-in** plugin: share your PvP games, and see which cards, artifacts and souls everyone plays. Turn it on in the **Plugins** list; it asks once more before anything is sent, and it needs your Undercards account linked (Wizascript tab → **Undercards Account**).
- Each of your PvP games sends your soul, the result, your division and Elo, your opponent's soul, and your **starting deck and artifacts**. CPU games are never sent. Your opponent's **name stays on your device** (your History shows it there).
- **📊** in the footer opens the statistics: cards, artifacts and souls by time range (Today, This Week, This Season, All Time) and division (including True Hub+, games started at 1820+ Elo). Search, sort, and an **Advanced** view.
- No one's deck is ever shown: only totals, and a division is only shown once at least 3 different players have played in it (a division with too few players is merged with the next one).
- Your **Profile** shows your stats per division, earlier seasons, and an **Elo Graph** you can move and resize.
- Your **History** shows every PvP game this season, 20 a page (the mouse wheel turns pages).
- **Download My Data** saves everything the Wizascript server keeps about you; **Delete My Data** removes everything you've sent.

### Privacy
- A **privacy notice** says what Wizascript keeps (linking, the Card Gallery, Usage Statistics), why, for how long, and how to see or delete it: [legal/PRIVACY.md](https://github.com/theWiza2341/Wizascript/blob/main/legal/PRIVACY.md). Links to it are in the Usage Statistics prompt, the Undercards Account dialog, and the gallery's Link and Submit screens.
- The server now deletes old data by itself: Usage Statistics games 12 months after your last game (or 30 days after you unlink every device), and post notes' messages 12 months after they close.

### Card Gallery
- **Review on phones:** on a narrow screen (the gallery website on a phone), Review's menu sits on top as a row of buttons instead of squeezing the page.

## 1.7.4

### Card Gallery: notes
The gallery staff can now write to you about one of your posts, and you can answer, right in the gallery (Card Maker or the website).
- A **✉** on your post in Browse, and **Notes** at the top of the gallery, open the conversation. Text only, no links.
- When you come back and there's a new message, a popup tells you; click it to open the note.
- If an upload isn't approved, the reason now arrives as a note, so you can ask about it.
- Either side can close a note when it's settled. It also closes when the post is approved, or when you cancel, withdraw or delete it.

### Changes
- **Link a Mobile Account:** the new **📱** button at the bottom left of the Card Gallery (in Card Maker and on the gallery website). On a linked device, **Generate a code**; on your phone or another browser, **Redeem a code** to link the same account, no void needed. If you have a gallery key, the code brings it along too. (Also in Wizascript tab → **Undercards Account**.)
- **Redeem Key** moved from the Card Maker tab to a **⚿** button at the bottom left of the Card Gallery, like on the gallery website.
- If you change your Undercards name, Wizascript unlinks the old name. Link again under the new one.

### Fixes
- **Downloads without Tampermonkey's request function:** True Hub Bridge's deck list had no fallback, and the fallbacks elsewhere (Card History, the Card Gallery, Flowery Mode) sent headers that GitHub refuses from a web page. Every request now goes one shared way that works either way. Thanks, feildmaster.

## 1.7.3

### Card Gallery
- **Take back your own posts:** in Browse, **Cancel** an upload that's still waiting, or **Delete** one of yours from the gallery (its votes go with it). Contest entries still use **Withdraw** in the Contest tab.
- **Guidelines** on Submit: what gets accepted into the gallery. Hide them once you know them; **Guidelines** brings them back.
- **feildmaster's Export files:** **Add files…** in Submit now takes the `.json` file from his editor's new Export, with the cards' real names, text and art (not just a picture).

### Fixes
- **Artifact pictures were unreadable:** an artifact added as a picture (e.g. from UC Editor's group download) was squeezed into one card's space. It's now redrawn card-shaped with its text rewrapped: one card's space for short text, two for long. Posts already in the gallery are fixed too.

## 1.7.2

### New
- **Card Gallery website:** the Card Gallery now has its own page, for friends without Wizascript: https://thewiza2341.github.io/Wizascript-Gallery/. It's the same gallery (same posts, votes and contests). With Wizascript installed, **Read from this editor** works there too.

### Changes
- **Card Maker:** removed the hotfix for feildmaster's editor. His editor now starts inside the Card Maker on its own (thanks, feildmaster!), so the setting and its note are gone.

## 1.7.1

### Fixes
- **Card Gallery:** fixed "Gallery server unreachable" for everyone after 1.7.0. Tampermonkey wasn't letting Wizascript talk to the gallery server.

## 1.7.0

### New: Card Maker
Make your own custom cards without leaving Undercards, and keep chatting while you do. Turn it on in the **Plugins** list.
- Click the new **Pack** button in the footer, left of Friends, or press **Primary + K** (Ctrl+K by default), to show or hide the Card Maker window. Move it by its title bar, resize it from any edge, or fill the screen with **□**. Chat windows stay on top of it, even when it fills the screen.
- **_** shrinks it to its title bar and keeps the editor open. **×** closes the editor completely, so nothing keeps running in the background; the editors save your work as you go, so it's still there when you open it again.
- It shows one of the community card editors: **feildmaster's Template Editor** (the default) or **UC Editor** by sernon158. Pick one in the window's title bar or on the Card Maker tab. Thanks to both of them for letting Wizascript show their editors.
- The editors are their authors' own sites, loaded as they are. Cards you make in the Card Maker are saved separately from the same editor opened on its own site. **↗** opens the editor's site in a new tab.
- If feildmaster's editor stays black inside the Card Maker, a note in the window offers a **hotfix** (also on the Card Maker tab). It's a stopgap until his editor is updated.

### New: Card Gallery
Share the cards you make. It's part of the Card Maker: use **Browse** and **Submit** in its title bar (**Editor** takes you back).
- **Read from this editor** lists every group and card you've made in the editor that's open. Tick the ones to add, one by one or a whole group as a set. UC Editor group files (.uceditor) and PNG downloads can be added too.
- Link parts into sets (A, B, C…) of up to 15 cards and rename them. **Review upload** shows exactly what will be sent; **Upload to Gallery** sends it and confirms what went. First press **Link my account**: it types a one-time line into void (chat room 0) for you to send, which proves which Undercards account you are. Your posts show that name, and one vote counts per player. **Browse** shows the gallery in four lists (**Newest**, This Week, This Month, All Time), a page at a time, and **My posts** / **Liked** narrow any list: sets show only their name, likes and dislikes sit under each card or set, and hovering a card shows it bigger with who posted it and when. Turn pages with ‹ › at the bottom right, or the scroll wheel (**Gallery: Scroll Wheel Pages**).
- **Size** (Small / Medium / Large) zooms the cards. Large stretches them to the window's width.
- Cards use the game's DTM-Mono font and card frames, and long names and text shrink to fit, the way UC Editor does it (thanks to sernon158).
- Artifacts take the same space as a card (two cards' width when their text is very long), and enchantments get a plain outer frame.
- Uploads are reviewed before they appear: until then they show under **My posts** as awaiting approval, and as "not approved" (with the reason, on hover) if they're turned down. Posts that weren't approved can be deleted for good (**Delete** under the post). Likes and dislikes are saved as you go; you can change or take back a vote. **↻** (bottom left of Browse) loads the latest posts and votes. Your draft is kept between visits. Don't want it? Turn off **Card Gallery** on the Card Maker tab.
- **Undercards Account** (on the Wizascript tab): link Wizascript to your Undercards account once, for features that need to know who you are. The Card Gallery uses it, and you can link from there too.
- **Contest** (★ in the title bar): themed card-design contests. Read the theme, rules and deadline, then press **Enter cards** to enter up to 3 designs (a set counts as one). You can withdraw an entry before the deadline to free its slot. There's no voting: the organizers judge the entries, and the results and every entry stay in the contest archive. Entries join the gallery once the results are out.

### New: Flowery Mode
Flowery's voice lines, even when Flowery isn't on the board. Turn it on in the **Plugins** list.
- In matches and while spectating, Flowery reacts now and then to some cards being played or cast, some attacks and a few other moments, including Flowery's normal interactions. There are lines in a few places around the site too. Part of the fun is finding out where.
- **Frequency** (on the Flowery Mode tab) sets how often: Normal is about 1-2 lines a match, and it goes up and down from there. **Opponent's Cards**, **While Spectating** and **Win/Loss Lines** turn those parts off, and **Every :Glue:** says "glue" for every Glue emote.
- Lines follow the game's sound volume. With Flowery on the board, the game's own lines play as usual and nothing doubles up.
- New lines and places can be added without a Wizascript update.
- **Advanced Settings** (on the Flowery Mode tab) lets you set the exact chance of each line yourself, with each one's default shown and **Restore Defaults** to undo.
- **Flowery Gold Icon:** your gold icon at the top of the page becomes a spinning Flowery coin.

## 1.6.2

### Improvements
- **Controller Support:** while it's switched off, it no longer adds anything to the page or keeps running in the background. Before, its cursor and other parts were still loaded on every page even when turned off.

### Fixes
- **Notepad:** using undo or redo after erasing no longer wipes the whole drawing. Before, the drawing on that layer was lost for good, because the blank result was saved.
- **Card History:** old versions now show cards and artifacts by the names they had at the time, and link to the right one even if it has been renamed since. For example, Soulless Kris's first versions say "Outbreak" instead of "Dark Fountain", and "Blue Flower" in old text links to Blue Rose (its name today) instead of the newer card Blue.
- **Card History:** versions of a card with no effect now show an empty text box, like the game, instead of "N/A". Old keyword lists like "Enter and Death:" now style both keywords.

## 1.6.1

### Fixes
- **UnderScript 0.65 support:** UnderScript now pages plugin tabs with its own ◀ ▶ arrows, so Wizascript no longer adds a second set on top. The first tab is still called **General**. On older UnderScript versions, Wizascript's own arrows are used as before.
- **Controller Support:** L1/R1 and the d-pad work with UnderScript 0.65's tab arrows too.
- **Cosmetic Wishlist:** Common avatars can no longer be pinned, since everyone already has them (free emotes were already blocked).
- **Cosmetic Wishlist:** things you already own can't be pinned either. Right-clicking one shows **Already Owned** instead of Add to Wishlist. Wizascript knows you own something once the Cosmetics Shop has shown it as owned, and always knows your own avatar and profile skin in your matches.
- Wizascript's pop-up buttons use UnderScript 0.65's new button format, and still work on older versions.

## 1.6.0

### New: Tier List Maker
Make your own tier lists right inside Undercards, using the game's current cards, so they never go out of date. Turn it on in the **Plugins** list.
- Press **Primary + L** (Ctrl+L by default) on any page, even during matches, to show or hide the window. Move it by its title bar, resize it from any edge, or fill the screen with **□**.
- Drag cards, souls, artifacts and your own text labels into tiers. Find cards with the same rarity, type and set icons as the Crafting page, or by name.
- On Crafting and Decks, you can drag a card straight from the page into your list.
- With **Card Tags** on, the card search also finds your tags. Type "wincon" to see every card you've tagged Wincon.
- Rename, recolour, reorder, add or delete tiers. Undo with **↶**.
- Keep as many lists as you like with **Lists ▾**, and swap them with friends using **Share…** and **Import…** codes.
- Rest the mouse on a card to see it in full.
- **Controller support:** with Controller Support on, Primary + Touchpad opens it and the d-pad moves around the whole window. ✕ picks a card up and puts it down, △ sends it straight to a tier, □ jumps between the tiers and the item panel, and ○ cancels (including in its menus, like the Lists menu). Primary + □ fills the screen and back. The window can be moved and resized with the controller cursor too. All of these can be changed in the Controller Support tab.
- Its own settings tab: card size, window opacity, names on tiles, preview delay, whether ranked items are greyed out or hidden in the panel, dragging from Crafting/Decks, and turning it off during your own matches.

### New: Cosmetic Wishlist
Pin the avatars, emotes and profile skins you want, and Wizascript tells you when the Cosmetics Shop has them. Turn it on in the **Miscellaneous** list.
- **Right-click** an avatar, emote or profile skin (in chat, in matches, or in the Cosmetics Shop) and choose **Add to Wishlist**. Right-click it again to remove it. With Controller Support on, point the cursor at it and press △, then ✕.
- When something you pinned is in the shop, a message pops up with its price (and any sale) and a **Take me there!** button that opens the shop with that item highlighted. Pinned items are outlined with a ★ in the shop.
- The shop is checked once after each daily and weekly refresh, in the background, never during a match. You can change how often, or check only when you visit the shop yourself.
- Things you buy leave your wishlist by themselves. Free cosmetics can't be pinned, since everyone already has them.
- Its own tab lists everything you've pinned, with when it was last in the shop, a **×** to remove each one, and **Check Shop Now**.

### New: Card History
See how any card or artifact used to look. Turn it on in the **Miscellaneous** list.
- On **Crafting** or **Decks**, **middle-click** a card to see every earlier version of it, drawn as real cards: old cost, stats, rarity, text, tribes and powers, with the version number in the corner. Today's card is last.
- On **Artifacts**, middle-click an artifact to see its versions as a list, with rarity and text.
- A **\*** marks anything that isn't certain or has a note. Hover the version number to read it.
- The histories come from the Undercards wikis, the official patch notes and feildmaster's Card-Tracker, and update by themselves after each patch, with no Wizascript update needed.
- Something look wrong? **Right-click** that version and choose **Report as Bugged/Inaccurate** (⚑). **My Reports** in the history window has a **Send** button that opens the chat with your report typed in: just press Enter. Versions several players have reported show a **⚠**.
- **Controller:** point the cursor at a card and press **Primary + ✕** (the new **Middle Click** binding in the Controller Support tab) to open its history. **△** on a version reports it.

### New: Report a Bug
**Report a Bug** in Wizascript's General tab opens the chat with a bug report started. Describe the problem and press Enter. Reports are collected automatically, so there's nothing else to do.

### Fixes
- Controller Support: the default Concede button ("−") no longer briefly opens UnderScript's menu outside a match.
- Controller Support: double-tapping the Channel Guide button no longer opens Wizascript Settings (only double-tapping Primary does).
- Controller Support: holding Controller Primary no longer also triggers an In-Game Input on the same button. Combos and In-Game Inputs can now share a button (like Toggle Tier List on Primary + Touchpad, and End Turn on Touchpad).
- The Notepad and Card Tracker's trackers can no longer be dragged off the screen, where their close button couldn't be reached. Ones already off-screen come back into view, and they stay in view if you make the browser window smaller.

## 1.5.0

Wizascript is now listed in UnderScript's plugin directory, so this update is all about making it easy to understand without a readme.

### Settings overhaul
- New **General** tab (the first tab in Wizascript's settings) with a **Plugins** list and a **Miscellaneous** list. Every feature now has its own on/off switch, with a short description when you hover it.
- Each enabled plugin gets its **own settings tab**. Plugins you haven't turned on don't show any settings at all.
- **Keybinds** only appear once you enable a plugin that uses them, and only list the shortcuts for plugins you actually have on, in a section per plugin.
- **Controller Support** has its own tab for controller bindings, split into Setup, General, a section per plugin, and In-Game Inputs, and likewise only lists actions for plugins you have on.
- Notepad and Card Tags are listed under Miscellaneous; Controller Support is now listed with the other plugins.
- Tab names are never cut off. When there are more tabs than fit, they're split into pages, and **◀ ▶ arrows** at the right end of the tab row flip between them.
- New **Changelog** button (you're reading it), and a one-time popup after each update.

### New
- **How-to guides**: every plugin now explains itself: which pages it works on, what it does, and its inputs (like right-clicking cards for Card Tags). Find it at the bottom of the plugin's settings tab, or click the **?** next to any plugin in the Plugins / Miscellaneous lists, even before turning it on. Keyboard shortcuts are shown with your current keys.
- **Back up & restore settings**: save all your Wizascript settings and data (toggles, keybinds, controller bindings, Card Tracker presets, Card Tags, Notepad) as one code or file from the General tab, and restore it on another browser or after reinstalling.
- **Share Card Tags**: in Manage Tags, share some or all of your tags (with the cards they're on) as a code, or import a friend's. Imported tags merge into yours by name and never remove anything.
- **Keybind warnings**: the Keybinds tab warns when a shortcut clashes with another shortcut, with your Primary key, or with UnderScript's Space-to-end-turn hotkey. The Controller Support tab does the same for controller bindings: two actions on one button, an In-Game Input on a combo's button or on a button that already clicks/goes back/navigates, and Controller Primary or the Channel Guide on a button they'd block.
- **Controller: L1/R1 switch tabs in Settings**: sidebar categories, or the open plugin's own tabs.
- Added Logo to main settings tab.

### Changes
- **Deck Tracker is now called Card Tracker**, to better describe what it does. Your trackers, presets and settings carry over.
- New installs start with every plugin switched off. If you were already using Wizascript, the plugins you had on stay on.
- Notepad has a new **Open Notepad on Page Load** setting, shown right under Notepad once it's enabled. The Toggle Notepad shortcut now opens/closes the notepad for the current page without switching the plugin off.
- UC TV's filter settings are disabled (greyed out) while match filtering is turned off.
- UC TV no longer prints its settings to the browser console on every page load unless debug logging is on.
- The separate "Enable debug logging" options on Patch Maker, True Hub Bridge, Card Tracker and UC TV are now one **Debug logging** option at the bottom of the General tab. If you had any of them on, it stays on.

### Fixes
- Controller Support: the d-pad works in the settings' **Plugins** section again (UnderScript 0.64 changed how plugin settings are laid out). A plugin's tabs are now one row you move along with left/right, including the ◀ ▶ arrows. Moving up from a setting returns to the tab you're on.
- Controller Support: binding ✕ or the d-pad now works when you clicked the binding box with the mouse or cursor (before, the press moved the settings sidebar instead of being recorded).

# gallery-boss (boss branch)

Card Gallery cards made into working cards for Boss Mode's secret Gallery fight. Wizascript reads `cards.py` and `pool.json` from the `boss` branch when that fight starts, or when a player's Deltacards deck has one of these cards (their pictures come from `art.json`); nothing here changes the gallery itself.

- `cards.py`: the cards, as Deltacards content. Each one is a gallery card (its name, stats, art and the author's text), with the effect written from that text.
  - `IDS`: the gallery's `<post>:<card>` → card id. `ARTIFACTS`: the same for artifacts and quests. `ENCHANTMENTS`: enchantments. `QUESTS`: card → the quest it starts. `NOTES`: where a text had to be read one way. `SOULS`: a soul that comes with the cards (Switch): its key, name and colours. `ALSO`: built because a ticked card needs it, though it isn't ticked itself.
  - The block at the top marked "shared engine pieces" (a turn ends, Program paid, takes N less DMG, keywords lent to allies…) is the same as items 27 and 28 of Wizascript's `boss-mode/py/wz_ir_ext.py` (also `blocks/tools/wz_ir_ext.py` on the `blocks` branch). Change them together.
  - Ids are `7_100_001`… and never reused (7_100_900+ belongs to the boss itself in Wizascript).
- `pool.json`: the registry of what's built. Each entry has a fingerprint of the gallery card (`sig`); Wizascript's Review → Boss pool uses it to show **built**, **changed** (the card was edited, so it gets built again) or **not built**.
  - `deck: true` cards can be drawn into the boss's deck, at `copies` copies (Legendary/DT 1, Epic 2, others 3). `quest` = the quest that card starts.
  - Artifacts: `boss: true` = one the boss can start with (tagged, not a token); `questOf` = the cards a quest belongs to. Tokens and enchantments are only used by other cards.
  - `pic`: the picture's name on the gallery when it was replaced (`11m-0-5873334477d1`). `soul`: an entry that is a soul.
- `view.json`: what those cards look like (name, text, stats, tribes, powers, art). Wizascript 1.10.0's Deltacards Decks shows them on the Decks, Crafting and Artifacts pages from this file. Made by `view.py`; **run it after every `build.py`**, or new cards won't show up there.
  - `ownTribes`: a tribe the author made up, with its icon (shown on the deck pages). `theme`: see `themes/`.
- `themes/`: themes that aren't on a gallery post (AFTERLIFE Flowey's Specimens), listed in `themes/index.json`. `told: true` = the match itself says when it plays (`_theme()` in `cards.py`), and playing that card is quiet. At most 10 seconds, Ogg Opus. Needs Wizascript 1.10.1. Themes players add in the gallery are on the `sounds` branch.
- `art.json`: all their pictures in one file (about 2.2 MB), also made by `view.py`. A picture is copied from the gallery once and then stays here, so a card keeps it if its post is deleted. If an author changes a picture, delete that key (or the whole file) and run `view.py` again. `view.json`'s `art` stamp changes with it, which is how browsers know to download it again.
- `view.py`: `python3 view.py <Deltacards checkout with the game's AllCards.json>`.
- `build.py`: makes `pool.json` from `cards.py` and an exported list (`python3 build.py gallery-boss-pool-<date>.json pool.json`), and reports what's tagged but not built, and posts that left the gallery.
- `test/`: `python3.14 run.py <this folder>` checks every card (`scenarios.py`: batches 1 to 3, `scen4a.py` and `scen4b.py`: batch 4, `scen5.py`: batch 5, `scen6.py`: batch 6), `run_blocks.py` does the same with their block versions, and `compare_blocks.py` plays the same random games with both (`RICH=1`: 10 G at every step, `FOCUS=1cc:1,1cg:0`: only these cards); `fight-runner.mjs fight.py` checks the boss's deck builder, artifacts and Balance with Wizascript's `py/gallery.py`.

**Random effects never make TOKEN cards** (`NON_TOKEN` in every `DISCOVER`), unless the card says so or asks for a tribe that is made of tokens. DETERMINATION cards can come up.

**White Mage's "cards that heal"** are the names in `_HEALS` (`cards.py`): add new cards that heal there by hand.

**Every card has a block version** on the `blocks` branch (made by its Action after an upload here). A card the converter can't follow needs one written by hand in `blocks/tools/ports.py`.

**Adding cards:** tick them in Review → Boss pool, press Download list, and hand the file to Claude together with this folder (or point Claude at it on the branch). Claude builds only the new and changed ones, tests them, and hands back this folder to upload here. A broken `cards.py` here breaks the fight for everyone, so only upload tested folders.

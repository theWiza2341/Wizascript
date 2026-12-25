# blocks (blocks branch)

Card code as **blocks** (Deltacards custom-content packs), kept here instead of inside the DC Editor userscript. The editor reads `index.json` and the packs it lists from this branch:

- sets marked `"layer": true` hold cards the engine has no code for. The editor loads them into its engine when it starts.
- the card library shows every card's blocks straight from here (no translating in the browser).
- if the branch can't be reached, the editor falls back to the engine's own code. The story/event pieces then have no code, and a few rewritten ("ported") cards can't be shown as blocks.

Nothing here is Python: packs are data, so they're safe to load and share (multiplayer will only allow block cards).

## What's here

| Folder | What | How it's made |
|---|---|---|
| `vanilla/` | The game's own cards, artifacts, quests and enchantments (each `"replaces"` its card id) | `tools/export.py` |
| `events/` | Story, Mad Dummy, Spears and The Knight pieces (no engine code upstream) | `tools/export.py` (from `tools/events.py`) |
| `gallery/` | Card Gallery cards built for Boss Mode (boss branch `gallery-boss/cards.py`), as new cards. Art comes from the gallery branch | `tools/export.py --gallery` |
| `custom/` | Hand-made cards from the DC Editor (created the first time you add some) | `tools/add_pack.py` |
| `index.json` | The list the editor reads: sets, packs (with a hash, so changed packs are downloaded again), each card's key and stats | `tools/build_index.py` (made by the others too) |
| `source/` | The card dump (`uc-live-*.json`, newest file wins) and `engine.txt` (the Deltacards commit) the export uses | you |
| `inbox/` | Drop DC Editor exports here (see below) | you |
| `tools/` | The exporter and the block translator (the same code the editor runs) | |

Each generated set has `report.md`: what converted, what didn't and why, and what changed since the last export. Changed cards marked "from Python" are worth a play-test.

## Adding blocks

**Hand-made cards (any time):** in the DC Editor, open Classic mode → Export → **Export editor backup** (brings pictures) or **Export content pack**. Upload that file into `blocks/inbox/`. The Action moves its cards into `custom/` and updates the index. Exporting the same pack again replaces it.

**A game patch (monthly / mid-month):**
1. Run `uc-live-dump.js` on undercards.net/Crafting and upload the `uc-live-YYYY-MM-DD.json` into `blocks/source/`.
2. If Deltacards changed too (a new PR or merge), put its commit in `blocks/source/engine.txt`, and the same commit in the editor's `DC_SHA`.

The Action exports everything again. Check each set's `report.md` against the patch notes.

**New Card Gallery cards** (after `gallery-boss/cards.py` changes on the boss branch): upload the boss branch **first**, then run the Action again (Actions → Blocks branch → Run workflow), or upload anything to `blocks/source/`. Gallery cards that don't convert yet are listed in `gallery/report.md`; they stay Boss Mode-only (Python) until they get a block version.

**A new set:** make a folder here with a `set.json` (`{"title": "…", "tag": "…", "order": 50, "layer": true}`; `tag` is the short label the library shows), put packs in it, and rebuild the index.

### Without the Action

```
python3.14 blocks/tools/export.py --dc <deltacards checkout> --live blocks/source/uc-live-….json --out blocks --gallery <gallery-boss/cards.py>
python3 blocks/tools/add_pack.py <exported file> [--set custom]
python3 blocks/tools/build_index.py blocks
```

`export.py` and the editor need Python 3.14 and nothing else; `add_pack.py` and `build_index.py` run on any Python 3.

## The Action (`.github/workflows/blocks.yml`)

It runs on pushes to this branch that touch `source/`, `tools/`, `inbox/`, `custom/` or a `set.json`. It needs Settings → Actions → General → Workflow permissions: **Read and write**. For the **Run workflow** button, the same file must also be on `main` (GitHub only shows it for workflows on the default branch). The Action commits only to this branch.

## Checks behind every export

- Each card's blocks must compile to exactly the card's own program. Cards whose engine code is Python are compared with their hand-written block version (`tools/ports.py`), itself checked in seeded games.
- Every set must load over the engine in order (vanilla, events, gallery…). A set that doesn't is flagged in its `report.md`.

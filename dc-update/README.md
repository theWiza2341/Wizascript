# Deltacards updates

Updates to [rashidsh/deltacards](https://github.com/rashidsh/deltacards) (GPL-3.0) that aren't merged there yet. Wizascript loads rashidsh's engine and puts the files of this branch over it. This branch is never merged into `main`.

## Add an update

1. Make a folder on your computer named with the date first, like `2027-01-06 Season 126`.
2. Put your changed files in it, in the same folders as in Deltacards: `2027-01-06 Season 126/deltacards/content/cards/...`. Only the files you changed.
3. On GitHub, open this branch → `dc-update` → `updates` → Add file → Upload files, and drag the whole folder in.

About a minute later the Action has stacked everything and `REPORT.md` says ✅ or ❌. With ❌ nothing changes for players until it's fixed.

**Changing a file again later?** Start from its newest version in `current/`, not from Deltacards. Folders stack by name: the newest one's version of a file is used, and older updates stay for everything else.

**Removing a card on purpose?** Add a `removed.txt` to the update with the class names (or file paths) that go away, one per line. The same file is for undoing an earlier change on purpose.

## Once rashidsh merged an update

Delete its folder in `updates/`. The Action then moves to his newest commit. With no folders left, the engine comes straight from his repo at that commit. `REPORT.md` also says when everything in a folder is in Deltacards.

**Keep the branch when it's empty.** Without the branch, Wizascript uses the Deltacards commit built into the script (`BUILT_IN` in `packages/deltacards/engine.js`), which may be older.

## Files

- `updates/`: the updates, one folder each. The only thing to change by hand.
- `base.txt` (optional): a Deltacards commit to stay on, instead of the newest.
- `bundle.json`, `REPORT.md`, `current/`: written by the Action.

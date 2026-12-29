# Deltacards updates

Updates to [rashidsh/deltacards](https://github.com/rashidsh/deltacards) (GPL-3.0) that aren't merged there yet. Wizascript loads the engine from here: rashidsh's files with ours over them. This branch is never merged into `main`.

## Add an update

1. Make a folder on your computer named with the date first, like `2027-01-06 Season 126`.
2. Put your changed files in it, in the same folders as in Deltacards: `2027-01-06 Season 126/deltacards/content/cards/...`. Only the files you changed.
3. On GitHub, open this branch → `dc-update` → `updates` → Add file → Upload files, and drag the whole folder in.

About a minute later the Action has stacked everything and `REPORT.md` says ✅ or ❌. With ❌ nothing changes for players until it's fixed.

**Changing a file again later?** Start from its newest version in `current/`, not from Deltacards. Folders stack by name: the newest one's version of a file is used, and older updates stay for everything else.

**Removing a card on purpose?** Add a `removed.txt` to the update with the class names (or file paths) that go away, one per line. The same file is for undoing an earlier change on purpose.

## Once rashidsh merged an update

Delete its folder in `updates/`. The Action then moves to his newest commit. With no folders left, players get his engine as it is at that commit. `REPORT.md` also says when everything in a folder is in Deltacards.

**Keep the branch when it's empty.** Without the branch, Wizascript uses the Deltacards commit built into the script (`BUILT_IN` in `packages/deltacards/engine.js`), which may be older.

## Files

- `updates/`: the updates, one folder each. The only thing to change by hand.
- `base.txt` (optional): a Deltacards commit to stay on, instead of the newest.
- `engine.json`: what Wizascript loads, the whole engine in one download. Written by the Action, like the rest:
- `bundle.json`: only our files. The Action reads it back, and Wizascript uses it if `engine.json` is missing.
- `REPORT.md`, `current/`, `LICENSE` (Deltacards' own).

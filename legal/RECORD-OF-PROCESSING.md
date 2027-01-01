# Record of processing (GDPR art. 30)

Last updated: 2026-12-31 (Wizascript 1.10.2, server 1.36.0). Kept with the code so it changes with it. The public notice is [PRIVACY.md](PRIVACY.md).

**Controller:** the Wizascript maintainer, an individual hobby project (contact in PRIVACY.md). No employees. No EU establishment.

**Systems:** the Wizascript userscript; the Wizascript server (Cloudflare Worker + D1 database, `wizascript-gallery-worker`, private repo); the public `gallery` branch (and the `themes/` folder of the `sounds` branch) of `theWiza2341/Wizascript` on GitHub; the gallery website (GitHub Pages, no server-side code).

## Processing activities

### 1. Account linking

| | |
|---|---|
| Purpose | Tie a Wizascript install to an Undercards account, for the Card Gallery and Usage Statistics |
| People | Players who press Link |
| Data | Undercards name and numeric id; install id, secret hash, link times; which accounts linked on one install (voter groups); one-time link and device codes (hashed); a gallery key carried by a device code (AES-GCM, key derived from the code, which isn't stored) |
| Source | The player (the void line they send; their page's `selfId` / `selfUsername`) |
| Basis | Legitimate interest (6(1)(f)): providing the features the player asks for, and preventing one person voting as many |
| Recipients | Cloudflare (host); Discord (reading the void relay channel; nothing kept) |
| Retention | While linked. Device codes: deleted a day after expiry; carried key cleared on use or expiry. Voter-group rows: until removed on request (`/v1/admin/forget`) |
| Tables | `installs`, `install_accounts`, `accounts`, `link_shares` |

### 1b. WZ Users (Worker 1.19)

| | |
|---|---|
| Purpose | The "WZ Users" count on Undercards' home page: how many linked Wizascript players have the site open |
| People | Players with a linked account and Wizascript running |
| Data | Linked account name and the time it was last seen (one row per account; no install, page, IP or history). Each browser pings about every 3 minutes (one tab); the row is rewritten at most every 2.5 minutes |
| Source | The player's browser (`POST /v1/presence` with its install credentials); unlinked installs and players without one only read the number |
| Basis | Legitimate interest (6(1)(f)): a public count of players using the tool; only the total is published |
| Recipients | Cloudflare (host). Published: the total only |
| Retention | Counted for 7 minutes after the last ping; the row is deleted by the cron 15 minutes after it. Also deleted by `/v1/admin/forget` |
| Tables | `presence` |

### 1c. Watching Boss Mode matches (Worker 1.20)

| | |
|---|---|
| Purpose | Letting other Wizascript players watch a Boss Mode match (a local match in the player's browser) live: a row on Wizascript players' home pages, and the match passed on to whoever watches |
| People | Players with a linked account who play a Boss Mode match with "Let Others Watch My Boss Matches" on (the default); people watching (no data kept about them) |
| Data | While the match runs: linked account name, the boss and mode, the deck's soul, LV, avatar and profile banner names, the start time, a hashed room token. The match's messages are passed on to viewers as they come and never stored. Viewers: only the number of open connections per side |
| Source | The player's browser (`POST /v1/watch/open` with its install credentials, then a WebSocket) |
| Basis | Legitimate interest (6(1)(f)): a feature the player can turn off (Boss Mode tab), shown only to Wizascript players |
| Recipients | Cloudflare (host, Durable Objects). Shown to Wizascript players: the home row (name, LV, avatar, banner, soul, boss, time) and the match itself |
| Retention | Deleted when the match ends: the row at once, the room 5 minutes later (after 3 hours at most, or 1 minute after the player leaves). Per account, the times of the last hour's matches are kept for an hour (rate limit) |
| Tables | None in D1: Durable Object storage only (`WatchRoom` `meta`, `WatchLobby` `state`) |

### 1c2. How many watch a match (Worker 1.34)

| | |
|---|---|
| Purpose | Showing a player how many Wizascript players watch their match, as a number |
| People | Wizascript players who watch one of Undercards' own matches; players with "Dynamic Spectators in your Matches" on (off by default) |
| Data | The match's number, watching or playing, and a truncated SHA-256 of the network address and the match's number (at most 4 connections each). No name, account or install id. Players are only sent the number |
| Source | The browser (`GET /v1/watch/eye`, a WebSocket) |
| Basis | Legitimate interest (6(1)(f)): an anonymous count |
| Recipients | Cloudflare (host, Durable Objects) |
| Retention | Only while the connection is open (it's the connection's own tag); never written to storage |
| Tables | None |

### 1d. Deltacards matches between two players (Worker 1.23, game rooms 1.24, timer 1.25, own cards and pictures 1.26, watching 1.27)

| | |
|---|---|
| Purpose | Letting two Wizascript players play a Deltacards match that runs in both their browsers: the server passes the moves on in one order and adds random numbers |
| People | Players with a linked account who create or join such a match; people watching one |
| Data | While the room or match is open: a hash of the room's password (its name is the host's account name), who was banned from it; both linked account names, LV, avatar and profile banner names, both decks (card and artifact ids, plus the definitions and blocks of the players' own cards in them; no themes), those cards' pictures (PNG, JPEG, GIF or WebP, 1.5 MB per player at most), the moves and when each was made (with a turn that ran out: whether the player touched the page during it, yes or no; and the moment they're back; nothing about what they did), a hashed room token per player, the start time, whether others can watch. While it's watched: the match's messages, passed on as they come and never stored; per viewer an open connection, the side they watch and, if they have a linked account, its name (in a signed ticket valid for a short time, and on the connection), to ask the watched player's browser if they're a friend. The friends list itself stays on the player's device (`localStorage` `wzDuel.friends`); the server only gets yes or no. Since Worker 1.32: the list of gallery cards random effects may make for each player (all of them except the ones on their Blacklist; the Blacklist itself is only kept in the browser, except while searching for a random opponent, 1e) |
| Source | The players' browsers (`POST /v1/duel/open`, `/v1/duel/join` with their install credentials, then a WebSocket) |
| Basis | Legitimate interest (6(1)(f)): only matches the player starts or joins themselves. Watching: only when both players have "Let Others Watch My Deltacards Matches" on (Worker 1.32.2), and both see it in the game room |
| Recipients | Cloudflare (host, Durable Objects). Once the host starts, the other player's browser gets the decks, looks and moves, as both browsers run the match. In the game room, before that: the other player's own cards (name, text, stats; not the deck). The pictures only when the other player asks to see them. Wizascript's owner: the open rooms and running matches (name, players, since when), to close one; closing is written to the review log (room name, players). Shown to Wizascript players on the Custom page: the open rooms (room name, host's name, slots, password yes/no), and on the home page the running matches others can watch (both names, LVs, avatars, banners, souls, time). Viewers: the match without the watched player's hand; with it only for that player's friends |
| Retention | The room's row: gone from players' lists when the match starts, and from the owner's when it ends or the room closes. The rest: deleted 5 minutes after the match ends or the room closes (after 3 hours at most, or 1 minute after both players left). Per account, a count of the last hour's matches (rate limit) |
| Tables | Durable Object storage only (`DuelRoom`: `meta`, `deck0`, `deck1`, `pics0`, `pics1`, `x…` moves; `DuelLobby`: `games`; `WatchLobby` `state` for the home page rows); a closed room's line in D1 `review_log`; the rate limit in D1 as for the other features |

### 1e. Deltacards PvP: searching for a random opponent (Worker 1.33)

| | |
|---|---|
| Purpose | Pairing two players who want a Deltacards match and whose decks fit each other's Blacklist |
| People | Players with a linked account who press Find an opponent |
| Data | While they're searching: linked account name, LV, avatar and profile banner names, the deck (soul, card and artifact ids; no cards of their own), which gallery cards are in it, their Blacklist (gallery card ids), how many of its cards they allow, the gallery cards random effects may make for them, whether others can watch, a version text (Wizascript's match code, the engine, the gallery's cards), Wizascript's version, since when, whether they're in another match right now, the opponent they were paired with and whether each has entered, a hashed ticket. In memory only: each player's last opponent, so the same two aren't paired again right away |
| Source | The players' browsers (`POST /v1/duel/search` with their install credentials, then a WebSocket) |
| Basis | Legitimate interest (6(1)(f)): only searches the player starts themselves |
| Recipients | Cloudflare (host, Durable Objects). The opponent they're paired with: the name (and, once both have entered, what 1d says). Other players: how many are searching; and, without a name, how many cards of a deck are on their own Blacklist when only that keeps the two apart. Wizascript's owner: how many are searching |
| Retention | Deleted when the match starts or the search ends: stopped, not entered in time, 30 seconds after the last page of the game is closed, or after 6 hours. The browser ends it by itself after 30 minutes without the player |
| Tables | Durable Object storage only (`DuelLobby`: `qs:…`, `qd:…`); in the browser `localStorage` `wizascript.pvp.*` (the ticket, the deck, the Blacklist as it was, when it began), not in Back up |

### 2. Card Gallery: posts, votes, review

| | |
|---|---|
| Purpose | A public gallery of fan-made cards: uploads, staff review, votes, contests |
| People | Players who post or vote; staff (owner, reviewers, judges) |
| Data | Post content and author name; status, decision, rejection reason; votes (voter group, account, value; since Worker 1.34 a post starts with its author's own upvote; since Worker 1.35 up to 3 flairs per vote, optional, from a fixed list, shown to the post's author, reviewers and the owner as numbers only: the 3 most picked of each side); staff names in the review log; judge scores. Since Worker 1.18 the owner can change a post before approving it (the author gets a post note saying what changed), and the review log shows the text already kept of rejected and removed posts (no new data). Since Worker 1.22: card themes (a sound of up to 10 s, its file name, author, status, reason). Since Worker 1.31: a card's block code, when sent from the Deltacards Editor (in the post's row while it waits, then `blocks/` on the public gallery branch; deleted with the post). Since Worker 1.30: edits authors ask for on their approved posts (author, the changed fields and art, an optional note of up to 300 characters, status, reason) |
| Basis | Legitimate interest: the gallery the player chooses to post to; staff accountability |
| Recipients | Cloudflare; **GitHub (public)**: approved posts with author name, and commit messages naming the author. Git history keeps earlier versions |
| Retention | Approved: until the author deletes it or staff remove it. Rejected: pictures 30 days (`REJECT_KEEP`), text kept for review context. Deleted: text only, staff-visible; since Worker 1.32, a post whose cards players could add to their own also stays on the public branch without its author's name (`kept`), until the owner takes it down or `/v1/admin/forget`. Review log: newest 1000 entries (`KEEP_LOG`). Votes: while the post exists. Themes: a waiting sound is only in the database; an approved one is a public file until the author or staff remove it; a refused or replaced one's sound is deleted at once, its row after 30 days (`KEEP` in `themes.js`). Edits: an accepted one's row is deleted (the post holds it); a refused one's content is deleted at once, its row after 30 days (`KEEP` in `changes.js`) or when the author clears it |
| Tables | `posts`, `changes`, `themes`, `votes`, `review_log`, `reviewers`, `scores`, `contests` |

### 3. Post notes

| | |
|---|---|
| Purpose | Text conversations between staff and a post's author (including rejection reasons) |
| Data | Messages (≤500 characters, no links), who wrote them, times |
| Basis | Legitimate interest |
| Retention | Messages deleted 12 months after the note closes (`KEEP_NOTES`); the note's log line (post, title, who, when) stays |
| Tables | `threads`, `thread_msgs` |

### 4. Usage Statistics (opt-in)

| | |
|---|---|
| Purpose | Published card/artifact/soul usage statistics (with soul + artifact pairs and week-on-week trends); the player's own Profile, History and My Stats (their own decks, matchups, streaks, card win rates; each account they play on, alts included) |
| People | Players who turn it on and confirm (opponents: see the balancing test below) |
| Data | Per PvP game: soul, result, division and Elo before/after, ranked flag, the opponent's **soul** (not name), starting deck and artifacts, time; the player name and id it was played on (alts) |
| Source | The player's own browser: the game's end message and the player's saved deck |
| Basis | **Consent** (6(1)(a)): the opt-in prompt; withdrawn by turning it off or Delete My Data |
| Not collected | The opponent's name (kept only on the recording device, for History); anything about the opponent's cards; anything during play |
| Retention | Decks: 15 days after the month ends (`KEEP_DECKS`; the month's statistics are rebuilt from them, and This Week's comparison with the week before reaches up to 7 days back into the last month). Shown back only to the player in their own games (`/v1/me/games`). Opponent's soul: until the month ends. Rows: 12 months after the account's last game (`KEEP_IDLE`), or 30 days after no device is linked (`KEEP_UNLINKED`). Published files: anonymous aggregates, kept |
| Anonymity of output | Aggregates only, no decklists. **All Time (Worker 1.18, the maintainer's decision):** published raw, every division on its own with no player minimum, built from raw frozen months (`rawfrozen:*`; months frozen before 1.18 stay as they were published, filtered). Its numbers for a thin division can come from one or two players, and comparing All Time over time can show recent raw totals. In Today, This Week and This Season (and the filtered `frozen:*` files): ranked divisions are grouped to ≥3 different players; a selection (group, Unranked, True Hub+) is shown in full only with ≥3 players, otherwise only its game/player counts; True Hub+ like any division (≥3 players; since Worker 1.15 the part of a top group below 1820 can be worked out by subtraction, accepted under anonymity by numbers); Total leaves out every blanked selection's cards and then uses only the souls shown (no working out by subtraction). Trends (Worker 1.16): the week before is only given for a selection shown in full with ≥3 players in both weeks. Soul + artifact pairs follow the same blanking as cards. Anonymity by numbers (Worker 1.14); the minimum can be raised |
| Tables | `games`, `stats_files` |

### 5. Abuse limits

| | |
|---|---|
| Purpose | Rate limiting |
| Data | The first 24 hex characters of SHA-256("wz-ip:" + IP), or an install/account id, with a counter |
| Basis | Legitimate interest (security) |
| Retention | 2 days |
| Tables | `rate` |

## Legitimate interest: balancing test (usage statistics' opponents, and the gallery)

1. **Interest.** A community tool for a free card game: a gallery players post to on purpose, and statistics on which cards are played. Lawful, clearly stated, real and present.
2. **Necessity.** The gallery needs the author's name (credit, review, abuse) and votes per voter group (one person, one vote). Usage Statistics does **not** need opponents' names, so since 1.8.0 they're never sent; the opponent's soul is kept only for the player's own History during the month.
3. **Balance.** The data is low-sensitivity (game names, game results, fan cards), much of it already public on Undercards. Players expect a gallery to show their name on what they post. Opponents are not identifiable from what the server keeps. Safeguards: opt-in for statistics, aggregates (no decklists; a 3-player minimum in Today, This Week and This Season), retention limits, Download/Delete in the plugin, deletion on request, no selling or ads. Players under 15 are asked to involve a parent.

Conclusion: the interests aren't overridden, given these safeguards.

## Requests

- Access / portability: the player's Download My Data (`GET /v1/me/export`), or on request.
- Erasure: Delete My Data (games), Browse → Delete (posts), or on request with `POST /v1/admin/forget { account }` (owner key). That deletes games, votes, notes, device links, themes that aren't public, and non-public posts, and lists approved and pending posts to remove by hand. Removing a post from the gallery branch's **git history** needs a history rewrite of that branch.
- Answer within one month (art. 12(3)).

## Security

HTTPS only; install secrets and gallery keys stored as SHA-256 hashes; device-code key carry encrypted; secrets (GitHub, Discord, admin) only in the Worker's environment; the private server repo; no third-party analytics.

## Known gaps / decisions

- **EU representative (art. 27):** not appointed. A free hobby project with no EU establishment; noted as a known gap, reviewed if the project grows.
- **Device-only data (1.10.0):** cards made in the Deltacards Editor (IndexedDB `deltacards-browser-content`), Deltacards decks (`deltacards.decks.saved`) and the last Undercards id seen (`deltacards.decks.me`, to keep each account's decks apart) stay in the browser. The pictures of gallery cards the player has seen, and copies of the gallery's lists (all public files), are kept in Cache Storage (`wizascript-art`, `wizascript-gallery`), and so is the match engine, as downloaded and as a started copy (`wizascript-engine`, `wizascript-started`): public files, nothing of the player's. Nothing is sent to the Wizascript server, except the deck of a match against another player (1d); card and deck codes are only shared by the player. The last deck picked for such a match (`deltacards.duel.deck`) stays in the browser, whether to show the opponent's pictures (`wzDuel.pics.<room>`, sessionStorage) until the tab is closed, and the seat in a running match (`wzDuel.<room>`, sessionStorage) until the tab is closed, or, to offer a way back, in `deltacards.duel.match` (localStorage) until the match ends (3 hours at most). Boss matches with custom cards can't be watched, so those cards aren't passed on either. The shared gallery cards are read from the public `boss` and `gallery` branches on GitHub: ordinary downloads, a picture when its card is first shown. GitHub (or jsDelivr, when GitHub doesn't answer) sees the IP address and which file was asked for; matches that use only those can be watched, because they're the reviewed ones.
- **Device-only data (1.8.3):** deck names in My Stats, the logged-in name, and, while the plugin is off, a PvP game count for the every-20-games reminder (`nudgeCount`, `nudgeOff`) stay in the browser and are never sent. The reminder is the one thing a turned-off Usage Statistics does, on purpose; "Don't ask again" ends it.
- **Age:** no age check; the opt-in prompt and notice ask under-15s to involve a parent.

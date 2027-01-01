"""
Build gallery-boss/pool.json (the registry of built gallery cards) from cards.py and an export.

Usage: python3 build.py <gallery-boss-pool-YYYY-MM-DD.json> [previous pool.json]

- Every tagged card (and enchantment/token a built card uses) that has an id in cards.py IDS /
  ARTIFACTS / ENCHANTMENTS is listed with its fingerprint ("sig"), deck copies and any note.
  A card that starts a quest has "quest": <artifact id>; a tagged non-token artifact has "boss": true
  (one the boss can start with).
- Reports: tagged but not built yet; built but no longer tagged; posts that left the gallery.
The fingerprint is the same as Wizascript's Boss pool screen (api.js bossSig): the first 12 hex
digits of SHA-256 over JSON [type, name, cost, atk, hp, desc, rarity] (no spaces).
"""
import ast, hashlib, json, re, sys, time
from pathlib import Path

HERE = Path(__file__).parent
# the game's tribes; anything else on a post is the author's own (shown on the deck pages, the engine doesn't know it)
TRIBES = set("ALL TEMMIE DOG AMALGAMATE G_FOLLOWER LOST_SOUL FROGGIT MOLD SNAIL BOMB PLANT ROYAL_GUARD"
             " CHAOS_WEAPON PIECE ARACHNID ROYAL_INVENTION PLUG THRASHING_PART BARGAIN DANCE GIGA_ATTACK ROUND PACK".split())
# tribes their authors gave an icon but no name (their card texts say what they're called); a name on the post comes first
TRIBE_NAMES = {"art/tribe-74e9e68c027f.png": "Specimen", "art/tribe-b0fea06b094f.png": "Bot"}
COPIES = {"LEGENDARY": 1, "EPIC": 2, "RARE": 3, "COMMON": 3, "BASE": 3, "DETERMINATION": 1, "TOKEN": 0}


def sig(p):
    text = json.dumps([p.get("type"), p.get("name"), p.get("cost"), p.get("atk"), p.get("hp"), p.get("desc") or "", p.get("rarity") or ""],
                      separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def read_cards_py():
    tree = ast.parse((HERE / "cards.py").read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("IDS", "ENCHANTMENTS", "NOTES", "ARTIFACTS", "QUESTS", "SOULS", "ALSO"):
            found[node.targets[0].id] = node.value
    def lit(node, G=7_100_000):
        # IDS values are (G + n, "name"): evaluate with G bound.
        return eval(compile(ast.Expression(node), "cards.py", "eval"), {"G": G, "Z": "​"})
    return (lit(found["IDS"]), lit(found["ENCHANTMENTS"]), lit(found["NOTES"]),
            lit(found["ARTIFACTS"]) if "ARTIFACTS" in found else {}, lit(found["QUESTS"]) if "QUESTS" in found else {},
            lit(found["SOULS"]) if "SOULS" in found else {}, lit(found["ALSO"]) if "ALSO" in found else [])


def main():
    export = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    prev = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if len(sys.argv) > 2 and Path(sys.argv[2]).exists() else {"cards": []}
    ids, enchs, notes, artifacts, quests, souls, also = read_cards_py()
    tagged, parts, gone = set(), {}, []
    for post in export["posts"]:
        if post.get("gone"):
            gone.append(post["id"])
            continue
        for n, p in enumerate(post["parts"]):
            parts[f"{post['id']}:{n}"] = (post, p)
        for n in post.get("tagged", []):
            tagged.add(f"{post['id']}:{n}")
    tagged_or_needed = tagged | set(also)   # ALSO: built for a ticked card, though not ticked itself
    cards = []
    for key, (cid, name) in ids.items():
        if key not in parts:
            continue
        post, p = parts[key]
        rar = str(p.get("rarity") or "").partition("_")[2] or "COMMON"
        cards.append({
            "key": key, "id": cid, "name": name.replace("​", ""), "type": p["type"], "rarity": p.get("rarity"),
            "copies": COPIES.get(rar, 3), "deck": rar not in ("TOKEN",) and key in tagged_or_needed,
            "author": post.get("author"), "sig": sig(p), **({"note": notes[key]} if key in notes else {}),
            **({"quest": artifacts[quests[key]][0]} if key in quests else {}),
            **({"ownTribes": own} if (own := [{**t, "name": t.get("name") or TRIBE_NAMES.get(str(t.get("icon")), "")} for t in p.get("tribes") or [] if t.get("name") not in TRIBES and re.fullmatch(r"art/[\w-]+\.png", str(t.get("icon")))]) else {}),
        })
    for key, (aid, name) in artifacts.items():
        if key not in parts:
            continue
        post, p = parts[key]
        rar = str(p.get("rarity") or "").partition("_")[2] or str(p.get("rarity") or "COMMON")
        cards.append({
            "key": key, "artifact": aid, "name": name, "type": "Artifact", "rarity": p.get("rarity"), "deck": False,
            # a tagged non-token artifact is one the boss can start with; quests come with their card
            "boss": rar != "TOKEN" and key in tagged, **({"questOf": [k for k, q in quests.items() if q == key]} if key in quests.values() else {}),
            "author": post.get("author"), "sig": sig(p), **({"note": notes[key]} if key in notes else {}),
        })
    for key, ench_id in enchs.items():
        if key in parts:
            post, p = parts[key]
            cards.append({"key": key, "enchantment": ench_id, "name": p["name"], "type": p["type"], "deck": False,
                          "author": post.get("author"), "sig": sig(p), **({"note": notes[key]} if key in notes else {})})
    for key, (soul, name, colors) in souls.items():   # a soul (its passive is the post's artifact)
        if key in parts:
            post, p = parts[key]
            cards.append({"key": key, "soul": soul, "name": name, "type": "Soul", "colors": colors, "deck": False,
                          "author": post.get("author"), "sig": sig(p), **({"note": notes[key]} if key in notes else {})})
    for c in cards:   # a picture that was replaced has another name on the gallery (11m-0-5873334477d1.png)
        pic = re.sub(r"^art/|\.png$", "", str(parts[c["key"]][1].get("art") or ""))
        if pic and pic != c["key"].replace(":", "-"):
            c["pic"] = pic
    built = {c["key"] for c in cards}
    out = {"format": 1, "built": int(time.time() * 1000), "cards": cards}
    (HERE / "pool.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    prev_keys = {c["key"] for c in prev.get("cards", [])}
    print(f"pool.json: {len(cards)} entries ({sum(1 for c in cards if c.get('deck'))} can go in the deck)")
    print("tagged, not built yet:", sorted(tagged - built) or "none")
    print("built, not tagged:", sorted(k for k in built - tagged) or "none")
    print("new since the previous registry:", sorted(built - prev_keys) if prev_keys else "(no previous registry)")
    if gone:
        print("left the gallery (drop from cards.py):", gone)


if __name__ == "__main__":
    main()

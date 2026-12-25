"""
Build gallery-boss/view.json: what the cards look like (name, text, stats, tribes, powers, art), so Wizascript's
Deltacards Decks can show them on the Decks, Crafting and Artifacts pages without starting the engine.

Usage: python3 view.py <deltacards checkout, with the game's AllCards.json in it>      (run it after build.py)

Only entries of pool.json are listed: a card that isn't in the registry never shows up anywhere.
"""
import json, os, shutil, sys, tempfile, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
# a transparent pixel for every picture: the real ones stay on the gallery branch
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c020000000b4944415478da6364600000000600023081d02f0000000049454e44ae426082")
KEEP = ("id", "extension", "rarity", "typeCard", "cost", "attack", "hp", "tribes", "statuses", "soul")
Z = "\u200b"
INDEX = "https://raw.githubusercontent.com/theWiza2341/Wizascript/gallery/index.json"


def pictures():
    """The parts that have a picture on the gallery right now ("<post>-<n>"), or None when it can't be read."""
    try:
        posts = json.load(urllib.request.urlopen(INDEX, timeout=20))["posts"]
    except Exception as e:
        print("the gallery's index wasn't read, so every card keeps its picture's address:", e)
        return None
    return {f"{p['id']}-{n}" for p in posts for n, x in enumerate(p.get("parts") or []) if x.get("art") or x.get("picture")}


def main():
    dc = Path(sys.argv[1]).resolve()
    pool = json.loads((HERE / "pool.json").read_text(encoding="utf-8"))
    entries = {c.get("id") or c.get("artifact"): c for c in pool["cards"] if c.get("id") or c.get("artifact")}
    tmp = Path(tempfile.mkdtemp())
    shutil.copy(HERE / "cards.py", tmp / "gallery_cards.py")
    (tmp / "art").mkdir()
    for c in pool["cards"]:
        (tmp / "art" / (c["key"].replace(":", "-") + ".png")).write_bytes(PNG)
    sys.path.insert(0, str(dc))
    os.chdir(dc)
    from deltacards.content.loader import load
    cat = load(content_paths=[tmp])
    view, tr = cat.frontend.custom_content_view(), cat.presentation.localization_entries("en")
    have = pictures()

    def art(e):
        k = e["key"].replace(":", "-")
        if have is not None and k not in have:
            print(f"no picture on the gallery any more: {e['name']} ({k})")
            return None
        return k
    out = {"format": 1, "built": pool["built"], "cards": [], "artifacts": [], "text": {}}
    for c in view["cards"]:
        e = entries.get(c["fixedId"])
        if not e:
            continue
        row = {k: c[k] for k in KEEP if c.get(k) not in (None, [])}
        row.update(id=c["fixedId"], name=e["name"], text=tr.get(f"card-{c['fixedId']}", ""), art=art(e), author=e.get("author"))
        if e.get("quest"):
            row["quest"] = e["quest"]
        out["cards"].append(row)
    for a in view["artifacts"]:
        e = entries.get(a["id"])
        if not e:
            continue
        rar = str(e.get("rarity") or "").partition("_")[2] or str(e.get("rarity") or "COMMON")
        out["artifacts"].append({"id": a["id"], "name": e["name"], "text": tr.get(f"artifact-{a['id']}", ""), "rarity": rar,
                                 "quest": bool(e.get("questOf")), "art": art(e), "author": e.get("author")})
    # words the texts use that aren't UC's own (enchantments made for these cards)
    out["text"] = {k: v.replace(Z, "") for k, v in tr.items() if k.startswith("enchant-gallery-")}
    missing = [i for i in entries if i not in {c["id"] for c in out["cards"] + out["artifacts"]}]
    if missing:
        sys.exit(f"in pool.json but not in cards.py: {missing}")
    lines = ",\n".join(json.dumps(x, ensure_ascii=False) for x in out["cards"])
    arts = ",\n".join(json.dumps(x, ensure_ascii=False) for x in out["artifacts"])
    (HERE / "view.json").write_text('{"format":1,"built":%d,"text":%s,\n"cards":[\n%s\n],\n"artifacts":[\n%s\n]}\n' % (out["built"], json.dumps(out["text"], ensure_ascii=False), lines, arts), encoding="utf-8")
    json.loads((HERE / "view.json").read_text(encoding="utf-8"))
    print(f"view.json: {len(out['cards'])} cards, {len(out['artifacts'])} artifacts and quests")


if __name__ == "__main__":
    main()

"""
Build gallery-boss/view.json: what the cards look like (name, text, stats, tribes, powers, art), so Wizascript's
Deltacards Decks can show them on the Decks, Crafting and Artifacts pages without starting the engine.

Also builds art.json: all their pictures in one file, which both those pages and the matches read (one download the
browser keeps, instead of one per card). A picture is copied from the gallery the first time and then stays here, so a
card keeps it even if its post is deleted. To take over a picture its author changed: delete that key from art.json, or
the whole file, before running this.

Usage: python3 view.py <deltacards checkout, with the game's AllCards.json in it>      (run it after build.py)

Only entries of pool.json are listed: a card that isn't in the registry never shows up anywhere.
"""
import base64, hashlib, json, os, re, shutil, sys, tempfile, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
# a transparent pixel for every picture: the real ones stay on the gallery branch
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c020000000b4944415478da6364600000000600023081d02f0000000049454e44ae426082")
KEEP = ("id", "extension", "rarity", "typeCard", "cost", "attack", "hp", "tribes", "statuses", "soul")
Z = "\u200b"
ART = "https://raw.githubusercontent.com/theWiza2341/Wizascript/gallery/art/"


def pictures(keys, names):
    """{key: base64 PNG} for these cards: the ones art.json has already, the others from the gallery."""
    old = HERE / "art.json"
    had = json.loads(old.read_text(encoding="utf-8"))["art"] if old.exists() else {}
    out = {}
    for k in keys:
        if k not in had:
            try:
                data = urllib.request.urlopen(f"{ART}{names.get(k, k)}.png", timeout=20).read()
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise   # GitHub is having trouble: never save a file with holes in it
                print("no picture on the gallery:", k)
                continue
            if not data.startswith(b"\x89PNG"):
                sys.exit(f"not a PNG: {k}")
            had[k] = base64.b64encode(data).decode()
        out[k] = had[k]
    return out


def tribe_icons(entry):
    """[{name, icon}] for the tribes on its post that aren't the game's (icon: a data: picture)."""
    out = []
    for t in entry.get("ownTribes") or []:
        data = urllib.request.urlopen(ART.removesuffix("art/") + t["icon"], timeout=20).read()
        if not data.startswith(b"\x89PNG") or len(data) > 20000:
            sys.exit(f"not a small PNG: {t['icon']}")
        out.append({"name": t["name"], "icon": "data:image/png;base64," + base64.b64encode(data).decode()})
    return out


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
    art_of = lambda e: e["key"].replace(":", "-")
    # every key in cards.py (IDS, ARTIFACTS, ENCHANTMENTS), as a match asks for them
    have = pictures(sorted({f"{a}-{b}" for a, b in re.findall(r'"([0-9a-z]+):(\d+)":\s', (HERE / "cards.py").read_text(encoding="utf-8"))}),
                    {art_of(e): e["pic"] for e in pool["cards"] if e.get("pic")})
    text = '{"format":1,"art":{\n' + ",\n".join(f"{json.dumps(k)}:{json.dumps(v)}" for k, v in have.items()) + "\n}}\n"
    (HERE / "art.json").write_text(text, encoding="utf-8")
    stamp = hashlib.sha256(text.encode()).hexdigest()[:12]   # changes with the pictures: pages know when to download again

    def art(e):
        return art_of(e) if art_of(e) in have else None
    icons = {}
    themes = json.loads((HERE / "themes" / "index.json").read_text(encoding="utf-8"))["themes"]
    for k, t in themes.items():
        if t.get("f") and not (HERE / "themes" / t["f"]).exists():
            sys.exit(f"no such theme file: {t['f']}")
    out = {"format": 1, "built": pool["built"], "cards": [], "artifacts": [], "souls": [], "text": {}}
    for c in view["cards"]:
        e = entries.get(c["fixedId"])
        if not e:
            continue
        row = {k: c[k] for k in KEEP if c.get(k) not in (None, [])}
        row.update(id=c["fixedId"], name=e["name"], text=tr.get(f"card-{c['fixedId']}", ""), art=art(e), author=e.get("author"))
        souls = getattr(cat.cards.get(c["fixedId"]).soul_id, "souls", None)   # a spell of several souls
        if souls:
            row["souls"] = [row["soul"]["name"], *sorted(souls - {row["soul"]["name"]})]
        if e.get("ownTribes"):
            own = json.dumps(e["ownTribes"])
            if own not in icons:
                icons[own] = tribe_icons(e)
            row["ownTribes"] = icons[own]
        if e["key"] in themes:   # {f: file in themes/, s: seconds, told: the match itself says when it plays}
            row["theme"] = themes[e["key"]]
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
    for e in pool["cards"]:   # souls decks can have (Deltacards only)
        if e.get("soul"):
            out["souls"].append({"key": e["soul"], "name": e["name"], "text": tr.get(f"soul-{e['soul'].lower()}-desc") or tr.get(f"soul-{e['soul']}-desc", ""),
                                 "colors": e["colors"], "art": art(e), "author": e.get("author")})
    # words the texts use that aren't UC's own (enchantments made for these cards)
    out["text"] = {k: v.replace(Z, "") for k, v in tr.items() if k.startswith("enchant-gallery-")}
    missing = [i for i in entries if i not in {c["id"] for c in out["cards"] + out["artifacts"]}]
    if missing:
        sys.exit(f"in pool.json but not in cards.py: {missing}")
    lines = ",\n".join(json.dumps(x, ensure_ascii=False) for x in out["cards"])
    arts = ",\n".join(json.dumps(x, ensure_ascii=False) for x in out["artifacts"])
    (HERE / "view.json").write_text('{"format":1,"built":%d,"art":"%s","text":%s,\n"cards":[\n%s\n],\n"artifacts":[\n%s\n],\n"souls":%s}\n' % (out["built"], stamp, json.dumps(out["text"], ensure_ascii=False), lines, arts, json.dumps(out["souls"], ensure_ascii=False)), encoding="utf-8")
    json.loads((HERE / "view.json").read_text(encoding="utf-8"))
    print(f"view.json: {len(out['cards'])} cards, {len(out['artifacts'])} artifacts and quests; art.json: {len(have)} pictures, {len(text) // 1000} KB")


if __name__ == "__main__":
    main()

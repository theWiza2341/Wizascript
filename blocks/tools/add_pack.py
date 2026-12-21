# Adds cards made in the DC Editor (or any Deltacards content pack) to a set of the blocks branch.
#
#   python3 add_pack.py <file.json> [--set custom]
#
# The file can be either export of the editor's Classic mode (Export):
#   "Export content pack"   {"schemaVersion": 1, "packId", "name", "entities": [...]}         (no pictures)
#   "Export editor backup"  {"backupVersion": 1, "pack": {...}, "editorEntities": [...], "assets": [...]}
# Pictures in a backup are saved as <set>/art/<assetId>.png, which the editor then shows for those cards.
# The pack is written as <set>/<pack name>.json (a pack with the same packId is replaced, so exporting the same
# cards again updates them), the set folder is made if it's new (set.json: shown in the card library under the
# set's tag, loaded into the editor's engine), and index.json is rebuilt.
# Plain Python 3, no engine: the cards were already checked by the editor. Only block cards belong here (packs
# are data, never Python).
import argparse, base64, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
ENTITY_KEYS = ('contentId', 'kind', 'definition', 'implementation')


def slug(name):
    s = re.sub(r'[^A-Za-z0-9]+', '-', name or '').strip('-').lower()
    return s[:60] or 'pack'


def read(path):
    raw = json.load(open(path, encoding='utf-8'))
    assets = []
    if isinstance(raw, dict) and raw.get('backupVersion') is not None:
        pack = dict(raw.get('pack') or {})
        pack['schemaVersion'] = pack.get('schemaVersion', 1)
        pack['entities'] = [{k: e[k] for k in ENTITY_KEYS if k in e} for e in raw.get('editorEntities') or []]
        assets = raw.get('assets') or []
    elif isinstance(raw, dict) and raw.get('schemaVersion') == 1:
        pack = raw
        pack['entities'] = [{k: e[k] for k in ENTITY_KEYS if k in e} | ({'replaces': e['replaces']} if 'replaces' in e else {})
                            for e in pack.get('entities') or []]
    else:
        sys.exit(f'{path}: not a Deltacards content pack or editor backup')
    if not pack.get('packId') or not pack.get('name') or not pack['entities']:
        sys.exit(f'{path}: the pack needs a packId, a name and at least one card')
    return pack, assets


def add(path, set_id='custom', root=ROOT):
    pack, assets = read(path)
    d = os.path.join(root, set_id)
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(os.path.join(d, 'set.json')):
        with open(os.path.join(d, 'set.json'), 'w', encoding='utf-8') as fh:
            json.dump({'title': 'Hand-made cards' if set_id == 'custom' else set_id, 'tag': 'Custom' if set_id == 'custom' else set_id,
                       'order': 40, 'layer': True, 'about': 'Cards made in the DC Editor and added by hand (add_pack.py).'}, fh, indent=1)
    # the same pack exported again replaces the earlier file
    for f in os.listdir(d):
        if f.endswith('.json') and f not in ('set.json', 'manifest.json'):
            try:
                if json.load(open(os.path.join(d, f), encoding='utf-8')).get('packId') == pack['packId']:
                    os.unlink(os.path.join(d, f))
            except (ValueError, AttributeError):
                pass
    out = os.path.join(d, slug(pack['name']) + '.json')
    n = 2
    while os.path.exists(out):
        out = os.path.join(d, f'{slug(pack["name"])}-{n}.json'); n += 1
    used = {img.get('assetId') for e in pack['entities'] for img in ((e.get('definition') or {}).get('image'), (e.get('definition') or {}).get('overlay'))
            if isinstance(img, dict) and img.get('source') == 'client'}
    saved = 0
    for a in assets:
        if a.get('assetId') in used and a.get('data') and re.fullmatch(r'[0-9a-f-]{36}', a['assetId']):
            os.makedirs(os.path.join(d, 'art'), exist_ok=True)
            open(os.path.join(d, 'art', a['assetId'] + '.png'), 'wb').write(base64.b64decode(a['data']))
            saved += 1
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(pack, fh, separators=(',', ':'), ensure_ascii=False)
    sys.path.insert(0, HERE)
    import build_index
    total = build_index.build(root)
    print(f'{os.path.relpath(out, root)}: {len(pack["entities"])} card(s), {saved} picture(s); index.json: {total} entities')
    missing = len(used) - saved
    if missing:
        print(f'note: {missing} picture(s) not in the file (use "Export editor backup" to bring pictures along)')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('file')
    p.add_argument('--set', default='custom')
    p.add_argument('--root', default=ROOT, help="the branch's blocks/ folder")
    a = p.parse_args()
    add(a.file, a.set, os.path.abspath(a.root))

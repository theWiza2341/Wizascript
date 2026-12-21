# Rebuilds blocks/index.json, the list the DC Editor reads, from the set folders. Plain Python 3, no engine.
#
#   python3 build_index.py [<blocks folder>]      (default: the folder above this tools/ folder)
#
# A set is a folder next to tools/ with a set.json:
#   {"title": "Card Gallery", "tag": "Gallery", "order": 30, "layer": true, "about": "..."}
#     tag    the short label the card library shows next to these cards ("" = none)
#     order  sets load in this order (lowest first); a later set may use names from an earlier one
#     layer  true = the editor loads the set's packs into its engine at start (cards the engine doesn't have);
#            false = the engine already has these cards, the editor only reads them for the card library
# Its packs are every other *.json in the folder (manifest.json aside), in name order: Deltacards custom-content
# packs ({"schemaVersion": 1, "packId", "name", "entities": [...]}), as the export or the DC Editor writes them.
# manifest.json (written by export.py) gives each entity its library key (a card id, "a:<id>", "e:<key>",
# "g:<post>:<part>") and flags; entities without one get "x:<contentId>".
# Pictures: an entity whose image is {"source": "client", "assetId": X} shows <set>/art/X.png if that file exists,
# else the URL the manifest's meta.assets gives.
import hashlib, json, os, sys

LIMIT_BYTES = 1_000_000  # Deltacards' default pack size limit
LIMIT_ENTITIES = 128


def _key_of(ent):
    rep = ent.get('replaces')
    if rep is not None:
        kind = ent.get('kind')
        return f'a:{rep}' if kind == 'artifact' else f'e:{rep}' if kind == 'enchantment' else str(rep)
    return f'x:{ent.get("contentId")}'


def _check_pack(p):
    if type(p) is not dict or p.get('schemaVersion') != 1 or type(p.get('entities')) is not list:
        return 'not a Deltacards pack (needs schemaVersion 1 and an entities list)'
    if not p.get('packId') or not p.get('name'):
        return 'the pack has no packId or name'
    if len(p['entities']) > LIMIT_ENTITIES:
        return f'more than {LIMIT_ENTITIES} entities (split it)'
    for i, e in enumerate(p['entities']):
        if type(e) is not dict or not all(k in e for k in ('contentId', 'kind', 'definition', 'implementation')):
            return f'entity {i} needs contentId, kind, definition and implementation'
        if e['kind'] not in ('monster', 'spell', 'artifact', 'enchantment'):
            return f'entity {i} has an unknown kind {e["kind"]!r}'
    return None


def build(root=None):
    root = os.path.abspath(root or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    sets, problems, seen_ids, seen_keys = [], [], {}, {}
    meta_all = {}
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isfile(os.path.join(d, 'set.json')):
            continue
        info = json.load(open(os.path.join(d, 'set.json'), encoding='utf-8'))
        man = {}
        if os.path.exists(os.path.join(d, 'manifest.json')):
            man = json.load(open(os.path.join(d, 'manifest.json'), encoding='utf-8'))
        meta = man.get('meta', {})
        key_by_cid = {v['contentId']: k for k, v in man.get('entities', {}).items() if v.get('contentId')}
        flags = man.get('entities', {})
        art_dir = os.path.join(d, 'art')
        local_art = {f[:-4] for f in os.listdir(art_dir) if f.endswith('.png')} if os.path.isdir(art_dir) else set()
        assets = dict(meta.get('assets') or {})
        for aid in local_art:
            assets[aid] = f'{name}/art/{aid}.png'
        packs, ents = [], {}
        for f in sorted(x for x in os.listdir(d) if x.endswith('.json') and x not in ('set.json', 'manifest.json')):
            path = os.path.join(d, f)
            raw = open(path, 'rb').read()
            try:
                p = json.loads(raw.decode('utf-8'))
            except ValueError as e:
                problems.append(f'{name}/{f}: not valid JSON ({e})')
                continue
            why = _check_pack(p) or (f'bigger than {LIMIT_BYTES:,} bytes (split it)' if len(raw) > LIMIT_BYTES else None)
            if why:
                problems.append(f'{name}/{f}: {why}')
                continue
            dup = [e['contentId'] for e in p['entities'] if e['contentId'] in seen_ids]
            if dup:
                problems.append(f'{name}/{f}: contentId {dup[0]} is also in {seen_ids[dup[0]]} (left out)')
                continue
            pi = len(packs)
            packs.append({'file': f'{name}/{f}', 'hash': hashlib.sha1(raw).hexdigest()[:12], 'entities': len(p['entities']),
                          'name': p['name']})
            for e in p['entities']:
                seen_ids[e['contentId']] = f'{name}/{f}'
                key = key_by_cid.get(e['contentId']) or _key_of(e)
                if key in seen_keys:
                    problems.append(f'{name}/{f}: {key} ({e["definition"].get("name")}) is also in {seen_keys[key]}; the later one is used')
                seen_keys[key] = f'{name}/{f}'
                df = e['definition']
                row = {'p': pi, 'n': df.get('name'), 'k': e['kind'], 'id': e['contentId']}
                for src, dst in (('cost', 'c'), ('attack', 'a'), ('hp', 'h'), ('rarity', 'r')):
                    if df.get(src) is not None:
                        row[dst] = df[src]
                if df.get('questGoal') is not None:
                    row['q'] = 1
                img = df.get('image')
                if isinstance(img, dict) and img.get('source') == 'client' and img.get('assetId') in assets:
                    row['img'] = img['assetId']
                fl = flags.get(key, {})
                if fl.get('fromPython'):
                    row['py'] = 1
                if fl.get('loose'):
                    row['lo'] = 1
                if e.get('replaces') is not None:
                    row['rep'] = e['replaces']
                ents[key] = row
        used = {r['img'] for r in ents.values() if 'img' in r}
        sets.append({'id': name, 'title': info.get('title', name), 'tag': info.get('tag', info.get('title', name)), 'order': info.get('order', 50),
                     'layer': bool(info.get('layer', True)), 'about': info.get('about', ''),
                     'packs': packs, 'assets': {k: v for k, v in sorted(assets.items()) if k in used}, 'entities': ents})
        for k in ('engine', 'liveData'):
            if meta.get(k) and k not in meta_all:
                meta_all[k] = meta[k]
    sets.sort(key=lambda s: (s['order'], s['id']))
    index = {'format': 1, 'engine': meta_all.get('engine'), 'liveData': meta_all.get('liveData'),
             'sets': sets, 'problems': problems}
    with open(os.path.join(root, 'index.json'), 'w', encoding='utf-8') as fh:
        json.dump(index, fh, separators=(',', ':'), ensure_ascii=False, sort_keys=True)
    for p in problems:
        print('problem:', p)
    return sum(len(s['entities']) for s in sets)


if __name__ == '__main__':
    n = build(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f'index.json: {n} entities')

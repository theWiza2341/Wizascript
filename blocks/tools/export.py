# Wizascript blocks export: every card, artifact, quest and enchantment of a Deltacards checkout as block code,
# written as sets of custom-content packs for the Wizascript repo's `blocks` branch.
#
#   python3.14 export.py --dc <deltacards checkout> --live <uc-live-*.json> --out <branch>/blocks
#                        [--gallery <boss branch gallery-boss/cards.py>]
#
# The checkout can be upstream main, a pull request's head, or any commit. It isn't changed: it's copied to a
# temporary folder, given the live card data (AllCards.json) and the event/story cards (events.py, which upstream
# has no code for), and booted exactly as the DC Editor boots it.
#
# Writes into --out (the previous files there are the "before" for the report):
#   vanilla/  the game's own cards, artifacts, quests, enchantments with engine code   ("replaces": <id>)
#   events/   the story / event pieces from events.py (no engine code upstream)        ("replaces": <id>)
#   gallery/  Card Gallery cards built for Boss Mode (--gallery), as new content
#   each set: pack-NN.json (Deltacards' default limits), manifest.json, report.md, set.json (kept if present)
#   then index.json (build_index.py), which is what the DC Editor reads.
#
# Each block version is checked the way the editor's card library checks it: it must compile to exactly the
# card's own program (cards written in Python are compared to their DSL port, itself checked by seeded games).
# Then every set is loaded over the engine (build_override_catalog), in order, to prove it builds.
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simplify import simplify  # noqa: E402  (0.26.0: shorter conditions, Layer B)

HERE = os.path.dirname(os.path.abspath(__file__))
NS = uuid.UUID('6f1c1d4e-5b8a-4c51-9a7e-77697a617363')  # fixed, so content ids stay the same between exports
GALLERY_ART = 'https://raw.githubusercontent.com/theWiza2341/Wizascript/gallery/art/{}.png'
SET_INFO = {
    'vanilla': {'title': 'Undercards cards', 'tag': '', 'order': 10, 'layer': False,
                'about': "The game's own cards with engine code, as blocks. The engine already has them, so the editor reads them only for the card library."},
    'events': {'title': 'Story and event pieces', 'tag': 'Event', 'order': 20, 'layer': True,
               'about': 'Story, Mad Dummy, Spears and The Knight pieces. The engine has no code for them: the editor loads these into its engine.'},
    'gallery': {'title': 'Card Gallery', 'tag': 'Gallery', 'order': 30, 'layer': True,
                'about': "Card Gallery cards built for Boss Mode's Gallery fight (boss branch gallery-boss/cards.py), as new cards."},
}


def args():
    p = argparse.ArgumentParser()
    p.add_argument('--dc', required=True, help='Deltacards checkout (repo root)')
    p.add_argument('--live', required=True, help='uc-live-*.json from uc-live-dump.js')
    p.add_argument('--out', required=True, help="the branch's blocks/ folder")
    p.add_argument('--events', default=os.path.join(HERE, 'events.py'))
    p.add_argument('--gallery', help="gallery-boss/cards.py from the boss branch (optional)")
    p.add_argument('--engine', help='what to record as the engine version (default: the checkout\'s git HEAD)')
    return p.parse_args()


def engine_version(dc):
    try:
        sha = subprocess.run(['git', '-C', dc, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(['git', '-C', dc, 'status', '--porcelain', 'deltacards'], capture_output=True, text=True).stdout.strip()
        return (sha or 'unknown') + (' + local changes' if dirty else '')
    except OSError:
        return 'unknown'


_PNG = bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010806000000'
                     '1f15c4890000000d49444154789c63f8cfc0f00f0004850180848c8c210000000049454e44ae426082')


def stage(a):
    """A temporary copy of the checkout with live card data, the event cards and (optionally) the gallery cards."""
    tmp = tempfile.mkdtemp(prefix='wz-export-')
    root = os.path.join(tmp, 'dc')
    shutil.copytree(a.dc, root, ignore=shutil.ignore_patterns('.git', '__pycache__', '.venv', 'node_modules', 'custom_content'))
    cache = os.path.join(root, 'data', 'cards.json')
    if os.path.exists(cache):
        os.unlink(cache)
    live = json.load(open(a.live, encoding='utf-8'))
    cards = [{k: v for k, v in c.items() if k != 'text'} for c in live['cards']]
    have = {c['id'] for c in cards}
    # ids the code has but the card data doesn't (a dump from before a patch): placeholders, reported
    coded = set()
    for dirpath, _, files in os.walk(os.path.join(root, 'deltacards', 'content')):
        for f in files:
            if f.endswith('.py'):
                coded |= {int(x) for x in re.findall(r'@card\(\s*(\d+)', open(os.path.join(dirpath, f), encoding='utf-8').read())}
    if a.events and os.path.exists(a.events):
        coded |= {int(x) for x in re.findall(r'@card\(\s*(\d+)', open(a.events, encoding='utf-8').read())}
        shutil.copy(a.events, os.path.join(root, 'deltacards', 'content', 'cards', 'cards_events.py'))
    placeholders = sorted(coded - have)
    for cid in placeholders:
        cards.append({'id': cid, 'fixedId': cid, 'typeCard': 0, 'name': f'Placeholder {cid}', 'image': 'Froggit',
                      'baseImage': 'Froggit', 'cost': 1, 'rarity': 'COMMON', 'originalCost': 1, 'attack': 1, 'hp': 1,
                      'maxHp': 1, 'originalAttack': 1, 'originalHp': 1, 'extension': 'BASE', 'tribes': [], 'statuses': []})
    json.dump(cards, open(os.path.join(root, 'AllCards.json'), 'w'))
    gallery_dir = None
    if a.gallery:
        gallery_dir = os.path.join(tmp, 'gallery_content', 'gallery')
        os.makedirs(os.path.join(gallery_dir, 'art'))
        shutil.copy(a.gallery, os.path.join(gallery_dir, 'cards.py'))
        # the pictures only need to exist here (the editor fetches the real ones from the gallery branch)
        for post, n in set(re.findall(r'"([0-9a-z]+):(\d+)"', open(a.gallery, encoding='utf-8').read())):
            open(os.path.join(gallery_dir, 'art', f'{post}-{n}.png'), 'wb').write(_PNG)
    return tmp, root, live, placeholders, gallery_dir


_B62 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def stable_ids(impl, seed):
    """Block ids (nodeId) are random in each translation; make them depend only on the card and the block's
    place, so an export of unchanged code is byte-for-byte the same and the repo's diffs show real changes."""
    n = [0]

    def nid():
        n[0] += 1
        v = int(hashlib.sha1(f'{seed}/{n[0]}'.encode()).hexdigest(), 16)
        return ''.join(_B62[(v >> (6 * i)) % 62] for i in range(20))

    def walk(x):
        if isinstance(x, dict):
            return {k: (nid() if k == 'nodeId' else walk(v)) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        return x
    return walk(impl)


def clean_text(t):
    # the pack refuses < and > in text; the game's own markup ({{KW:...}}) stays as it is
    t = (t or '').replace('<br>', ' ').replace('<br/>', ' ')
    return re.sub(r'<[^>]*>', '', t).replace('<', '‹').replace('>', '›')


def impl_hash(impl):
    return hashlib.sha1(json.dumps(impl, sort_keys=True).encode()).hexdigest()[:12]


def split_packs(entities, lim, set_id, title, group=None):
    """Deltacards' default limits (1 MB, 128 entities, 16,384 blocks a pack) hold for every pack, so any engine
    that takes custom content takes these: split into as many packs as needed, in a fixed order."""
    packs, cur, size, nodes = [], [], 0, 0
    # group(entity): entities with the same group (a gallery post, whose cards name each other) stay in one pack
    left = lambda i: 1 if group is None else next((j for j in range(1, len(entities) - i) if group(entities[i + j]) != group(entities[i])), len(entities) - i)
    for i, ent in enumerate(entities):
        new_group = group is None or i == 0 or group(entities[i - 1]) != group(ent)
        more = entities[i:i + left(i)] if new_group else [ent]
        es = len(json.dumps(ent, separators=(',', ':'))) + 1
        en = json.dumps(ent).count('"nodeId"')
        if cur and new_group and (len(cur) + len(more) > lim.max_entities or size + len(json.dumps(more, separators=(',', ':'))) > lim.max_pack_bytes * 0.9
                                  or nodes + json.dumps(more).count('"nodeId"') > lim.max_ir_nodes_per_pack):
            packs.append(cur); cur, size, nodes = [], 0, 0
        cur.append(ent); size += es; nodes += en
    if cur:
        packs.append(cur)
    return [{'schemaVersion': 1, 'packId': str(uuid.uuid5(NS, f'wizascript-blocks-{set_id}-{i + 1}')),
             'name': f'{title} {i + 1}/{len(packs)}', 'entities': p} for i, p in enumerate(packs)]


def build_error_text(e):
    diags = getattr(e, 'diagnostics', None)
    if diags:
        return f'{type(e).__name__}: ' + '; '.join(
            f'{getattr(x, "code", "")} {getattr(x, "path", "")} {getattr(x, "message", x)}'[:200] for x in list(diags)[:8])
    return f'{type(e).__name__}: {str(e)[:600]}'


def entity_from(G, lid, res, live_text, live_img, art_text, ench_text, set_id):
    d = json.loads(G['wz_lib_definition'](lid))['definition']
    if lid.startswith('a:'):
        kind, replaces = 'artifact', lid[2:]
        d['description'] = clean_text(art_text.get(d['name'], ''))
        d['image'] = {'source': 'existing', 'name': re.sub(r'[^\w]', '', d['name'].replace(' ', '_').replace('-', '_'))}
    elif lid.startswith('e:'):
        kind, replaces = 'enchantment', lid[2:]
        d['description'] = clean_text(ench_text.get(lid[2:], ''))
        d['image'] = None
    else:
        kind, replaces = res['kind'], int(lid)
        d['description'] = clean_text(live_text.get(int(lid), ''))
        d['image'] = {'source': 'existing', 'name': live_img.get(int(lid)) or d['name'].replace(' ', '_')}
    replaces = int(replaces) if isinstance(replaces, str) and replaces.lstrip('-').isdigit() else replaces
    return kind, replaces, d


def fix_definition(d, lid, name, notes):
    zero = [k for k, v in (d.get('statuses') or {}).items() if not v]
    if zero:  # a printed status with no number (Mold Spore 0): the pack only takes 1-999
        d['statuses'] = {k: v for k, v in d['statuses'].items() if v}
        notes.append(f'`{lid}` {name}: printed status {", ".join(zero)} at 0 left out of the definition')
    if isinstance(d.get('image'), dict) and d['image'].get('source') == 'existing':
        d['image']['name'] = re.sub(r'[^A-Za-z0-9_-]', '', d['image']['name']) or 'Froggit'


def read_prev(out, set_id):
    p = os.path.join(out, set_id, 'manifest.json')
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding='utf-8')).get('entities', {})
        except ValueError:
            return {}
    return {}


def write_set(out, set_id, packs, manifest, meta, report_lines):
    d = os.path.join(out, set_id)
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if re.fullmatch(r'pack-\d+\.json', f):
            os.unlink(os.path.join(d, f))
    meta = dict(meta, packs=[f'pack-{i + 1:02d}.json' for i in range(len(packs))])
    for f, p in zip(meta['packs'], packs):
        with open(os.path.join(d, f), 'w', encoding='utf-8') as fh:
            json.dump(p, fh, separators=(',', ':'), ensure_ascii=False)
    with open(os.path.join(d, 'manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump({'meta': meta, 'entities': manifest}, fh, indent=1, sort_keys=True, ensure_ascii=False)
    if not os.path.exists(os.path.join(d, 'set.json')):
        info = SET_INFO.get(set_id, {'title': set_id, 'order': 50, 'layer': True})
        with open(os.path.join(d, 'set.json'), 'w', encoding='utf-8') as fh:
            json.dump(info, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(d, 'report.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(report_lines) + '\n')


def diff_lines(manifest, prev):
    if not prev:
        return []
    changed = [k for k in manifest if k in prev and prev[k]['hash'] != manifest[k]['hash']]
    new = [k for k in manifest if k not in prev]
    gone = [k for k in prev if k not in manifest]

    def line(k, src):
        m = src[k]
        return f'- `{k}` {m["name"]}' + (' (from Python: play-test it)' if m.get('fromPython') else '')
    L = [f'## Changed since the last export ({len(changed)})', '', 'Check each one against the patch notes.', '']
    L += [line(k, manifest) for k in sorted(changed, key=lambda x: (x[0].isdigit(), x))] or ['- none']
    L += ['', f'## New ({len(new)})', ''] + ([line(k, manifest) for k in new] or ['- none'])
    L += ['', f'## No longer in blocks ({len(gone)})', ''] + ([line(k, prev) for k in gone] or ['- none'])
    return L + ['']


def soul_uuid(key):
    """The content id of a soul's key (WZS + the id without dashes): the same one the Decks page and matches use."""
    return str(uuid.UUID(hex=key[3:]))


def gallery_souls(G, mod, cat, failed):
    """cards.py SOULS: a soul's passive, as an artifact with "wzSoul" (wz_ir_ext 26)."""
    from deltacards.model.artifacts import Artifact, ArtifactRarity
    out = []
    X, tr = G['_wz_lib_setup']()
    for key, (skey, name, colors) in getattr(mod, 'SOULS', {}).items():
        cls = cat.souls[skey]
        keep = {k: v for k, v in cls.__dict__.items() if k not in ('__dict__', '__weakref__', '__slots__', 'definition_id', 'post_event_handlers', 'var_definitions', '_abilities')
                and not k.startswith('_content') and not k.startswith('__wz')}
        like = type(cls)(cls.__name__, (Artifact,), {'__module__': cls.__module__, 'rarity': ArtifactRarity.LEGENDARY,
                                                     **{k: v for k, v in keep.items() if k in X.ABILITY_ATTRS or type(v).__name__ in ('StateVar', 'EventHandler') or isinstance(v, (type(lambda: 0),)) or 'Var' in type(v).__name__},
                                                     **{f'on_{i}': h for i, h in enumerate(h for hs in cls.__dict__.get('post_event_handlers', {}).values() for h in hs)}})
        for attr, v in keep.items():
            if type(v).__name__ == 'StateVar':
                cls.__dict__[attr]  # (the same object: its name stays)
        impl, why = X.translate_card(tr, like)
        if impl is None:
            failed.append((f'g:{key}', name, why))
            continue
        try:
            text = clean_text(cat.presentation.presentation('soul', skey).text('en').description or '')
        except Exception:  # noqa: BLE001
            text = ''
        art = key.replace(':', '-')
        ent = {'contentId': soul_uuid(skey), 'kind': 'artifact',
               'definition': {'name': name, 'description': text, 'rarity': 'LEGENDARY', 'initialCounter': 0, 'questGoal': None, 'overlay': None,
                              'image': {'source': 'client', 'assetId': str(uuid.uuid5(NS, f'gallery-art:{art}'))}, 'wzSoul': {'color': colors[0], 'spells': []}},
               'implementation': stable_ids(simplify(impl), f'gallery:{key}')}
        out.append((f'g:{key}', ent, {'fromPython': True, 'loose': False}, art, skey))
    return out


def gallery_entities(G, gallery_dir, notes):
    """Card Gallery cards: loaded as custom content over the engine, translated like any card, then turned into
    new pack content (their own definition, art from the gallery branch). Keys are the gallery's <post>:<part>."""
    from pathlib import Path
    from deltacards.content.discovery import load_custom_content
    from deltacards.content.catalog import ContentBuilder
    from deltacards.model.templates import SpellTemplate
    base = G['WZ_CATALOG']
    mods = load_custom_content([Path(os.path.dirname(gallery_dir))])
    mod = next(m for m in mods if hasattr(m, 'IDS') and hasattr(m, 'NOTES'))
    b = ContentBuilder(base=base)
    b.add_modules(mods)
    cat = b.finalize()
    key_of = {}
    for key, (cid, _name) in mod.IDS.items():
        key_of[str(cid)] = key
    for key, (cid, _name) in getattr(mod, 'ARTIFACTS', {}).items():
        key_of[f'a:{cid}'] = key
    for key, ench in getattr(mod, 'ENCHANTMENTS', {}).items():
        key_of[f'e:{ench}'] = key
    G['WZ_CATALOG'] = cat
    G['_wz_lib'].clear()  # the translator must see the gallery cards too
    out, failed = [], []
    try:
        for lid, key in sorted(key_of.items(), key=lambda kv: kv[1]):
            res = json.loads(G['wz_lib_card'](lid))
            got = json.loads(G['wz_lib_definition'](lid))
            if got is None:
                failed.append((f'g:{key}', key, 'NO_CODE'))
                continue
            d = got['definition']
            name = d['name']
            if not res.get('ok'):
                failed.append((f'g:{key}', name, res.get('why')))
                continue
            kind = res['kind']
            ck = {'artifact': 'artifact', 'enchantment': 'enchantment'}.get(kind, 'card')
            ckey = lid[2:] if ':' in lid else int(lid)
            ckey = int(ckey) if isinstance(ckey, str) and ckey.isdigit() else ckey
            try:
                d['description'] = clean_text(cat.presentation.presentation(ck, ckey).text('en').description or '')
            except Exception:  # noqa: BLE001
                d['description'] = ''
            post, _, part = key.partition(':')
            art = f'{post}-{part}'
            d['image'] = {'source': 'client', 'assetId': str(uuid.uuid5(NS, f'gallery-art:{art}'))}
            if kind in ('monster', 'spell'):
                t = cat.cards.get(int(lid))
                d['wzExtension'] = getattr(getattr(t, 'expansion', None), 'name', 'BASE')
                souls = getattr(t.soul_id, 'souls', None)   # a spell of several souls, or of a gallery soul
                if souls:
                    d['wzSouls'] = [d['soulId'], *sorted(x for x in souls if x != d['soulId'])]
                elif kind == 'spell' and str(d.get('soulId') or '').startswith('WZS'):
                    d['soulId'] = soul_uuid(d['soulId'])
            fix_definition(d, f'g:{key}', name, notes)
            impl = stable_ids(simplify(res['impl']), f'gallery:{key}')
            ent = {'contentId': str(uuid.uuid5(NS, f'gallery:{key}')), 'kind': kind, 'definition': d, 'implementation': impl}
            eid = lid.split(':', 1)[-1]
            out.append((f'g:{key}', ent, res, art, int(eid) if eid.lstrip('-').isdigit() else eid))
        out = sorted(out + gallery_souls(G, mod, cat, failed), key=lambda x: (x[0].split(':')[1], int(x[0].split(':')[2])))
    finally:
        G['WZ_CATALOG'] = base
        G['_wz_lib'].clear()
    return out, failed


def main():
    a = args()
    for k in ('dc', 'live', 'out', 'events', 'gallery'):  # the engine boot changes the working folder
        if getattr(a, k):
            setattr(a, k, os.path.abspath(getattr(a, k)))
    tmp, root, live, placeholders, gallery_dir = stage(a)
    sys.path.insert(0, HERE)
    import wzboot
    G = wzboot.boot(root)
    if G['WZ_CATALOG'] is None:
        sys.exit('the engine did not load (see the [wz] lines above)')
    import wz_ir_ext as W
    from deltacards.scripted.limits import DEFAULT_SCRIPTED_CONTENT_LIMITS as lim
    events_loaded = bool(G['WZ_CARD_PATCHES'])
    engine = a.engine or engine_version(a.dc)
    live_text = {c['id']: c.get('text', '') for c in live['cards']}
    live_img = {c['id']: c.get('image') for c in live['cards']}
    art_text = {a_['name']: a_.get('text', '') for a_ in live['artifacts'] + live.get('unlistedArtifacts', [])}
    ench_text = {e['key']: e.get('text', '') for e in live['enchantments']}
    cat = G['WZ_CATALOG']

    def is_event(lid):
        s = str(lid)
        if s.startswith('a:') or s.startswith('e:'):
            table = cat.artifacts if s[0] == 'a' else cat.enchantments
            k = s[2:]
            cls = table.get(int(k)) if k.lstrip('-').isdigit() and int(k) in table else table.get(k)
        else:
            cls = cat.card_implementations.get(int(s))
        return bool(cls) and cls.__module__.endswith('cards_events')

    sets = {'vanilla': {'entities': [], 'manifest': {}, 'failed': [], 'notes': []},
            'events': {'entities': [], 'manifest': {}, 'failed': [], 'notes': []}}
    for row in json.loads(G['wz_lib_list']()):
        lid = str(row['id'])
        S = sets['events' if is_event(lid) else 'vanilla']
        res = json.loads(G['wz_lib_card'](lid))
        name = row['name']
        if not res.get('ok'):
            S['failed'].append((lid, name, res.get('why')))
            continue
        kind, replaces, d = entity_from(G, lid, res, live_text, live_img, art_text, ench_text, None)
        fix_definition(d, lid, name, S['notes'])
        impl = stable_ids(simplify(res['impl']), f'{kind}:{replaces}')
        ent = {'contentId': str(uuid.uuid5(NS, f'{kind}:{replaces}')), 'kind': kind, 'replaces': replaces,
               'definition': d, 'implementation': impl}
        S['entities'].append(ent)
        S['manifest'][lid] = {'name': name, 'kind': kind, 'hash': impl_hash(impl), 'contentId': ent['contentId'],
                              'fromPython': bool(res.get('fromPython')), 'loose': bool(res.get('loose'))}

    if gallery_dir:
        S = sets['gallery'] = {'entities': [], 'manifest': {}, 'failed': [], 'notes': [], 'assets': {}}
        try:   # a picture that was replaced has another name on the gallery (pool.json, next to cards.py)
            pool = os.path.join(os.path.dirname(a.gallery), 'pool.json')
            if os.path.exists(pool): pool = open(pool, encoding='utf-8').read()
            else: pool = __import__('subprocess').run(['git', 'show', 'origin/boss:gallery-boss/pool.json'], capture_output=True, check=True, cwd=os.path.dirname(os.path.abspath(__file__))).stdout.decode()   # the Action only takes cards.py out of the boss branch
            pics = {c['key'].replace(':', '-'): c['pic'] for c in json.loads(pool)['cards'] if c.get('pic')}
        except Exception as e:  # noqa  (the cards still work, but replaced pictures are missing in the editor)
            print('no pool.json for the picture names:', type(e).__name__); pics = {}
        got, S['failed'] = gallery_entities(G, gallery_dir, S['notes'])
        # keep only what builds on its own: a card that names a gallery piece that isn't in blocks can't be loaded
        keep = list(got)
        while keep:
            pack = {'schemaVersion': 1, 'packId': str(uuid.uuid4()), 'name': 'check', 'entities': [e for _, e, *_ in keep]}
            from deltacards.scripted.builder import validate_scripted_pack
            from deltacards.scripted.limits import ScriptedContentLimits
            v = validate_scripted_pack(pack, base=cat, limits=ScriptedContentLimits(max_pack_bytes=64 << 20, max_entities=2000, max_ir_nodes_per_pack=10 ** 7))
            if v.valid:
                break
            bad = set()
            for x in v.diagnostics:
                m = re.match(r'\$\.entities\[(\d+)\]', getattr(x, 'path', '') or '')
                if m:
                    bad.add(int(m.group(1)))
            if not bad:
                S['notes'].append('gallery pack refused: ' + '; '.join(f'{x.code} {x.path} {x.message}'[:160] for x in v.diagnostics[:4]))
                keep = []
                break
            for i in sorted(bad, reverse=True):
                k, e, *_ = keep[i]
                why = next((f'{x.code}: {x.message}' for x in v.diagnostics if (getattr(x, 'path', '') or '').startswith(f'$.entities[{i}]')), '?')
                S['failed'].append((k, e['definition']['name'], 'pack: ' + why[:140]))
                del keep[i]
        for k, ent, res, art, engine_id in keep:
            S['entities'].append(ent)
            S['assets'][ent['definition']['image']['assetId']] = GALLERY_ART.format(pics.get(art, art))
            S['manifest'][k] = {'name': ent['definition']['name'], 'kind': ent['kind'], 'hash': impl_hash(ent['implementation']),
                                'contentId': ent['contentId'], 'fromPython': bool(res.get('fromPython')),
                                'loose': bool(res.get('loose')), 'bossId': engine_id, 'art': art}

    # build every set over the engine, in order (vanilla, events, gallery), as the editor would
    os.makedirs(a.out, exist_ok=True)
    base = cat
    summary = []
    for set_id in [s for s in ('vanilla', 'events', 'gallery') if s in sets]:
        S = sets[set_id]
        info = SET_INFO[set_id]
        prev = read_prev(a.out, set_id)
        post_of = {e['contentId']: k.split(':')[1] for k, e in ((k, next(x for x in S['entities'] if x['contentId'] == m['contentId'])) for k, m in S['manifest'].items())} if set_id == 'gallery' else None
        packs = split_packs(S['entities'], lim, set_id, f'Wizascript {info["title"]}', (lambda e: post_of[e['contentId']]) if post_of else None)
        build_error = None
        try:
            for p in packs:
                base = W.build_override_catalog(p, base=base).catalog
        except Exception as e:  # noqa: BLE001
            build_error = build_error_text(e)
        meta = {'engine': engine, 'liveData': live.get('at'), 'converted': len(S['entities']),
                'notConverted': len(S['failed'])}
        if set_id == 'vanilla':
            meta['placeholders'] = placeholders
        if set_id == 'events':
            meta['eventsLoaded'] = events_loaded
        if set_id == 'gallery':
            meta['assets'] = S['assets']
        L = [f'# Blocks export: {info["title"]}', '', f'- Engine: `{engine}`', f'- Card data: {live.get("at")}',
             f'- Converted to blocks: **{len(S["entities"])}**; not converted: **{len(S["failed"])}**',
             f'- Builds over the engine (after the sets before it): {"yes" if not build_error else "NO: " + build_error}', '']
        if set_id == 'events' and not events_loaded:
            L += ['**The event cards did not load** (check the [wz] lines of the run).', '']
        if set_id == 'vanilla' and placeholders:
            L += ['## Placeholder card data', '', 'The code has these card ids but the card data doesn\'t (the dump is older '
                  'than the patch). Run `uc-live-dump.js` again and re-export: ' + ', '.join(map(str, placeholders)), '']
        L += diff_lines(S['manifest'], prev)
        if S['notes']:
            L += ['## Notes', ''] + ['- ' + x for x in S['notes']] + ['']
        why_py = ('These stay Python (gallery-boss/cards.py, Boss Mode\'s Gallery fight only) until they get a block version.'
                  if set_id == 'gallery' else 'These keep their engine (Python) code; multiplayer can\'t use them.')
        L += [f'## Not converted ({len(S["failed"])})', '', why_py, '']
        L += [f'- `{i}` {n}: {str(w)[:160]}' for i, n, w in S['failed']] or ['- none']
        write_set(a.out, set_id, packs, S['manifest'], meta, L)
        summary.append(f'{set_id}: {len(S["entities"])} in blocks, {len(S["failed"])} not, {len(packs)} pack(s)'
                       + ('' if not build_error else f', BUILD FAILED: {build_error}'))
    os.chdir(a.out)
    shutil.rmtree(tmp, ignore_errors=True)
    import build_index
    n = build_index.build(a.out)
    print('\n'.join(summary))
    print(f'index.json: {n} entities')
    if any('BUILD FAILED' in s for s in summary):
        sys.exit(1)


if __name__ == '__main__':
    main()

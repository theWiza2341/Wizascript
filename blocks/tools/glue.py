# Answers the content editor's server calls (Deltacards' app.py /v1/content/validate), inside Pyodide.
import sys, types, json, os
sys.path.insert(0, '/dc')
os.chdir('/dc')
st = types.ModuleType('starlette'); stw = types.ModuleType('starlette.websockets')
class _WS: pass
class _WSD(Exception): pass
stw.WebSocket = _WS; stw.WebSocketDisconnect = _WSD; st.websockets = stw
sys.modules.setdefault('starlette', st); sys.modules.setdefault('starlette.websockets', stw)
from deltacards.content.loader import load_standard_catalog
from deltacards.scripted.builder import validate_scripted_pack, build_scripted_catalog
import wz_ir_ext  # noqa: F401  Wizascript's block-format extensions (new blocks)
# The live game's cards, loaded the way Boss Mode does it (py/cards_live.py: today's Ralsei, The Shufflers,
# quests...; anything it redoes loses its upstream class first, since the catalog rejects duplicate ids), plus
# the event and story cards the engine has no code for (cards_events.py). Card data from before those cards
# existed (no template for their ids) loads without them.
import deltacards.content.loader as _wz_loader
from deltacards.content.registration import registrations_from_module as _wz_regs, registration_of as _wz_reg_of
from importlib import import_module as _wz_import
_WZ_BASE_MODULES = tuple(_wz_loader.CONTENT_MODULES)
WZ_CARD_PATCHES = tuple(m for m in ('deltacards.content.cards.cards_live', 'deltacards.content.cards.cards_events')
                        if os.path.exists('/dc/' + m.replace('.', '/') + '.py'))
_wz_removed = []


def _wz_patch_cards(mods):
    patched = {(r.kind, r.content_id) for m in mods for r in _wz_regs(_wz_import(m))}
    for name in _WZ_BASE_MODULES:
        mod = _wz_import(name)
        for attr, value in list(mod.__dict__.items()):
            if isinstance(value, type) and value.__module__ == mod.__name__:
                r = _wz_reg_of(value)
                if r is not None and (r.kind, r.content_id) in patched:
                    _wz_removed.append((mod, attr, value))
                    delattr(mod, attr)
    _wz_loader.CONTENT_MODULES = _WZ_BASE_MODULES + tuple(mods)


def _wz_unpatch():
    for _m, _a, _v in _wz_removed:
        setattr(_m, _a, _v)
    _wz_removed.clear()
    _wz_loader.CONTENT_MODULES = _WZ_BASE_MODULES


WZ_CATALOG = None
for _wz_try in (WZ_CARD_PATCHES, WZ_CARD_PATCHES[:1], ()):  # all; live cards only; plain engine
    try:
        _wz_unpatch()
        _wz_patch_cards(_wz_try)
        WZ_CATALOG = load_standard_catalog(force_rebuild=True)
        WZ_CARD_PATCHES = _wz_try
        break
    except Exception as _e:  # noqa: BLE001
        print('[wz] card patches', _wz_try, 'left out:', type(_e).__name__, str(_e)[:200])


# ---- Packs from the Wizascript repo's blocks branch (the userscript writes them to /dc/wz_blocks/ and lists
# them in layer.json, in load order): the sets the engine has no code for (story / event pieces, Card Gallery
# cards, hand-made packs) are loaded over the engine. Each entity with "replaces" takes that content's id; the
# rest are new cards. A pack that doesn't build is left out and reported; the others still load.
WZ_BLOCKS = {'loaded': [], 'failed': [], 'ids': {}}
WZ_CORE_CATALOG = WZ_CATALOG  # the engine + packs that only stand in for existing cards (no new card names)
_WZ_NEW_PACKS = []  # the packs that add new cards (Card Gallery, hand-made), in load order
_wz_cat_cache = {}


def _wz_layer_blocks():
    """Two passes: packs that only replace existing content first (story / event pieces: WZ_CORE_CATALOG, what
    Advanced mode builds on, so a Python file may reuse a Card Gallery card's name as before), then the packs
    that add new cards (Card Gallery, hand-made: WZ_CATALOG, what Beginner checks against)."""
    global WZ_CATALOG, WZ_CORE_CATALOG
    lst = '/dc/wz_blocks/layer.json'
    if WZ_CATALOG is None or not os.path.exists(lst):
        return
    items = []
    for item in json.load(open(lst)):
        try:
            pack = json.load(open(item['path'], encoding='utf-8'))
            only_replaces = all(type(e) is dict and e.get('replaces') is not None for e in pack.get('entities') or ())
        except Exception as e:  # noqa: BLE001
            WZ_BLOCKS['failed'].append([item['file'], f'{type(e).__name__}: {str(e)[:200]}'])
            continue
        items.append((not only_replaces, item, pack))
    for adds_new, item, pack in sorted(items, key=lambda x: x[0]):  # (stable: set order kept within each pass)
        try:
            build = wz_ir_ext.build_override_catalog(pack, base=WZ_CATALOG)
        except Exception as e:  # noqa: BLE001
            d = getattr(e, 'diagnostics', None)
            why = '; '.join(f'{x.code} {x.path} {x.message}'[:160] for x in list(d)[:3]) if d else str(e)[:300]
            WZ_BLOCKS['failed'].append([item['file'], f'{type(e).__name__}: {why}'])
            print('[wz] blocks pack left out:', item['file'], why)
            continue
        WZ_CATALOG = build.catalog
        if not adds_new:
            WZ_CORE_CATALOG = WZ_CATALOG
        else:
            _WZ_NEW_PACKS.append(pack)
        WZ_BLOCKS['loaded'].append(item['file'])
        kinds = {e['contentId']: e.get('kind') for e in pack['entities']}
        for cid, eid in build.assigned_ids.items():
            k = kinds.get(cid)
            WZ_BLOCKS['ids'][cid] = f'a:{eid}' if k == 'artifact' else f'e:{eid}' if k == 'enchantment' else eid


_wz_layer_blocks()


def _wz_norm(name):
    from deltacards.content.library import normalize_content_name
    return normalize_content_name(str(name or ''))


def _wz_catalog_for(pack):
    """The catalog to check the player's own cards against. Their own card wins: a Card Gallery / hand-made card
    with the same name as one of theirs is left out (and so is anything from those sets that needs it)."""
    if not _WZ_NEW_PACKS or type(pack) is not dict or type(pack.get('entities')) is not list:
        return WZ_CATALOG
    theirs = {_wz_norm((e.get('definition') or {}).get('name')) for e in pack['entities'] if type(e) is dict}
    ours = {_wz_norm(e['definition']['name']) for p in _WZ_NEW_PACKS for e in p['entities']}
    clash = frozenset(theirs & ours)
    if not clash:
        return WZ_CATALOG
    if clash not in _wz_cat_cache:
        import re as _re
        cat = WZ_CORE_CATALOG
        for p in _WZ_NEW_PACKS:
            ents = [e for e in p['entities'] if _wz_norm(e['definition']['name']) not in clash]
            for _ in range(len(ents) + 1):  # drop what can't build without the left-out cards, then try again
                if not ents:
                    break
                try:
                    cat = wz_ir_ext.build_override_catalog(dict(p, entities=ents), base=cat).catalog
                    break
                except Exception as e:  # noqa: BLE001
                    bad = {int(m.group(1)) for x in (getattr(e, 'diagnostics', None) or ())
                           for m in [_re.match(r'\$\.entities\[(\d+)\]', getattr(x, 'path', '') or '')] if m}
                    if not bad:
                        break
                    ents = [x for i, x in enumerate(ents) if i not in bad]
        _wz_cat_cache[clash] = cat
    return _wz_cat_cache[clash]


def wz_blocks_state():
    """What the blocks branch added: loaded / failed packs and contentId -> library id."""
    return json.dumps(WZ_BLOCKS, default=str)

def wz_editor_validate(text):
    """-> (status, json text), like app.py's validate_content."""
    try:
        pack = json.loads(text)
    except ValueError:
        return 400, json.dumps({'error': {'code': 'INVALID_JSON', 'message': 'The request body is not valid JSON.'}})
    if type(pack) is not dict:
        return 400, json.dumps({'error': {'code': 'INVALID_PACK', 'message': 'A scripted content pack must be a JSON object.'}})
    base = _wz_catalog_for(pack)  # (0.23.0) the player's own cards win over same-named branch cards
    validation = validate_scripted_pack(pack, base=base)
    result = validation.to_dict()
    if validation.valid:
        build = build_scripted_catalog(pack, base=base)
        base_tr = base.presentation.localization_entries('en')
        prev_tr = build.catalog.presentation.localization_entries('en')
        result['catalogPreview'] = {
            'baseCardsVersion': base.frontend.cards_version,
            'cardsVersion': build.catalog.frontend.cards_version,
            'customContent': build.catalog.frontend.custom_content_view(),
            'translations': {k: v for k, v in prev_tr.items() if base_tr.get(k) != v},
        }
    return 200, json.dumps(result, default=str)


# ---- Card library (Wizascript addition): the engine's own cards, translated to blocks on request ----
_wz_lib = {}


def _wz_lib_setup():
    if 'tr' not in _wz_lib:
        import wz_dsl2ir as X
        import wz_pyreact as PR  # Python "when ..." handlers -> reactions (Probe 1)
        X.PYREACT = PR
        import wz_aura as AU  # Python iter_modifiers -> Auras (Probe 3)
        X.AURAS = AU
        try:  # Python cards rewritten in blocks-friendly DSL (block-gaps groups 1-3); since 0.23.0 only in the
            import wz_ports as PO  # CPython tools: the editor reads those cards' blocks from the blocks branch
            PO.install(WZ_CATALOG)
            X.PORTS = PO
        except ImportError:
            X.PORTS = None
        _wz_lib['X'] = X
        oracle = X.Oracle(WZ_CATALOG)
        PR.CX = PR.Ctx(oracle, WZ_CATALOG)
        _wz_lib['tr'] = X.Translator(oracle)
    return _wz_lib['X'], _wz_lib['tr']


def wz_lib_list():
    """Every card the engine has code for: id, name, kind and stats, for the search list."""
    from deltacards.model.templates import SpellTemplate
    from deltacards.model.enums import CardRarity
    out = []
    for cid in sorted(WZ_CATALOG.card_implementations):
        try:
            t = WZ_CATALOG.cards.get(cid)
        except KeyError:
            continue
        spell = isinstance(t, SpellTemplate)
        out.append({'id': cid, 'name': t.name, 'kind': 'spell' if spell else 'monster', 'cost': t.cost,
                    'attack': None if spell else t.attack, 'hp': None if spell else t.hp,
                    'rarity': t.rarity.name, 'token': t.rarity is CardRarity.TOKEN})
    for key, cls in WZ_CATALOG.artifacts.items():
        out.append({'id': f'a:{key}', 'name': cls.name, 'kind': 'artifact', 'rarity': cls.rarity.name,
                    'token': cls.rarity.name == 'TOKEN', 'quest': any(c.__name__ == 'QuestArtifact' for c in cls.__mro__[1:])})
    for key, cls in WZ_CATALOG.enchantments.items():
        out.append({'id': f'e:{key}', 'name': cls.name, 'kind': 'enchantment'})
    return json.dumps(out)


def _wz_entity(cid):
    """'a:<key>' artifact, 'e:<key>' enchantment, else a card id -> (kind, class, definition) or None."""
    from deltacards.model.templates import SpellTemplate
    s = str(cid)
    if s.startswith('a:') or s.startswith('e:'):
        table = WZ_CATALOG.artifacts if s[0] == 'a' else WZ_CATALOG.enchantments
        key = s[2:]
        cls = table.get(int(key)) if key.lstrip('-').isdigit() and int(key) in table else table.get(key)
        if cls is None:
            return None
        d = {'name': f'{cls.name} [check]', 'description': '', 'image': None,
             'initialCounter': getattr(cls, 'initial_counter', 0) or 0}
        if s[0] == 'a':
            d['rarity'] = cls.rarity.name
            d.update(_wz_lib_setup()[0].definition_extras(cls))  # a quest keeps its goal (wz_ir_ext 15)
        return ('artifact' if s[0] == 'a' else 'enchantment'), cls, d
    cid = int(s)
    cls = WZ_CATALOG.card_implementations.get(cid)
    if cls is None:
        return None
    t = WZ_CATALOG.cards.get(cid)
    kind = 'spell' if isinstance(t, SpellTemplate) else 'monster'
    d = {'name': f'{t.name} [check]', 'description': '', 'rarity': t.rarity.name, 'cost': t.cost,
         'keywords': [], 'statuses': {}, 'image': None}
    if kind == 'spell':
        d['soulId'] = t.soul_id
    else:
        d.update({'attack': t.attack, 'hp': max(1, t.hp), 'tribes': []})
    return kind, cls, d


def wz_lib_definition(cid):
    """A card / artifact / enchantment's own details (stats, rarity, keywords, statuses, tribes, soul) for
    "Load as a new card". The art and the text come from the page (allCards / the game's translations)."""
    from deltacards.model.enums import CardKeyword
    ent = _wz_entity(cid)
    if ent is None:
        return json.dumps(None)
    kind, cls, d = ent
    d = dict(d)
    d['name'] = d['name'].removesuffix(' [check]')
    if kind in ('monster', 'spell'):
        t = WZ_CATALOG.cards.get(int(cid))
        d['keywords'] = [k.name for k in CardKeyword if k.value and k.name and k in t.keywords]
        d['statuses'] = {getattr(k, 'name', str(k)): v for k, v in dict(t.statuses).items()}
        if kind == 'monster':
            d['tribes'] = [x.name for x in t.tribes]
            d['hp'] = max(1, t.hp)
        elif t.tribes:   # spells have them too (Chaos Weapons, Royal Inventions); wz_ir_ext 21 reads them
            d['tribes'] = [x.name for x in t.tribes]
    # the keys of the text the game shows on this card (UC's own translations, as Deltacards uses them)
    try:
        s = str(cid)
        if s.startswith('a:'):
            keys = WZ_CATALOG.presentation.localization_keys('artifact', getattr(cls, 'definition_id', s[2:]))
        elif s.startswith('e:'):
            keys = WZ_CATALOG.presentation.localization_keys('enchantment', s[2:])
        else:
            keys = WZ_CATALOG.presentation.localization_keys('card', int(s))
    except Exception:  # noqa: BLE001
        keys = None
    if d.get('soulId') is not None:
        d['soulId'] = str.__str__(d['soulId'])
    return json.dumps({'kind': kind, 'definition': d, 'textKey': keys[1] if keys else None})


def wz_lib_card(cid):
    """One card / artifact / enchantment as block-editor IR, or why it can't be shown as blocks."""
    X, tr = _wz_lib_setup()
    ent = _wz_entity(cid)
    if ent is None:
        return json.dumps({'ok': False, 'why': 'NO_CODE'})
    kind, cls, d = ent
    impl, why = X.translate_card(tr, cls)
    if impl is None:
        return json.dumps({'ok': False, 'why': why})
    # the same check Probe 0 makes: the translation must compile to exactly the card's own program
    import uuid
    from deltacards.scripted.builder import _compile_pack
    from deltacards.scripted.limits import DEFAULT_SCRIPTED_CONTENT_LIMITS
    if d.get('soulId') is not None:   # (a gallery soul or several souls: only the blocks are checked here)
        d = dict(d, soulId=str.__str__(d['soulId'])); d['soulId'] = d['soulId'] if d['soulId'].isupper() and not d['soulId'].startswith('WZS') else None
    comp = _compile_pack({'schemaVersion': 1, 'packId': str(uuid.uuid4()), 'name': 'check',
                          'entities': [{'contentId': str(uuid.uuid4()), 'kind': kind, 'definition': d, 'implementation': impl}]},
                         base=WZ_CATALOG, limits=DEFAULT_SCRIPTED_CONTENT_LIMITS)
    if not comp.validation.valid:
        return json.dumps({'ok': False, 'why': 'pack:' + comp.validation.diagnostics[0].code + ' ' + comp.validation.diagnostics[0].message[:120]})
    from deltacards.model.enums import Ability
    prog = next(iter(comp.programs.values()))
    # a card rewritten in blocks-friendly DSL (wz_ports) is checked against that rewrite; the rewrite itself was
    # checked against the original by playing seeded games
    port = X.PORTS.PORTS[cls.__name__] if X.PORTS and not getattr(cls, '_wz_port', False) and X.PORTS.applies(cls) else None
    if port is not None:
        cls = port
    own = cls.__dict__
    orig = (own.get('targets'), own.get('need'), tuple((a, own[a]) for a in X.ABILITY_ATTRS if own.get(a) is not None),
            tuple((h.result_type.__name__, None if h.condition is True else h.condition, h.effect) for _, h in X.handlers_of(cls)))
    got = (prog.targets, prog.need, tuple((a, prog.abilities.get(Ability(a))) for a in X.ABILITY_ATTRS if own.get(a) is not None),
           tuple((r.result_type.__name__, None if r.condition is True else r.condition, r.effect) for r in prog.reactions))
    # reactions rewritten from Python handlers have no DSL to compare with (Probe 1 checks them by playing
    # seeded games against the originals); compare everything else
    py = any(h.function is not None for hs in own.get('post_event_handlers', {}).values() for h in hs) or 'iter_modifiers' in own
    if py:
        got = got[:3] + (tuple(x for x in got[3] if any(X.norm(x) == X.norm(o) for o in orig[3])),)
    if X.norm(orig) == X.norm(got):
        loose = bool(tr.loose)
    elif X.same_loose(orig, got):
        loose = True
    else:
        return json.dumps({'ok': False, 'why': 'mismatch'})
    return json.dumps({'ok': True, 'kind': kind, 'impl': impl, 'loose': loose, 'fromPython': py or port is not None})


# ---- Advanced mode (Wizascript addition): Deltacards Python -> editor cards ----
# The source is the user's own (or an AI's they pasted): it runs here, in their browser, as Deltacards' own
# custom content does. Cards that translate to the block format become normal editor cards (plain data, safe
# to share); the rest are reported with the reason.
_WZ_PNG = bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010806000000'
                        '1f15c4890000000d49444154789c63f8cfc0f00f0004850180848c8c210000000049454e44ae426082')


def _wz_adv_line(exc, path):
    import traceback
    line, e = None, exc
    while e is not None:
        for fr in traceback.extract_tb(e.__traceback__):
            if fr.filename == path:
                line = fr.lineno
        if isinstance(e, SyntaxError) and e.filename == path:
            line = e.lineno
        e = e.__cause__ or e.__context__
    return line


def _wz_adv_message(exc):
    e = exc
    while (e.__cause__ or e.__context__) is not None and str(e).startswith('Could not load custom content file'):
        e = e.__cause__ or e.__context__
    return f'{type(e).__name__}: {e}'


def _wz_adv_image(spec):
    """-> ('existing', name) / ('file', 'x.png') / None for an ImageSpec."""
    from deltacards.content.registry import ExistingImage, CustomImage
    if isinstance(spec, ExistingImage):
        return {'existing': spec.name}
    if isinstance(spec, CustomImage):
        return {'file': os.path.basename(str(getattr(spec, 'path', '') or ''))}
    return None


def wz_adv_compile(source):
    import re, uuid, inspect
    from pathlib import Path
    from deltacards.content.discovery import import_content_file
    from deltacards.content.catalog import ContentBuilder
    from deltacards.model.enums import CardKeyword
    from deltacards.model.templates import SpellTemplate
    X, lib_tr = _wz_lib_setup()
    PR = sys.modules.get('wz_pyreact')
    folder = Path('/tmp/wz_adv') / uuid.uuid4().hex
    (folder / 'images').mkdir(parents=True)
    # pictures are only needed to exist here (the editor keeps the real ones): one stand-in per name used
    for m in re.finditer(r'CustomImage\(\s*["\']([^"\']+)["\']', source):
        p = (folder / m.group(1)).resolve()
        if str(p).startswith(str(folder)) and p.suffix.lower() == '.png':
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(_WZ_PNG)
    path = folder / 'cards.py'
    path.write_text(source)
    try:
        module = import_content_file(path)
        builder = ContentBuilder(base=WZ_CORE_CATALOG)
        builder.add_modules([module])
        cat = builder.finalize()
    except BaseException as exc:  # noqa: BLE001  (the user's code: report any failure)
        return json.dumps({'ok': False, 'error': _wz_adv_message(exc), 'line': _wz_adv_line(exc, str(path))})
    oracle = X.Oracle(cat)
    tr = X.Translator(oracle)
    saved_cx = getattr(PR, 'CX', None) if PR else None
    if PR:
        PR.CX = PR.Ctx(oracle, cat)
    entries = []
    try:
        def line_of(cls):
            try:
                return inspect.getsourcelines(cls)[1]
            except (OSError, TypeError):
                return None

        def text_of(kind, key):
            try:
                return cat.presentation.presentation(kind, key).text('en').description
            except Exception:  # noqa: BLE001
                return ''

        def image_of(kind, key, role='image'):
            try:
                return _wz_adv_image(getattr(cat.presentation.presentation(kind, key), role))
            except Exception:  # noqa: BLE001
                return None

        def translate(cls):
            try:
                return X.translate_card(tr, cls)
            except Exception as exc:  # noqa: BLE001
                return None, f'CRASH {type(exc).__name__}: {exc}'

        for cid in sorted(set(cat.card_implementations) - set(WZ_CORE_CATALOG.card_implementations)):
            cls = cat.card_implementations[cid]
            t = cat.cards.get(cid)
            spell = isinstance(t, SpellTemplate)
            d = {'name': t.name, 'description': text_of('card', cid), 'rarity': t.rarity.name, 'cost': t.cost,
                 'keywords': [k.name for k in CardKeyword if k.value and k.name and k in t.keywords],
                 'statuses': {getattr(k, 'name', str(k)): v for k, v in dict(t.statuses).items()},
                 'wzExtension': getattr(getattr(t, 'expansion', None), 'name', 'BASE')}
            if spell:
                d['soulId'] = t.soul_id
                if t.tribes:
                    d['tribes'] = [x.name for x in t.tribes]
            else:
                d.update({'attack': t.attack, 'hp': max(1, t.hp), 'tribes': [x.name for x in t.tribes]})
            impl, why = translate(cls)
            entries.append({'key': f'card:{cid}', 'kind': 'spell' if spell else 'monster', 'name': t.name, 'line': line_of(cls),
                            'definition': d, 'image': image_of('card', cid), 'impl': impl, 'why': why})
        for key in sorted(set(cat.artifacts) - set(WZ_CORE_CATALOG.artifacts), key=str):
            cls = cat.artifacts[key]
            d = {'name': cls.name, 'description': text_of('artifact', key), 'rarity': cls.rarity.name,
                 'initialCounter': getattr(cls, 'initial_counter', 0) or 0}
            d.update(X.definition_extras(cls))
            impl, why = translate(cls)
            e = {'key': f'artifact:{key}', 'kind': 'artifact', 'name': cls.name, 'line': line_of(cls), 'definition': d,
                 'image': image_of('artifact', key), 'impl': impl, 'why': why}
            if 'questGoal' in d:
                e['overlay'] = image_of('artifact', key, 'overlay')
            entries.append(e)
        for key in sorted(set(cat.enchantments) - set(WZ_CORE_CATALOG.enchantments), key=str):
            cls = cat.enchantments[key]
            d = {'name': cls.name, 'description': text_of('enchantment', key), 'initialCounter': getattr(cls, 'initial_counter', 0) or 0}
            impl, why = translate(cls)
            entries.append({'key': f'enchantment:{key}', 'kind': 'enchantment', 'name': cls.name, 'line': line_of(cls),
                            'definition': d, 'image': image_of('enchantment', key), 'impl': impl, 'why': why})
    finally:
        if PR:
            PR.CX = saved_cx
    return json.dumps({'ok': True, 'entries': entries}, default=str)

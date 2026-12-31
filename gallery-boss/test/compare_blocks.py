# The same random games twice, with the Python cards and with their block versions: everything on the table must stay the same.
#   python3.14 compare_blocks.py <blocks folder> <deltacards checkout with custom_content = gallery cards> <games> [seed] [all]   (all: every converted gallery card, not just batch 4)
import sys, os, json, random, dataclasses, collections, time
B, DC, N = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]); base_seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
sys.path.insert(0, DC); sys.path.insert(0, '/home/claude/tools/blocks'); os.chdir(DC)
import wz_ir_ext as W
from pathlib import Path
from deltacards.content.loader import load, load_standard_catalog
from deltacards.content.catalog import normalize_content_name as ncn
from deltacards.engine.game import Game
from deltacards.engine.runner import GameRunner
from deltacards.model.player import Player
from deltacards.model.enums import PlayerId
from deltacards.model.requests import *
from deltacards.model.requests import MulliganResponse, PlayerActionResponse, ChoiceResponse, EndTurn, PendingMulliganRequest, PendingPlayerActionRequest, PendingChoiceRequest
base = load_standard_catalog(); ids = {}
for s in ('events', 'gallery'):
    for f in sorted(os.listdir(f'{B}/{s}')):
        if f.startswith('pack-'): b = W.build_override_catalog(json.load(open(f'{B}/{s}/{f}')), base=base); base = b.catalog; ids.update(b.assigned_ids)
CAT = load(content_paths=[Path(DC + '/custom_content')]); M = next(m for m in list(sys.modules.values()) if hasattr(m, 'IDS') and hasattr(m, 'NOTES'))
man = json.load(open(f'{B}/gallery/manifest.json'))['entities']
impl, arts, enchs, souls = dict(CAT.card_implementations), dict(CAT.artifacts), dict(CAT.enchantments), dict(CAT.souls)
def same(o, c):
    c.name = o.name; c.definition_id = getattr(o, 'definition_id', None); return c
swapped = []
for k, e in man.items():
    key = k[2:]; new = ids[e['contentId']] if e['contentId'] in ids else None
    if key in M.IDS: impl[M.IDS[key][0]] = base.card_implementations[new]; swapped.append(M.IDS[key][0])
    elif key in M.SOULS: souls[M.SOULS[key][0]] = same(CAT.souls[M.SOULS[key][0]], base.souls[M.SOULS[key][0]])
    elif key in M.ARTIFACTS: i = M.ARTIFACTS[key][0]; arts[i] = same(CAT.artifacts[i], base.artifacts[new])
    elif key in M.ENCHANTMENTS: i = M.ENCHANTMENTS[key]; enchs[i] = same(CAT.enchantments[i], base.enchantments[new])
CAT_B = dataclasses.replace(CAT, card_implementations=impl, artifacts=arts, enchantments=enchs, souls=souls,
                            artifacts_by_name={ncn(a.name): a for a in arts.values()}, enchantments_by_name={ncn(a.name): a for a in enchs.values()})
new = [i for i in swapped if (i >= M.G + 85 or 'all' in sys.argv) and i != M.IDS['11m:0'][0]]   # (in blocks it uses the story pieces' Chasing Spears)
# the engine never learned that these cards start with Shock, Support… on: pool cards' templates already say so
# FOCUS=1cc:1,1cg:0 plays decks of only these (and a few fillers); RICH=1 gives both players 10 G at every step
if os.environ.get('FOCUS'): new = [M.IDS[k][0] for k in os.environ['FOCUS'].split(',')] + [M.IDS[k][0] for k in ('12z:0', '17z:0')]
played = collections.Counter()
SOULS = [M.SWITCH_SOUL, 'KINDNESS', 'JUSTICE', 'BRAVERY', 'PATIENCE', 'INTEGRITY', 'PERSEVERANCE', 'DETERMINATION']
ART = [M.ARTIFACTS['19y:0'][0], M.ARTIFACTS['12k:0'][0], M.ARTIFACTS['16v:0'][0], M.ARTIFACTS['139:0'][0], 10, 12, 15]
nm = lambda c: c.template.name
def state(g):
    return [[p.hp, p.gold, [(nm(c), c.cost, getattr(c, 'attack', None), getattr(c, 'hp', None), int(c.keywords), sorted((str(k), v) for k, v in c.statuses.items())) for z in (p.hand, p.board, p.deck) for c in z.cards],
             sorted(map(nm, p.dustpile.cards)), [(a.name, a.counter, a.active) for a in p.artifacts], [e.name for e in g.active_enchantments(p)]] for p in g.players.values()]
def play(cat, seed):
    r = random.Random(seed); pls = []
    for pid in (PlayerId.P1, PlayerId.P2):
        s = r.choice(SOULS); ok = [i for i in new if cat.cards.get(i).soul_id is None or cat.cards.get(i).soul_id == s]
        pls.append(Player(pid, deck=tuple(r.choice(ok) for _ in range(25)), soul_id=s, artifact_ids=(r.choice(ART),)))
    g = Game(tuple(pls), content=cat, seed=seed); run = GameRunner(g); tr = []; last = 'start'
    try:
        upd = run.resolve_until_blocked()
        for _ in range(1500):
            tr.append((last, state(g)))
            if g.game_over or not upd.pending: break
            if os.environ.get('RICH'):
                for p in g.players.values(): p.gold = 10
            q = upd.pending[0]
            if isinstance(q, PendingMulliganRequest): a = MulliganResponse(request_id=q.request_id, player_id=q.player_id, replace_card_ids=()); last = 'mulligan'
            elif isinstance(q, PendingPlayerActionRequest):
                acts = [x for x in run.legal_player_actions(q.player_id) if not isinstance(x, EndTurn)]
                act = r.choice(acts) if acts and r.random() < .9 else EndTurn(); c = g.entities.get(getattr(act, 'card_id', getattr(act, 'attacker_id', None)))
                last = type(act).__name__ + ' ' + (nm(c) if c is not None else ''); a = PlayerActionResponse(request_id=q.request_id, player_id=q.player_id, action=act)
            else: o = r.choice(q.prompt.options); last = 'choose'; a = ChoiceResponse(request_id=q.request_id, player_id=q.player_id, selected_option_ids=(o.id,))
            run.provide_input(a); upd = run.resolve_until_blocked()
    except Exception as e:
        c = e
        while c.__cause__ or c.__context__: c = c.__cause__ or c.__context__
        tr.append(('CRASH ' + last, type(c).__name__ + ' ' + str(c)[:200]))
    played.update(t[0] for t in tr if t[0].startswith(('Play', 'CRASH')))
    return tr
res = collections.Counter(); why = collections.Counter(); ex = {}
for s in range(base_seed, base_seed + N):
    A, Z = play(CAT, s), play(CAT_B, s)
    if A == Z: res['same'] += 1; continue
    res['different'] += 1; k = next((i for i, (x, y) in enumerate(zip(A, Z)) if x != y), min(len(A), len(Z)) - 1); lbl = A[k][0]; why[lbl] += 1
    if lbl not in ex:
        d = []
        def diff(x, y, path=''):
            if type(x) in (list, tuple) and type(y) in (list, tuple) and len(x) == len(y):
                for i, (u, v) in enumerate(zip(x, y)): diff(u, v, f'{path}.{i}')
            elif x != y: d.append((path, str(x)[:160], str(y)[:160]))
        diff(A[k][1], Z[k][1]); ex[lbl] = (s, k, d[:3], [t[0] for t in A[max(0, k - 3):k + 1]])
print(dict(res), len(new), 'cards')
for l, n in why.most_common(25): print(n, 'x', l, ex[l])

print('not played:', sorted(CAT.cards.get(i).name for i in new if not any(k.endswith(' ' + CAT.cards.get(i).name) for k in played)))
print('crashes:', sum(v for k, v in played.items() if k.startswith('CRASH')))

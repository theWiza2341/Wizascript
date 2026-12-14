# The Gallery boss (Wizascript py/gallery.py) with the real gallery cards and pool.json.
import sys, os, random, json, traceback
sys.path.insert(0, '/dc'); os.chdir('/dc')
from pathlib import Path
from deltacards.content.loader import load
from deltacards.engine.game import Game
from deltacards.engine.runner import GameRunner
from deltacards.model.player import Player
from deltacards.model.enums import PlayerId, CardZone, CardRarity
from tests.rig import TestRig, RigConfig

CAT = load(content_paths=[Path('/dc/custom_content')])
G = next(m for m in list(sys.modules.values()) if hasattr(m, 'build_deck') and hasattr(m, 'pick_artifacts'))
POOL = G.load_pool()
BY_ID = {c['id']: c for c in POOL if c.get('id')}
out, res = [], []
def check(name, ok, extra=''):
    res.append(bool(ok)); out.append(f"{'PASS' if ok else 'FAIL'}  {name}{'' if ok else '  ' + str(extra)[:400]}")

MAXC = {'LEGENDARY': 1, 'EPIC': 2, 'RARE': 3, 'COMMON': 3, 'BASE': 3, 'DETERMINATION': 1}
def legal(ids):
    from collections import Counter
    for cid, n in Counter(ids).items():
        r = str(BY_ID[cid]['rarity']).partition('_')[2]
        if n > MAXC[r]:
            return False, (BY_ID[cid]['name'], n)
    return True, None

# ---- deck builder over many seeds
bad, dts, quests_ok, sizes = [], set(), True, set()
for seed in range(300):
    ids, quests = G.build_deck(POOL, random.Random(seed))
    sizes.add(len(ids))
    n_dt = sum(1 for i in ids if str(BY_ID[i]['rarity']).endswith('DETERMINATION'))
    ok, why = legal(ids)
    if n_dt != 1 or not ok or any(BY_ID[i].get('deck') is not True for i in ids):
        bad.append((seed, n_dt, why))
    dt = next(i for i in ids if str(BY_ID[i]['rarity']).endswith('DETERMINATION'))
    dts.add(BY_ID[dt]['name'])
    want = {BY_ID[i]['quest'] for i in set(ids) if BY_ID[i].get('quest')}
    if set(quests) != want:
        quests_ok = False
check('deck builder: always 25 cards', sizes == {25}, sizes)
check('deck builder: exactly 1 DT, copies within the legal max, only tagged deck cards (300 seeds)', not bad, bad[:3])
check('deck builder: every DT shows up across seeds', dts == {c['name'] for c in POOL if str(c.get('rarity','')).endswith('DETERMINATION') and c.get('deck')}, dts)
check('deck builder: a quest for each quest card in the deck (DT and Shadow Mantle)', quests_ok)
ids, q = G.build_deck([c for c in POOL if not str(c.get('rarity','')).endswith('DETERMINATION')], random.Random(1))
check('deck builder: no DT in the pool -> 25 non-DT cards', len(ids) == 25 and legal(ids)[0])
tiny = [c for c in POOL if c.get('deck')][:2]
ids, q = G.build_deck(tiny, random.Random(1))
check('deck builder: a tiny pool still makes 25 (repeats)', len(ids) == 25)
check('deck builder: an empty pool gives Dummies', G.build_deck([], random.Random(1))[0] == [1] * 25)

# ---- artifacts
picks = {tuple(G.pick_artifacts(POOL, random.Random(s))) for s in range(50)}
arts = {c['artifact']: c for c in POOL if c.get('artifact')}
check('boss artifacts: one Legendary or the tagged non-Legendary one(s), never quests/tokens', all(
    (len(p) == 1) and arts[p[0]].get('boss') for p in picks) and len(picks) >= 2, picks)

# ---- a real game against the boss
def game(seed=5):
    p1 = Player(PlayerId.P1, deck=tuple([2] * 25), soul_id='KINDNESS', artifact_ids=(2, 4))
    p2 = Player(PlayerId.P2, deck=tuple([1] * 25), soul_id='GALLERY', artifact_ids=(7100901,) + tuple(G.pick_artifacts(POOL, random.Random(seed))))
    g = Game((p1, p2), content=CAT, seed=seed)
    rig = TestRig(game=g, runner=GameRunner(g, no_initial_shuffle=True), config=RigConfig(auto_mulligan=True))
    rig.resolve_until_blocked()
    return rig

try:
    r = game()
    b = r.game.player(PlayerId.P2)
    cards = list(b.hand.cards) + list(b.deck.cards)
    real = [c for c in cards if c.template.id != 1]
    check('soul swaps the 25 Dummies for the gallery deck', len([c for c in cards if c.template.id in BY_ID]) == 25 and not [c for c in cards if c.template.id == 1], [c.template_name for c in cards][:10])
    dt = [c for c in cards if c.template.rarity is CardRarity.DETERMINATION]
    qnames = {a.name for a in b.artifacts}
    want = {BY_ID[c.template.id].get('quest') for c in cards if BY_ID.get(c.template.id, {}).get('quest')}
    have = {a.definition_id for a in b.artifacts}
    check('the deck has 1 DT and its quest is set up', len(dt) == 1 and want <= have, (len(dt), want, have))
    check('the boss keeps Balance + its gallery artifact(s)', 7100901 in have, have)
    # Balance: a card in hand gets Balance (1) at the boss's turn end, then +1 per turn end (max 3); a card in hand
    # that already has 3 gets -1 cost instead (min 0). 4 turn ends: 1, 2, 3 counters, then -1 cost.
    def end_round():
        if r.game.turn_player.id is PlayerId.P1:
            r.p1.end_turn()
        r.p2.end_turn() if r.game.turn_player.id is PlayerId.P2 and not r.game.pending_requests_for(PlayerId.P2) else None
    # drive: P1 ends, the boss (a CPU here would play) just ends via the rig
    hand0 = {c.id: c.cost for c in b.hand.cards}
    for _ in range(4):
        if r.game.turn_player.id is PlayerId.P1: r.p1.end_turn()
        if r.game.turn_player.id is PlayerId.P2: r.p2.end_turn()
    bal = getattr(r.game, 'wz_balance', {})
    kept = [c for c in b.hand.cards if c.id in hand0 and hand0[c.id] > 0]
    check('Balance: cards held 4 boss turn ends have 3 counters (the max)', kept and all(bal.get(c.id) == 3 for c in kept), [(c.template_name, bal.get(c.id)) for c in kept])
    check('Balance: and -1 cost (4th turn end), never below 0', kept and all(c.cost == max(0, hand0[c.id] - 1) for c in kept), [(c.template_name, hand0[c.id], c.cost) for c in kept])
except Exception as e:
    check('boss game runs', False, traceback.format_exc()[-800:])

print('\n'.join(out)); print(f"{sum(res)}/{len(res)} passed")

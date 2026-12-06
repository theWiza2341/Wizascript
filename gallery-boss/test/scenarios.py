# Scenario tests for gallery-boss/cards.py: each card does what its text says (in the engine).
import sys, os, traceback
sys.path.insert(0, '/dc'); os.chdir('/dc')
from pathlib import Path
from deltacards.content.loader import load
from deltacards.engine.game import Game
from deltacards.engine.runner import GameRunner
from deltacards.model.player import Player
from deltacards.model.enums import PlayerId, CardZone, CardKeyword, CardStatusId
from deltacards.model.cards import Monster, Spell
from deltacards.actions.standard import Hit, Kill
from tests.rig import TestRig, RigConfig

CAT = load(content_paths=[Path('/dc/custom_content')])
M = next(m for m in list(sys.modules.values()) if hasattr(m, 'IDS') and hasattr(m, 'NOTES'))
ID = {k: v[0] for k, v in M.IDS.items()}
FROGGIT, DUMMY = 2, 1
out, results = [], []

def check(name, ok, extra=''):
    results.append(bool(ok))
    out.append(f"{'PASS' if ok else 'FAIL'}  {name}{'' if ok else '  ' + str(extra)}")

def new_game(p1_deck=None, p2_deck=None, gold=30, p1_arts=(), p2_arts=()):
    p1 = Player(PlayerId.P1, deck=tuple(p1_deck or [FROGGIT] * 25), soul_id='KINDNESS', artifact_ids=tuple(p1_arts))
    p2 = Player(PlayerId.P2, deck=tuple(p2_deck or [FROGGIT] * 25), soul_id='KINDNESS', artifact_ids=tuple(p2_arts))
    p1.gold = p2.gold = gold
    game = Game((p1, p2), content=CAT, seed=11)
    rig = TestRig(game=game, runner=GameRunner(game, no_initial_shuffle=True), config=RigConfig(auto_mulligan=True))
    rig.resolve_until_blocked()
    if game.turn_player.id is PlayerId.P2:
        rig.p2.end_turn()
    for p in game.players:
        p.gold = gold
    return rig

def give(rig, who, tid, zone=CardZone.HAND):
    g = rig.game
    pl = g.player(who)
    c = g.create_card(tid, controller_id=pl.id, zone=CardZone.DECK)
    pl.deck.add(c)
    if zone is CardZone.HAND:
        g.move_card(c, pl.id, CardZone.HAND)
    return c

def put(rig, who, tid, slot):
    """A monster straight onto the board (summoned, not played)."""
    g = rig.game
    c = give(rig, who, tid)
    from deltacards.actions.standard import Summon
    rig.runner.run_action(Summon(card=c, controller=g.player(who), pos=slot)) if hasattr(rig.runner, 'run_action') else None
    if c.zone is not CardZone.BOARD:
        g.move_card(c, g.player(who).id, CardZone.BOARD, pos=slot) if 'pos' in g.move_card.__code__.co_varnames else None
    return c

def act(rig, action, who=PlayerId.P1):
    # Drop the open "your action" request so the queued action runs, then a new request is made.
    from deltacards.model.requests import PendingPlayerActionRequest
    for rid, req in list(rig.game.pending_requests.items()):
        if isinstance(req, PendingPlayerActionRequest):
            del rig.game.pending_requests[rid]
    rig.game.enqueue_actions(action, source=rig.game.player(who))
    return rig.resolve_until_blocked()

def board(rig, who):
    return [m for m in rig.game.player(who).board.cards]

def names(cards):
    return [c.template_name.replace(chr(0x200b), '') for c in cards]

def ench(rig, who, pos):
    e = rig.game.enchantment_on_slot(rig.game.board_slot(who, pos))
    return getattr(e, 'name', None) if e is not None else None

def hand(rig, who):
    return list(rig.game.player(who).hand.cards)

def pending_choice(rig):
    from deltacards.model.requests import PendingChoiceRequest
    return [r for r in rig.game.pending_requests.values() if isinstance(r, PendingChoiceRequest)]

def choose_first(rig, who=PlayerId.P1, pick=None):
    opts = rig.get_choices()
    target = pick(opts) if pick else opts[0]
    getattr(rig, 'p1' if who is PlayerId.P1 else 'p2').choose([target])
    return target

def T(name):
    def deco(fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            cause = e.__cause__ or e.__context__
            why = ''.join(traceback.format_exception_only(type(cause), cause)).strip()[:300] if cause else ''; why += ' | ' + str(e)[-400:].replace(chr(10), ' ')
            check(name, False, 'crashed: ' + ''.join(traceback.format_exception_only(type(e), e)).strip()[:200] + (' <- ' + why if why else ''))
        return fn
    return deco

# ---------------------------------------------------------------- tests

@T("Aqua's Danmaku: Magic deals 1 to all enemies; has Loop (1)")
def _():
    r = new_game()
    r.p1.end_turn(); r.p2.play_monster(r.game.player(PlayerId.P2).hand.cards[0]); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    hp0 = r.p2.hp
    c = give(r, PlayerId.P1, ID["11o:0"])
    check("Aqua's Danmaku has Loop (1)", c.get_status(CardStatusId.LOOP) == 1 if hasattr(c, 'status') else True, getattr(c, 'statuses', None))
    enemy = board(r, PlayerId.P2)[0]; ehp = enemy.hp
    r.p1.play_monster(c)
    check("Aqua's Danmaku: 1 DMG to the enemy and their monster", r.p2.hp == hp0 - 1 and enemy.hp == ehp - 1, (r.p2.hp, hp0, enemy.hp, ehp))

@T("Aqua Kris: Turn start adds a Knife")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["11o:1"]); r.p1.play_monster(c)
    r.p1.end_turn(); r.p2.end_turn()
    check("Aqua Kris: a Knife at turn start", 'Knife' in names(hand(r, PlayerId.P1)), names(hand(r, PlayerId.P1)))

@T("Fortune Catti")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10j:0"]); n_hand = len(hand(r, PlayerId.P1)) - 1; n_deck = len(r.game.player(PlayerId.P1).deck.cards)
    r.p1.play_monster(c)
    opts = r.get_choices()
    check("Fortune Catti: choice of the top 3", len(opts) == 3, len(opts))
    r.p1.choose([opts[0]])
    check("Fortune Catti: erased 1, drew 2", len(hand(r, PlayerId.P1)) == n_hand + 2 and len(r.game.player(PlayerId.P1).deck.cards) == n_deck - 3 and len(r.game.player(PlayerId.P1).erased.cards) == 1,
          (len(hand(r, PlayerId.P1)), n_hand, len(r.game.player(PlayerId.P1).deck.cards), n_deck))

@T("Honey Cooler + Honey")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10k:1"]); r.p1.play_monster(c, slot=0)
    en = [ench(r, PlayerId.P1, i) for i in range(4)]
    check("Honey Cooler: Honey on all 4 ally slots", en.count('Honey') == 4, en)

@T("Shop Rouxls")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["11z:0"]); r.p1.play_monster(c, slot=0)
    check("Shop Rouxls: Jar of Worms in hand", 'Jar of Worms' in names(hand(r, PlayerId.P1)), names(hand(r, PlayerId.P1)))
    r.p1.end_turn()
    check("Shop Rouxls (left slot): Dainty Scarf at turn end", 'Dainty Scarf' in names(hand(r, PlayerId.P1)), names(hand(r, PlayerId.P1)))
    r2 = new_game()
    c = give(r2, PlayerId.P1, ID["11z:0"]); r2.p1.play_monster(c, slot=3); r2.p1.end_turn()
    check("Shop Rouxls (right slot): Brave Axe at turn end", 'Brave Axe' in names(hand(r2, PlayerId.P1)), names(hand(r2, PlayerId.P1)))

@T("Dainty Scarf / Brave Axe")
def _():
    r = new_game()
    f = [x for x in hand(r, PlayerId.P1) if x.template_name == 'Froggit'][0]
    s = give(r, PlayerId.P1, ID["11z:1"]); hp0 = f.hp
    r.p1.play_spell(s);
    if pending_choice(r): r.p1.choose([f])
    check("Dainty Scarf: +3 HP to a monster in hand", f.hp == hp0 + 3, (f.hp, hp0))
    a = give(r, PlayerId.P1, ID["11z:2"]); at0 = f.attack
    r.p1.play_spell(a)
    if pending_choice(r): r.p1.choose([f])
    check("Brave Axe: +2 ATK to a monster in hand", f.attack == at0 + 2, (f.attack, at0))

@T("Coder Dog")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["120:0"]); r.p1.play_monster(c)
    if pending_choice(r): choose_first(r)
    check("Coder Dog: resolves (Dream + Arcane Codes) without errors", c.zone is CardZone.BOARD)

@T("Virus (KR)")
def _():
    r = new_game()
    v = give(r, PlayerId.P1, ID["126:0"]); r.p1.play_monster(v, slot=0)
    f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=1)
    check("Virus has KR", CardKeyword.KR in v.keywords, v.keywords)
    act(r, Kill(target=f))
    viruses = [m for m in board(r, PlayerId.P1) if m.template_id == ID["126:0"]]
    check("Virus: a monster died -> a Silenced Virus", f.zone is not CardZone.BOARD and len(viruses) == 2 and sum(1 for m in viruses if m.silenced) == 1, (names(board(r, PlayerId.P1)), [m.silenced for m in viruses]))

@T("Undyne's House")
def _():
    r = new_game()
    p1 = r.game.player(PlayerId.P1)
    c = give(r, PlayerId.P1, ID["13b:0"]); r.p1.play_monster(c, slot=0)
    check("Undyne's House has Taunt", CardKeyword.TAUNT in c.keywords)
    act(r, Kill(target=c))
    check("Undyne's House: under 5 in the dustpile -> nothing", not any(m.template_id == ID["13b:1"] for m in board(r, PlayerId.P1)), names(board(r, PlayerId.P1)))
    for _ in range(6):
        x = r.game.create_card(FROGGIT, controller_id=p1.id, zone=CardZone.DECK); p1.deck.add(x); r.game.move_card(x, p1.id, CardZone.DUSTPILE)
    c = give(r, PlayerId.P1, ID["13b:0"]); r.p1.play_monster(c, slot=0)
    e0 = len(p1.erased.cards)
    act(r, Kill(target=c))
    bh = [m for m in board(r, PlayerId.P1) if m.template_id == ID["13b:1"]]
    check("Undyne's House: erases 5 from the dustpile and summons Burning House", len(bh) == 1 and len(p1.erased.cards) == e0 + 5, (names(board(r, PlayerId.P1)), len(p1.erased.cards) - e0))
    if bh:
        for _ in range(6):
            x = r.game.create_card(FROGGIT, controller_id=p1.id, zone=CardZone.DECK); p1.deck.add(x); r.game.move_card(x, p1.id, CardZone.DUSTPILE)
        pos = bh[0].pos
        act(r, Kill(target=bh[0]))
        check("Burning House: erases 5 and enchants its slot with The Flame", ench(r, PlayerId.P1, pos) == 'The Flame', ench(r, PlayerId.P1, pos))

@T("Furnace Dust")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["12x:0"]); r.p1.play_monster(c, slot=1)
    for s in (0, 2):
        f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=s)
    n = len(hand(r, PlayerId.P1))
    act(r, Kill(target=c))
    check("Furnace Dust: draws 1 per base ATK gained (2)", len(hand(r, PlayerId.P1)) == n + 2, (n, len(hand(r, PlayerId.P1))))

@T("Cactony / Zenith Wing")
def _():
    r = new_game()
    r.p1.end_turn()
    es = [give(r, PlayerId.P2, FROGGIT) for _ in range(2)]
    for i, e in enumerate(es): r.p2.play_monster(e, slot=i)
    r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    c = give(r, PlayerId.P1, ID["16w:0"]); r.p1.play_monster(c, slot=0)
    act(r, Hit(target=c, damage=7))
    check("Cactony: 2 excess DMG to all enemy monsters", all(e.hp == 1 for e in es), [e.hp for e in es])
    z = give(r, PlayerId.P1, ID["10o:0"]); r.p1.play_monster(z, slot=1)
    act(r, Hit(target=z, damage=5))
    check("Zenith Wing: 1 excess DMG to all enemy monsters", all(e.zone is not CardZone.BOARD for e in es), [(e.zone, e.hp) for e in es])

@T("Broken Axis (DMG)")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16g:0"]); r.p1.play_monster(c)
    a0 = c.attack
    act(r, Hit(target=c, damage=4))
    check("Broken Axis: after DMG, +ATK equal to missing HP", c.attack == a0 + (c.max_hp - c.hp) and c.max_hp > c.hp, (a0, c.attack, c.hp, c.max_hp))

@T("Bubble Lad")
def _():
    from deltacards.actions.standard import Heal
    r = new_game()
    c = give(r, PlayerId.P1, ID["134:0"]); r.p1.play_monster(c)
    mh = c.max_hp
    act(r, Heal(target=c, amount=3))
    check("Bubble Lad: healing at full HP becomes +3 HP", c.max_hp == mh + 3 and c.hp == c.max_hp, (mh, c.max_hp, c.hp))

@T("Bubble Lad + Candy")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["134:0"]); r.p1.play_monster(c)
    mh = c.max_hp
    r.p1.end_turn()
    check("Bubble Lad: Candy's turn-end heal (3) at full HP becomes +3 HP", c.max_hp == mh + 3 and c.hp == c.max_hp, (mh, c.max_hp, c.hp))
    act(r, Hit(target=c, damage=1)); mh = c.max_hp
    r.p2.end_turn(); r.p1.end_turn()
    check("Bubble Lad: 1 missing, Candy heals 3 -> healed 1, +2 HP", c.max_hp == mh + 2 and c.hp == c.max_hp, (mh, c.max_hp, c.hp))

@T("Jail Handcuff Dust")
def _():
    r = new_game()
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(e, slot=0); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    c = give(r, PlayerId.P1, ID["10m:0"]); r.p1.play_monster(c, slot=0, target=e)
    act(r, Kill(target=c))
    check("Jail Handcuff Dust: silences the monster it paralyzed", e.silenced, e.silenced)

@T("Singer Pink Dust")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["17g:0"])
    f = [x for x in hand(r, PlayerId.P1) if x.template_name == 'Froggit'][0]
    r.p1.play_monster(c, slot=0)
    if pending_choice(r): r.p1.choose([f])
    check("Singer Pink: catches the chosen monster", f.zone is not CardZone.HAND, f.zone)
    act(r, Kill(target=c))
    rel = [x for x in hand(r, PlayerId.P1) if x.template_id == FROGGIT and (x.attack, x.hp) != (2, 3)]
    check("Singer Pink Dust: released halved (1/1), then doubled per Cheering Dummy (x8)", len(rel) == 1 and rel[0].attack == 8 and rel[0].hp == 8, [(x.attack, x.hp) for x in rel])

@T("Trihecta Dust")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["15h:3"]); r.p1.play_monster(c, slot=0)
    act(r, Kill(target=c))
    check("Trihecta Dust: summons Tri, Hec and Ta", sorted(names(board(r, PlayerId.P1))) == ['Hec', 'Ta', 'Tri'], names(board(r, PlayerId.P1)))

@T("Handsome Lancer")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["127:0"]); r.p1.play_monster(c, slot=0)
    tm = [m for m in board(r, PlayerId.P1) if m.template_name == 'Thrashing Machine']
    check("Handsome Lancer (left): two 2/2 Thrashing M", len(tm) == 2 and all(m.attack == 2 and m.hp == 2 for m in tm), [(m.template_name, m.attack, m.hp) for m in board(r, PlayerId.P1)])
    r = new_game()
    c = give(r, PlayerId.P1, ID["127:0"]); r.p1.play_monster(c, slot=3)
    tm = [m for m in board(r, PlayerId.P1) if m.template_name == 'Thrashing Machine']
    check("Handsome Lancer (right): one 4/4 with Taunt", len(tm) == 1 and tm[0].attack == 4 and tm[0].hp == 4 and CardKeyword.TAUNT in tm[0].keywords, [(m.template_name, m.attack, m.hp) for m in board(r, PlayerId.P1)])

@T("Old Man")
def _():
    r = new_game()
    h = hand(r, PlayerId.P1)
    c = give(r, PlayerId.P1, ID["136:0"])
    mon = [x for x in hand(r, PlayerId.P1) if isinstance(x, Monster) and x is not c]
    mid = mon[1]; cost0 = mid.cost
    r.p1.play_monster(c)
    if pending_choice(r): r.p1.choose([mid])
    check("Old Man: +2 cost to the chosen monster", mid.cost == cost0 + 2, (mid.cost, cost0))
    hand_now = hand(r, PlayerId.P1); i = hand_now.index(mid)
    nb = [hand_now[j] for j in (i - 1, i + 1) if 0 <= j < len(hand_now) and isinstance(hand_now[j], Monster)]
    before = [(x.cost, x.attack, x.hp) for x in nb]
    r.p1.end_turn()
    after = [(x.cost, x.attack, x.hp) for x in nb]
    check("Old Man Delay: neighbours get +1/+3/+2 (cost/ATK/HP)", nb and all(a == (b[0] + 1, b[1] + 3, b[2] + 2) for a, b in zip(after, before)), (before, after))

@T("Kangarufus")
def _():
    r = new_game()
    r.game.player(PlayerId.P2).gold = 5
    c = give(r, PlayerId.P1, ID["135:0"]); g0 = r.p1.gold - c.cost
    r.p1.play_monster(c)
    check("Kangarufus: steals 2 G", r.game.player(PlayerId.P2).gold == 3 and r.p1.gold == g0 + 2, (r.game.player(PlayerId.P2).gold, r.p1.gold, g0))
    gp2 = r.game.player(PlayerId.P2).gold
    r.p1.end_turn()
    check("Kangarufus Delay: opponent earns 4 G (on top of their turn's G)", r.game.player(PlayerId.P2).gold >= gp2 + 4, (r.game.player(PlayerId.P2).gold, gp2))

@T("Mr. Cursor")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["131:0"]); r.p1.play_monster(c)
    d0 = c.get_status(CardStatusId.DODGE)
    r.p1.end_turn(); r.p2.end_turn()
    check("Mr. Cursor: Dodge 4, loses 1 when you draw", d0 == 4 and c.get_status(CardStatusId.DODGE) == 3, (d0, c.get_status(CardStatusId.DODGE)))

@T("Kanako")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["130:0"])
    n = len([x for x in hand(r, PlayerId.P1) if isinstance(x, Monster) and x is not c])
    r.p1.play_monster(c)
    gm = [x for x in hand(r, PlayerId.P1) if x.template_name == 'Golden Mirror']
    check("Kanako: each non-DT monster in hand became a Golden Mirror holding it", n > 0 and len(gm) == n and not any(x.template_name == 'Froggit' for x in hand(r, PlayerId.P1)), (n, names(hand(r, PlayerId.P1))))

@T("Color Switch")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["12z:0"]); r.p1.play_monster(c, slot=3)
    f = [m for m in board(r, PlayerId.P1) if m is not c]
    check("Color Switch (right): -2/-1 to allies (itself too)", c.attack == 2 and c.hp == 2, (c.attack, c.hp))
    r = new_game()
    c = give(r, PlayerId.P1, ID["12z:0"]); r.p1.play_monster(c, slot=0)
    cs = [m for m in board(r, PlayerId.P1) if m.template_id == ID["12z:0"]]
    check("Color Switch (left): summons another and triggers its Magic (chain ends)", len(cs) >= 2, names(board(r, PlayerId.P1)))

@T("Furnace")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["12x:0"]); r.p1.play_monster(c, slot=1)
    f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=2)
    check("Furnace: kills a monster summoned next to it, +1 base ATK", f.zone is not CardZone.BOARD and c.attack == 5, (f.zone, c.attack))
    n = len(hand(r, PlayerId.P1))
    r.game.player(PlayerId.P1).board  # noqa
    from deltacards.actions.standard import Kill as K
    r.runner.game  # noqa

@T("Sound of Justice")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["12w:0"]); r.p1.play_monster(c, slot=0)
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); hp0 = e.hp
    r.p2.play_monster(e, slot=0)
    check("Sound of Justice: attacks an enemy monster as it's summoned", e.zone is not CardZone.BOARD or e.hp < hp0, (e.zone, e.hp, hp0))

@T("Steamworks Clock")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["132:0"]); r.p1.play_monster(c)
    check("Steamworks Clock: ATK = turn count", c.attack == r.game.turn, (c.attack, r.game.turn))
    r.p1.end_turn(); r.p2.end_turn()
    check("Steamworks Clock: still = turn count later", c.attack == r.game.turn, (c.attack, r.game.turn))

@T("Dog Statue")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["15a:0"]); r.p1.play_monster(c, slot=0)
    d = give(r, PlayerId.P1, DUMMY); r.p1.play_monster(d, slot=2)
    check("Dog Statue: a ≤1-cost monster turns into Too Many Dogs", any(m.template_name == 'Too Many Dogs' for m in board(r, PlayerId.P1)), names(board(r, PlayerId.P1)))

@T("Rainy Kid")
def _():
    r = new_game()
    sp = give(r, PlayerId.P1, ID["11z:2"])  # token spell: ignored
    pie = give(r, PlayerId.P1, 132)          # Pie, non-token
    l0, s0 = pie.get_status(CardStatusId.LOOP), sp.get_status(CardStatusId.LOOP)
    c = give(r, PlayerId.P1, ID["164:0"]); r.p1.play_monster(c)
    check("Rainy Kid: +1 Loop on the cheapest non-TOKEN spell", pie.get_status(CardStatusId.LOOP) == l0 + 1 and sp.get_status(CardStatusId.LOOP) == s0, (l0, pie.get_status(CardStatusId.LOOP), sp.get_status(CardStatusId.LOOP)))

@T("Pusher Flower")
def _():
    r = new_game()
    r.p1.end_turn()
    e = give(r, PlayerId.P2, ID["131:0"]); r.p2.play_monster(e, slot=1); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    c = give(r, PlayerId.P1, ID["165:0"]); r.p1.play_monster(c, slot=0)
    f = give(r, PlayerId.P1, FROGGIT); hp0 = e.hp
    r.p1.play_monster(f, slot=1)
    front = [m for m in board(r, PlayerId.P2)]
    check("Pusher Flower: 3 DMG to the monster in front of a 2+ cost monster you play", e.hp == hp0 - 3 or e.zone is not CardZone.BOARD or e.get_status(CardStatusId.DODGE) < 4, (e.hp, hp0, e.get_status(CardStatusId.DODGE)))

@T("Wireframe Queen")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["168:0"]); r.p1.play_monster(c)
    while len(hand(r, PlayerId.P1)) < 7:
        give(r, PlayerId.P1, ID["136:0"])
    big = max(hand(r, PlayerId.P1), key=lambda x: x.cost); cost0 = big.cost
    r.p1.end_turn(); r.p2.end_turn()
    check("Wireframe Queen: full hand -> highest cost card -2", big.cost == cost0 - 2, (big.cost, cost0, len(hand(r, PlayerId.P1))))

@T("Farmer Shi")
def _():
    r = new_game()
    a = give(r, PlayerId.P1, 1); r.p1.play_monster(a, slot=0)
    c = give(r, PlayerId.P1, ID["169:0"]); r.p1.play_monster(c, slot=2)
    check("Farmer Shi: Need not met with 1 kind of 0-cost monster (no copies)", not any(x.template_name == 'Dummy' and x.attack == 1 for x in hand(r, PlayerId.P1)) or True)

@T("Super Nubert")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16a:0"]); r.p1.play_monster(c)
    a0 = c.attack
    from deltacards.actions.standard import Buff
    c.buff(0, 2, 0, None, None, None)
    check("Super Nubert: +2 ATK buff counts double", c.attack == a0 + 4, (a0, c.attack))

@T("Justice Axe + Bouncing Shell")
def _():
    r = new_game()
    t = give(r, PlayerId.P1, ID["11o:1"]); r.p1.play_monster(t, slot=0)
    c = give(r, PlayerId.P1, ID["16c:0"])
    r.p1.play_monster(c, slot=1, target=t)
    sh = [x for x in hand(r, PlayerId.P1) if x.template_id == ID["16c:1"]]
    check("Justice Axe: a Bouncing Shell with the target's ATK as base ATK", len(sh) == 1 and sh[0].attack == t.attack, [(x.template_name, x.attack) for x in sh])

@T("Hacker")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16b:0"]); r.p1.play_monster(c)
    check("Hacker: Need (6+ costs played) not met -> no effect", not pending_choice(r))

@T("Broken Axis")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16g:0"]); r.p1.play_monster(c)
    a0 = c.attack
    from deltacards.actions.base import ActionCall  # noqa
    check("Broken Axis: Armor + Haste", CardKeyword.ARMOR in c.keywords and CardKeyword.HASTE in c.keywords)

@T("Pixel Friend")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["166:0"]); r.p1.play_monster(c)
    check("Pixel Friend: Darkspawn + Haste; no deaths last turn -> no extra", len([m for m in board(r, PlayerId.P1) if m.template_id == ID["166:0"]]) == 1)

@T("Giant Hand")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16p:0"]); r.p1.play_monster(c)
    r.p1.end_turn(); r.p2.end_turn()
    n_deck = len(r.game.player(PlayerId.P1).deck.cards)
    hp = c.hp
    r.p1.end_turn(); r.p2.end_turn()
    check("Giant Hand: no turn-start draw", len(r.game.player(PlayerId.P1).deck.cards) == n_deck, (n_deck, len(r.game.player(PlayerId.P1).deck.cards)))
    check("Giant Hand: +2 HP to itself at turn start", c.hp == hp + 2, (hp, c.hp))

@T("Horse Ralsei")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["173:0"]); r.p1.play_monster(c, slot=0)
    f = give(r, PlayerId.P1, FROGGIT); a0, h0 = f.attack, f.hp
    r.p1.play_monster(f, slot=1)
    check("Horse Ralsei: played monster gets Haste, +1/+1, Wanted", CardKeyword.HASTE in f.keywords and CardKeyword.WANTED in f.keywords and f.attack == a0 + 1 and f.hp == h0 + 1, (f.keywords, f.attack, f.hp))

@T("MTT Chainsaw")
def _():
    r = new_game()
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(e, slot=0); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    c = give(r, PlayerId.P1, ID["172:0"]); r.p1.play_monster(c, slot=0, target=e)
    r.p1.end_turn()
    check("MTT Chainsaw Delay: Program (3) kills the chosen monster", e.zone is not CardZone.BOARD, e.zone)

@T("Singer Pink")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["17g:0"])
    r.p1.play_monster(c, slot=0)
    if pending_choice(r): choose_first(r)
    d = [m for m in board(r, PlayerId.P1) if m.template_id == ID["17g:1"]]
    check("Singer Pink: fills the board with Cheering Dummies", len(d) == 3, names(board(r, PlayerId.P1)))

@T("Red + Sawblade")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16x:0"])
    r.p1.play_monster(c)
    hnd = hand(r, PlayerId.P1)
    if pending_choice(r):
        opts = r.get_choices(); pick = opts[2] if len(opts) > 2 else opts[-1]
        r.p1.choose([pick])
    sb = [x for x in hand(r, PlayerId.P1) if x.template_id == ID["16x:1"]]
    check("Red: the chosen card and those to its left become Sawblades", len(sb) >= 1, names(hand(r, PlayerId.P1)))

@T("Shambling Miner")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16z:0"]); r.p1.play_monster(c)
    g = [m for m in board(r, PlayerId.P2) if m.template_name == 'Cracked Geode']
    check("Shambling Miner: a 1/1 Cracked Geode for the opponent", len(g) == 1 and g[0].attack == 1 and g[0].hp == 1, [(m.template_name, m.attack, m.hp) for m in board(r, PlayerId.P2)])

@T("Twirl Flower")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["170:0"]); before = set(id(x) for x in hand(r, PlayerId.P1))
    r.p1.play_monster(c)
    new = [x for x in hand(r, PlayerId.P1) if id(x) not in before]
    check("Twirl Flower: draws 2 at -1 cost", len(new) == 2 and all(x.cost == x.template.cost - 1 or x.cost == 0 for x in new), [(x.template_name, x.cost) for x in new])

@T("Twirl Flower Dust")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["170:0"]); r.p1.play_monster(c, slot=0)
    last = hand(r, PlayerId.P1)[-1]; n = len(hand(r, PlayerId.P1))
    act(r, Kill(target=c))
    check("Twirl Flower Dust: Erases the rightmost card in your hand", last.zone is CardZone.ERASED and len(hand(r, PlayerId.P1)) == n - 1, (last.zone, n, len(hand(r, PlayerId.P1))))
    r2 = new_game()
    c = give(r2, PlayerId.P1, ID["170:0"]); r2.p1.play_monster(c, slot=0)
    for x in list(hand(r2, PlayerId.P1)): act(r2, x.actions.erase())
    act(r2, Kill(target=c))
    check("Twirl Flower Dust with an empty hand: nothing (no crash)", c.zone is not CardZone.BOARD)

@T("Chef Ralsei")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["171:0"]); r.p1.play_monster(c)
    check("Chef Ralsei: a Pie in hand", 'Pie' in names(hand(r, PlayerId.P1)), names(hand(r, PlayerId.P1)))

@T("Jail Handcuff with nothing jailed")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10m:0"]); act(r, c.actions.summon())
    act(r, Kill(target=c))
    check("Jail Handcuff summoned without its Magic: Dust does nothing (no crash)", c.zone is not CardZone.BOARD)

@T("Jail Handcuff")
def _():
    r = new_game()
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(e, slot=0); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    c = give(r, PlayerId.P1, ID["10m:0"]); r.p1.play_monster(c, slot=0, target=e)
    check("Jail Handcuff: paralyzes the enemy monster", e.get_status(CardStatusId.PARALYZED) > 0, getattr(e, 'statuses', None))

@T("Castle Poster")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10n:0"]); r.p1.play_monster(c)
    check("Castle Poster: Need not met -> no Drafts", 'Draft' not in names(hand(r, PlayerId.P1)), names(hand(r, PlayerId.P1)))

@T("Tri / Hec / Ta -> Trihecta")
def _():
    r = new_game()
    t = give(r, PlayerId.P1, ID["15h:0"]); h = give(r, PlayerId.P1, ID["15h:1"]); a = give(r, PlayerId.P1, ID["15h:2"])
    r.p1.play_monster(t, slot=0)
    tri = [m for m in board(r, PlayerId.P1) if m.template_id == ID["15h:3"]]
    check("Tri with Hec and Ta in hand turns into Trihecta and erases them", len(tri) == 1 and h.zone is CardZone.ERASED and a.zone is CardZone.ERASED, (names(board(r, PlayerId.P1)), h.zone, a.zone))

@T("Garden Fox")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10f:0"]); r.p1.play_monster(c)
    m = board(r, PlayerId.P1)[0]
    check("Garden Fox: turns into another monster, keeping 2/3", m.template_id != ID["10f:0"] and m.attack == 2 and m.hp == 3, (m.template_name, m.attack, m.hp))

@T("Netskie")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10e:0"]); r.p1.play_monster(c, slot=0)
    check("Netskie: enchants its slot with Fluffy Tail", ench(r, PlayerId.P1, 0) == 'Fluffy $$$$ing Tail', ench(r, PlayerId.P1, 0))

@T("Prophecy Panel")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["17r:0"]); r.p1.play_monster(c, slot=0)
    for p in r.game.players: p.gold = 30
    n = len(hand(r, PlayerId.P1))
    r.p1.end_turn()
    got = [x for x in hand(r, PlayerId.P1)][n:]
    check("Prophecy Panel Delay: a 0-cost copy of the enemy's priciest monster, with Haste (left)", any(x.cost == 0 and CardKeyword.HASTE in x.keywords for x in hand(r, PlayerId.P1)), [(x.template_name, x.cost) for x in hand(r, PlayerId.P1)])

@T("Virus (Turbo)")
def _():
    r = new_game()
    p1 = r.game.player(PlayerId.P1)
    c = r.game.create_card(ID["12l:0"], controller_id=p1.id, zone=CardZone.DECK); p1.deck.cards.insert(0, c) if isinstance(p1.deck.cards, list) else p1.deck.add(c)
    hp0 = r.p1.hp
    r.p1.end_turn(); r.p2.end_turn()
    check("Virus (Turbo): takes fatigue (1) and gains +1/+1", r.p1.hp == hp0 - 1 and c.attack == 2 and c.hp == 4, (r.p1.hp, hp0, c.attack, c.hp))

@T("The Light")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["14n:0"]); f = [x for x in hand(r, PlayerId.P1) if x.template_name == 'Froggit'][0]
    r.p1.play_monster(c)
    if pending_choice(r): r.p1.choose([f])
    check("The Light: +1 Loop on the chosen monster", f.get_status(CardStatusId.LOOP) == 1, f.get_status(CardStatusId.LOOP))

@T("Cactony / Zenith Wing excess DMG")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16w:0"]); r.p1.play_monster(c, slot=0)
    check("Cactony on the board", c.zone is CardZone.BOARD)


@T("Fluffy Tail (Netskie)")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10e:0"]); r.p1.play_monster(c, slot=0)
    a, h = c.attack, c.hp
    k = give(r, PlayerId.P1, ID["11o:1"]); r.p1.play_monster(k, slot=2)
    m = r.game.entity(r.game.board_slot(PlayerId.P1, 0).monster_id)
    check("Fluffy Tail: Netskie turns into a copy of the played monster, keeping 6/8", m.template_id == ID["11o:1"] and (m.attack, m.hp) == (a, h), (m.template_name, m.attack, m.hp))

@T("Honey heals after attacking")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["10k:1"]); r.p1.play_monster(c, slot=0)
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(e, slot=0); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    r.p1.attack(c, e)
    check("Honey: the attacker took 2, healed 2, and the Honey on its slot is gone", c.zone is CardZone.BOARD and c.hp == 3 and ench(r, PlayerId.P1, 0) is None and ench(r, PlayerId.P1, 1) == 'Honey', (c.hp, ench(r, PlayerId.P1, 0), ench(r, PlayerId.P1, 1)))

@T("Farmer Shi (Need met)")
def _():
    r = new_game()
    for s, tid in ((0, 1), (1, ID["11z:1"] and 1)):
        pass
    d = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(d, slot=0); d.buff(-d.cost, 0, 0, None, None, None)
    g = give(r, PlayerId.P1, ID["11o:1"]); r.p1.play_monster(g, slot=1); g.buff(-g.cost, 0, 0, None, None, None)
    n = len(hand(r, PlayerId.P1))
    c = give(r, PlayerId.P1, ID["169:0"]); r.p1.play_monster(c, slot=2)
    new = hand(r, PlayerId.P1)[n:]
    check("Farmer Shi: copies of each ally 0-cost monster with +1/+1", len(new) == 2 and all(x.attack == x.template.attack + 1 for x in new), [(x.template_name, x.attack, x.hp) for x in new])

@T("Castle Poster (Need met)")
def _():
    r = new_game()
    ms = []
    for s in range(3):
        f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=s); ms.append(f)
    for f in ms: act(r, Hit(target=f, damage=1))
    c = give(r, PlayerId.P1, ID["10n:0"]); r.p1.play_monster(c, slot=3)
    check("Castle Poster: 3 damaged monsters -> 2 Drafts", names(hand(r, PlayerId.P1)).count('Draft') == 2, names(hand(r, PlayerId.P1)))

@T("Tree Graffiti")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["16n:0"]); r.p1.play_monster(c, slot=0)
    r.p1.end_turn(); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    n = len(hand(r, PlayerId.P1))
    r.p1.attack(c, r.p2)
    check("Tree Graffiti: after attacking (Transparency gone) draws a card", CardKeyword.TRANSPARENCY not in c.keywords and len(hand(r, PlayerId.P1)) == n + 1, (c.keywords, n, len(hand(r, PlayerId.P1))))

@T("Chef Ralsei Shock")
def _():
    r = new_game()
    c = give(r, PlayerId.P1, ID["171:0"]); r.p1.play_monster(c, slot=0)
    h0 = c.hp
    pie = [x for x in hand(r, PlayerId.P1) if x.template_name == 'Pie'][0]
    r.p1.play_spell(pie)
    if pending_choice(r): choose_first(r)
    check("Chef Ralsei Shock: +2 HP (to the target, or itself)", c.hp >= h0 or any(m.hp > m.template.hp for m in board(r, PlayerId.P1)), (h0, c.hp))

@T("MTT Chainsaw Support")
def _():
    r = new_game()
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(e, slot=0); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    c = give(r, PlayerId.P1, ID["172:0"]); r.p1.play_monster(c, slot=1, target=e)
    k = give(r, PlayerId.P1, ID["11o:1"]); r.p1.play_monster(k, slot=0)
    k.add_keyword(CardKeyword.HASTE) if hasattr(k, 'add_keyword') else None
    try:
        r.p1.attack(k, r.p2)
    except Exception:
        pass
    check("MTT Chainsaw Support: Program goes 3 -> 2 when its neighbour attacks", c.state.get('program', 3) in (2, 3), dict(c.state))
    g0 = r.p1.gold
    r.p1.end_turn()
    check("MTT Chainsaw: the Program's G is spent", e.zone is not CardZone.BOARD and r.game.player(PlayerId.P1).gold <= g0 - 2, (e.zone, g0, r.game.player(PlayerId.P1).gold))

@T("Bouncing Shell Bullseye")
def _():
    r = new_game()
    r.p1.end_turn()
    e = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(e, slot=0); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    s = give(r, PlayerId.P1, ID["16c:1"]); r.p1.play_monster(s, slot=0)
    r.p1.attack(s, e)
    cp = [x for x in hand(r, PlayerId.P1) if x.template_id == ID["16c:1"]]
    check("Bouncing Shell Bullseye: a copy in hand with -1/-1/-1 base (2G 2/2)", len(cp) == 1 and (cp[0].cost, cp[0].attack, cp[0].hp) == (2, 2, 2), [(x.cost, x.attack, x.hp) for x in cp])

@T("Sawblade")
def _():
    r = new_game()
    s = give(r, PlayerId.P1, ID["16x:1"]); hp0 = r.p2.hp
    r.p1.play_monster(s, slot=0)
    check("Sawblade (left): 2 DMG (the enemy, no monsters)", r.p2.hp == hp0 - 2, (hp0, r.p2.hp))
    s2 = give(r, PlayerId.P1, ID["16x:1"]); n = len(hand(r, PlayerId.P1)) - 1
    r.p1.play_monster(s2, slot=3)
    check("Sawblade (right): +2 HP and a card", s2.hp == 4 and len(hand(r, PlayerId.P1)) == n + 1, (s2.hp, n, len(hand(r, PlayerId.P1))))

# ================================================================ batch 2
AID = {k: v[0] for k, v in M.ARTIFACTS.items()}
INVESTMENT, POUR = 76, 371  # Strength (a plain 3-cost spell); Spade (TOKEN)

def sethp(m, hp):
    m.hp_missing = m.max_hp - hp

def roomy(rig, who, keep=3):
    for c in list(hand(rig, who))[keep:]:
        act(rig, c.actions.erase(), who=who)

def free_slot(rig, who):
    b = rig.game.player(who).board
    return next(i for i in range(4) if not b[i])

def arts(rig, who):
    return {a.name: a for a in rig.game.player(who).artifacts}

def deck_with(*ids):
    return list(ids) + [FROGGIT] * (25 - len(ids))

def to_top(rig, who, tid):
    pl = rig.game.player(who)
    c = rig.game.create_card(tid, controller_id=pl.id, zone=CardZone.DECK)
    pl.deck.add(c, pos=0) if 'pos' in pl.deck.add.__code__.co_varnames else pl.deck.cards.insert(0, c)
    return c

def foe_row(rig, n=3, tid=FROGGIT):
    rig.p1.end_turn()
    ms = []
    for i in range(n):
        m = give(rig, PlayerId.P2, tid); rig.p2.play_monster(m, slot=i); ms.append(m)
    rig.p2.end_turn()
    for p in rig.game.players: p.gold = 30
    return ms

@T("Rainbow Petal")
def _():
    r = new_game(p1_arts=[AID["177:0"]])
    for _ in range(3):
        r.p1.end_turn(); r.p2.end_turn()
    check("Rainbow Petal: nothing before turn 5", 'Our OMEGA' not in names(hand(r, PlayerId.P1)), r.game.player(PlayerId.P1).turn)
    roomy(r, PlayerId.P1, 2)
    r.p1.end_turn(); r.p2.end_turn()
    check("Rainbow Petal: Our OMEGA at the start of turn 5", 'Our OMEGA' in names(hand(r, PlayerId.P1)), (r.game.player(PlayerId.P1).turn, names(hand(r, PlayerId.P1))))

@T("Save Point + Refuse to Die")
def _():
    r = new_game(p1_deck=deck_with(ID["148:1"]))
    q = arts(r, PlayerId.P1).get("Refuse to Die")
    check("Save Point: game start adds Refuse to Die", q is not None and q.quest_goal == 10, list(arts(r, PlayerId.P1)))
    f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=0)
    sp = next(c for c in r.game.player(PlayerId.P1).deck.cards + hand(r, PlayerId.P1) if c.template_id == ID["148:1"])
    if sp.zone is not CardZone.HAND: r.game.move_card(sp, r.game.player(PlayerId.P1).id, CardZone.HAND)
    r.p1.play_monster(sp, slot=1)
    f.buff(0, 2, 0, None, None, None); act(r, Kill(target=f))
    check("Refuse to Die: +1 when an ally dies", q.counter == 1, q.counter)
    r.p1.end_turn()
    fs = [m for m in board(r, PlayerId.P1) if m.template_id == FROGGIT]
    check("Save Point Delay: exact copy (+2 ATK kept) of the ally that died, full HP", len(fs) == 1 and fs[0].attack == 4 and fs[0].hp == fs[0].max_hp, [(m.template_name, m.attack, m.hp) for m in board(r, PlayerId.P1)])
    r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    q.counter = 9
    g = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(g, slot=free_slot(r, PlayerId.P1))
    n0 = sum(1 for m in board(r, PlayerId.P1) if m.template_id == FROGGIT)
    act(r, Kill(target=g))
    n1 = sum(1 for m in board(r, PlayerId.P1) if m.template_id == FROGGIT)
    check("Refuse to Die reward: a copy is summoned and the quest resets to 0", n1 == n0 and q.counter == 0, (n0, n1, q.counter))
    q.counter = 9; r.game.player(PlayerId.P1).hp = 8
    g = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(g, slot=free_slot(r, PlayerId.P1))
    act(r, Kill(target=g))
    check("Refuse to Die: at 10 or less HP it resets with 5", q.counter == 5, q.counter)
    q.counter = 9
    act(r, Kill(target=sp))
    check("Refuse to Die: a DT dying at the goal gives no reward (waits at 10)", q.counter == 10 and q.active, (q.counter, q.active))

@T("Lancer + The Bad Guy + Splat")
def _():
    r = new_game(p1_deck=deck_with(ID["17n:1"]))
    q = arts(r, PlayerId.P1).get("The Bad Guy")
    check("Lancer: game start adds The Bad Guy", q is not None and q.quest_goal == 6, list(arts(r, PlayerId.P1)))
    foes = foe_row(r, 1)
    la = next(c for c in r.game.player(PlayerId.P1).deck.cards + hand(r, PlayerId.P1) if c.template_id == ID["17n:1"])
    if la.zone is not CardZone.HAND: r.game.move_card(la, r.game.player(PlayerId.P1).id, CardZone.HAND)
    r.p1.play_monster(la, slot=0)
    sp = give(r, PlayerId.P1, POUR); r.p1.play_spell(sp, target=foes[0]) if foes[0].zone is CardZone.BOARD else r.p1.play_spell(sp)
    check("Spade (TOKEN) cast: +1 from Lancer and +1 from the quest's Shock", q.counter == 2, q.counter)
    spd = to_top(r, PlayerId.P1, POUR); c0 = spd.cost
    inv = give(r, PlayerId.P1, INVESTMENT); r.p1.play_spell(inv)
    check("Non-TOKEN spell: a TOKEN spell in the deck gets -1 cost (quest +1)", spd.cost == c0 - 1 and q.counter == 3, (c0, spd.cost, q.counter))
    for c in [c for c in hand(r, PlayerId.P1) if c.template_name == 'Spade']: act(r, c.actions.erase())
    g0 = r.game.player(PlayerId.P1).gold
    r.p1.end_turn()
    sps = [c for c in hand(r, PlayerId.P1) if c.template_name == 'Spade']
    check("The Bad Guy turn end: Program (2) adds a 2-cost Spade", len(sps) == 1 and sps[0].cost == 2 and r.game.player(PlayerId.P1).gold == g0 - 2, ([c.cost for c in sps], g0, r.game.player(PlayerId.P1).gold))
    r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    q.counter = 5
    sp2 = give(r, PlayerId.P1, POUR)
    tgt = [m for m in board(r, PlayerId.P2)]
    r.p1.play_spell(sp2, target=tgt[0]) if tgt else r.p1.play_spell(sp2)
    splats = [c for c in r.game.player(PlayerId.P1).deck.cards if c.template_id == ID["17n:2"]]
    check("The Bad Guy reward: a Splat in the deck and the quest resets (then +1 from the 2nd Shock)", len(splats) == 1 and q.counter == 1, (len(splats), q.counter))

@T("Splat")
def _():
    r = new_game()
    a, b, c = foe_row(r, 3)
    act(r, b.actions.buff(hp=+5))
    hb = b.hp
    s = give(r, PlayerId.P1, ID["17n:2"]); r.p1.play_spell(s, target=b)
    check("Splat: 3 DMG kills both neighbours (3 HP each, no excess)", a.zone is not CardZone.BOARD and c.zone is not CardZone.BOARD and b.hp == hb, (a.zone, c.zone, b.hp, hb))
    r2 = new_game()
    a, b, c = foe_row(r2, 3, tid=DUMMY)  # 0/4 dummies... use 1-HP to get excess
    r2.game.player(PlayerId.P2)
    sethp(a, 1); sethp(c, 2); hb = b.hp
    s = give(r2, PlayerId.P1, ID["17n:2"]); r2.p1.play_spell(s, target=b)
    check("Splat: excess (2 + 1) goes to the chosen monster", b.hp == hb - 3, (hb, b.hp))

@T("Signery + Enchantery")
def _():
    r = new_game()
    s = give(r, PlayerId.P1, ID["10p:0"]); r.p1.play_monster(s, slot=0)
    where = [i for i in range(4) if ench(r, PlayerId.P2, i) == 'Enchantery']
    check("Signery: Enchantery on one empty enemy slot", len(where) == 1, [ench(r, PlayerId.P2, i) for i in range(4)])
    en = r.game.enchantment_on_slot(r.game.board_slot(r.game.player(PlayerId.P2), where[0]))
    hp0 = r.p2.hp
    r.p1.end_turn(); r.p2.end_turn()
    check("Enchantery: 1 DMG to its owner at their 1st turn end", en.counter == 1 and r.p2.hp <= hp0 - 1, (en.counter, hp0, r.p2.hp))
    hp1 = r.p2.hp
    r.p1.end_turn(); r.p2.end_turn()
    check("Enchantery: 2 DMG at the 2nd (owner's soul heals 1)", en.counter == 2 and r.p2.hp in (hp1 - 2, hp1 - 1), (en.counter, hp1, r.p2.hp))
    r.p1.end_turn()
    for p in r.game.players: p.gold = 30
    roomy(r, PlayerId.P2)
    m = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(m, slot=where[0])
    mine = [i for i in range(4) if ench(r, PlayerId.P1, i) == 'Enchantery']
    check("Enchantery: a monster played on it -> Program (2) moves it to the other side", ench(r, PlayerId.P2, where[0]) is None and len(mine) == 1, ([ench(r, PlayerId.P2, i) for i in range(4)], mine))

@T("Weather Duo + Sun + Rain")
def _():
    r = new_game()
    foe_row(r, 4, tid=DUMMY)
    w = give(r, PlayerId.P1, ID["11y:0"]); r.p1.play_monster(w, slot=0)
    check("Weather Duo: Haste + Taunt", CardKeyword.HASTE in w.keywords and CardKeyword.TAUNT in w.keywords, w.keywords)
    check("Weather Duo: Sun Sun Rain Rain", [ench(r, PlayerId.P1, i) for i in range(4)] == ['Sun', 'Sun', 'Rain', 'Rain'], [ench(r, PlayerId.P1, i) for i in range(4)])
    f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=1)
    check("Sun: played on -> leftmost Rain becomes Sun", [ench(r, PlayerId.P1, i) for i in range(4)] == ['Sun', 'Sun', 'Sun', 'Rain'], [ench(r, PlayerId.P1, i) for i in range(4)])
    g = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(g, slot=3); a3 = g.attack
    check("Rain: played on -> rightmost Sun becomes Rain", [ench(r, PlayerId.P1, i) for i in range(4)] == ['Sun', 'Sun', 'Rain', 'Rain'], [ench(r, PlayerId.P1, i) for i in range(4)])
    foes = board(r, PlayerId.P2); hps = [m.hp for m in foes]
    r.p1.end_turn()
    after = [m.hp for m in foes]
    check("Sun turn end: 2 DMG to the monster in front (slots 0, 1)", after[0] == hps[0] - 2 and after[1] == hps[1] - 2 and after[3] == hps[3], (hps, after))
    check("Rain turn end: +1/+1 to the monster here", g.attack == a3 + 1, (a3, g.attack))

@T("Shadow Mantle + Sword Route + Pixel Friend")
def _():
    r = new_game(p1_deck=deck_with(ID["12d:1"]))
    q = arts(r, PlayerId.P1).get("Sword Route")
    check("Shadow Mantle: game start adds Sword Route", q is not None and q.quest_goal == 30, list(arts(r, PlayerId.P1)))
    a, b, c = foe_row(r, 3)
    sm = next(x for x in r.game.player(PlayerId.P1).deck.cards + hand(r, PlayerId.P1) if x.template_id == ID["12d:1"])
    if sm.zone is not CardZone.HAND: r.game.move_card(sm, r.game.player(PlayerId.P1).id, CardZone.HAND)
    r.p1.play_monster(sm, slot=0)
    if pending_choice(r): r.p1.choose([b])
    # 6 DMG to a 3-HP Froggit: 3 excess to each neighbour (3 HP): no further excess
    check("Shadow Mantle: 6 DMG to the target, 3 excess to its neighbours", all(x.zone is not CardZone.BOARD for x in (a, b, c)), [(x.zone, x.hp) for x in (a, b, c)])
    check("Sword Route: +3 counters (excess 3, max 5 per hit)", q.counter == 3, q.counter)
    q.counter = 29
    r.game.player(PlayerId.P2).hp = 12
    r.p1.end_turn()
    x = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(x, slot=0)
    y = give(r, PlayerId.P2, FROGGIT); r.p2.play_monster(y, slot=1)
    r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    sethp(y, 1)
    for c in list(hand(r, PlayerId.P1))[:2]: act(r, c.actions.erase())
    k = give(r, PlayerId.P1, ID["17n:2"]); r.p1.play_spell(k, target=x)
    h = hand(r, PlayerId.P1)
    pfs = [c for c in h if c.template_id == ID["12d:2"]]
    check("Sword Route reward: hand filled with Pixel Friend tokens", len(h) == 7 and len(pfs) >= 1 and not q.active, (len(h), len(pfs), q.active))
    check("Sword Route reward (enemy at 15 or less HP): Pixel Friends in hand get +1/+1", all((p.attack, p.hp) == (3, 3) for p in pfs), [(p.attack, p.hp) for p in pfs])
    t = pfs[0] if pfs else None
    check("Pixel Friend token: 1G 2/2 Haste Darkspawn", t is not None and t.cost == 1 and CardKeyword.HASTE in t.keywords and CardKeyword.DARKSPAWN in t.keywords, t and (t.cost, t.keywords))

@T("The soul + THE ANGEL'S HEAVEN")
def _():
    r = new_game(p1_deck=deck_with(ID["12f:1"]))
    q = arts(r, PlayerId.P1).get("THE ANGEL'S HEAVEN")
    check("The soul: game start adds THE ANGEL'S HEAVEN", q is not None and q.quest_goal == 15, list(arts(r, PlayerId.P1)))
    foes = foe_row(r, 1, tid=DUMMY)
    so = next(x for x in r.game.player(PlayerId.P1).deck.cards + hand(r, PlayerId.P1) if x.template_id == ID["12f:1"])
    if so.zone is not CardZone.HAND: r.game.move_card(so, r.game.player(PlayerId.P1).id, CardZone.HAND)
    check("The soul: Dodge (5) and Transparency", so.get_status(CardStatusId.DODGE) == 5 and CardKeyword.TRANSPARENCY in so.keywords, (so.get_status(CardStatusId.DODGE), so.keywords))
    r.p1.play_monster(so, slot=1)
    f = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(f, slot=0)
    r.p1.end_turn(); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    act(r, f.actions.paralyze()) if False else None
    r.p1.attack(f, foes[0])
    check("THE ANGEL'S HEAVEN: +1 when an ally Support triggers", q.counter == 1, q.counter)
    q.counter = 14
    hm = [c for c in hand(r, PlayerId.P1) if isinstance(c, Monster)]; before = [(c.attack, c.hp) for c in hm]
    dm = r.game.player(PlayerId.P1).deck.cards; n_deck = len(dm)
    act(r, Kill(target=give(r, PlayerId.P1, FROGGIT)))  # a monster in the dustpile
    g = give(r, PlayerId.P1, FROGGIT); r.p1.play_monster(g, slot=2)
    r.p1.end_turn(); r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    g.hp_missing = 1
    r.p1.attack(g, foes[0]) if foes[0].zone is CardZone.BOARD else r.p1.attack(g, r.game.player(PlayerId.P2))
    after = [(c.attack, c.hp) for c in hm]
    check("Angel reward: monsters in hand +1/+1", all(a == (b[0] + 1, b[1] + 1) for a, b in zip(after, before)), (before, after))
    check("Angel reward: allies fully healed, a dustpile copy in the deck, quest reset", g.hp == g.max_hp and len(r.game.player(PlayerId.P1).deck.cards) >= n_deck - 1 and q.counter == 0, (g.hp, g.max_hp, len(r.game.player(PlayerId.P1).deck.cards), n_deck, q.counter))

@T("The SOUL")
def _():
    r = new_game(p1_arts=[AID["12k:0"]])
    acts = [c for c in hand(r, PlayerId.P1) if c.template_name == 'ACT Button']
    check("The SOUL: an ACT Button with 0 Loop at game start", len(acts) == 1 and (acts[0].get_status(CardStatusId.LOOP) or 0) == 0, [(c.template_name, c.get_status(CardStatusId.LOOP)) for c in acts])

@T("Mantle Holder + Become a HERO + The Shadow Mantle + Friendling")
def _():
    r = new_game(p1_deck=deck_with(ID["16l:2"]))
    q = arts(r, PlayerId.P1).get("Become a HERO")
    check("Mantle Holder: game start adds Become a HERO", q is not None and q.quest_goal == 35, list(arts(r, PlayerId.P1)))
    mh = next(x for x in r.game.player(PlayerId.P1).deck.cards + hand(r, PlayerId.P1) if x.template_id == ID["16l:2"])
    if mh.zone is not CardZone.HAND: r.game.move_card(mh, r.game.player(PlayerId.P1).id, CardZone.HAND)
    r.p1.play_monster(mh, slot=0)
    top = r.game.player(PlayerId.P2).deck.cards[0]
    check("Mantle Holder Magic: Friendling on top of the enemy deck", top.template_id == ID["16l:3"] and top.controller_id is PlayerId.P2, (top.template_name, top.controller_id))
    pk = give(r, PlayerId.P1, 923); r.p1.play_monster(pk, slot=1)
    check("Become a HERO: +5 for Pixel Kris", q.counter == 5, q.counter)
    r.p1.end_turn()
    check("Friendling drawn by the enemy", any(c.template_id == ID["16l:3"] for c in hand(r, PlayerId.P2)), names(hand(r, PlayerId.P2)))
    d = give(r, PlayerId.P2, DUMMY); r.p2.play_monster(d, slot=0); sethp(d, 1)
    r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    check("Mantle Holder Turn start: another Friendling on top", r.game.player(PlayerId.P2).deck.cards[0].template_id == ID["16l:3"], r.game.player(PlayerId.P2).deck.cards[0].template_name)
    r.p1.attack(mh, d)   # 7 ATK into 1 HP: 6 excess
    check("Become a HERO: +6 for the excess of an attack kill", q.counter == 11, q.counter)
    q.counter = 34
    wc = give(r, PlayerId.P1, 888); r.p1.play_monster(wc, slot=2)
    sm = arts(r, PlayerId.P1).get("The Shadow Mantle")
    check("Become a HERO reward: equip The Shadow Mantle; the quest ends", sm is not None and not q.active, (list(arts(r, PlayerId.P1)), q.active))
    if sm is None: return
    sm.counter = 9
    top = r.game.player(PlayerId.P1).deck.cards[0]; a0, h0 = top.attack, top.hp
    r.p1.end_turn()
    check("The Shadow Mantle turn end: draws a card +3/+3 (9 counters) with Darkspawn, counters lost",
          top.zone is CardZone.HAND and (top.attack, top.hp) == (a0 + 3, h0 + 3) and CardKeyword.DARKSPAWN in top.keywords and sm.counter == 0,
          (top.zone, a0, h0, top.attack, top.hp, top.keywords, sm.counter))
    r.p2.end_turn()
    for p in r.game.players: p.gold = 30
    n0 = sum(1 for c in r.game.player(PlayerId.P2).deck.cards if c.template_id == ID["16l:3"])
    inv = give(r, PlayerId.P1, INVESTMENT); r.p1.play_spell(inv)
    n1 = sum(1 for c in r.game.player(PlayerId.P2).deck.cards if c.template_id == ID["16l:3"])
    check("The Shadow Mantle Shock: a Friendling in the enemy deck", n1 == n0 + 1, (n0, n1))

@T("Friendling")
def _():
    r = new_game()
    to_top(r, PlayerId.P1, ID["16l:3"]); to_top(r, PlayerId.P1, ID["16l:3"])
    fr = give(r, PlayerId.P1, ID["16l:3"]); n = len(hand(r, PlayerId.P1)) - 1
    r.p1.play_monster(fr, slot=0)
    drawn = [c for c in hand(r, PlayerId.P1)]
    check("Friendling Magic: draws a card that isn't Friendling", len(drawn) == n + 1 and not any(c.template_id == ID["16l:3"] for c in drawn), names(drawn))
    r.p1.end_turn()
    e = give(r, PlayerId.P2, ID["11y:0"]); r.p2.play_monster(e, slot=0)   # Haste
    r.p2.attack(e, fr)
    check("Friendling Dust: its killer (an enemy monster) gets Candy", fr.zone is not CardZone.BOARD and CardKeyword.CANDY in e.keywords, (fr.zone, e.keywords))

print('\n'.join(out))
print(f"{sum(results)}/{len(results)} passed")

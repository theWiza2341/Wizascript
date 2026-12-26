# batch 4: every new card, 1: helpers and cards 11m - 17u
from deltacards.actions.standard import Summon, Heal as _Heal, Cast as _Cast, Silence as _Sil, SpendGold as _Spend, Erase as _Erase, AddArtifact as _AddArt, DrawNext as _DN, Enchant as _Ench
from deltacards.model.enums import CardRarity, Tribe, KillCause
from deltacards.actions.base import ActionCall
P1, P2 = PlayerId.P1, PlayerId.P2
CK, CS = CardKeyword, CardStatusId
_BYNAME = {}
for _t in CAT.cards.ordered_templates: _BYNAME.setdefault(_t.name, _t.id)
def cid(x): return ID[x] if isinstance(x, str) and x in ID else _BYNAME[x] if isinstance(x, str) else x
class W:
    """A game with empty hands and boards."""
    def __init__(s, deck1=None, deck2=None, gold=30, soul='KINDNESS', arts=()):
        s.r = new_game(deck1 and [cid(c) for c in deck1], deck2 and [cid(c) for c in deck2], gold=gold, soul=soul, p1_arts=arts)
        s.g = s.r.game; s.a, s.b = s.g.player(P1), s.g.player(P2)
        for p in (s.a, s.b):
            for c in list(p.hand.cards): s.g.move_card(c, p.id, CardZone.ERASED)
            p.gold = gold
    def pl(s, w): return s.a if w == 1 else s.b
    def deck(s, w, *names):
        p = s.pl(w)
        for c in list(p.deck.cards): s.g.move_card(c, p.id, CardZone.ERASED)
        for n in names: s.g.move_card(s.g.create_card(cid(n), controller_id=p.id), p.id, CardZone.DECK, pos='bottom')
        return list(p.deck.cards)
    def hand(s, w, *names):
        out_ = []
        for n in names:
            c = s.g.create_card(cid(n), controller_id=s.pl(w).id); s.g.move_card(c, s.pl(w).id, CardZone.HAND); out_.append(c)
        return out_ if len(out_) != 1 else out_[0]
    def mon(s, w, slot, atk=2, hp=5, name=FROGGIT, **kw):
        c = s.g.create_card(cid(name), controller_id=s.pl(w).id)
        s.g.move_card(c, s.pl(w).id, CardZone.BOARD, pos=slot)
        if atk is not None: c.set_base_stats(attack=atk, hp=hp)
        for k in kw.get('kw', ()): c.add_keyword(k)
        if kw.get('dmg'): c.hp_missing = kw['dmg']; c._invalidate_rules()
        return c
    def play(s, name, slot=None, target=None, auto=True):
        c = name if not isinstance(name, (str, int)) else s.hand(1, name)
        tg = s.a if target == 'me' else s.b if target == 'foe' else target
        if isinstance(c, Monster): s.r.p1.play_monster(c, slot=slot, target=tg)
        else: s.r.p1.play_spell(c, target=tg)
        while auto and pending_choice(s.r) and target is None:
            s.choose(0)
        return c
    def opts(s): return s.r.get_choices()
    def choose(s, i): o = s.opts(); s.r.p1.choose([o[i] if isinstance(i, int) else i]) if pending_choice(s.r)[0].player_id is P1 else s.r.p2.choose([o[0]]); return o
    def act(s, a, w=1): act(s.r, a, s.pl(w).id)
    def kill(s, m, w=2): s.act(Kill(target=m), w)
    def end(s): s.r.p1.end_turn()
    def back(s): s.r.p2.end_turn()
    def round(s): s.end(); s.back()
    def attack(s, x, y): s.r.p1.attack(x, y)
    def h(s, w=1): return names(s.pl(w).hand.cards)
    def d(s, w=1): return names(s.pl(w).deck.cards)
    def bd(s, w=1): return names(s.pl(w).board.cards)
    def art(s, name, w=1): return next((a for a in s.pl(w).artifacts if a.name.replace(chr(0x200b), '') == name), None)
    def ench(s, w, i): return ench(s.r, s.pl(w).id, i)
def st(m): return (m.attack, m.hp)
def on(m): return m.zone is CardZone.BOARD
def eq(name, got, want): check(name, got == want, (got, 'wanted', want))
F = 'Froggit'

@T('Armored Undyne')
def _():
    w = W()
    for i in range(3):
        m = w.mon(1, 0, name='Spear'); w.kill(m)
    c = w.play('11m:0', 1)
    a = w.art('Chasing Spears'); eq('Armored Undyne: Chasing Spears set to 3 (Spears in the dustpile)', a and a.counter, 3)
    check('…Taunt and Armor', CK.TAUNT in c.keywords and CK.ARMOR in c.keywords)
    w.mon(2, 0, 0, 2); w.round(); eq('Chasing Spears: turn start spends one, a Spear attacks the lowest HP enemy', (a.counter, w.bd().count('Spear'), len(w.b.board.cards)), (2, 1, 0))
    sp = next(m for m in w.a.board.cards if m.template_name == 'Spear'); w.kill(sp); w.kill(c)
    w.play('11m:0', 2); eq('…again: a Spear it made does not count', a.counter, 3)

@T('Business Dude')
def _():
    w = W(gold=6); c = w.mon(1, 0, None, name='11r:0'); w.end(); eq('Business Dude left: +1 G', w.a.gold, 7)
    w = W(gold=6); c = w.mon(1, 3, None, name='11r:0'); w.end(); n = [m for m in w.a.board.cards if m is not c]
    eq('Business Dude right: spends all, a 6/6', (w.a.gold, [st(m) for m in n]), (0, [(6, 6)])); eq('…is the gallery one', n[0].template_id, ID['11r:0'])
    w = W(gold=0); c = w.mon(1, 3, None, name='11r:0'); w.end(); eq('…with 0 G nothing', len(w.a.board.cards), 1)

@T('Spawn Overseer')
def _():
    w = W(); b0, sp = w.hand(1, F, 'Spear'); k = w.mon(1, 3, name=F); e = w.mon(2, 0)
    c = w.play('11s:0', 0)
    eq('Overseer: BASE cards in hand cost 1 less, others not', (b0.cost, sp.cost), (b0.base.cost - 1, 3))
    check('Overseer: ally BASE monsters have Taunt and Darkspawn', all(CK.TAUNT in m.keywords and CK.DARKSPAWN in m.keywords for m in w.a.board.cards if m is not c) and 'Migosp' in w.bd())
    check('…not itself (Taunt), not enemies', CK.TAUNT not in c.keywords and CK.TAUNT not in e.keywords)
    s = w.r.game.to_snapshot() if hasattr(w.r.game, 'to_snapshot') else None
    check('…shown in the snapshot', CK.TAUNT in k.to_snapshot().keywords)
    w.act(_Sil(target=c)); check('…gone when Silenced; cost back', CK.TAUNT not in k.keywords and b0.cost == b0.base.cost, (k.keywords, b0.cost))

@T('John G. Takis')
def _():
    w = W(); c = w.mon(1, 0, None, name='11t:0'); w.hand(2, F, F, F); w.end(); eq('Takis turn end: draw 7', len(w.a.hand.cards), 7)
    w.back(); eq('Takis: the enemy hand is erased at the end of their turn', len(w.b.hand.cards), 0); check('…own hand kept', len(w.a.hand.cards) >= 7)

@T('Arcade Queen')
def _():
    w = W(); c = w.mon(1, 1, None, name='12m:0'); f = w.mon(2, 1, 1, 9)
    eq('Arcade Queen Dodge', c.get_status(CS.DODGE), 2); w.act(Hit(target=c, damage=3), 2); eq('Arcade Queen: dodge -> its ATK to the front', (c.get_status(CS.DODGE), f.hp, c.hp), (1, 5, 4))

@T('First Aid / Hope / Twirl')
def _():
    w = W(); a = w.mon(1, 0, 2, 5, dmg=4); b_ = w.mon(1, 1, 2, 5, dmg=3); w.mon(1, 2, 1, 1)
    s = w.hand(1, '12n:0'); w.r.p1.play_spell(s); eq('First Aid: only the damaged one at 1 HP', w.opts(), [a]); w.choose(a); eq('…Dodge (1), Candy', (a.get_status(CS.DODGE), CK.CANDY in a.keywords), (1, True))
    s = w.hand(1, '12n:1'); w.r.p1.play_spell(s); eq('First Aid 2: 2 HP or less', set(w.opts()), {a, b_}); w.choose(b_)
    w = W(); w.play('12o:0'); eq('Hope: 2 Dreams', w.h(), ['Dream', 'Dream'])
    w = W(); w.play('12o:1'); eq('Hope 2: hand and top', (w.h(), w.d()[0]), (['Dream'], 'Dream'))
    w = W(); w.hand(1, F, 'Spear', 'Overheat'); w.hand(2, 'Armored Undyne', F); s = w.hand(1, '12p:0'); w.play(s)
    eq('Twirl', (w.h(), w.d()[-1], w.h(2), w.d(2)[-1]), ([F, 'Spear', 'Change of Winds'], 'Overheat', [F, 'Change of Winds'], 'Armored Undyne'))
    w = W(); w.hand(2, 'Spear'); w.play('12p:1'); eq('Twirl 2', (w.h(2), w.d(2)[-1]), (['Change of Winds'] * 2, 'Spear'))

@T('Rushdown / Fair Play / Exploit / Criminell')
def _():
    w = W(); a = w.mon(1, 1, 3, 20); f = w.mon(2, 1, 1, 9); w.play('12q:0', target=a); eq('Rushdown: twice', (f.hp, a.hp, w.b.hp), (3, 18, 30))
    w = W(); a = w.mon(1, 1, 3, 20); f = w.mon(2, 1, 1, 3); w.play('12q:0', target=a); eq('Rushdown: dies, then the opponent', (on(f), w.b.hp), (False, 27))
    w = W(); x, y = w.hand(1, 'Spear', 'Overheat'); w.play('12r:0'); eq('Fair Play', (w.bd(2), x.cost, y.cost), (['Blue Rose'], 2, 3))
    w = W(); [w.mon(2, i) for i in range(4)]; x = w.hand(1, 'Spear'); w.play('12r:0'); eq('Fair Play: full enemy board, nothing', x.cost, 3)
    w = W(); w.mon(2, 0, kw=[CK.KR]); w.mon(2, 1, kw=[CK.KR]); w.mon(2, 2); w.play('12s:0'); eq('Exploit', w.bd(), ['Red Flower'] * 2)
    w.act(Kill(target=w.a.board.cards[0]), 1); w.play('12s:1'); eq('Exploit 2', w.bd().count('Purple Flower'), 2); check('…KR', CK.KR in next(m for m in w.a.board.cards if m.template_name == 'Purple Flower').keywords)
    w = W(); f = w.mon(2, 0, 2, 9, dmg=1); g = w.mon(2, 1); w.play('12t:0', target=f); eq('Criminell: damaged', (f.get_status(CS.PARALYZED), CK.WANTED in f.keywords, f.hp), (2, True, 6))
    w.play('12t:0', target=g); eq('…not damaged', (g.get_status(CS.PARALYZED), CK.WANTED in g.keywords, g.hp), (2, False, 5))
    w = W(); w.play('12t:1'); m = w.b.hand.cards[0]; eq('Criminell 2: monster drawn', (len(w.a.hand.cards), CK.WANTED in m.keywords, m.get_status(CS.PARALYZED)), (1, True, 2))
    w = W(); w.deck(2, 'Pie', F); w.play('12t:1'); check('…a spell: nothing', not w.b.hand.cards[0].keywords)

@T('Fire Extinguisher / Echo / Campfire')
def _():
    w = W(); f = w.mon(2, 0, 1, 9); a = w.play('13a:0', 0); c = w.a.hand.cards[0]; eq('Fire Extinguisher', (f.hp, c.template_name, c.cost, st(c), c.get_status(CS.LOOP)), (7, 'Fire Extinguisher', 0, (2, 3), 0)); check('…Haste', CK.HASTE in a.keywords)
    w = W(); w.play('139:1', 0); e = w.art('Echo'); w.kill(w.a.board.cards[0]); w.end(); eq('Echo turn end +1', e.counter, 1); w.back(); eq('…turn start +1', e.counter, 2)
    e.counter = 4; w.mon(1, 0, 3, 5); w.mon(2, 0, 1, 5); w.end(); eq('Echo 5: least ATK takes 5', (e.counter, w.a.hp, w.b.hp), (0, 30, 25))
    e.counter = 4; w.b.board.cards[0].set_base_stats(attack=3); w.back(); eq('Echo tie: both (their KINDNESS soul heals 1)', (w.a.hp, w.b.hp), (25, 21))
    w = W(); a = w.mon(1, 0, 1, 9, dmg=3); b_ = w.mon(1, 1, 1, 9, dmg=4); hs = w.hand(1, F, F, F, F, 'Pie'); s = w.hand(1, '13c:0'); w.r.p1.play_spell(s); o = w.opts(); eq('Campfire: any slot', len(o), 8); w.choose(o[2])
    eq('…The Flame, 5 healed, 3 buffed', (sum(ench(w.r, p, i) == 'The Flame' for p in (P1, P2) for i in range(4)), a.hp_missing + b_.hp_missing, sum(getattr(h, 'attack', 0) == h.base.attack + 1 for h in hs[:4])), (1, 2, 3))

@T('Jitter / Pedla / Clock / Screen / Jandroid')
def _():
    w = W(); x, y = w.hand(2, F, 'Spear'); w.hand(2, 'Overheat'); w.deck(1, '13h:0'); w.act(_DN(player=w.a)); eq('Jitterbuggerer Turbo', (x.cost - x.base.cost, y.cost), (0, 4))
    w = W(); w.hand(1, F, F, F); w.play('144:0', 0); c = w.a.hand.cards[-1]; eq('Pedla', (c.template_name, st(c)), ('Green Clover', (4, 4)))
    w = W(); w.play('143:0', 0); eq('Clock Robot', (w.h(), w.h(2)), (['Overheat'], ['Overheat']))
    w = W(); a = w.mon(1, 0, 6, 5); b_ = w.mon(1, 1, 5, 5); c = w.play('141:0', 2); eq('Mr. Screen', (a.hp, b_.hp, c.hp), (7, 5, 4))
    w = W(); w.hand(1, 'Spear', 'Spear', 'Spear'); w.play('140:0', 0); eq('Jandroid', (len(w.a.hand.cards), len(w.a.deck.cards)), (3, len(w.a.deck.cards))); check('…', w.h().count('Spear') + w.d().count('Spear') == 3)

@T('Shambling Miner / Manta / Vendy / Boba / Cool Bone / Mooch')
def _():
    w = W(); a = w.mon(1, 0, 1, 9, dmg=7); c = w.mon(1, 1, None, name='13y:0'); w.kill(c); eq('Shambling Miner: 5 healed', a.hp_missing, 2); check('…new one is this one', c.template_id != ID['16z:0'])
    w = W(); a = w.mon(1, 0, dmg=1); b_ = w.mon(1, 1); w.play('13x:0', 2); eq('Manta', (a.attack, b_.attack), (3, 2))
    w = W(); v = w.mon(1, 0, None, name='13v:0'); a = w.mon(1, 2, 5, 2, kw=[CK.CHARGE]); f = w.mon(2, 0, 5, 2); w.attack(a, f); g = w.a.board[2]; eq('Vendy: Granola in its place', g and g.template_name, 'Gravity Granola'); check('…Charge, Invulnerable', CK.CHARGE in g.keywords and CK.INVULNERABLE in g.keywords)
    w.act(Hit(target=g, damage=9), 2); check('…takes no DMG', on(g)); w.end(); check('…dies at turn end', not on(g))
    w = W(); v = w.mon(1, 0, None, name='13v:0'); a = w.mon(1, 2, 5, 2, kw=[CK.CHARGE]); f = w.mon(2, 0, 5, 9); w.attack(a, f); eq('Vendy: no kill, nothing', len(w.a.board.cards), 1)
    w = W(); w.play('13u:0', 0); eq('Boba Drinker', ([w.ench(2, i) for i in range(4)], len(w.a.hand.cards)), (['Coolant'] * 4, 2))
    m = w.a.board.cards[0]; f = w.mon(2, 0); w.act(Kill(target=f), 1); eq('Coolant: killed by an effect: your monster +2 ATK, expires', (m.attack, w.ench(2, 0)), (5, None))
    f = w.mon(2, 1, 1, 1); m.add_keyword(CK.CHARGE); w.attack(m, f); eq('…killed in combat: nothing', (m.attack, w.ench(2, 1)), (5, 'Coolant'))
    w = W(); c = w.play('14a:0', 0); f = w.mon(2, 0, 1, 1); w.attack(c, f); eq('Cool Bone', sum(w.ench(2, i) == 'Blue Bones' for i in range(4)), 1)
    w = W(); f = w.mon(2, 0); g = w.mon(2, 1); w.play('14e:0', 0); eq('Mooch', (CK.WANTED in f.keywords and CK.WANTED in g.keywords, w.h()), (True, ['Quick Draw']))

@T('Switch spells')
def _():
    w = W(); w.a.hp = 20; f = w.mon(2, 0, 2, 7); w.play('14k:0', target=f); eq('Heartbreak left: 7 -> 4, you +3', (f.hp, w.a.hp), (4, 23))
    w = W(); w.a.hp = 20; a = w.mon(1, 0, 2, 9, dmg=5); f = w.mon(2, 3, 2, 8); w.play('14k:0', target=f); eq('Heartbreak right: 4 split', (f.hp, w.a.hp - 20 + 5 - a.hp_missing), (4, 4))
    w = W(); a = w.mon(1, 1); b_ = w.mon(1, 2); w.play('14k:1', target=a); w.play('14k:1', target=b_); eq('Date Night', (st(a), st(b_), CK.WANTED in a.keywords), ((4, 5), (2, 7), True))
    w = W(); fs = [w.mon(2, i) for i in (0, 1, 3)]; w.play('14k:2'); eq('Rejection', [f.silenced for f in fs], [True, False, True])
    w = W(); a = w.mon(1, 0, 5, 7); b_ = w.mon(1, 1); w.play('14k:3', target=a); eq('Cleave left', (st(a), st(b_)), ((3, 4), (4, 8)))
    w = W(); a = w.mon(1, 2, 5, 7); b_ = w.mon(1, 1); h_ = w.hand(1, 'Spear'); w.play('14k:3', target=a); eq('Cleave right', (st(a), st(b_), st(h_)), ((3, 4), (2, 5), (5, 6)))
    w = W(); a = w.mon(1, 1, name='Spear', atk=None); f = w.mon(2, 1, name='Rock', atk=None); w.play('14k:4', target=a); eq('Maze', (w.h(2), w.h(), w.a.hand.cards[0].cost), (['Spear'], ['Rock'], f.base.cost - 2))
    w = W(); a = w.mon(1, 0, 6, 9); w.play('14k:5', target=a); w.end(); c = w.a.board.cards[1]; eq('Warped Perception left', (st(a), st(c), CK.TAUNT in c.keywords), ((3, 5), (3, 5), True))
    w = W(); a = w.mon(1, 3, 6, 9); w.play('14k:5', target=a); w.end(); c = next(m for m in w.a.board.cards if m is not a); eq('Warped Perception right', c.get_status(CS.DODGE), 1)
    w = W(); a = w.mon(1, 3, 6, 9); w.play('14k:5', target=a); w.kill(a); w.end(); eq('…dead: nothing', len(w.a.board.cards), 0)
    w = W(gold=6); a = w.mon(1, 0); w.hand(1, 'Spear', 'Pie', 'Rock', 'Armored Undyne'); w.play('14k:6', target=a); m = w.a.board.cards[0]; eq('Transition left, Haste for 1', (m.template_name, CK.HASTE in m.keywords, w.a.gold), ('Spear', True, 0))
    w = W(gold=5); a = w.mon(1, 2); w.hand(1, 'Spear', 'Pie', 'Rock', 'Armored Undyne'); w.play('14k:6', target=a); m = w.a.board.cards[0]; eq('Transition right (max 7 cost), no G', (m.template_name, CK.HASTE in m.keywords), ('Rock', False))
    w = W(); a = w.mon(1, 0, None, name='Rock'); b_ = w.mon(1, 1, None, name='Spear'); w.play('14k:7', target=a); w.play('14k:7', target=b_); eq('Mean Face', (a.hp - a.base.hp, CK.TAUNT in a.keywords, b_.hp - b_.base.hp, CK.ARMOR in b_.keywords), (2, True, 1, True))
    w = W(); w.mon(2, 0, 2, 5); f = w.mon(2, 1, 6, 8, name='Rock'); w.play('14k:8'); d_ = w.a.board.cards[0]; eq('Elusive Exclusive (Loop)', (d_.caught_card is not None, d_.hp, len(w.b.board.cards), w.h()), (True, 4, 1, ['Elusive Exclusive']))
    w.play(w.a.hand.cards[0]); eq('…no Loop: +2 HP', w.a.board.cards[1].hp, 6); w.kill(d_); m = next(m for m in w.b.board.cards); eq('Switch Doors Dust', (m.template_name, m.hp, m.attack), ('Rock', (m.base.hp + 1) // 2, (m.base.attack + 1) // 2))
    w = W(); w.deck(1, 'Dream', 'Rock', 'Overheat'); w.play('14k:9'); w.play('14k:9'); a, b_ = w.a.hand.cards; eq('Tearjerker', (a.template_name, a.get_status(CS.DODGE), b_.template_name, b_.get_status(CS.LOOP)), ('Rock', 1, 'Overheat', 1))
    w = W(); a = w.mon(1, 0, 3, 5); b_ = w.mon(1, 3, 3, 5); f = w.mon(2, 0, 2, 9); w.play('14k:10'); eq('Dance Battle', (a.get_status(CS.DODGE), b_.get_status(CS.DODGE), f.hp, a.hp), (0, 1, 6, 5))
    w = W(); a = w.mon(1, 0); f = w.mon(2, 0); g = w.mon(2, 3); w.play('14k:11', target=f); w.play('14k:11', target=g); eq('Royal Switch', (st(a), CK.HASTE in a.keywords, CK.TAUNT in a.keywords, st(f)), ((4, 8), True, True, (2, 5)))
    w = W(soul=M.SWITCH_SOUL); b = lambda: [m.attack - m.base.attack for m in w.a.board.cards]; t0 = w.a.turn; w.play(F, 0); eq('SWITCH soul: not on your turn 1', (t0, b()), (1, [0]))
    w.round(); w.a.gold = 9; w.play(F, 1); w.play(F, 2); eq('…on turn 2: the first one, +1 ATK on the left', (w.a.turn, b()), (2, [0, 1, 0])); w.round(); w.a.gold = 9; w.play(F, 3); eq('…not on turn 3', (w.a.turn, b()), (3, [0, 1, 0, 0]))
    w = W(soul=M.SWITCH_SOUL); w.round(); w.a.gold = 9; w.play(F, 3); eq('…on the right: +1 HP', [m.max_hp - m.base.hp for m in w.a.board.cards], [1])
    w = W(soul=M.SWITCH_SOUL); w.play('Alphys', 0); eq('Alphys gives a Switch player Royal Switch', w.h(), ['Royal Switch']); w = W(soul='JUSTICE'); w.play('Alphys', 0); eq('…and Justice still Royal Justice', w.h(), ['Royal Justice'])

@T('Takoyaki / SWORD / Documents / Bath Bombs / Treasure / Sweets')
def _():
    w = W(); w.play('14g:0', 0); c = w.a.hand.cards[0]; eq('Takoyaki Stand: a 2-cost', c.cost, 2); w.end(); eq('…free at the turn\'s end', c.cost, 0)
    w = W(); a = w.mon(1, 1, 2, 30); f = w.mon(2, 0, 1, 9); g = w.mon(2, 1, 1, 5); w.play('159:0', 0, target=a); eq('SWORD', (f.hp, g.hp, a.silenced, a.attack), (3, 5, True, 2))
    w = W(); w.deck(1, *[F] * 4); a, b_ = w.hand(1, 'Spear', 'Rock'); w.hand(1, 'Pie'); w.mon(1, 0, None, name='14x:0'); w.end(); eq('Documents left', (a.cost, st(a), b_.cost - b_.base.cost), (2, (4, 2), -1))
    w = W(); a = w.hand(1, 'Spear'); w.mon(1, 3, None, name='14x:0'); w.end(); eq('Documents right: 0 in dustpile is even', a.cost, 2)
    w = W(); a = w.mon(1, 1, 1, 9); c = w.play('15g:0', 0); eq('Bath Bombs Magic (Armor saves it)', (a.hp, w.a.hp, w.b.hp, c.hp), (8, 29, 29, 5)); w.round(); eq('…Turn end and start', (a.hp, w.b.hp), (6, 27)); a.add_keyword(CK.CHARGE); w.attack(a, w.b); eq('…Support', w.b.hp, 25); w.a.gold = 9; w.play('Overheat', target=a); eq('…Shock', w.b.hp, 24)
    w = W(); w.play('15f:0', 0); check('Card Treasure: Need not met', 'Breaking Love' not in w.d()); w = W(); w.play('Armored Undyne', 0); w.round(); w.a.gold = 9; w.play('15f:0', 1); eq('Card Treasure: 11 G spent last turn', w.d().count('Breaking Love'), 3)
    w = W(); a = w.mon(1, 1); c = w.play('15e:0', 0); w.end(); eq('Bakery: no buffs', a.hp, 5); w = W(); a = w.mon(1, 1); c = w.play('15e:0', 0); c.buff(hp=1); w.end(); eq('Bakery', (a.hp, CK.CANDY in a.keywords), (7, True))

@T('Flowey / Virus / Tree / Plug / Queenriel / Tao')
def _():
    w = W(); c = w.play('11l:1', 0); f = w.mon(2, 0, 1, 3); w.attack(c, f); eq('Cowboy Flowey bullseye 1: opponent', w.b.hp, 28); g = w.mon(2, 1, 1, 9); h_ = w.mon(2, 2, 1, 3); c.add_keyword(CK.CHARGE); None
    c.has_attacked = False; w.attack(c, h_); eq('…2: a random enemy monster', (w.b.hp, g.hp), (28, 7)); w.end(); eq('…Delay: heals 4', c.hp_missing, 0)
    w = W(); f = w.mon(2, 0, 2, 9); c = w.play('11f:0', 0, target=f); eq('Virus', (CK.KR in f.keywords, c.hp, f.hp), (True, 1, 6))
    w = W(); w.mon(2, 0, 1, 1); f = w.mon(2, 1, 1, 2); w.mon(1, 1, 1, 1); c = w.play('12a:0', 0); eq('Burning Tree', (c.attack, f.hp, c.hp), (5, 1, 7))
    w = W(); f = w.mon(2, 2, 3, 9); c = w.play('12c:0', 2); eq('Wall Plug Chain', (f.hp, f.attack, on(c)), (6, 1, False)); check('…PLUG', Tribe.PLUG in c.template.tribes)
    w = W(); q = w.mon(1, 0, None, name='12j:0'); a = w.mon(1, 1, 3, 9, kw=[CK.CHARGE]); f = w.mon(2, 0, 5, 9); w.attack(a, f); eq('Queenriel Support', (st(q), a.hp, f.attack), ((7, 5), 7, 2)); a.has_attacked = False; a.add_keyword(CK.CHARGE); w.attack(a, w.b); eq('…at the opponent: nothing', st(q), (7, 5))
    seen = 0
    for i in range(25):
        w = W(); w.g.rng._rng.seed(i); w.mon(2, 0, 2, 9); w.mon(1, 1, 2, 9); w.hand(1, F, 'Pie'); c = w.play('13p:0', 0); seen += 1; w.round()
    check('Tao: 25 random Magics ran', seen == 25)

@T('Sunshine / Rosa / Ed / Delta / Bounty / Hex / Menu / Bin / Lanino')
def _():
    w = W(); f = w.mon(2, 0); g = w.mon(2, 1); w.play('13s:0', 0, target=f); eq('Mr. Sunshine', (f.silenced, f.hp > 0, g.hp), (True, True, 2))
    w = W(); w.mon(2, 0); w.mon(2, 1); w.play('14b:0', 0); eq('Rosa', w.h(), ['Red Flower'] * 2)
    w = W(); w.a.hp = 20; f = w.mon(2, 0, 1, 3, kw=[CK.KR]); g = w.mon(2, 1, 1, 3); a = w.mon(1, 2, 1, 9, kw=[CK.WANTED]); c = w.play('14c:0', 0); eq('Ed: attacks both sides\' ones, Bullseye heals 2', (on(f), g.hp, a.hp, w.a.hp), (False, 3, 6, 22))
    w = W(); c = w.play('14d:0', 0); ig = [m for m in w.a.board.cards if m is not c]; eq('Delta Rock', (len(ig), all(m.silenced for m in ig)), (2, True)); w.kill(c); check('…Dust clears them', not any(m.silenced for m in ig)); w.round(); eq('…so they hatch', w.bd().count('Frostermit'), 2)
    w = W(); c = w.play('15d:0', 0); eq('Bounty Board left', (w.a.hand.cards[0].cost - w.a.hand.cards[0].base.cost, CK.WANTED in c.keywords), (-1, True)); w = W(); c = w.play('15d:0', 3); eq('…right', (w.a.hand.cards[0].cost - w.a.hand.cards[0].base.cost, CK.WANTED in c.keywords), (0, False))
    w = W(); [w.kill(w.mon(2, 0)) for _ in range(2)]; w.kill(w.mon(1, 0, name='Spear', atk=None)); f = w.mon(2, 1, 1, 9); w.play('16j:0', 0, target=f); eq('Hex Flame: 2 non-TOKEN died', f.hp, 7)
    w = W(); c = w.mon(1, 0, None, name='174:0'); w.round(); eq('Diner Menu', ('Pie' in w.h(), 'Pie' in w.d(), c.silenced), (True, True, True)); eq('…0 cost', [x.cost for x in w.a.hand.cards + w.a.deck.cards if x.template_name == 'Pie'], [0, 0])
    w = W(); w.deck(1); w.kill(w.mon(2, 0, None, name='Ice')); w.kill(w.mon(1, 0, None, name='Spear')); c = w.play('175:0', 0); w.end(); d_ = w.a.deck.cards; eq('Recycling Bin', [(x.template_name, x.cost, st(x)) for x in d_], [('Ice', 2, (1, 3))])
    w = W(); s = w.g.board_slot(w.a, 2); f = w.mon(1, 1); h_ = w.hand(1, 'Spear'); [w.act(_Ench(slot=x, enchantment=w.g.create_enchantment('gallery-coolant', x) if 0 else M.ENCHANTMENT_BY_NAME('Coolant'))) for x in ()]; w.play('13u:0', 3); c = w.play('17c:0', 0); eq('Lanino left', (w.ench(2, 1), w.ench(2, 0), st(f), st(c), st(h_)), (None, None, (6, 9), (9, 9), (3, 3)))

@T('Pixel Monster / Protocol / Pacify / Titan Eye')
def _():
    w = W(); a = w.mon(1, 1); c = w.mon(1, 0, None, name='176:0'); w.kill(c); check('Pixel Monster', CK.CANDY in a.keywords)
    w = W(); c = w.play('16v:1', 0); w.end(); p = w.art('DEFENS1VE PR0TOCOL'); check('AXIS: the protocol', p is not None); w.back(); w.a.gold = 30; x = w.hand(1, 'Spear', 'Spear', 'Spear', 'Pie'); eq('Protocol: 2 counters, -1 cost', (p.counter, x[0].cost), (2, 2))
    w.act(Hit(target=w.a, damage=3), 2); eq('…-1 DMG', w.a.hp, 28); w.play('Fortune'); eq('…1-cost: free', p.counter, 2); w.play(x[0], 1); w.play(x[1], 2); eq('…spends 2', p.counter, 0)
    ok, why = w.g.can_play_from_hand(w.a, x[2].id, 3); eq('…0 counters: cannot play', (ok, why), (False, 'cannot_play')); w.round(); eq('…2 again at turn start', p.counter, 2); check('…the opponent is not held back', w.g.can_play_from_hand(w.b, w.b.hand.cards[0].id, 0)[1] != 'cannot_play')
    w = W(gold=6); f = w.mon(2, 0, 2, 4, dmg=2, name='Spear'); g = w.mon(2, 1, 2, 4, dmg=1); s = w.hand(1, '17f:0'); w.r.p1.play_spell(s); eq('Pacify: half or less', w.opts(), [f]); w.choose(f); eq('…killed, copy for 2', (on(f), w.h(), w.a.gold), (False, ['Spear'], 0))
    w = W(); t = w.mon(1, 0, None, name='17u:0'); a = w.mon(1, 1, 1, 9, kw=[CK.CHARGE]); f = w.mon(2, 0, 5, 20); w.attack(a, f); eq('Titan Eye', (st(t), f.hp), ((3, 3), 15))
    w = W(); t = w.mon(1, 0, None, name='17u:0'); u = w.mon(1, 2, None, name='17u:0'); a = w.mon(1, 1, 1, 9, kw=[CK.CHARGE]); f = w.mon(2, 0, 1, 90); w.attack(a, f); check('two Titan Eyes: ends', st(t)[0] < 4 and st(u)[0] < 4, (st(t), st(u), f.hp)); out.append(f'      two Titan Eyes: {st(t)} {st(u)} {f.hp}')

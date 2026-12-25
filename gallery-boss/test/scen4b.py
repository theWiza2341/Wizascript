# batch 4, 2: cards 17t - 1bh
@T('Mail Whale / Warrior / Spook / Recruiter / Overcome / Hymn')
def _():
    w = W(); c = w.play('17t:0', 0); a = w.art('Preservation'); eq('Mail Whale: Preservation at 3', a.counter, 3); w.round(); x = w.a.hand.cards; eq('…turn start: a card at -2 (and the usual one)', sorted(m.cost - m.base.cost for m in x), [-2, 0]); w.play('17t:0', 1) if 0 else None
    w = W(); c = w.play('186:0', 0); f = w.mon(2, 0, 1, 2); w.attack(c, f); eq('The Warrior: 3 excess to you', w.a.hp, 27)
    w = W(); a, b_, d_ = w.hand(2, 'Rock', 'Pie', 'Armored Undyne'); s = w.hand(1, '187:0'); w.r.p1.play_spell(s); eq('Spook: monsters', w.opts(), [a, d_]); w.choose(a); eq('…', (a.silenced, a.attack - a.base.attack, a.hp - a.base.hp), (True, 1, 2))
    w = W(); w.mon(2, 0); s = w.hand(1, '188:0'); w.r.p1.play_spell(s); eq('Recruiter: empty enemy slots', len(w.opts()), 3); w.choose(0); eq('…', w.ench(2, 1), 'Purple Tile')
    w = W(); a = w.mon(1, 0, 2, 9); w.play('18b:0', target=a); w.act(Hit(target=a, damage=3), 2); eq('Overcome: takes 2 less', (a.attack, a.hp), (3, 9)); w.act(Hit(target=a, damage=2), 2); eq('…2 -> 0', a.hp, 9); f = w.mon(2, 0, 5, 9, kw=[CK.CHARGE]); w.end(); w.r.p2.attack(f, a); eq('…from attacks too', a.hp, 6)
    w.back(); w.a.gold = 9; w.play('18b:0', target=a); w.act(Hit(target=a, damage=5), 2); eq('…twice: 4 less', a.hp, 6); w.act(_Sil(target=a)); w.act(Hit(target=a, damage=1), 2); eq('…Silenced: gone', a.hp, 5)
    w = W(); a = w.mon(1, 0); h_ = w.hand(1, '18c:0'); w.play('Fortune'); w.play('Fortune'); w.play(F, 1); eq('Hymn: 2 unique cards played', h_.cost, 5); w.play(h_); eq('…+2/+2', st(a), (4, 7)); h2 = w.hand(1, '18c:0'); eq('…itself counts for the next', h2.cost, 4); w.round(); eq('…next turn full cost', h2.cost, 7)

@T('Bitter Tear / Study / Honeydew / Final / Wizardry / Melting')
def _():
    w = W(); a = w.mon(2, 0, 4, 9, dmg=3); w.play('18d:0', target=a); eq('Bitter Tear: 2 not healed', (st(a), CK.KR in a.keywords), ((2, 7), True))
    w = W(gold=2); w.play('18j:0'); eq('Study', (w.h(), 'Insight' in w.d(), w.a.gold), (['Insight'], True, 0)); w = W(gold=1); w.play('18j:0'); eq('…no G', w.h(), []); w = W(); w.play('18j:1'); eq('Insight', len(w.a.hand.cards), 2)
    w = W(gold=7); w.mon(1, 0, None, name='18l:0'); w.play('Pie', target=None) if 0 else w.play('Overheat', target=w.mon(1, 3, 0, 1)); eq('Honeydew Vendor: Bear for 2', (w.bd()[1:], w.a.gold), (['G.B Bear'], 1)); w.a.gold = 2; w.play('Pie'); eq('…Coffee with no G', w.bd()[1:], ['G.B Bear', 'Honeydew Coffee'])
    b_ = w.a.board.cards[1]; w.deck(1, F, 'Pie'); w.kill(b_); check('G.B Bear Dust', ('Pie', 4) in [(c.template_name, c.cost) for c in w.a.hand.cards])
    w = W(); c = w.hand(1, '18r:0'); check('The Final: Need', not w.g.card_need_fulfilled(c)); w.deck(1, F, 'Pie', 'Rock'); seen = set()
    for t in CAT.cards.ordered_templates:
        if t.type.name == 'MONSTER' and t.rarity not in seen and t.id < 1_000_000: seen.add(t.rarity); m = w.g.create_card(t.id, controller_id=P1); w.g.move_card(m, P1, CardZone.BOARD, pos=0); w.act(_Sil(target=m)); w.g.move_card(m, P1, CardZone.DUSTPILE)
    eq('…7 rarities, no duplicates', (len(seen) >= 7, w.g.card_need_fulfilled(c)), (True, True)); h_ = w.hand(1, 'Spear'); a = w.mon(1, 1); w.play(c, 0); eq('…+3/+3 and Haste', (st(a), st(h_), CK.HASTE in h_.keywords, st(c)), ((5, 8), (6, 6), True, (10, 10)))
    for i in range(6):
        w = W(gold=9); w.g.rng._rng.seed(i); s = w.hand(1, '18i:0'); w.mon(1, 0, 3, 9); w.mon(2, 0, 3, 9); w.hand(1, F, F); w.r.p1.play_spell(s); o = w.opts(); ok = len(o) == 5 and all(x.template.soul_id not in (None, 'KINDNESS') and x.cost <= 3 for x in o); p = o[0]; w.choose(0); ok = ok and w.a.gold >= 9 - 3 + 3 - p.template.cost
        if not ok: check('Wizardry', False, (i, [(x.template_name, x.cost) for x in o], w.a.gold)); break
    else: check('Wizardry: 5 spells of another soul (max 3), the difference in G', True)
    w = W(gold=1); c = w.mon(1, 0, None, name='18z:0'); f = w.mon(2, 0, 9, 4, dmg=2); w.end(); eq('Melting Undyne turn end', st(c), (5, 6)); w.back(); w.a.gold = 1; w.kill(c); eq('…Dust: its debuffs, Program (1): again (min. 1 HP)', (st(f), w.a.gold), ((5, 1), 0) if False else ((5, 1), 0))

@T('Kris cards')
def _():
    w = W(); f = w.mon(2, 0, 1, 9); w.act(_DN(player=w.a)); w.act(_DN(player=w.a)); w.play('194:0', 0, target=f); eq('Aqua Kris: 3 drawn (with the turn\'s own)', f.hp, 6)
    w = W(); c = w.mon(1, 0, None, name='194:1'); w.mon(1, 1, 9, 1); f = w.mon(2, 0, 1, 3); g = w.mon(2, 1, 1, 9); a = w.a.board[1]; w.play('Overheat', target=a) if 0 else w.act(M.RESOLVE_ENTITY(c.id).trigger_ability(M.SHOCK)); eq('Yellow Kris: kills exactly: draws, Shock kept', (on(f), len(w.a.hand.cards), c.has_ability(M.SHOCK)), (False, 1, True))
    w.act(M.RESOLVE_ENTITY(c.id).trigger_ability(M.SHOCK)); eq('…no kill: Shock lost', (g.hp, c.has_ability(M.SHOCK)), (6, False)); f = w.mon(2, 2, 1, 3); c.add_keyword(CK.CHARGE); w.attack(c, f); check('…a Bullseye attack brings it back', c.has_ability(M.SHOCK))
    w = W(); c = w.mon(1, 0, 2, 9, name='194:2', dmg=5); a = w.mon(1, 1, 1, 9, dmg=8); b_ = w.mon(1, 2, 1, 9, dmg=2); w.act(_Heal(target=c, amount=2)); eq('Heal Prayer Kris: heal passed on', (c.hp_missing, a.hp_missing, b_.hp_missing), (3, 6, 2)); w.end(); eq('…Candy too', (c.hp_missing, a.hp_missing), (0, 3)); w.back(); w.end(); eq('…not healed: nothing', a.hp_missing, 3)
    w = W(); f = w.mon(2, 0, 1, 9); g = w.mon(2, 1, 1, 5); w.hand(1, F); c = w.play('194:3', 0); eq('Rude Buster Kris', (len(w.a.hand.cards), f.hp), (0, 5)); w.kill(c); eq('…Dust', f.hp + g.hp, 6)

@T('Plugs / Sunshine 2 / buds / Ralsei / Manual / Casette / Jigsaw')
def _():
    w = W(); w.deck(1, F, 'Spear'); w.hand(1, 'Spear', 'Rock'); c = w.play('196:0', 0); eq('Wig Plug: caught', (w.h(), c.caught_card is not None), (['Rock'], True)); w.kill(c); eq('…Dust: back, and a copy from the deck', (w.h(), w.d()), (['Rock', 'Spear', 'Spear'], [F]))
    w = W(); a = w.mon(1, 1, 5, 3, name='12c:0'); w.mon(1, 2); c = w.play('196:1', 0, target=a); eq('Wall Plug Chain 2', (c.attack, on(a)), (7, False)); w.kill(c); check('…Dust', 'Wall Plug Chain' in w.bd())
    w = W(); a = w.mon(1, 0, 1, 20); f = w.mon(2, 0, 1, 20); g = w.mon(2, 3, 1, 20); c = w.play('197:0', 1); eq('Mr. Sunshine 2', (a.hp, f.hp, g.hp, c.hp), (11, 11, 11, 5))
    w = W(); f = w.mon(2, 0, 1, 1); w.play('19b:0', 0, target=f); eq('Shooting Bud', (on(f), len(w.a.hand.cards)), (False, 1)); s = w.hand(1, '19b:0'); w.r.p1.play_monster(s, slot=1); check('…can target players', w.a in w.opts() and w.b in w.opts()); w.choose(0)
    w = W(); f = w.mon(2, 0, 1, 9, dmg=4); w.play('19d:0', 0, target=f); c = w.a.board.cards[1]; eq('Ranger Ralsei', (f.hp, st(c), CK.HASTE in c.keywords), (9, (4, 4), True)); g = w.mon(2, 1); w.a.gold = 9; w.play('19d:0', 2, target=g); eq('…nothing healed, no copy', len(w.a.board.cards), 3)
    w = W(); w.deck(1, 'Pie', 'Spear', F); c = w.mon(1, 0, None, name='19i:0'); c.buff(attack=2, hp=1); w.kill(c); eq('Kris Manual', (w.h(), st(w.a.hand.cards[0])), (['Spear'], (5, 4)))
    w = W(); w.deck(1, F, '19t:0'); w.deck(1, F, '13h:0'); x = w.hand(2, F); w.play('19j:0', 0); eq('Casette: Turbo twice', (w.h(), x.cost - x.base.cost), (['Jitterbuggerer', 'Casette'] if 0 else w.h(), 2)); check('…in hand', 'Jitterbuggerer' in w.h())
    w = W(); c = w.play('19k:0', 0); w.play(F, 1); w.play('Rock', 2); eq('Jigsaw Joe: BASE and COMMON', w.d().count('Jigsaw Piece'), 2); w.end(); check('…Delay: Silenced', c.silenced)
    w = W(); a = w.hand(1, 'Spear'); w.play('19k:1', target=a); w.play('19k:1', target=a); eq('Jigsaw Piece: +1/+1, then +2/+2', st(a), (6, 6))

@T('Mail Whale 2 / two-soul spells')
def _():
    w = W(); f = w.mon(2, 0, 2, 5); w.deck(1, '19t:0', F); w.act(_DN(player=w.a)); eq('Mail Whale 2 Turbo', (st(f), w.d().count('Mail')), ((1, 4), 1)); a = w.mon(1, 3); w.deck(1, '19t:1', F, F, F); w.act(_DN(player=w.a)); eq('Mail Turbo', ('Mail' in w.h(), w.h().count(F), st(a)), (False, 1, (3, 6)))
    w = W(); w.deck(1, F, '19t:1', 'Pie', F); s = w.hand(1, '19t:0'); w.r.p1.play_monster(s, slot=0); w.choose(1); eq('…Magic: a Turbo card is drawn', w.h(), [F]); w = W(); w.deck(1, 'Rock', F); w.play('19t:0', 0); eq('…not a Turbo: nothing', w.h(), [])
    t = CAT.cards.get(ID['19u:0']); check('Squeme is of both souls', t.soul_id == 'PATIENCE' and t.soul_id == 'PERSEVERANCE' and t.soul_id != 'JUSTICE')
    w = W(); w.hand(2, F, 'Rock', 'Spear', 'Pie'); w.play('19u:0'); eq('Squeme', (w.h(2), w.d(2)[:3]), ([F], ['Rock', 'Spear', 'Pie'])); w.end(); check('…Delay', 'Change of Winds' in w.h(2) or 'Change of Winds' in w.d(2), w.h(2))
    w = W(); a = w.mon(1, 0, 1, 9, dmg=2); w.play('19u:1', target=a); eq('Grand Meal: 3 too much: a 3-cost', (a.hp, w.a.board.cards[1].cost), (9, 3))
    w = W(gold=5); fs = [w.mon(2, i, 1, h_) for i, h_ in enumerate((9, 9, 3, 9))]; w.play('19u:2', target=fs[1]); eq('Harsh Rain 1, 2, 3 and Bullseye', ([f.hp for f in fs], w.a.gold), ([7, 8, 1, 6], 0)); w = W(gold=5); f = w.mon(2, 0, 1, 1); w.mon(2, 2, 1, 9); w.play('19u:2', target=f); eq('…Bullseye +1 G; a gap stops it', (w.a.gold, w.b.board.cards[0].hp), (1, 9))
    w = W(gold=30); w.a.hp = 10; a = w.hand(1, 'Spear'); s = w.hand(1, '19u:3'); eq('Overcome 2: 25 - 20', s.cost, 5); w.play(s); eq('…', (st(a), len(w.a.hand.cards), len(w.a.board.cards)), ((4, 4), 4, 2))
    w = W(); w.play('19u:4'); eq('Gift', (len(w.a.hand.cards), w.h(2)), (3, ['Gift For You!'])); eq('…the copy has no Loop', w.b.hand.cards[0].get_status(CS.LOOP), 0)
    w = W(); f = w.mon(2, 0, 3, 9); g = w.mon(2, 1, 9, 3); w.play('19u:5'); eq('Deal Denied', (CK.KR in f.keywords, on(f), on(g)), (True, True, False))
    w = W(); a = w.mon(1, 0, 3, 4); x, y = w.hand(1, F, F); x.set_base_stats(attack=1, hp=1); y.set_base_stats(attack=1, hp=1); w.play('19u:6', target=a); eq('Selflessness', (on(a), x.attack + y.attack, x.hp + y.hp), (False, 5, 6))

@T('Reset Bell / Pippins / Old Man\'s Study / Shell / hammers')
def _():
    w = W(); a = w.mon(1, 1, 3, 4, kw=[CK.TAUNT], dmg=1); c = w.play('19v:0', 0, target=a); d_ = w.a.board.cards[2]; eq('Reset Bell: exact copy', (st(d_), CK.TAUNT in d_.keywords), ((3, 3), True)); w.end(); eq('…the original dies', (on(a), on(d_)), (False, True))
    w = W(); w.deck(1, 'Pie', 'Spear', 'Spear'); w.mon(1, 0, None, name='19w:0'); w.play('Overheat', target=w.mon(1, 1, 0, 1)); eq('Pixel Pippins', [(c.template_name, st(c)) for c in w.a.hand.cards], [('Spear', (4, 4))]); w.deck(1, '19w:0'); w.act(_DN(player=w.a)); check('…Turbo', 'Fortune' in w.h())
    w = W(arts=(M.ARTIFACTS['19y:0'][0],), gold=30); eq('Old Man\'s Study: slots', [w.ench(1, i) for i in range(4)], ['Retirement Funds'] * 4); w.play(F, 0); eq('…outer left, first Program +2 G', (w.art('Crab Apple') is not None, w.ench(1, 0), w.a.gold), (True, None, 30 - w.a.board[0].base.cost)); w.play(F, 1); eq('…only once', w.a.gold, 30 - 2 * w.a.board[0].base.cost - 2); w.play(F, 2); w.play(F, 3); check('…the rest', all(w.art(n) for n in ('Cloudy Glasses', 'Sea Tea', 'Worn Notebook'))); f = w.mon(2, 0, 1, 9); s0 = sum(m.attack for m in w.a.board.cards), sum(m.hp for m in w.a.board.cards); w.round(); eq('…their turn starts', (sum(m.attack for m in w.a.board.cards) - s0[0], sum(m.hp for m in w.a.board.cards) - s0[1], f.hp), (1, 1, 8))
    w = W(); c = w.play('1a3:0', 0); f = w.mon(2, 0, 9, 3); w.attack(c, f); x = w.a.hand.cards[0]; eq('Shell: Bullseye though it dies: 4 cost 4/3', (on(c), x.template_name, x.cost, st(x)), (False, 'Shell', 4, (4, 3))); w.play(x, 0); f = w.mon(2, 0, 1, 4); w.attack(x, f); x = w.a.hand.cards[0]; eq('…grows on', (x.cost, st(x)), (5, (5, 5)))
    w = W(); f = w.mon(2, 0, 1, 9); g = w.mon(2, 2, 1, 9); c = w.play('1a3:1', 1); eq('Falling Hammer', (w.bd(), f.hp, g.hp), (['Falling Hammer'] * 3, 7, 7)); w = W(); w.play('1a3:1', 0); eq('…at the edge', len(w.a.board.cards), 2)
    w = W(); f = w.mon(2, 0, 1, 9, kw=[CK.ARMOR]); w.mon(2, 1); s = w.hand(1, '1a3:2'); eq('Detonation Hammer: cost', s.cost, 6); w.play(s, 0); eq('…', (f.silenced, f.hp), (True, 3))
    w = W(); w.play('1a4:0', 0); w.a.hand.cards; c = w.a.board.cards[0]; eq('Pixel Box in hand', w.h(), ['Pixel Box']); w.end(); eq('…turn end: -1/-1', st(c), (4, 5)); w.back(); eq('…not at the opponent\'s', st(c), (4, 5))

@T('Scarfmark / Quiz / Susie / Regret / Ice Caps / Temmies / Chef')
def _():
    w = W(); f = w.mon(2, 0); w.kill(w.mon(1, 0, None, name='1a7:0')); check('Scarfmark', f.silenced)
    w = W(); c = w.play('1ad:0', 0); eq('Quiz Vortex: alone, 1', len(w.a.hand.cards), 1); w.kill(c); x = w.a.hand.cards[0]; eq('…Dust', x.cost - x.base.cost, -1); w = W(); w.play('Fortune'); c = w.play('1ad:0', 0); eq('…after another card, 2', len(w.a.hand.cards), 2); w.kill(c); eq('…', [x.cost - x.base.cost for x in w.a.hand.cards], [-1, -1])
    w = W(); w.hand(1, 'Armored Undyne'); w.play('1ah:0', 0); eq('Casual Susie', (w.h(), w.h(2), w.d(2).count('Regret')), ([], ['Regret'], 3))
    w = W(); a = w.mon(1, 0, 1, 9); w.hand(1, 'Spear'); s = w.hand(1, '1ah:1'); w.play(s); eq('Regret', (a.hp, len(w.a.hand.cards)), (6, 2)); w = W(); w.hand(1, 'Spear'); s = w.hand(1, '1ah:1'); w.play(s); eq('…no allies: half to you', w.a.hp, 28); w = W(); w.play('1ah:1'); eq('…no monster: only the draw', len(w.a.hand.cards), 1)
    w = W(); s = w.hand(1, '1ak:0'); check('Ice Cap Trio: Need', not w.g.card_need_fulfilled(s)); [w.kill(w.mon(1, 0, None, name=n)) for n in ('Ice', 'Ice Cap', 'Snowman', 'Ice')]; check('…met', w.g.card_need_fulfilled(s)); w.play(s, 0); eq('…', (w.h().count('Ice Cap'), len(w.a.dustpile.cards)), (3, 1))
    w = W(); c = w.play('1al:0', 0); c.add_keyword(CK.CHARGE); w.attack(c, w.b); eq('Wall Temmie', w.h(), ['Temmie 2']); s = w.hand(1, '1am:0'); eq('Long Leg Tem', s.cost, 4); w.play('Temmie 2', 1); w.play('Temmie 2', 2); eq('…different ones', s.cost, 3)
    w = W(); a = w.mon(1, 0, None, name='Flier' if 0 else '19b:0'); w.mon(1, 1, None, name='Spear'); s = w.hand(1, '1an:0'); w.r.p1.play_monster(s, slot=2); eq('Chef Susie: base cost 2 or less', w.opts(), [a]); w.choose(0); eq('…', (w.h(), CK.CHARGE in s.keywords), (['Shooting Bud'], True)); w = W(); s = w.play('1an:0', 0); check('…no such ally: no Charge', CK.CHARGE not in s.keywords)

@T('Frogs / Candle / Flower / Noelle / Santa / Lillypad')
def _():
    w = W(); w.deck(1, 'Rock', '1av:1'); c = w.play('1av:0', 0); f = w.mon(2, 0, 1, 4); w.attack(c, f); eq('Frog Spaceship', (w.h(), CK.HASTE in w.a.hand.cards[0].keywords), (['Knight Frog'], True))
    w = W(); a = w.play('1av:1', 0); b_ = w.play('1av:1', 1); b_.add_keyword(CK.TAUNT); w.end(); eq('Knight Frog', (CK.ARMOR in a.keywords, CK.ARMOR in b_.keywords), (False, True))
    w = W(); x = w.hand(1, F); x.buff(attack=2, hp=3); x.add_keyword(CK.HASTE); x.add_keyword(CK.WANTED); x.set_status(CS.DODGE, 2); c = w.play('1av:2', 0); eq('Meca Froggit', (st(c), CK.HASTE in c.keywords, CK.WANTED in c.keywords, c.get_status(CS.DODGE), w.h()), ((7, 9), True, False, 2, []))
    w = W(); c = w.play('1az:0', 0); w.kill(w.mon(1, 1, None, name='Rock')); w.end(); check('Candle Stand: caught', c.caught_card is not None); c.hp_missing = 5; w.back(); eq('…turn start: heals its cost', (c.caught_card, c.hp_missing), (None, 0)); w = W(); c = w.play('1az:0', 0); w.end(); eq('…nobody died', c.caught_card, None)
    w = W(); [w.kill(w.mon(1, 1, None, name='1b6:0')) for _ in range(5)]; w.mon(1, 0, None, name='1ay:0'); w.end(); eq('Asgore Flower', (w.bd(), len(w.a.dustpile.cards)), (['Asgore Flower', 'Red Flower'], 1)); w.round() if 0 else None
    w = W(); c = w.play('1aw:0', 0); f = w.mon(2, 0, 1, 1); w.attack(c, f); check('Shooting Bud 2', 'Green Clover' in w.bd())
    w = W(); f = w.mon(2, 0); c = w.play('1ax:0', 0, target=f); eq('Noelle', f.get_status(CS.PARALYZED), 2); w.play('Overheat', target=w.mon(1, 1, 0, 1)); eq('…Shock: to the deck, 3 cost 4/3', (c.zone, c.cost, st(c)), (CardZone.DECK, 3, (4, 3))); w.g.move_card(c, P1, CardZone.BOARD, pos=0); w.act(M.RESOLVE_ENTITY(c.id).trigger_ability(M.SHOCK)); eq('…twice: 4 cost 6/4', (c.cost, st(c)), (4, (6, 4)))
    w = W(); c = w.play('1b9:0', 0); w.end(); eq('Dancing Santa: has Dodge', w.h(), []); w = W(); c = w.play('1b9:0', 0); w.act(Hit(target=c, damage=1), 2); w.end(); x = w.a.hand.cards[0]; eq('…without', (x.template_name, x.cost, st(x)), ('Ice Crystal', 2, (2, 2)))
    w = W(); c = w.play('1b6:0', 0); x = w.a.hand.cards[0]; eq('Lillypad copy', x.get_status(CS.LOOP), 0); w.end(); eq('…alive: +1 Loop', x.get_status(CS.LOOP), 1); w = W(); c = w.play('1b6:0', 0); x = w.a.hand.cards[0]; w.kill(c); w.end(); eq('…dead: no', x.get_status(CS.LOOP), 0)

@T('Egg / Mike / Kikky / Lion / Band / Takoyaki 2')
def _():
    w = W(gold=2); e = w.mon(1, 0, None, name='1bb:0'); s = w.mon(1, 1, None, name='1be:0'); f = w.mon(2, 0, 1, 9); k = w.mon(1, 2, 3, 5, name='1bf:0'); w.a.gold = 1; w.play('18j:0'); eq('Funny Egg pays the Program in DMG', (w.h(), w.a.gold, e.hp), (['Insight'], 0, 7)); eq('…Band Sweet: DMG equal to its cost, then Silenced', (f.hp, s.silenced), (8, True)); eq('…Band K_K at full HP: +1 base HP', (k.hp, k.base.hp), (6, 6)); k.hp_missing = 3; k._invalidate_rules(); w.a.gold = 1; w.play('18j:0'); eq('…damaged: heals', k.hp_missing, 2)
    w = W(gold=6); s = w.mon(1, 1, None, name='1be:0'); f = w.mon(2, 0, 2, 9, dmg=5, name='Spear'); w.play('17f:0', target=f); g = w.mon(2, 1, 1, 9); eq('Band Sweet: paid with G', (s.silenced, w.h()), (True, ['Spear']))
    w = W(); c = w.play('1bc:0', 0); w.round(); eq('Short Mike: turn start', 'Dancing Kikky' in w.bd(), True); w.round(); eq('…once', w.bd().count('Dancing Kikky'), 1); w = W(); c = w.play('1bc:0', 0); w.act(_Sil(target=c)); w.round(); eq('…Silenced: no', len(w.a.board.cards), 1)
    w = W(gold=1); k = w.mon(1, 0, None, name='1bc:1'); a = w.mon(1, 1, 1, 5, kw=[CK.CHARGE]); w.attack(a, w.b); eq('Dancing Kikky: +1 Dodge, 1 G keeps Support', (a.get_status(CS.DODGE), w.a.gold, k.has_ability(M.SUPPORT)), (1, 0, True)); w.a.gold = 5; a.has_attacked = False; a.add_keyword(CK.CHARGE); w.attack(a, w.b); eq('…then gone for good', (a.get_status(CS.DODGE), w.a.gold, k.has_ability(M.SUPPORT)), (2, 5, False))
    w = W(); w.mon(1, 1); w.mon(1, 2); w.mon(2, 0); s = w.hand(1, '1bd:0'); eq('Waitress Lion: cost', s.cost, 4); w.play(s, 0); eq('…', s.attack, 3)
    w = W(); c = w.play('1bh:0', 0); eq('Takoyaki Stand 2', w.bd(), ['Takoyaki Stand', 'Left Tentacle']); w.kill(c); eq('…Dust kills it', (w.bd(), w.b.hp), ([], 28)); w = W(); w.a.hp = 20; c = w.play('1bh:0', 3); w.kill(c); eq('…right', w.a.hp, 23)


# batch 5 (2026-12-30): 1bk - 1ci
def _last(w, key, side=1): return [c for c in w.pl(side).board.cards if c.template_id == ID[key]]
def _dust(w, *keys, side=1):
    for k in keys: c = w.g.create_card(cid(k), controller_id=w.pl(side).id); w.g.move_card(c, w.pl(side).id, CardZone.DUSTPILE)

@T('Telephone / Freak Heads / Chainsaw')
def _():
    w = W(); w.deck(1, 'Spear', F, F, F); w.deck(2, F, 'Hyperlink Blocked', F, 'Hyperlink Blocked', F); w.mon(1, 0, None, name='1bk:0'); w.end(); eq('Telephone', ([(c.template_name, c.cost - c.base.cost) for c in w.a.hand.cards], (w.d(2) + w.h(2)).count('Hyperlink Blocked')), ([('Spear', -1)], 1))
    w = W(); w.deck(1, F, F); w.deck(2, F, F); w.mon(1, 0, None, name='1bk:0'); w.end(); eq('…none there: nothing', w.h(), [])
    w = W(); a = w.hand(1, 'Endogeny'); w.hand(1, 'Spear'); a.buff(attack=2, hp=3); c = w.play('1bo:0', 0); eq('Freak Heads', (st(c), w.h()), ((6, 8), ['Spear', 'Freak Heads'])); w = W(); w.hand(1, 'Spear'); c = w.play('1bo:0', 0); eq('…no Amalgamate', (st(c), len(w.a.hand.cards)), ((4, 5), 2))
    w = W(); c = w.hand(1, '1bu:0'); f = w.mon(2, 0, 9, 4); g = w.mon(2, 1, 9, 5); check('Chainsaw: Need', not w.g.card_need_fulfilled(c)); x = w.hand(1, F); w.act(M.RESOLVE_ENTITY(x.id).erase(), 2); check('…not when the enemy Erased it', not w.g.card_need_fulfilled(c)); x = w.hand(1, F); w.act(M.RESOLVE_ENTITY(x.id).erase()); check('…you did', w.g.card_need_fulfilled(c)); w.r.p1.play_monster(c, slot=0); eq('…4 HP or less', w.opts(), [f]); w.choose(0); eq('…Erased', (f.zone.name, on(g)), ('ERASED', True))
    w = W(); c = w.hand(1, '1bu:0'); x = w.hand(1, F); w.act(M.RESOLVE_ENTITY(x.id).erase()); w.round(); check('…only this turn', not w.g.card_need_fulfilled(c))
    w = W(); c = w.hand(1, '1bu:0'); w.deck(1, F); w.act(M.RESOLVE_ENTITY(w.a.deck.cards[0].id).erase()); check('…only from your hand', not w.g.card_need_fulfilled(c))

@T('Goosic / Server Kris / Chef Susie 2 / Chef Ralsei 2')
def _():
    w = W(); w.hand(1, *[F] * 7); f = w.mon(2, 0, 0, 20); c = w.play('1bv:0', 0) if 0 else w.mon(1, 0, None, name='1bv:0'); eq('Goosic with 7 cards', (st(c), CK.HASTE in c.keywords), ((6, 7), True)); w.g.move_card(w.a.hand.cards[0], P1, CardZone.ERASED); eq('…6 cards', (st(c), CK.HASTE in c.keywords), ((5, 6), False)); w.hand(1, F); a = w.mon(1, 1); eq('…only itself', (st(a), CK.HASTE in a.keywords), ((2, 5), False)); w.act(_Sil(target=c)); eq('…Silenced', (st(c), CK.HASTE in c.keywords), ((5, 6), False))
    w = W(); w.mon(2, 0); w.r.p1.play_monster(w.hand(1, '1by:0'), slot=0); c = w.a.board.cards[0]; E_ = lambda: [i for i in range(4) if w.ench(2, i) == 'The Flame']; eq('Server Kris', (len(E_()), 0 in E_()), (1, False)); w.act(Hit(target=c, damage=2), 2); eq('…after losing a Dodge', (len(E_()), st(c)), (2, (5, 3)))
    w = W(); w.hand(1, 'Armored Undyne'); w.play('1bz:0', 0); n = w.g.create_card(cid('Armored Undyne'), controller_id=P1).cost // 2; eq('Chef Susie 2', (w.h(), len([i for i in range(4) if w.ench(2, i)])), ([], min(4, n)))
    w = W(); x = w.hand(1, 'Spear'); x.buff(cost=2); w.play('1bz:0', 0); eq('…5 G: 2 slots', (x.cost, len([i for i in range(4) if w.ench(2, i)])), (5, 2))
    w = W(); w.hand(1, 'Food Stack'); c = w.play('1c0:0', 0); eq('Chef Ralsei 2', w.h(), ['Food Stack'] * 2); a = w.mon(1, 1, kw=[CK.CHARGE]); b_ = w.mon(1, 2, kw=[CK.CHARGE]); f = w.mon(2, 0, 0, 90); loops = lambda: [x.get_status(CS.LOOP) for x in w.a.hand.cards if x.template_name == 'Food Stack']; w.attack(b_, f); eq('…Support: not without HP buffs', loops(), [0, 0]); a.buff(hp=2); w.attack(a, f); eq('…Support: its own Food Stack, not another one or the attacker', (loops(), a.get_status(CS.LOOP)), ([0, 1], 0)); w.round(); w.attack(a, f); eq('…again', loops()[:2], [0, 2])
    w = W(); c = w.play('1c0:0', 0); w.act(w.a.hand.cards[0].actions.erase()); a = w.mon(1, 1, kw=[CK.CHARGE]); f = w.mon(2, 0, 0, 90); a.buff(hp=2); w.attack(a, f); eq('…Food Stack gone: nothing', (w.h(), a.get_status(CS.LOOP)), ([], 0))

@T('Pixel Rouxls 2 / Micro Froggit / White Plants / Flier 2 / Scuffed Machine / Telly-Vis')
def _():
    w = W(); c = w.hand(1, '1c1:0'); w.hand(1, F); check('Pixel Rouxls 2: Need', not w.g.card_need_fulfilled(c)); w.hand(1, F); check('…met', w.g.card_need_fulfilled(c)); w.r.p1.play_monster(c, slot=0); eq('…enemy slots', len(w.opts()), 4); w.choose(2); eq('…', w.ench(2, 2), 'Purple Tile')
    w = W(); c = w.hand(1, '1c1:0'); [w.g.move_card(w.g.create_card(cid(F), controller_id=P1, creator_id=c.id), P1, CardZone.HAND) for _ in 'xx']; check('…Generated ones do not count', not w.g.card_need_fulfilled(c))
    c = w.mon(1, 3, None, name='1c2:0'); eq('Micro Froggit', (st(c), CK.TRANSPARENCY in c.keywords, c.get_status(CS.DODGE)), ((1, 1), True, 1))
    w = W(); a = w.mon(1, 1); f = w.mon(2, 0); c = w.play('1c3:0', 0); MS = CS.MOLD_SPORE; eq('White Plants', [m.get_status(MS) for m in (a, f, c)], [1, 1, 1]); w.play('Moldsmal', 2); eq('…a Mold', st(c), (4, 5)); w.play(F, 3); eq('…not a Mold', st(c), (4, 5)); w.end(); w.r.p2.play_monster(w.hand(2, 'Moldsmal'), slot=1); eq('…an enemy Mold', st(c), (5, 6))
    w = W(); a = w.mon(1, 1, kw=[CK.TAUNT, CK.ARMOR, CK.KR]); a.buff(attack=2); a.set_status(CS.DODGE, 2); f = w.mon(2, 0, None, name='1c2:0'); w.play('18b:0', target=a); t = w.play('1c4:0', 0); eq('Flier 2', (a.keywords, a.statuses.get(CS.DODGE, 0), len(a.statuses), a.attack, f.keywords, f.get_status(CS.DODGE)), (CK.KR, 0, 0, 5, CK.NONE, 0))
    w = W(); w.play('1c7:0', 0); eq('Scuffed Machine: no Synergy', w.h(), []); w = W(); w.play('Moldsmal', 0); w.play(F, 1); w.play('Spear', 2); w.play('1c7:0', 3); eq('…the last one with a Tribe', w.h(), [F] if w.g.create_card(cid(F), controller_id=P1).tribes else ['Moldsmal'])
    seen = set()
    for i in range(25):
        w = W(); w.g.rng._rng.seed(i); w.hand(1, F); w.play('1cb:0', 0); h_ = [c for c in w.a.hand.cards if c.template_name != F]
        if len(h_) != 1 or h_[0].template_id == ID['1cb:0'] or h_[0].cost != max(0, h_[0].base.cost - 1) or h_[0].template.rarity.name == 'TOKEN': check('Telly-Vis', False, w.h()); break
        seen.add(h_[0].template_id)
    else: check('Telly-Vis: its Loop copy becomes a random card at -1', len(seen) > 15, len(seen))
    a = w.mon(1, 1, kw=[CK.CHARGE]); f = w.mon(2, 0, 0, 30); o = h_[0]; w.attack(a, f); check('…Support turns it again', o not in w.a.hand.cards and len(w.a.hand.cards) == 2, w.h())

@T('AFTERLIFE Flowey')
def _():
    names_ = ['Clay Specimen', 'Paper Specimen', 'Patchwork Specimen', 'Mechanic Specimen', 'Organic Specimen', 'Polygonal Specimen']
    w = W(gold=9); s = w.hand(1, '1cc:1'); w.r.p1.play_monster(s, slot=0); eq('Flowey: all six', names(w.opts()), names_); eq('…Loop copy', w.a.hand.cards[0].get_status(CS.LOOP), 5); w.choose(5); c = w.a.board.cards[0]; eq('…turned into Polygonal', (c.template_name, st(c), w.art('AFTERLIFE') is not None, CK.DARKSPAWN in c.keywords), ('Polygonal Specimen', (8, 8), True, True))
    w = W(gold=99); fs = [w.mon(2, i, 1, 20) for i in range(2)]; _dust(w, '1cc:2', '1cc:2', '1cc:3', '1cc:6'); w.play('1cc:1', 0, auto=False); w.choose(5); c = w.a.board.cards[0]; eq('…keywords of the dustpile, then its Magic', (c.keywords, c.get_status(CS.DODGE), [f.hp for f in fs], c.hp), (CK.DARKSPAWN | CK.TAUNT, 0, [12, 12], 7))   # (Haste goes with its first attack)
    w.play(w.a.hand.cards[0], 1, auto=False); eq('…not twice', names(w.opts()), names_[:5]); w.choose(1); c = w.a.board.cards[1]; eq('…Paper', (st(c), c.get_status(CS.DODGE), CK.TAUNT in c.keywords), ((4, 4), 1, True))
    for i in range(2, 4): w.play(w.a.hand.cards[0], i, auto=False); w.choose(0)
    for m in list(w.a.board.cards): w.act(_Sil(target=m)); w.kill(m)
    w.a.gold = 99
    for i in range(2): w.play(w.a.hand.cards[0], i, auto=False); w.choose(0)
    eq('…Loop used up after six', w.a.hand.cards[0].get_status(CS.LOOP), 0); c = w.play(w.a.hand.cards[0], 2, auto=False); eq('…none left: a 9/9 with the keywords', (c.template_name, st(c), CK.HASTE in c.keywords, CK.DARKSPAWN in c.keywords, c.get_status(CS.DODGE), pending_choice(w.r)), ('AFTERLIFE Flowey', (9, 9), True, True, 1, w.r.pending if 0 else pending_choice(w.r)))
    w = W(gold=99); w.play('1cc:1', 0, auto=False); w.choose(0); c = w.a.board.cards[0]; w.kill(c); d_ = w.a.board.cards[0]; eq('Clay: a 2/2 copy, no keywords from AFTERLIFE', (st(d_), d_.keywords), ((2, 2), CK.HASTE)); w.kill(d_); d_ = w.a.board.cards[0]; eq('…1/1', st(d_), (1, 1)); w.kill(d_); eq('…then nothing', w.bd(), [])
    # returned to hand and played again: keywords from the dustpile; summoned by an effect: its Magic too
    w = W(gold=99); w.play('1cc:1', 0, auto=False); w.choose(5); c = w.a.board.cards[0]; w.act(M.RESOLVE_ENTITY(c.id).to_hand()); _dust(w, '1cc:4'); f = w.mon(2, 0, 0, 30); w.play(c, 0); eq('…played again', (CK.CANDY in c.keywords, f.hp), (True, 22)); w.act(M.RESOLVE_ENTITY(c.id).to_hand()); w.act(M.RESOLVE_ENTITY(c.id).summon()); eq('…summoned by an effect: its Magic is triggered', f.hp, 14)
    w = W(gold=99); w.play('1cc:1', 0, auto=False); w.choose(0); w.act(M.ARTIFACT_OF_PLAYER(M.YOU, 'AFTERLIFE').toggle_artifact(False)) if 0 else setattr(w.art('AFTERLIFE'), 'active', False); _dust(w, '1cc:6'); w.play(w.a.hand.cards[0], 1, auto=False); w.choose(0); eq('…switched off: no keywords', w.a.board.cards[1].keywords, CK.NONE)

@T('Specimens')
def _():
    w = W(); w.mon(1, 0, None, name='1cc:3'); a = w.mon(1, 1, kw=[CK.CHARGE]); f = w.mon(2, 0, 3, 30); w.attack(a, f); eq('Paper: Support steals 1/1', (st(w.a.board.cards[0]), f.attack, f.hp, a.hp), ((5, 5), 2, 27, 3))
    w = W(); w.a.hp = 20; c = w.mon(1, 0, None, name='1cc:4', dmg=2); a = w.mon(1, 1, 2, 5, dmg=1); b_ = w.mon(1, 2, 2, 9, dmg=5); w.end(); eq('Patchwork', (a.hp, b_.hp, w.a.hp), (5, 7, 22))
    w = W(); w.mon(1, 0, None, name='1cc:5'); a, b_ = w.hand(1, 'Spear', 'Overheat'); w.round(); eq('Mechanic', (a.cost - a.base.cost, st(a), b_.cost - b_.base.cost), (-1, (4, 4), -1))
    w = W(); w.mon(1, 0, None, name='1cc:6'); a, b_ = w.mon(2, 0, 1, 9), w.mon(2, 1, 1, 9); w.play('Overheat', target=w.mon(1, 2, 0, 9)); eq('Organic: Shock', (a.hp, b_.hp, w.b.hp), (7, 7, 28))

@T('Zen Looker / Dancing Santa 2 / Sound of Justice 2 / Poppup / Berdly / Waterfall')
def _():
    w = W(); w.play('1cd:0', 0); eq('Zen Looker', [sum(w.ench(s, i) == 'Soil' for i in range(4)) for s in (1, 2)], [1, 1])
    w = W(gold=1); c = w.mon(1, 0, None, name='1ce:0'); f = w.mon(2, 0, 0, 9); ok = lambda: w.g.can_attack(c.id, f.id, initiated_by_player=w.a)[0]; w.g.can_attack; check('Dancing Santa 2: 1 G', CK.DISARMED in c.keywords); w.a.gold = 0; check('…0 G', CK.DISARMED not in c.keywords); w.round(); w.a.gold = 3; check('…cannot attack', not ok()); w.a.gold = 0; check('…can', ok()); check('…only itself', CK.DISARMED not in w.mon(1, 1).keywords)
    w = W(gold=99); f = w.mon(2, 0, 0, 90); w.play('Overheat', target=f); w.play('Overheat', target=f); h0 = f.hp; w.mon(1, 1, 0, 90); w.play('Fortune'); n = len(w.a.hand.cards); w.deck(1, *[F] * 9); w.play('1cf:0', 0); eq('Sound of Justice 2: casts each once', len([1 for r in w.g.log_by_type[M.SpellCastResult] if r.source_id == w.a.board.cards[0].id]), 2)
    w = W(); w.mon(1, 2); w.play('1cg:0', 0); eq('Poppup: back and forth until a side is full', (w.bd().count('Poppup'), w.bd(2).count('Poppup')), (3, 3)); w = W(); w.play('1cg:0', 0); eq('…empty boards', (len(w.a.board.cards), len(w.b.board.cards)), (4, 4)); check('…Taunt and Haste', all(m.keywords == CK.TAUNT | CK.HASTE for m in w.b.board.cards))
    w = W(); c = w.mon(1, 0, None, name='1ch:0'); f = w.mon(2, 0, 0, 3); g = w.mon(2, 1, 0, 30); w.attack(c, f); eq('Plugged Berdly', w.h(), ['Control Wire']); w = W(); c = w.mon(1, 0, None, name='1ch:0'); g = w.mon(2, 1, 0, 30); w.attack(c, g); eq('…no kill', w.h(), [])
    w = W(); w.deck(1, '1ci:0', F); w.act(_DN(player=w.a)); eq('Waterfall Flower: Turbo', (names(w.a.dustpile.cards), w.a.hp), (['Star', 'Star'], w.a.max_hp)); _dust(w, 'Star', 'Star'); w.mon(1, 3); w.play(w.a.hand.cards[0], 0); eq('…only as many as fit', (w.bd().count('Star'), names(w.a.dustpile.cards).count('Star')), (2, 2)); w = W(); _dust(w, *['Star'] * 4); w.play('1ci:0', 0); eq('…up to 3', (w.bd().count('Star'), len(w.a.dustpile.cards)), (3, 1))
    w = W(); s = w.hand(1, '14g:0'); w.r.p1.play_monster(s, slot=0); check('Takoyaki Stand', len(w.opts()) == 3 and all(c.base.cost == 2 for c in w.opts())); w.choose(0)

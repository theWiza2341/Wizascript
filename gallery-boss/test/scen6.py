# batch 6 (2026-12-31): 1bq - 1bw
import sys as _s6
def _HEALS_(): return next(m._HEALS for m in list(_s6.modules.values()) if hasattr(m, "_HEALS")) if any(hasattr(m, "_HEALS") for m in list(_s6.modules.values())) else None   # (None: the block versions, which have no list to look at)
Z = chr(0x200b)
@T('Golf Flag / White Mage')
def _():
    w = W(); eq('Golf Flag: plain slot', st(w.play('1bq:0', 0)), (2, 3))
    w = W(gold=99); w.play('10k:1', 0); eq('…enchanted slot', (w.ench(1, 1), st(w.play('1bq:0', 1))), ('Honey', (4, 4)))
    w = W(gold=99); c = w.hand(1, '1br:0'); need = lambda: w.g.card_need_fulfilled(c); check('White Mage: Need', not need()); w.a.hp = 20; w.b.hp = 20; w.act(M.OPPONENT.heal(3)); check('…healing the enemy does not count', not need()); w.act(M.YOU.heal(3)); check('…healing you does', need()); w.round(); check('…only this turn', not need())
    m = w.mon(1, 1, 1, 9, dmg=4); w.act(M.RESOLVE_ENTITY(m.id).heal(1)); check('…an ally monster does', need())
    seen = set()
    for i in range(60):
        w = W(gold=99); w.g.rng._rng.seed(i); w.a.hp = 20; w.act(M.YOU.heal(3)); w.r.p1.play_monster(w.hand(1, '1br:0'), slot=0); o = w.opts(); r = {x.template.rarity.name for x in o}; seen |= {x.template_name for x in o}
        if len(o) != 4 or len({x.template_id for x in o}) != 4 or r & {'TOKEN', 'DETERMINATION'} or 'White Mage' in names(o): check('White Mage: choices', False, names(o)); break
    else: check('White Mage: 4 different cards that heal, no TOKEN or DT', True)
    bad = [] if _HEALS_() is None else [n for n in seen if n.replace(Z, '') not in {x.replace(Z, '') for x in _HEALS_()}]; eq('…all from the list', bad, []); check('…many of them come up', len(seen) > 40, len(seen))
    w.choose(0); h = w.a.hand.cards[-1]; eq('…-3 cost', h.cost, max(0, h.base.cost - 3)); lost = [n for n in _HEALS_() or [] if not any(t.name == n for t in w.g.content.cards.ordered_templates)]; eq('…every name on the list is a card', lost, [])
    w = W(gold=99); w.play('1br:0', 0, auto=False); eq('…no Need: nothing', (len(w.a.board.cards), w.h()), (1, []))

@T('Samurai Guard / Sporting Guard / Madjick Head')
def _():
    w = W(gold=99); w.play('1bs:0', 0, auto=False); eq('Samurai Guard: empty dustpile', (len(w.a.board.cards), w.h()), (1, []))
    w = W(gold=99); _dust(w, '1bt:0', '16x:0', 'Water Sausage', '1bt:0'); r = w.hand(1, '16x:0'); w.r.p1.play_monster(w.hand(1, '1bs:0'), slot=0); eq('…only Royal Guards with Dust', names(w.opts()), ['Sporting Guard'] * 2); w.choose(0); eq('…erased, its Dust triggers', (r.cost - r.base.cost, sorted(c.template_name for c in w.a.dustpile.cards)), (-1, ['Red', 'Sporting Guard', 'Water Sausage']))
    w = W(gold=99); r, x = w.hand(1, '16x:0', F); c = w.play('1bt:0', 0); eq('Sporting Guard: Magic', (r.cost - r.base.cost, x.cost - x.base.cost), (-1, 0)); w.kill(c); eq('…and Dust', r.cost - r.base.cost, -2); w = W(gold=99); w.hand(1, F); w.play('1bt:0', 0); eq('…no Royal Guard', w.a.hand.cards[0].cost - w.a.hand.cards[0].base.cost, 0)
    w = W(gold=99); a, b_, d_ = w.mon(1, 0, 1, 2), w.mon(1, 2, 5, 3, dmg=1), w.mon(1, 3, 1, 4); f = w.mon(2, 1, 1, 2); w.play('1bw:0', 1); eq('Madjick Head', [st(x) for x in (a, d_, f)], [(2, 1), (1, 4), (1, 2)]); s0 = st(b_); w.round(); eq('…Delay: +1/+1 for those two', [st(x) for x in (a, b_, d_)], [(3, 2), (s0[0] + 1, s0[1] + 1), (1, 4)])
    w = W(gold=99); a = w.mon(1, 0, 1, 2); c = w.play('1bw:0', 1); w.kill(c); w.round(); eq('…also when it died', st(a), (3, 2)); w = W(gold=99); eq('…alone: nothing', st(w.play('1bw:0', 0)), (4, 4)); w = W(gold=99); a = w.mon(1, 0, 0, 4); w.play('1bw:0', 1); eq('…0 ATK becomes 0 HP: it dies', a in w.a.board.cards, False)
    w = W(gold=99); c = w.mon(1, 0, None, name='171:0'); m = w.mon(1, 1, 1, 9, dmg=3); h = c.hp; w.play('Pie', target=m); eq('Chef Ralsei: +2 HP to the target, not itself', (m.buffs.max_hp, c.hp), (2, h)); m = w.mon(1, 2, 1, 1); w.play('Overheat', target=m); eq('…target dead: itself', c.hp, h + 2)
    w = W(gold=99); c = w.mon(1, 0, None, name='171:0'); h = c.hp; m = w.mon(1, 1, 1, 9, dmg=3); x = w.hand(1, 'Pie'); w.act(x.actions.set_base_stats(cost=1)); w.play(x, target=m); eq('…a spell with base cost 1 is no Shock', (m.buffs.max_hp, c.hp), (0, h))
    w = W(gold=99); w.mon(1, 0, None, name='18l:0'); m = [w.mon(1, i, 1, 9) for i in (1, 2, 3)][0]; x = w.hand(1, 'Pie'); g0 = w.a.gold; w.play(x, target=m); eq('Honeydew Vendor: full board, no G spent', (len(w.a.board.cards), g0 - w.a.gold), (4, x.template.cost))

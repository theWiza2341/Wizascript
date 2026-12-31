# Probe 3: turn Python iter_modifiers (lasting stat / cost / damage / heal changes) into Aura IR
# (wz_ir_ext 9). Uses pyreact's symbolic runner:
#  - the zone check at the top ("if self.zone is not CardZone.BOARD: return") gives the aura's `while`;
#  - each IntModifier(...) is recorded; its `applies` is run with a stand-in query whose subject (the card /
#    monster / target) and source are marks: facts about the subject become `affects`, facts about the
#    source become `from`, q.kind becomes `damageKind`, anything else becomes `condition`;
#  - its `apply` is run with a stand-in value X: X + n -> add n; a constant -> set / prevent; min(X, n) ->
#    at most n; "X if X >= n else 0" -> threshold n.
import operator
try:
    import pyreact as PR
except ImportError:  # in the browser it's shipped as wz_pyreact
    import wz_pyreact as PR
Unsupported, Ent, Lit, Fact, BR, Mark = PR.Unsupported, PR.Ent, PR.Lit, PR.Fact, PR.BR, PR.Mark
enumerate_paths, lit_pred, and_preds, mentions = PR.enumerate_paths, PR.lit_pred, PR.and_preds, PR.mentions
from deltacards.dsl import core as D
from deltacards.engine import modifiers as M
from deltacards.model.enums import CardZone, DamageKind

STAT_OF = {M.ModKind.ATTACK: 'attack', M.ModKind.MAX_HP: 'max_hp', M.ModKind.COST: 'cost',
           M.ModKind.DAMAGE: 'damage', M.ModKind.HEAL: 'heal'}


class _Rec:
    def __init__(self, **kw):
        self.kw = kw


class _ZoneProbe:
    """self.zone at the top of iter_modifiers: remembers which zone the aura is for."""
    def __init__(self, box):
        self.box = box

    def __eq__(self, z):
        self.box.append(z)
        return True

    def __ne__(self, z):
        self.box.append(z)
        return False

    __hash__ = object.__hash__


class AuraSelf(PR.SelfP):
    def __getattr__(self, name):
        if name == 'zone':
            return _ZoneProbe(self._zones)
        if name == 'active':
            self._zones.append('active')
            return True
        return PR.SelfP.__getattr__(self, name)


class _KindFact:
    def __init__(self, kind):
        self.kind = kind

    def __bool__(self):
        return BR.decide(self)


class _KindProbe:
    def __eq__(self, k):
        return _KindFact(k)

    def __ne__(self, k):
        return not _KindFact(k)

    __hash__ = object.__hash__


class _Query:
    def __init__(self, stat, subj, src, att=None):
        self._stat, self._subj, self._src, self._att = stat, subj, src, att

    def __getattr__(self, name):
        if name in ('card', 'monster', 'target'):
            want = {'card': 'cost', 'monster': ('attack', 'max_hp'), 'target': ('damage', 'heal')}[name]
            if self._stat == want or self._stat in want:
                return Ent(self._subj, False)
        if name == 'source' and self._stat in ('damage', 'heal'):
            return Ent(self._src, False)
        if name == 'combat_attacker' and self._stat == 'damage':
            return Ent(self._att, False)
        if name == 'kind' and self._stat == 'damage':
            return _KindProbe()
        if name == 'game':
            return PR.GameP()
        if name == 'stat':
            raise Unsupported('q.stat')
        raise Unsupported(f'query.{name}')


class _X(D.ValueExpr):
    """The value being changed (damage / cost / attack) in apply()."""
    __slots__ = ()

    def eval(self, ctx, entity=None, **kw):
        raise Unsupported('symbolic value evaluated')

    def __repr__(self):
        return 'X'


PR.SYM_GLOBALS['IntModifier'] = _Rec


def _truth(x):
    return x if isinstance(x, bool) else bool(x)


def _canon_kind(c):
    return c


def translate_modifiers(tr, cls, kind):
    fn = cls.__dict__['iter_modifiers']
    sfn = PR.symbolic(fn)
    BR.ev = None
    zones = []
    me = AuraSelf(cls)
    object.__setattr__(me, '_zones', zones)
    olds = [c.__dict__.get('__bool__') for c in PR._PATCH]
    for c in PR._PATCH:
        c.__bool__ = lambda self: BR.decide(self)
    try:
        runs = enumerate_paths(lambda: list(sfn(me, PR.GameP()) or ()))
        recs = {}
        for trace, mods in runs:
            for m in mods:
                if not isinstance(m, _Rec):
                    raise Unsupported('iter_modifiers yields something else')
                recs.setdefault(m.kw.get('description'), []).append((trace, m))
        n_runs = len(runs)
        while_ = _while(zones, kind)
        auras = []
        for desc, occ in recs.items():
            # modifiers made only on some ways through become conditional
            extra = None
            if len(occ) != n_runs:
                if len(occ) != 1:
                    raise Unsupported('modifier made on several (not all) ways through')
                extra = occ[0][0]
            auras.append(_one(tr, occ[0][1].kw, while_, extra, kind))
        return auras
    finally:
        for c, old in zip(PR._PATCH, olds):
            if old is None:
                try:
                    del c.__bool__
                except AttributeError:
                    pass
            else:
                c.__bool__ = old


def _while(zones, kind):
    zs = {z if isinstance(z, str) else z.name for z in zones}
    if kind == 'enchantment':
        if zs:
            raise Unsupported('enchantment aura with a zone check')
        return 'always'
    if kind == 'artifact':
        if zs != {'active'}:
            raise Unsupported('artifact aura without the active check')
        return 'active'
    if zs == {'BOARD'}:
        return 'board'
    if zs == {'HAND'}:
        return 'hand'
    if not zs and kind == 'monster':   # (wz_ir_ext 28) on the board and in hand
        return 'always'
    raise Unsupported(f'aura zones {sorted(zs)}')


def _one(tr, kw, while_, extra_trace, kind):
    stat = STAT_OF.get(kw['kind'])
    layer = kw['layer']
    import wz_ir_ext as WX
    op = next((o for o, l in WX.AURA_LAYERS[stat].items() if l == layer), None)
    if op is None:
        raise Unsupported(f'{stat} layer {layer!r}')
    subj, src, att = Mark('subject'), Mark('source'), Mark('attacker')
    q = _Query(stat, subj, src, att)
    # applies
    paths = enumerate_paths(lambda: _truth(kw['applies'](q)))
    hits = [t for t, r in paths if r]
    if len(hits) != 1:
        raise Unsupported('aura applies in several different ways' if hits else 'aura never applies')
    affects, source, attacker, dkind, conds = [], [], [], 'any', []
    for c, v in hits[0] + list(extra_trace or []):
        if isinstance(c, _KindFact):
            if not v:
                raise Unsupported('"not this damage kind"')
            dkind = c.kind.value
            continue
        if mentions(c, subj):
            p = lit_pred(c, v, subj, affects)
            if p is None:
                raise Unsupported('a check on the affected card blocks can\'t say')
            affects += p
        elif mentions(c, src):
            p = lit_pred(c, v, src, source)
            if p is None:
                raise Unsupported('a check on the damage source blocks can\'t say')
            source += p
        elif mentions(c, att):
            p = lit_pred(c, v, att, attacker)
            if p is None:
                raise Unsupported('a check on the attacker blocks can\'t say')
            attacker += p
        else:
            conds.append((c, v))
    if not affects:
        raise Unsupported('aura applies to everything')
    # apply
    X = _X()
    vpaths = enumerate_paths(lambda: kw['apply'](X, q))
    amount = _amount(op, vpaths, X)
    if isinstance(amount, str):
        op, amount = 'prevent', None
    raw = {'stat': stat, 'op': op, 'amount': tr.val(amount) if amount is not None else None,
           'affects': tr.pred(and_preds(affects)), 'from': tr.pred(and_preds(source)) if source else None,
           'damageKind': dkind, 'condition': None, 'while': while_, 'unique': bool(kw.get('unique'))}
    if attacker:
        raw['attacker'] = tr.pred(and_preds(attacker))
    if conds:
        parts = [PR._lit(tr, c, v, len(conds) == 1) for c, v in conds]
        raw['condition'] = PR._and(tr, parts)
    return tr.nid(raw)


def _amount(op, vpaths, X):
    if op == 'threshold' and len(vpaths) == 1 and not vpaths[0][0] and type(vpaths[0][1]) is int and vpaths[0][1] == 0:
        return 'PREVENT'  # "can't be damaged at all" (threshold that always gives 0) = prevent
    if op == 'threshold':
        if len(vpaths) == 2:
            (t1, r1), (t2, r2) = vpaths
            c, v = t1[0]
            if isinstance(c, Fact) and c.left is X and len(t1) == 1 and len(t2) == 1:
                pc = c.op if v else PR._NEG[c.op]
                if pc is operator.ge and r1 is X and type(r2) is int and r2 == 0:
                    return c.right
        raise Unsupported('threshold shape')
    if len(vpaths) != 1 or vpaths[0][0]:
        raise Unsupported('aura value with a choice in it')
    r = vpaths[0][1]
    if op == 'prevent':
        if not (type(r) is int and r == 0):
            raise Unsupported('prevent with a value')
        return None
    if op == 'set':
        if mentions(r, X) or r is X:
            raise Unsupported('"set" that reads the old value')
        return D.to_value(r)
    if op == 'at_most':
        from deltacards.dsl import values as V
        if type(r) is V.LeastGreatestValue and r.mode == 'least':
            if r.a is X and not mentions(r.b, X):
                return r.b
            if r.b is X and not mentions(r.a, X):
                return r.a
        raise Unsupported('cap shape')
    # add
    if type(r) is D.BinaryValue and r.left is X and not mentions(r.right, X):
        name = getattr(r.op, '__name__', '')
        if name == 'add':
            return r.right
        if name == 'sub':
            rv = PR._un(r.right)
            if type(rv) is int:
                return D.LiteralValue(-rv)
            return D.NegValue(r.right)
    raise Unsupported('aura value shape')

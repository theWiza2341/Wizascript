# Probe 1: turn Python event handlers (@on_event methods) into scripted-IR reactions.
#
# Each handler is run symbolically: `res`, `self` and `game` are stand-ins that hand back Deltacards
# DSL objects (EVENT values, event selectors, SELF.x ...). Every `if` on a symbolic value is a
# decision; all true/false combinations are explored (depth-first), and every path that returns an
# effect becomes one reaction: condition = AND of that path's decisions, effect = the returned DSL.
# Conditions are built so they can never crash while being checked (the IR's AND does not
# short-circuit): facts about an event card are written as "this card, filtered by ..., exists".
import ast, builtins, dataclasses, copy, inspect, operator, textwrap, types as _types
from deltacards.dsl import core as D
from deltacards.dsl.events import EVENT, EventValue
from deltacards.dsl.selectors import RESOLVE_ENTITY, ResolveEntitySelector
from deltacards.dsl import values as V
from deltacards.actions.base import Action
from deltacards.scripted import ir as IR
from deltacards.model.cards import Monster, Spell, Card
from deltacards.model.player import Player
from deltacards.model.entity import EventHandler

MAX_PATHS = 64


class Unsupported(Exception):
    pass


# ---------------------------------------------------------------- symbolic stand-ins
class RoleId(D.ValueExpr):
    """res.<role>_id: the id of an entity taking part in the event."""
    __slots__ = ('role', 'path', 'snap')

    def __init__(self, role, path, snap):
        object.__setattr__(self, 'role', role)
        object.__setattr__(self, 'path', path)
        object.__setattr__(self, 'snap', snap)

    def eval(self, ctx, entity=None, **kw):
        raise Unsupported('symbolic id evaluated')

    def live(self):
        return RESOLVE_ENTITY(EventValue(self.path))

    def ident(self):  # safe selector for identity tests (snapshot: None -> nobody)
        return EVENT.select(self.snap) if self.snap else self.live()

    __hash__ = object.__hash__


class EntAttr(V.SelectorAttrValue):
    """An attribute of an event card (may be a player, may be gone): compared by filtering."""
    __slots__ = ()


class Fact:
    """A comparison whose false side is written with the opposite operator (reads better as blocks)."""
    __slots__ = ('sel', 'left', 'op', 'right')

    def __init__(self, sel, left, op, right):
        self.sel, self.left, self.op, self.right = sel, left, op, right

    def dsl(self, truth):
        op = self.op if truth else _NEG[self.op]
        p = D.ComparisonPredicate(self.left, op, self.right)
        return p if self.sel is None else self.sel & p


class Lit:
    """A yes/no fact: `sel` has someone in it (or not, when positive is False)."""
    __slots__ = ('sel', 'positive')

    def __init__(self, sel, positive=True):
        self.sel, self.positive = sel, positive

    def __bool__(self):
        v = BR.decide(self.sel)
        return v if self.positive else not v

    def __invert__(self):
        return Lit(self.sel, not self.positive)


def _safe_sels():
    from deltacards.dsl import selectors as S
    out = set()
    for n in ('SELF', 'YOU', 'OPPONENT', 'TURN_PLAYER'):
        out.add(id(getattr(S, n)))
    return out


class Ctx:
    """Per-catalog helpers (predicates built through the IR compiler so they translate back)."""

    def __init__(self, oracle, catalog):
        self.o = oracle
        self.C = catalog
        from deltacards.dsl import selectors as S
        self.S = S
        self.safe = _safe_sels()
        self.cand = {}
        for key, (val, _ty) in IR._CANDIDATE_VALUES.items():
            if key not in IR._SELECTOR_ATTRIBUTES:  # base stats (wz_ir_ext 14) have no live-attribute twin
                continue
            attr = IR._SELECTOR_ATTRIBUTES[key][0]
            self.cand[attr] = val
        for key, attr in (('baseCost', 'base_cost'), ('baseAttack', 'base_attack'), ('baseHp', 'base_hp')):
            if key in IR._CANDIDATE_VALUES:  # card.base.cost (wz_ir_ext 14)
                self.cand[attr] = IR._CANDIDATE_VALUES[key][0]
        self.names = {}
        for t in self.C.cards._by_id.values():
            self.names.setdefault(t.name, []).append(t.id)

    def pred(self, raw):
        out = self.o.compile('predicate', raw)
        if type(out).__name__ == '_Fail':
            raise Unsupported(f'predicate {raw}')
        return out

    def is_safe(self, sel):
        return id(sel) in self.safe


CX = None  # set by translate_handlers


class Ent:
    """A game entity. Safe ones (SELF, YOU, TURN_PLAYER) give plain values; event cards give EntAttr."""

    def __init__(self, sel, safe):
        self._sel, self._safe = sel, safe

    @property
    def actions(self):
        return self._sel

    def _g(self):
        """The selector narrowed by any isinstance() already true on this path. The IR's AND checks every
        part, so 'defender is a monster AND its rarity ...' must not read rarity from a player."""
        return self._sel if self._safe else BR.guards.get(repr(self._sel), self._sel)

    def _attr(self, a):
        return V.SelectorAttrValue(self._sel, a) if self._safe else EntAttr(self._g(), a)

    def __getattr__(self, name):
        if name.startswith('_'):
            raise AttributeError(name)
        if name in ('id', 'cost', 'attack', 'hp', 'max_hp', 'hp_missing', 'age', 'pos', 'controller_id',
                    'creator_id', 'gold', 'turn', 'counter', 'quest_goal', 'template_id', 'name', 'rarity', 'slot_id'):
            return self._attr(name)
        if name == 'template':
            return _Template(self)
        if name == 'buffs':
            return _BuffsP(self)
        if name == 'base':
            return _BaseP(self)
        if name == 'controller':
            if self._sel is CX.S.SELF:
                return Ent(CX.S.YOU, True)
            return Ent(_of('controller', self._sel), False)
        if name == 'opponent':
            if self._sel is CX.S.YOU:
                return Ent(CX.S.OPPONENT, True)
            return Ent(_of('opponent', self._sel), self._safe)
        if name == 'slot_id':
            return self._attr('slot_id')
        if name in ('board', 'hand', 'deck', 'dustpile') and self._safe:
            return _ZoneP(self._sel, name.upper())
        if name == 'zone':
            return _ZoneAttr(self)
        if name == 'soul' and self._safe:  # player.soul.id: the player's soul
            return _SoulP(self._sel)
        if name in ('is_generated', 'generated'):
            return Lit(self._g() & CX.pred({'node': 'predicate.generated', 'generated': True}))
        if name == 'silenced':
            return Lit(self._g() & CX.pred({'node': 'predicate.has_status', 'status': 'SILENCED'}))
        raise Unsupported(f'entity.{name}')

    def __eq__(self, other):  # `x is None` / `x is y` (is -> == when run symbolically)
        if isinstance(other, SelfP):
            other = Ent(CX.S.SELF, True)
        if other is None:
            if self._safe:
                return False
            return Lit(self._sel, False)
        if isinstance(other, Ent):
            return Lit(self._sel & other._sel)
        return NotImplemented

    def __ne__(self, other):
        r = self.__eq__(other)
        if r is NotImplemented:
            return r
        return (not r) if isinstance(r, bool) else ~r

    __hash__ = object.__hash__

    def get_status(self, st):
        return _StatusP(self, st)

    def has_tribe(self, t):
        return Lit(self._g() & CX.pred({'node': 'predicate.has_tribe', 'tribe': t.name}))

    def has_ability(self, a):
        return Lit(self._g() & CX.pred({'node': 'predicate.has_ability', 'ability': a.name}))

    def has_keyword(self, k):
        return Lit(self._g() & CX.pred({'node': 'predicate.has_keyword', 'keyword': k.name}))

    def has_status(self, s, *a):
        return Lit(self._g() & CX.pred({'node': 'predicate.has_status', 'status': s.name}))


def _of(kind, sel):
    """CONTROLLER_OF / OPPONENT_OF through the IR compiler, so the result translates back."""
    import deltacards.scripted.ir as _ir
    fn = getattr(_ir, 'CONTROLLER_OF' if kind == 'controller' else 'OPPONENT_OF')
    return fn(sel)


class _StatusP:
    """entity.get_status(X) compared with 0: 'has X' / 'doesn't have X'."""
    def __init__(self, ent, st):
        self.e, self.st = ent, st

    def _has(self):
        return Lit(self.e._g() & CX.pred({'node': 'predicate.has_status', 'status': self.st.name}))

    def __gt__(self, o):
        if o == 0:
            return self._has()
        raise Unsupported('status amount compared')

    def __ge__(self, o):
        if o == 1:
            return self._has()
        raise Unsupported('status amount compared')

    def __eq__(self, o):
        if o == 0:
            return ~self._has()
        raise Unsupported('status amount compared')

    __hash__ = object.__hash__


class _ZoneAttr:
    """card.zone == CardZone.X: 'is in a hand / on a board ...' (either player's)."""
    def __init__(self, ent):
        self.e = ent

    def _in(self, zone):
        S = CX.S
        sel = S.ZoneSelector(zone=zone, player=S.YOU) | S.ZoneSelector(zone=zone, player=S.OPPONENT)
        return Lit(self.e._g() & InSelector(sel))

    def __eq__(self, z):
        return self._in(z)

    def __ne__(self, z):
        return ~self._in(z)

    __hash__ = object.__hash__


class _Template:
    def __init__(self, ent):
        self.e = ent

    def __eq__(self, other):  # card.template is self.template: same card (template id)
        if isinstance(other, _Template):
            return self.e._attr('template_id') == other.e._attr('template_id')
        return NotImplemented

    def __ne__(self, other):
        if isinstance(other, _Template):
            return self.e._attr('template_id') != other.e._attr('template_id')
        return NotImplemented

    __hash__ = object.__hash__

    def __getattr__(self, name):
        if name == 'name':
            return self.e._attr('name')
        if name == 'rarity':
            return self.e._attr('rarity')
        if name == 'id':
            return self.e._attr('template_id')
        if name == 'tribes':
            raise Unsupported('template.tribes')
        if name in ('cost', 'attack', 'hp', 'soul_id'):  # the card as printed (wz_ir_ext 17l)
            return _detail(self.e, {'cost': 'printedCost', 'attack': 'printedAttack', 'hp': 'printedHp', 'soul_id': 'soul'}[name])
        raise Unsupported(f'template.{name}')


class Res:
    def __init__(self, ev):
        self.ev = ev
        self.spec = IR._EVENTS[ev]

    def __getattr__(self, name):
        sp = self.spec
        # attacker_id is also a plain number since wz_ir_ext 14; Python handlers use it as the attacker
        if name in sp.value_fields and name != 'attacker_id':
            return EventValue((name,))
        roles = [r for r, path in sp.live_roles.items() if path == (name,)]
        roles.sort(key=lambda r: r == 'subject')  # prefer the named role ('attacker') over 'subject'
        if roles:
            role = roles[0]
            snap = sp.snapshot_roles.get(role)
            return RoleId(role, (name,), snap if snap and snap != 'history_subject' else None)
        for role, field in sp.snapshot_roles.items():
            if field == name:
                return Ent(EVENT.select(field), False)
        if name == 'turn_player_id':
            return V.SelectorAttrValue(CX.S.TURN_PLAYER, 'id')
        raise Unsupported(f'event detail res.{name} (not exposed to blocks for {self.ev})')


class SelfP:
    def __init__(self, cls):
        object.__setattr__(self, '_cls', cls)

    def __getattr__(self, name):
        cls = self._cls
        if name == 'actions':
            return CX.S.SELF
        if name == 'state':
            raise Unsupported('per-card memory (self.state)')
        if name == 'silenced':      # a Silenced monster hears no events, and a disabled artifact neither: these checks are always passed
            return False
        if name == 'active':
            return True
        if name in cls.__dict__ or any(name in c.__dict__ for c in cls.__mro__[1:] if c.__module__.startswith('deltacards.content')):
            v = getattr(cls, name)
            if isinstance(v, _types.FunctionType):
                return _types.MethodType(symbolic(v), self)
            return v
        return getattr(Ent(CX.S.SELF, True), name)

    def has_tribe(self, t): return Ent(CX.S.SELF, True).has_tribe(t)
    def has_ability(self, a): return Ent(CX.S.SELF, True).has_ability(a)
    def has_keyword(self, k): return Ent(CX.S.SELF, True).has_keyword(k)


class _PlayersP:
    def __init__(self, game):
        self.g = game

    def __getitem__(self, x):
        return self.g.entity(x)


def _detail(ent, d):
    import wz_ir_ext as _W  # (17l) printed stats, buffs, soul
    return _W.CardDetailValue(ent._g() if not ent._safe else ent._sel, d)


class _SoulP:
    def __init__(self, player):
        self.p = player

    def __getattr__(self, name):
        if name == 'id':
            from deltacards.dsl.history import PLAYER_SOUL
            return PLAYER_SOUL(player=self.p)
        raise Unsupported(f'soul.{name}')


class _BuffsP:
    """card.buffs.attack / .max_hp: what buffs added (value.card_detail bonusAttack / bonusHp)."""
    def __init__(self, ent):
        self.e = ent

    def __getattr__(self, name):
        if name == 'attack':
            return _detail(self.e, 'bonusAttack')
        if name in ('max_hp', 'hp'):
            return _detail(self.e, 'bonusHp')
        raise Unsupported(f'buffs.{name}')


class GameP:
    def __getattr__(self, name):
        if name == 'turn_player':
            return Ent(CX.S.TURN_PLAYER, True)
        if name == 'log_by_type':
            return _LogP()
        if name == 'turn':
            return _GameTurn()
        if name == 'players':  # game.players[some_id]: same as game.player(some_id)
            return _PlayersP(self)
        raise Unsupported(f'game.{name}')

    def entity(self, x):
        if isinstance(x, RoleId):
            return Ent(x.live(), False)
        if type(x) is V.SelectorAttrValue and x.attr == 'id' and CX.is_safe(x.selector):
            return Ent(x.selector, True)
        if type(x) is V.SelectorAttrValue and x.attr == 'controller_id' and x.selector is CX.S.SELF:
            return Ent(CX.S.YOU, True)
        if isinstance(x, EntAttr) and x.attr == 'id':
            sp = IR._EVENTS[BR.ev]
            sel = x.selector
            path = getattr(sel, 'path', None)
            for role, field in sp.snapshot_roles.items():
                if path == (field,) and role in sp.live_roles and role != 'subject':
                    return Ent(RESOLVE_ENTITY(EventValue(sp.live_roles[role])), False)
        raise Unsupported('game.entity(<computed>)')

    def player(self, x):
        return self.entity(x)

    def active_enchantments(self, player):
        if isinstance(player, Ent) and player._safe:
            import deltacards.scripted.ir as _ir
            return Coll(_ir.ENCHANTMENTS_OF(player._sel))
        raise Unsupported('enchantments of a computed player')


# ---------------------------------------------------------------- the decision recorder
class Brancher:
    def __init__(self):
        self.forced, self.trace, self.guards = [], [], {}

    def decide(self, x):
        cond = canon(x)
        if isinstance(cond, bool):
            return cond
        key = _fact_key(cond)
        if key is not None:  # the same fact asked twice in one run gets the same answer (`a and b` reads a twice)
            for c, v in self.trace:
                if _fact_key(c) == key:
                    return v
        k = len(self.trace)
        v = self.forced[k] if k < len(self.forced) else True
        self.trace.append((cond, v))
        return v


BR = Brancher()


def _fact_key(c):
    try:
        from dsl2ir import norm
    except ImportError:
        from wz_dsl2ir import norm
    try:
        if isinstance(c, Fact):
            return ('F', repr(norm(c.dsl(True))))
        if isinstance(c, tuple) and c and c[0] == 'not':
            return ('N', repr(norm(c[1])))
        if type(c).__name__ == '_KindFact':
            return ('K', c.kind)
        return ('P', repr(norm(c)))
    except Exception:  # noqa
        return None

_NEG = {operator.eq: operator.ne, operator.ne: operator.eq, operator.lt: operator.ge, operator.ge: operator.lt,
        operator.le: operator.gt, operator.gt: operator.le}
_OPS = {operator.eq: operator.ne, operator.ne: operator.eq, operator.lt: operator.gt, operator.gt: operator.lt,
        operator.le: operator.ge, operator.ge: operator.le}


def CX_fields(role_id):
    return IR._EVENTS[BR.ev].value_fields


def _un(x):
    return x.value if isinstance(x, D.LiteralValue) else x


def canon(x):
    """-> a DSL condition (Predicate / selector / bool ValueExpr), possibly wrapped ('not', c)."""
    if isinstance(x, HistFact):
        return x
    if isinstance(x, Lit):
        return x.sel if x.positive else ('not', x.sel)
    if isinstance(x, D.ComparisonPredicate):
        a, op, b = _un(x.left), x.op, _un(x.right)
        sym = lambda v: isinstance(v, (RoleId, EntAttr))
        if sym(b) and not sym(a):
            a, b, op = b, a, (_OPS.get(op) or op)
        if isinstance(a, RoleId):
            if op not in (operator.eq, operator.ne):
                raise Unsupported('ordering of ids')
            pos = op is operator.eq
            if b is None:
                if not a.snap:
                    raise Unsupported(f'res.{a.path[0]} is None')
                return canon(Lit(EVENT.select(a.snap), not pos))
            if isinstance(b, RoleId):
                return canon(Lit(a.ident() & b.ident(), pos))
            if type(b) is V.SelectorAttrValue and b.attr == 'id' and not a.snap and a.path[0] in CX_fields(a):
                return Fact(None, EventValue(a.path), op, b)
            if type(b) in (V.SelectorAttrValue, EntAttr) and b.attr == 'id':
                return canon(Lit(a.ident() & b.selector, pos))
            if type(b) is V.SelectorAttrValue and b.attr == 'controller_id' and b.selector is CX.S.SELF:
                return canon(Lit(a.ident() & CX.S.YOU, pos))
            raise Unsupported(f'id compared with {b!r}')
        if isinstance(a, EntAttr):
            if a.attr == 'slot_id' and type(b) is V.SelectorAttrValue and b.attr == 'slot_id' and CX.is_safe(b.selector):
                # same board slot: same position and same side as the slot of SELF
                if op not in (operator.eq, operator.ne):
                    raise Unsupported('ordering of slots')
                slot = CX.S.SlotOfSelector(b.selector)
                f = a.selector & D.ComparisonPredicate(CX.cand['pos'], operator.eq, V.SelectorAttrValue(slot, 'pos')) \
                    & D.ComparisonPredicate(CX.cand['controller_id'], operator.eq, V.SelectorAttrValue(slot, 'controller_id'))
                return canon(Lit(f, op is operator.eq))
            cand = CX.cand.get(a.attr)
            if cand is None:
                raise Unsupported(f'compare event card {a.attr}')
            if isinstance(b, EntAttr):
                raise Unsupported('two event-card attributes compared')
            if a.attr == 'name' and isinstance(b, str):
                from deltacards.dsl.history import TEMPLATE_NAME
                if op not in (operator.eq, operator.ne):
                    raise Unsupported('ordering of names')
                return Fact(a.selector, TEMPLATE_NAME, op, D.LiteralValue(b))
            if op in _NEG:
                return Fact(a.selector, cand, op, D.to_value(clean(b)))
            return canon(Lit(a.selector & D.ComparisonPredicate(cand, op, D.to_value(clean(b))), True))
        if x.op in _NEG:
            return Fact(None, clean(x.left), x.op, clean(x.right))
        return D.ComparisonPredicate(clean(x.left), x.op, clean(x.right))
    if isinstance(x, (RoleId,)):
        raise Unsupported('id used as yes/no')
    if isinstance(x, EntAttr):
        cand = CX.cand.get(x.attr)
        if cand is None:
            raise Unsupported(f'event card {x.attr} as yes/no')
        return canon(Lit(x.selector & D.ComparisonPredicate(cand, operator.eq, D.LiteralValue(True))))
    return clean(x)


# ---------------------------------------------------------------- turning results into plain DSL
def clean(o, depth=0):
    if depth > 60:
        raise Unsupported('too deep')
    c = lambda v: clean(v, depth + 1)
    if isinstance(o, RoleId):
        return o.live()
    if isinstance(o, EntAttr) and o.attr in ('base_cost', 'base_attack', 'base_hp'):  # card.base.cost as a value
        return V.SelectorBaseStatValue(c(o.selector), o.attr[5:])
    if isinstance(o, EntAttr):
        return V.SelectorAttrValue(c(o.selector), o.attr)
    if type(o).__name__ == 'CardDetailValue':
        return type(o)(c(o.selector), o.detail)
    if isinstance(o, Ent):
        return o._sel
    if isinstance(o, (Lit, SelfP, GameP, Res, _Template)):
        raise Unsupported(f'{type(o).__name__} used inside an effect')
    if isinstance(o, (D.ComparisonPredicate, D.BinaryValue)):  # operands are values: an id stays an id
        val = lambda v: V.SelectorAttrValue(_un(v).live(), 'id') if isinstance(_un(v), RoleId) else c(v)
        n = copy.copy(o)
        object.__setattr__(n, 'left', val(o.left))
        object.__setattr__(n, 'right', val(o.right))
        return n
    if isinstance(o, ResolveEntitySelector):
        inner = _un(o.entity_id)
        if isinstance(inner, RoleId):
            return inner.live()
        if type(inner) is V.SelectorAttrValue and inner.attr == 'id':
            return c(inner.selector)
        return ResolveEntitySelector(c(o.entity_id))
    if isinstance(o, D.LiteralValue):
        v = _un(o)
        if isinstance(v, (RoleId, EntAttr, Ent)):
            return c(v)
        return o
    if isinstance(o, Action):
        n = copy.copy(o)
        n._exprs = {k: c(v) for k, v in o._exprs.items()}
        return n
    if isinstance(o, (list, tuple)):
        return type(o)(c(v) for v in o)
    if isinstance(o, dict):
        return {k: c(v) for k, v in o.items()}
    if dataclasses.is_dataclass(o) and not isinstance(o, type) and type(o).__module__.startswith('deltacards'):
        ch = {}
        for f in dataclasses.fields(o):
            v = getattr(o, f.name)
            nv = c(v)
            if nv is not v:
                ch[f.name] = nv
        if not ch:
            return o
        n = copy.copy(o)
        for k, v in ch.items():
            object.__setattr__(n, k, v)
        return n
    return o


# ---------------------------------------------------------------- running a handler symbolically
class _IsToEq(ast.NodeTransformer):
    def visit_Call(self, node):
        self.generic_visit(node)
        f = node.func
        if isinstance(f, ast.Name) and f.id in ('sum', 'any') and len(node.args) == 1 and isinstance(node.args[0], ast.GeneratorExp):
            g = node.args[0]
            if len(g.generators) == 1 and isinstance(g.generators[0].target, ast.Name):
                comp = g.generators[0]
                conds = list(comp.ifs) + ([g.elt] if f.id == 'any' else [])
                test = conds[0] if len(conds) == 1 else (ast.BoolOp(op=ast.And(), values=conds) if conds else ast.Constant(True))
                body = ast.IfExp(test=test, body=ast.Constant(True) if f.id == 'any' else g.elt, orelse=ast.Constant(None))
                lam = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=comp.target.id)], kwonlyargs=[],
                                                    kw_defaults=[], defaults=[]), body=body)
                return ast.Call(func=ast.Name(id='__wz_' + f.id, ctx=ast.Load()), args=[lam, comp.iter], keywords=[])
        return node

    def visit_For(self, node):
        # for x in coll: (if c: continue)* ; n += 1   ->   n += sum(1 for x in coll if not c ...)
        self.generic_visit(node)
        body = node.body
        if (not node.orelse and isinstance(node.target, ast.Name) and body and isinstance(body[-1], ast.AugAssign)
                and isinstance(body[-1].op, ast.Add) and isinstance(body[-1].value, ast.Constant) and body[-1].value.value == 1
                and isinstance(body[-1].target, ast.Name)
                and all(isinstance(st, ast.If) and not st.orelse and len(st.body) == 1 and isinstance(st.body[0], ast.Continue)
                        for st in body[:-1])):
            expr = ast.Constant(1)
            for st in reversed(body[:-1]):
                expr = ast.IfExp(test=st.test, body=ast.Constant(None), orelse=expr)
            lam = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=node.target.id)], kwonlyargs=[],
                                                kw_defaults=[], defaults=[]), body=expr)
            total = ast.Call(func=ast.Name(id='__wz_sum', ctx=ast.Load()), args=[lam, node.iter], keywords=[])
            return ast.AugAssign(target=ast.Name(id=body[-1].target.id, ctx=ast.Store()), op=ast.Add(), value=total)
        return node

    def visit_Tuple(self, node):
        self.generic_visit(node)
        if node.elts and all(isinstance(e, ast.Starred) for e in node.elts) and isinstance(node.ctx, ast.Load):
            return ast.Call(func=ast.Name(id='__wz_union', ctx=ast.Load()), args=[e.value for e in node.elts], keywords=[])
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        node.ops = [ast.Eq() if isinstance(op, ast.Is) else ast.NotEq() if isinstance(op, ast.IsNot) else op for op in node.ops]
        return node


def _sym_isinstance(x, classes):
    if isinstance(x, (Ent, SelfP)):
        sel = x._sel if isinstance(x, Ent) else CX.S.SELF
        cl = classes if isinstance(classes, tuple) else (classes,)
        parts = []
        for k in cl:
            if k is Monster:
                parts.append(sel & CX.pred({'node': 'predicate.is_monster'}))
            elif k is Spell:
                parts.append(sel & CX.pred({'node': 'predicate.is_spell'}))
            elif k is Player:
                parts.append(sel & CX.S.ALL_PLAYERS)
            elif k is Card:
                parts.append(sel & (CX.pred({'node': 'predicate.is_monster'}) | CX.pred({'node': 'predicate.is_spell'})))
            else:
                raise Unsupported(f'isinstance(..., {k.__name__})')
        s = parts[0]
        for p in parts[1:]:
            s = s | p
        v = bool(Lit(s))
        if v and isinstance(x, Ent) and not x._safe:
            BR.guards[repr(x._sel)] = s
        return v
    if isinstance(x, (RoleId, EntAttr, HistFact)):   # plain Python would say False here, and quietly drop that whole path
        raise Unsupported('isinstance() of an event value')
    return builtins.isinstance(x, classes)


_SYMCACHE = {}
SYM_GLOBALS = {}  # extra names for symbolic runs (aura.py adds IntModifier)


# ---------------------------------------------------------------- the game's log ("cards you played this game")
class _BaseP:
    """card.base.cost: the card's printed stats (BASE_COST ...), compared like its other stats."""
    def __init__(self, ent):
        self.e = ent

    def __getattr__(self, name):
        if name in ('cost', 'attack', 'hp'):
            return EntAttr(self.e._g(), 'base_' + name)
        raise Unsupported(f'base.{name}')


class _LogP:
    def __getitem__(self, result_type):
        return HistColl(result_type)


class HistColl:
    """game.log_by_type[X]: the recorded results of X, counted / checked like a set of cards."""
    def __init__(self, result_type):
        self.result_type = result_type

    def __iter__(self):
        raise Unsupported('python loop over the game log')


class _GameTurn:
    """game.turn (only compared with an entry's turn)."""
    def __eq__(self, other):
        if isinstance(other, _HistTag) and other.what == 'turn':
            return other.__eq__(self)
        raise Unsupported('game.turn compared')

    __hash__ = object.__hash__


class HistFact:
    """A fact about a log entry that the history selector itself expresses: whose it is, which turn."""
    __slots__ = ('what', 'value')

    def __init__(self, what, value):
        self.what, self.value = what, value

    def __bool__(self):
        return BR.decide(self)

    def __repr__(self):
        return f'HIST({self.what}={self.value!r})'


class _NotHist:
    def __init__(self, f):
        self.f = f

    def __bool__(self):
        return not bool(self.f)


class _HistTag:
    def __init__(self, what):
        self.what = what

    def __eq__(self, other):
        S = CX.S
        if self.what == 'player' and type(other) is V.SelectorAttrValue and other.attr == 'controller_id' and other.selector is S.SELF:
            return HistFact('player', 'you')
        if self.what == 'turn' and isinstance(other, _GameTurn):
            return HistFact('turn', 'this')
        if self.what == 'turn_player' and type(other) is V.SelectorAttrValue and other.attr == 'id' and other.selector is S.TURN_PLAYER:
            return HistFact('turn_player', 'this')
        raise Unsupported(f'log entry {self.what} compared with {other!r}')

    def __ne__(self, other):
        return _NotHist(self.__eq__(other))

    __hash__ = object.__hash__


class HistRes:
    """One entry of game.log_by_type[...] while counting: its card is the entry's subject."""
    def __init__(self, mark, result_type):
        self._mark, self._rt = mark, result_type

    def __getattr__(self, name):
        if name.startswith('_'):
            raise AttributeError(name)
        if name == 'player_id':
            return _HistTag('player')
        if name == 'turn':
            return _HistTag('turn')
        if name == 'turn_player_id':
            return _HistTag('turn_player')
        if name == 'card' and getattr(self._rt, 'history_subject_attr', None) == 'card':
            return Ent(self._mark, False)
        if name in ('is_played', 'has_need_condition', 'need_fulfilled'):
            from deltacards.dsl.history import HistoryAttrValue
            return Lit(self._mark & D.ComparisonPredicate(HistoryAttrValue(name), operator.eq, D.LiteralValue(True)))
        raise Unsupported(f'log entry .{name}')


# ---------------------------------------------------------------- collections ("for monster in your board")
class Mark(D.TargetSelector):
    """Stands for 'the one being looked at' (an element of a collection, an aura's subject)."""
    __slots__ = ('name',)

    def __init__(self, name):
        object.__setattr__(self, 'name', name)

    def eval(self, ctx, **kw):
        raise Unsupported('symbolic element evaluated')

    def __repr__(self):
        return f'<{self.name}>'

    __hash__ = object.__hash__


class Coll:
    def __init__(self, sel):
        self.sel = sel

    def __iter__(self):
        raise Unsupported('python loop over cards')


class _ZoneP:
    def __init__(self, player, zone):
        self.player, self.zone = player, zone

    @property
    def cards(self):
        from deltacards.model.enums import CardZone as _CZ
        return Coll(CX.S.ZoneSelector(zone=getattr(_CZ, self.zone), player=self.player))


def mentions(o, mark, depth=0):
    if o is mark:
        return True
    if depth > 60:
        return False
    if isinstance(o, Fact):
        return any(mentions(x, mark, depth + 1) for x in (o.sel, o.left, o.right))
    if isinstance(o, tuple):
        return any(mentions(x, mark, depth + 1) for x in o)
    if isinstance(o, Action):
        return any(mentions(v, mark, depth + 1) for v in o._exprs.values())
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return any(mentions(getattr(o, f.name), mark, depth + 1) for f in dataclasses.fields(o))
    return False


def _true_pred():
    return None


def sel_pred(sel, mark):
    """A selector built on `mark` (mark & SELF, mark filtered by …) -> the predicate it applies to mark."""
    if sel is mark:
        return []
    S = CX.S
    if type(sel) is D.FilterSelector:
        base = sel_pred(sel.inner, mark)
        return None if base is None else base + [sel.pred]
    if type(sel) is D.UnionSelector:  # isinstance(x, (Monster, Spell)): "is a monster or a spell"
        l, r = sel_pred(sel.left, mark), sel_pred(sel.right, mark)
        if l is None or r is None or not l or not r:
            return None
        join = lambda ps: ps[0] if len(ps) == 1 else __import__('functools').reduce(lambda a, b: a & b, ps)
        return [join(l) | join(r)]
    if type(sel) is D.IntersectionSelector:
        base = sel_pred(sel.left, mark)
        if base is None:
            return None
        r = sel.right
        if r is S.ALL_PLAYERS:
            return base + [InSelector(S.ALL_PLAYERS)]
        if any(r is x for x in (S.SELF, S.YOU, S.OPPONENT, S.TURN_PLAYER)) or not mentions(r, mark):
            return base + [D.ComparisonPredicate(CX.cand['id'], operator.eq, V.SelectorAttrValue(r, 'id'))
                           if any(r is x for x in (S.SELF, S.YOU, S.OPPONENT, S.TURN_PLAYER)) else InSelector(r)]
    return None


def InSelector(sel):
    import wz_ir_ext as WX
    return WX.InSelectorPredicate(sel)


def _pkey(p):
    try:
        from dsl2ir import norm
    except ImportError:
        from wz_dsl2ir import norm
    return repr(norm(p))


def lit_pred(c, truth, mark, known=()):
    """Fact c (with value truth) about `mark` -> a list of predicates (AND), or None if it isn't one.
    known: predicates already required (a negated check drops those: "not (a monster with Armor)" after
    "is a monster" reads "doesn't have Armor")."""
    if isinstance(c, Fact):
        if c.sel is None:
            return None
        return sel_pred(c.dsl(truth), mark)
    neg = isinstance(c, tuple) and c[0] == 'not'
    sel = c[1] if neg else c
    if not isinstance(sel, D.TargetSelector):
        return None
    parts = sel_pred(sel, mark)
    if parts is None:
        return None
    holds = truth != neg
    if holds:
        return parts
    kk = {_pkey(k) for k in known}
    parts = [x for x in parts if _pkey(x) not in kk] or parts
    p = parts[0]
    for x in parts[1:]:
        p = p & x
    return [D.NotPredicate(p)]


def and_preds(parts):
    out, seen = [], set()
    for p in parts:
        k = _pkey(p)
        if k not in seen:
            seen.add(k); out.append(p)
    if not out:
        return None
    p = out[0]
    for x in out[1:]:
        p = D.AndPredicate(p, x)
    return p


def enumerate_paths(run):
    """All decision paths of run() (nested-safe): [(trace, result)]."""
    saved = (BR.forced, BR.trace, BR.guards)
    out = []
    try:
        forced, n = [], 0
        while True:
            n += 1
            if n > MAX_PATHS:
                raise Unsupported('too many branches')
            BR.forced, BR.trace, BR.guards = list(forced), [], {}
            res = run()
            trace = list(BR.trace)
            out.append((trace, res))
            vals = [v for _, v in trace]
            while vals and vals[-1] is False:
                vals.pop()
            if not vals:
                break
            vals[-1] = False
            forced = vals
    finally:
        BR.forced, BR.trace, BR.guards = saved
    return out


def _counted_history(fn, coll, what):
    from deltacards.dsl import history as H
    from deltacards.dsl import aggregates as AG
    mark = Mark('entry')
    paths = enumerate_paths(lambda: fn(HistRes(mark, coll.result_type)))
    hits = [(t, r) for t, r in paths if r is not None and r is not False]
    if len(hits) != 1:
        raise Unsupported(f'{what}() over the log with {len(hits)} ways to match')
    trace, r = hits[0]
    kw, scope, parts = {}, H.THIS_GAME, []
    turn_bits = set()
    for c, v in trace:
        if isinstance(c, HistFact):
            if not v:
                raise Unsupported('a log entry that is NOT yours / this turn')
            if c.what == 'player':
                kw['player'] = CX.S.YOU
            else:
                turn_bits.add(c.what)
            continue
        lp = lit_pred(c, v, mark, parts)
        if lp is None:
            raise Unsupported(f'{what}() over the log: condition not about the entry')
        parts += lp
    if turn_bits:
        if turn_bits != {'turn', 'turn_player'}:
            raise Unsupported('log entry: only half of "this turn"')
        scope = H.THIS_TURN
    sel = H.HistorySelector(coll.result_type, scope=scope, **kw)
    p = and_preds(parts)
    if p is not None:
        sel = sel & p
    if what == 'any':
        return AG.ExistsValue(sel)
    if r == 1 and type(r) is int:
        return AG.CountValue(sel)
    raise Unsupported('sum() of something other than 1')


def _counted(fn, coll, what):
    if isinstance(coll, HistColl):
        return _counted_history(fn, coll, what)
    if not isinstance(coll, Coll):
        raise Unsupported(f'{what}() over something that isn\'t a set of cards')
    mark = Mark('each')
    paths = enumerate_paths(lambda: fn(Ent(mark, False)))
    hits = [(t, r) for t, r in paths if r is not None and r is not False]
    if not hits:
        return D.LiteralValue(0) if what == 'sum' else D.LiteralValue(False)
    if len(hits) > 1:
        raise Unsupported(f'{what}() with several ways to match')
    trace, r = hits[0]
    parts = []
    for c, v in trace:
        lp = lit_pred(c, v, mark, parts)
        if lp is None:
            raise Unsupported(f'{what}() condition not about the card')
        parts += lp
    p = and_preds(parts)
    sel = coll.sel if p is None else (coll.sel & p)
    from deltacards.dsl import aggregates as AG
    if what == 'any':
        return AG.ExistsValue(sel)
    if r == 1 and type(r) is int:
        return AG.CountValue(sel)
    raise Unsupported('sum() of something other than 1')


def _sym_minmax(mode, real):
    def f(*args):
        if len(args) == 2 and any(isinstance(a, D.ValueExpr) for a in args):
            return V.LeastGreatestValue(mode, D.to_value(args[0]), D.to_value(args[1]))
        return real(*args)
    return f


def _sym_len(x):
    if isinstance(x, Coll):
        from deltacards.dsl import aggregates as AG
        return AG.CountValue(x.sel)
    return len(x)


def _union(*parts):
    if not all(isinstance(p, Coll) for p in parts):
        raise Unsupported('joining things that aren\'t sets of cards')
    s = parts[0].sel
    for p in parts[1:]:
        s = s | p.sel
    return Coll(s)


class _SymMath:
    """math.ceil(a / b) / math.floor(a / b) on symbolic values: -((-a) // b) / a // b."""
    def __getattr__(self, name):
        import math as _m
        real = getattr(_m, name)
        if name in ('ceil', 'floor'):
            def f(x):
                if isinstance(x, D.BinaryValue) and x.op is __import__('operator').truediv:
                    return -((-x.left) // x.right) if name == 'ceil' else x.left // x.right
                if isinstance(x, D.ValueExpr):
                    raise Unsupported(f'math.{name} of a computed value')
                return real(x)
            return f
        return real


SYM_GLOBALS['math'] = _SymMath()

class _AdjProbe:
    """abs(x.pos - self.pos) == 1: x is next to this on the board (the board's 'adjacent' relation)."""
    def __init__(self, ent_sel):
        self.sel = ent_sel

    def __eq__(self, n):
        if n != 1:
            raise Unsupported('distance on the board other than 1')
        rel = __import__('deltacards.dsl.selectors', fromlist=['ADJACENT']).ADJACENT(CX.S.SELF)
        return Lit(self.sel & InSelector(rel))

    def __ne__(self, n):
        return ~self.__eq__(n)

    __hash__ = object.__hash__


def _sym_abs(x):
    if isinstance(x, D.BinaryValue) and x.op is operator.sub:
        a, b = x.left, x.right
        if isinstance(a, EntAttr) and a.attr == 'pos' and type(b) is V.SelectorAttrValue and b.attr == 'pos' and b.selector is CX.S.SELF:
            return _AdjProbe(a.selector)
    if isinstance(x, D.ValueExpr):
        raise Unsupported('abs() of a computed value')
    return abs(x)


SYM_BUILTINS = {'abs': _sym_abs,'min': _sym_minmax('least', min), 'max': _sym_minmax('greatest', max), 'len': _sym_len,
                '__wz_sum': lambda fn, coll: _counted(fn, coll, 'sum'), '__wz_any': lambda fn, coll: _counted(fn, coll, 'any'),
                '__wz_union': _union}


def symbolic(fn):
    if fn in _SYMCACHE:
        return _SYMCACHE[fn]
    src = textwrap.dedent(inspect.getsource(fn))
    tree = ast.parse(src)
    fdef = tree.body[0]
    fdef.decorator_list = []
    tree = ast.fix_missing_locations(_IsToEq().visit(tree))
    bdict = dict(vars(builtins))
    bdict['isinstance'] = _sym_isinstance
    bdict.update(SYM_BUILTINS)
    g = dict(fn.__globals__)
    g.update(SYM_GLOBALS)
    g['__builtins__'] = bdict
    ns = {}
    exec(compile(tree, f'<sym {fn.__qualname__}>', 'exec'), g, ns)
    out = ns[fdef.name]
    _SYMCACHE[fn] = out
    return out


_PATCH = (D.ValueExpr, D.Predicate, D.TargetSelector)


def run_paths(fn, cls, ev, keep_none=False):
    """-> [(decisions, effect)] for every path (only those that return an effect unless keep_none)."""
    sfn = symbolic(fn)
    BR.ev = ev
    olds = [c.__dict__.get('__bool__') for c in _PATCH]
    for c in _PATCH:
        c.__bool__ = lambda self: BR.decide(self)
    paths = []
    try:
        forced = []
        n = 0
        while True:
            n += 1
            if n > MAX_PATHS:
                raise Unsupported('too many branches')
            BR.forced, BR.trace, BR.guards = list(forced), [], {}
            ret = sfn(SelfP(cls), Res(ev), game=GameP())
            trace = list(BR.trace)
            if ret is not None or keep_none:
                paths.append((trace, None if ret is None else clean(ret)))
            vals = [v for _, v in trace]
            while vals and vals[-1] is False:
                vals.pop()
            if not vals:
                break
            vals[-1] = False
            forced = vals
    finally:
        for c, old in zip(_PATCH, olds):
            if old is None:
                try:
                    del c.__bool__
                except AttributeError:
                    pass
            else:
                c.__bool__ = old
    return paths


# ---------------------------------------------------------------- shaping: one power per handler
# The paths are rebuilt into the handler's own decision tree. Early "return None" checks at the top
# become the reaction's condition (checked when the event happens, as in Python); the rest becomes
# if / else blocks inside the power, the way a person would build it.
def _tree(paths, d=0):
    if len(paths) == 1 and len(paths[0][0]) == d:
        return ('leaf', paths[0][1])
    if any(len(t) <= d for t, _ in paths):
        raise Unsupported('paths disagree')
    c = paths[0][0][d][0]
    T = [p for p in paths if p[0][d][1]]
    F = [p for p in paths if not p[0][d][1]]
    return ('if', c, _tree(T, d + 1) if T else ('leaf', None), _tree(F, d + 1) if F else ('leaf', None))


def _full(node):
    """Every way through this subtree does something (so a merged power never fires for nothing)."""
    return node[1] is not None if node[0] == 'leaf' else (_full(node[2]) and _full(node[3]))


def _empty(node):
    return node[1] is None if node[0] == 'leaf' else (_empty(node[2]) and _empty(node[3]))


def _role_of(sel, live=False):
    """The event role a plain-language condition can name for this selector, or None."""
    from wz_ir_ext import event_role_selector, event_role_live
    try:
        from dsl2ir import norm
    except ImportError:  # in the browser it's shipped as wz_dsl2ir
        from wz_dsl2ir import norm
    spec = IR._EVENTS[BR.ev]
    for r in list(spec.live_roles) + list(spec.snapshot_roles):
        if r == 'subject':
            continue
        rs = (event_role_live if live else event_role_selector)(spec, r)
        if rs is not None and norm(rs) == norm(sel):
            return r
    return None


def _sugar(c, truth):
    """Plain-language condition node for this fact (or None)."""
    try:
        import wz_ir_ext  # noqa: F401
    except ImportError:
        return None
    S = CX.S
    if isinstance(c, Fact):
        op = c.op if truth else _NEG[c.op]
        if op not in (operator.eq, operator.ne):
            return None
        r_self_ctrl = type(c.right) is V.SelectorAttrValue and c.right.attr == 'controller_id' and c.right.selector is S.SELF
        if c.sel is None and r_self_ctrl and type(c.left) is V.SelectorAttrValue and c.left.attr == 'id' and c.left.selector is S.TURN_PLAYER:
            return {'node': 'condition.turn', 'whose': 'yours' if op is operator.eq else 'opponents'}
        if c.sel is not None and r_self_ctrl and c.left is CX.cand.get('controller_id'):
            role = _role_of(c.sel)
            if role:
                return {'node': 'condition.event_side', 'role': role, 'side': 'yours' if op is operator.eq else 'opponents'}
        return None
    neg = isinstance(c, tuple) and c[0] == 'not'
    sel = c[1] if neg else c
    holds = truth != neg  # is "sel has someone" true on this path?
    import wz_ir_ext as WX
    if type(sel) is D.FilterSelector or (type(sel) is D.IntersectionSelector and sel.right is S.ALL_PLAYERS):
        k = sel.pred if type(sel) is D.FilterSelector else S.ALL_PLAYERS
        kind = next((n for n, v in WX.EVENT_KINDS.items() if v is k), None)
        role = _role_of(sel.inner if type(sel) is D.FilterSelector else sel.left, live=True) if kind else None
        if role:
            return {'node': 'condition.event_kind', 'role': role, 'operator': 'is' if holds else 'is_not', 'kind': kind}
    if type(sel) is D.IntersectionSelector:
        who = next((k for k, v in (('this', S.SELF), ('you', S.YOU), ('opponent', S.OPPONENT)) if sel.right is v), None)
        role = _role_of(sel.left) if who else None
        if role:
            return {'node': 'condition.event_is', 'role': role, 'operator': 'is' if holds else 'is_not', 'who': who}
    return None


def _lit(tr, c, truth, alone):
    """IR condition for fact c having value `truth`. alone: not inside and/not (bare selectors are fine)."""
    sug = _sugar(c, truth)
    if sug is not None:
        return tr.nid(sug)
    if isinstance(c, Fact):
        raw = tr.cond(c.dsl(truth))
        return raw if alone else exists(tr, raw)
    neg = isinstance(c, tuple) and c[0] == 'not'
    base = c[1] if neg else c
    raw = tr.cond(base)
    if neg == truth:  # the fact is false on this path
        return tr.nid({'node': 'predicate.not', 'predicate': exists(tr, raw)})
    return raw if alone else exists(tr, raw)


def _and(tr, conds):
    if not conds:
        return None
    if len(conds) == 1:
        return conds[0]
    return tr.nid({'node': 'predicate.and', 'predicates': [exists(tr, c) for c in conds]})


def _effect(tr, node):
    if node[0] == 'leaf':
        return tr.eff(node[1])
    _, c, A, B = node
    if _empty(A):
        return tr.nid({'node': 'effect.if', 'condition': _lit(tr, c, False, True), 'then': _effect(tr, B), 'else': None})
    if _empty(B):
        return tr.nid({'node': 'effect.if', 'condition': _lit(tr, c, True, True), 'then': _effect(tr, A), 'else': None})
    return tr.nid({'node': 'effect.if', 'condition': _lit(tr, c, True, True), 'then': _effect(tr, A), 'else': _effect(tr, B)})


SPLIT = False  # True: one reaction per path (Probe 1's first form, every check made when the event happens)


def handler_reactions(tr, cls, h, ev):
    """IR reactions for one Python handler (raises Unsupported / Untranslatable)."""
    paths = run_paths(h.function, cls, ev, keep_none=True)
    node = _tree(paths)
    if _empty(node):
        return []
    guards = []
    while node[0] == 'if':
        _, c, A, B = node
        if _empty(A):
            guards.append((c, False)); node = B
        elif _empty(B):
            guards.append((c, True)); node = A
        else:
            break
    if SPLIT or not _full(node):
        # some way through does nothing: one reaction per way that does something, every check made when
        # the event happens (a merged power would 'trigger' visibly and then do nothing)
        out = []
        for trace, eff in paths:
            if eff is None:
                continue
            conds = [tr.cond(h.condition)] if h.condition is not True else []
            conds += [_lit(tr, c, v, False) for c, v in trace]
            out.append(tr.nid({'event': ev, 'condition': _and(tr, conds), 'effect': tr.eff(eff)}))
        return out
    conds = [tr.cond(h.condition)] if h.condition is not True else []
    conds += [_lit(tr, c, v, len(guards) == 1 and not conds) for c, v in guards]
    return [tr.nid({'event': ev, 'condition': _and(tr, conds), 'effect': _effect(tr, node)})]


def exists(tr, raw):
    """Selectors inside and/not are wrapped in 'there is ...' (value.exists).
    Deltacards bug (88ecd09): and/not evaluate a bare selector through BooleanValue, which passes
    entity= on to selector.eval; a filter selector then calls pred.test(x, entity=...) twice -> TypeError."""
    if isinstance(raw, dict) and str(raw.get('node', '')).startswith('selector.'):
        return tr.nid({'node': 'value.exists', 'selector': raw})
    return raw

# Probe 0: translate Deltacards' Python cards (DSL objects) into scripted IR (the block editor's format).
# Every translated piece is checked by compiling it back with Deltacards' own IR compiler and comparing
# the result with the original object (norm() below treats LiteralValue(x) and x as equal, and matches
# variables by order of appearance).
import enum, itertools, types as _types
from deltacards.scripted import ir as IR
from deltacards.scripted.ir import IRCompiler, NodeBudget, _CompileAbort
from deltacards.scripted.validation import ValidationContext, ParsedEntity
from deltacards.scripted.limits import DEFAULT_SCRIPTED_CONTENT_LIMITS as LIMITS
from deltacards.dsl import core as D
from deltacards.dsl import selectors as S, values as V, predicates as P, transforms as TR, aggregates as AG
from deltacards.dsl import vars as VA, history as H, events as EV
from deltacards.engine import effects as E
from deltacards.actions.base import Action, Arg
from deltacards.actions import standard as ST


try:  # Wizascript's block-format extensions (claude/tools/blocks-wz-ir-ext.py), when loaded
    import wz_ir_ext  # noqa: F401
    HAS_EXT = True
except ImportError:
    HAS_EXT = False


class Untranslatable(Exception):
    pass


AURAS = None  # set to the aura module to translate iter_modifiers into Auras (Probe 3)
PYREACT = None  # set to the pyreact module to translate Python event handlers (Probe 1)


def unlit(x):
    return x.value if isinstance(x, D.LiteralValue) else x


# ---------------------------------------------------------------- normalising for comparison
LOOP_CAP = 128  # ScriptedContentLimits.max_iteration_count
NE0_TRUTHY = True  # see norm()
LOOSE = False  # set True for the 'equal except and/or short-circuit' comparison


def norm(o, vm=None, depth=0):
    if vm is None:
        vm = {}
    if depth > 80:
        return '<deep>'
    n = lambda x: norm(x, vm, depth + 1)
    if LOOSE:
        import operator as _op
        if isinstance(o, D.PredicateAsValueExpr):
            return n(o.pred)
        if isinstance(o, D.AndPredicate) or (isinstance(o, D.BinaryValue) and o.op is _op.and_):
            return ('AND', n(o.left), n(o.right))
        if isinstance(o, D.OrPredicate) or (isinstance(o, D.BinaryValue) and o.op is _op.or_):
            return ('OR', n(o.left), n(o.right))
        if isinstance(o, D.NotPredicate):
            return ('NOT', n(o.pred))
        if isinstance(o, D.NotValue):
            return ('NOT', n(o.value))
    if isinstance(o, D.LiteralValue):
        return n(o.value)
    #  a number used as yes/no is written (x != 0) for the editor (Translator.cond): same truth value
    if isinstance(o, D.ComparisonPredicate) and o.op is __import__('operator').ne and type(unlit(o.right)) is int \
            and unlit(o.right) == 0 and NE0_TRUTHY:
        return n(o.left)
    # Equivalent forms (checked against the engine's eval code):
    #  bool(x) is only used where truthiness is taken anyway (Not/And/Or/Check), so bool(x) == x;
    if isinstance(o, D.BooleanValue):
        return n(o.value)
    #  constant arithmetic folds (selector.index compiles to [(i + 1) - 1]);
    if isinstance(o, D.BinaryValue):
        l, r = n(o.left), n(o.right)
        if type(l) is int and type(r) is int:
            try:
                return o.op(l, r)
            except Exception:
                pass
    #  effect.repeat (Wizascript extension) caps a computed count at the pack's loop limit: For(count=
    #  clamp(x, 0, 128)) counts as For(count=x) (the cap is a safety limit; no card goes near it);
    if isinstance(o, E.For) and isinstance(o.count, V.ClampValue) and unlit(o.count.lower) == 0 \
            and unlit(o.count.upper) == LOOP_CAP:
        return n(E.For(count=o.count.value, effect=o.effect, index_var=o.index_var, success_mode=o.success_mode))
    #  effect.while (wz_ir_ext 17) is the engine's While capped at 128 rounds (a safety limit; no card goes near it)
    if type(o).__name__ == 'CappedWhile':
        return n(E.While(o.cond, o.effect, o.success_mode))
    #  ToggleAbility converts Ability -> CardToggleableAbility by value.
    if type(o).__name__ == 'CardToggleableAbility':
        return ('Ability', o.name)
    if isinstance(o, VA.StateVar):  # remembered variables (wz_ir_ext 12) match by order, like Vars
        orig = getattr(o, '_orig', None)
        k = id(o if orig is None else orig)
        if k not in vm:
            vm[k] = len(vm)
        d = o.default
        return ('statevar', vm[k], None if d is VA._MISSING else ('default', n(d)))
    #  a loop's own variable is named by the loop that binds it: two loops reusing one Var (Glyde's _steal_from in
    #  both branches) equal two loops with a variable each, as the scopes never overlap
    if isinstance(o, E.ForEach):
        saved = {id(x): vm.get(id(x)) for x in (o.var, o.index_var) if x is not None}
        level = sum(1 for v in vm.values() if isinstance(v, tuple) and v[0] == 'bound')
        for i, x in enumerate((o.var, o.index_var)):
            if x is not None:
                vm[id(x)] = ('bound', level, i)
        try:
            return ('ForEach', n(o.iterable), n(o.effect), n(o.var), n(o.index_var), n(o.success_mode))
        finally:
            for k, v in saved.items():
                if v is None:
                    vm.pop(k, None)
                else:
                    vm[k] = v
    #  X.controller used as a player selector is the controller of X (one card): same as CONTROLLER_OF(X)
    if type(o) is V.SelectorAttrValue and o.attr == 'controller':
        return n(S.EntityControllerSelector(o.selector))
    if isinstance(o, VA.Var):
        if id(o) not in vm:
            vm[id(o)] = len(vm)
        ty = getattr(o, 'type', None)
        tname = 'selector' if isinstance(o, VA.SelectorVar) else (ty.__name__ if isinstance(ty, type) else str(ty))
        d = getattr(o, 'default', VA._MISSING)
        return ('var', type(o).__name__, tname, vm[id(o)], None if d is VA._MISSING else ('default', n(d)))
    if isinstance(o, enum.Enum):
        return (type(o).__name__, o.name)
    if o is None or isinstance(o, (bool, int, float, str)):
        return o
    if isinstance(o, (list, tuple)):
        return tuple(n(x) for x in o)
    if isinstance(o, (set, frozenset)):
        return ('set', tuple(sorted((n(x) for x in o), key=repr)))
    if isinstance(o, dict):
        return ('dict', tuple(sorted(((k, n(v)) for k, v in o.items()), key=repr)))
    if isinstance(o, slice):
        return ('slice', n(o.start), n(o.stop), n(o.step))
    if isinstance(o, type):
        return ('class', o.__name__)
    if isinstance(o, (_types.FunctionType, _types.BuiltinFunctionType, _types.MethodType)):
        return ('fn', getattr(o, '__qualname__', str(o)))
    if isinstance(o, Action):
        fields = {}
        for c in type(o).__mro__:
            for k, v in c.__dict__.items():
                if isinstance(v, Arg) and k not in fields:
                    fields[k] = getattr(o, k)
        return (type(o).__name__, tuple((k, n(fields[k])) for k in sorted(fields)))
    fields = {}
    for c in type(o).__mro__:
        for s in getattr(c, '__slots__', ()):
            if s not in fields and hasattr(o, s):
                fields[s] = getattr(o, s)
    d = getattr(o, '__dict__', None)
    if d:
        for k, v in d.items():
            if k not in fields and not k.startswith('_cache'):
                fields[k] = v
    return (type(o).__name__, tuple((k, n(v)) for k, v in sorted(fields.items())))


def first_diff(a, b, path=''):
    if a == b:
        return None
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f'{path}[{i}]')
            if d:
                return d
    return (path, str(a)[:400], str(b)[:400])


def same(a, b):
    return norm(a) == norm(b)


def same_loose(a, b):
    global LOOSE
    LOOSE = True
    try:
        return norm(a) == norm(b)
    finally:
        LOOSE = False


# ---------------------------------------------------------------- the compiler as an oracle
class Oracle:
    def __init__(self, catalog):
        self.catalog = catalog
        ent = ParsedEntity(content_id='probe', kind='monster', definition={'name': 'Probe'},
                           implementation={}, path='$.entities[0]')
        self.comp = IRCompiler(ent, base=catalog, entities=[], validation=ValidationContext(LIMITS), budget=NodeBudget())
        self.leaves = {k: {} for k in ('selector', 'predicate', 'value')}
        self._build_leaves()

    def compile(self, kind, raw, variables=None, event=None):
        c = self.comp
        c.validation = ValidationContext(LIMITS)
        c.budget = NodeBudget()
        c.entity_node_count = 0
        c.variables = dict(variables or {})
        c.event_name = event
        fn = {'selector': c._selector, 'predicate': c._predicate, 'value': c._value,
              'effect': c._effect, 'condition': c._condition}[kind]
        try:
            return fn(raw, path='$', depth=1, allow_target=True)
        except _CompileAbort:
            return _Fail(c.validation.diagnostics)
        except Exception as e:  # noqa
            return _Fail(repr(e))

    def _add(self, kind, raw):
        out = self.compile(kind, raw)
        if not isinstance(out, _Fail):
            self.leaves[kind].setdefault(norm(out), raw)

    def _build_leaves(self):
        for node in list(IR._SIMPLE_SELECTORS) + ['selector.target']:
            self._add('selector', {'node': node})
        for node in IR._SIMPLE_PREDICATES:
            self._add('predicate', {'node': node})
        for node, field, en in (('predicate.has_keyword', 'keyword', IR.CardKeyword), ('predicate.has_status', 'status', IR.CardStatusId),
                                ('predicate.has_tribe', 'tribe', IR.Tribe), ('predicate.has_ability', 'ability', IR.Ability),
                                ('predicate.expansion', 'expansion', IR.Expansion)):
            for m in en:
                self._add('predicate', {'node': node, field: m.name})
        for g in (True, False):
            self._add('predicate', {'node': 'predicate.generated', 'generated': g})
        for st in ('empty', 'occupied', 'enchanted', 'unenchanted'):
            self._add('predicate', {'node': 'predicate.slot_state', 'state': st})
        for r in IR.CardRarity:
            for op in OPS:
                self._add('predicate', {'node': 'predicate.rarity', 'rarity': r.name, 'operator': op})
        for a in IR._CANDIDATE_VALUES:
            self._add('value', {'node': 'value.candidate_attribute', 'attribute': a})
        self._add('value', {'node': 'value.synergy_triggered'})


class _Fail:
    def __init__(self, why):
        self.why = why

    def __repr__(self):
        return f'<fail {self.why}>'


OPS = ('eq', 'ne', 'lt', 'le', 'gt', 'ge')
INT_NODES = {'value.count', 'value.sum', 'value.min', 'value.max', 'value.math', 'value.negate', 'value.clamp', 'value.least',
             'value.greatest', 'value.status', 'value.base_stat', 'value.buff', 'value.empty_slots', 'value.count_distinct',
             'value.count_unique_tribes'}
MATH = {'+': 'add', '-': 'subtract', '*': 'multiply', '/': 'divide', '//': 'floor_divide', '%': 'modulo'}


# ---------------------------------------------------------------- the translator
class Translator:
    def __init__(self, oracle):
        self.o = oracle
        self.ids = itertools.count(1)
        self.missing = {}  # reason -> count (for this card)

    # variables known to the compiler while verifying (name -> original Var object)
    def start_card(self, card_vars):
        self.loose = False
        self.vars = {}
        self.var_names = {}
        for i, v in enumerate(card_vars):
            base = ''.join(ch for ch in (getattr(v, 'name', '') or 'var') if ch.isalnum() or ch == '_')[:40].lstrip('_') or 'var'
            if base[0].isdigit():
                base = 'v' + base
            name, k = base, 2
            while name in self.vars:
                name, k = f'{base}_{k}', k + 1
            self.vars[name] = v
            self.var_names[id(v)] = name
        self.event = None

    def compile_vars(self):
        """The variable table for compiling: a card's remembered (StateVar) variables go in as the
        RememberedVar the IR compiler makes for them (same name and starting value)."""
        if not HAS_EXT or not any(isinstance(v, VA.StateVar) for v in self.vars.values()):
            return self.vars
        out = {}
        for k, v in self.vars.items():
            if isinstance(v, VA.StateVar) and not isinstance(v, wz_ir_ext.RememberedVar):
                t = bool if var_type(v) == 'boolean' else int
                rv = wz_ir_ext.RememberedVar(t, default=v.default)
                rv.name = v.name
                rv._orig = v
                out[k] = rv
            else:
                out[k] = v
        return out

    def nid(self, raw):
        raw['nodeId'] = f'n{next(self.ids)}'
        return raw

    def check(self, kind, raw, original):
        out = self.o.compile(kind, raw, self.compile_vars(), self.event)
        return (not isinstance(out, _Fail)) and same(out, original), out

    debug = False

    def pick(self, kind, original, candidates):
        """First candidate whose compiled form equals the original."""
        last = None
        outs = []
        for raw in candidates:
            ok, out = self.check(kind, raw, original)
            if ok:
                return raw
            outs.append((raw, out))
            last = out
            if self.debug:
                print('  DIFF', kind, type(original).__name__, first_diff(norm(original), norm(out)) if not isinstance(out, _Fail) else out)
        for raw, out in outs:
            if not isinstance(out, _Fail) and same_loose(out, original):
                self.loose = True
                return raw
        raise Untranslatable(f'{kind}:{type(original).__name__} (no candidate matched: {str(last)[:120]})')

    # ---- selectors
    def sel(self, o):
        key = norm(o)
        if key in self.o.leaves['selector']:
            return dict(self.o.leaves['selector'][key])
        if isinstance(o, VA.Var):
            return self.var_ref(o)
        t = type(o)
        c = []
        if t is D.UnionSelector:
            c = [{'node': 'selector.union', 'left': self.sel(o.left), 'right': self.sel(o.right)}]
        elif t is D.IntersectionSelector:
            c = [{'node': 'selector.intersection', 'left': self.sel(o.left), 'right': self.sel(o.right)}]
        elif t is D.DifferenceSelector:
            c = [{'node': 'selector.difference', 'left': self.sel(o.left), 'right': self.sel(o.right)}]
        elif t is D.FilterSelector:
            inner = self.sel(o.inner)
            c = [{'node': 'selector.filter', 'selector': inner, 'predicate': self.pred(o.pred)}]
        elif t is D.SliceSelector:
            inner = self.sel(o.inner)
            it = unlit(o.item)
            if isinstance(it, slice):
                it = slice(unlit(it.start), unlit(it.stop), unlit(it.step))
                if it.start in (None, 0) and isinstance(it.stop, int) and it.stop >= 0 and it.step is None:
                    c.append({'node': 'selector.take', 'selector': inner, 'side': 'first', 'count': self.lit(it.stop)})
                if isinstance(it.start, int) and it.start < 0 and it.stop is None and it.step is None:
                    c.append({'node': 'selector.take', 'selector': inner, 'side': 'last', 'count': self.lit(-it.start)})
            elif isinstance(it, int) and it >= 0:
                c.append({'node': 'selector.index', 'selector': inner, 'index': self.lit(it + 1)})
            else:
                try:
                    c.append({'node': 'selector.index', 'selector': inner,
                              'index': {'node': 'value.math', 'operator': 'add', 'left': self.val(it), 'right': self.lit(1)}})
                    if HAS_EXT:
                        c.append({'node': 'selector.index0', 'selector': inner, 'index': self.val(it)})
                except Untranslatable:
                    pass
            if not c:
                raise Untranslatable(f'selector:slice {it!r}')
        elif t is D.TransformedSelector:
            c = self.transformed(o)
        elif t is S.ZoneSelector:
            c = [{'node': 'selector.zone', 'player': self.sel(o.player), 'zone': o.zone.name}]
        elif t is S.EntityControllerSelector:
            c = [{'node': 'selector.controller_of', 'selector': self.sel(o.inner)}]
        elif t is S.EntityOpponentSelector:
            c = [{'node': 'selector.opponent_of', 'selector': self.sel(o.inner)}]
        elif t is S.RelativeBoardSelector or t is S.RelativeBoardRangeSelector:
            inner = self.sel(o.inner)
            c = [{'node': 'selector.relative_board', 'selector': inner, 'relation': r} for r in IR._BOARD_RELATIONS]
        elif t is S.RelativeHandSelector or getattr(S, 'RelativeHandRangeSelector', None) is t:
            inner = self.sel(o.inner)
            c = [{'node': 'selector.relative_hand', 'selector': inner, 'relation': r} for r in IR._HAND_RELATIONS]
        elif t is S.CardByNameSelector:
            c = [{'node': 'selector.card_by_name', 'name': o.name}]
        elif t is S.ArtifactByNameSelector:
            c = [{'node': 'selector.artifact_by_name', 'name': o.name}]
        elif t is S.EnchantmentByNameSelector:
            c = [{'node': 'selector.enchantment_by_name', 'name': o.name}]
        elif t is S.PlayerArtifactSelector:
            c = [{'node': 'selector.artifact_of_player', 'player': self.sel(o.player), 'name': o.name}]
        elif t is S.PlayerBoardSlotsSelector:
            c = [{'node': 'selector.board_slots_of', 'player': self.sel(o.player)}]
        elif t is S.PlayerEnchantmentsSelector:
            c = [{'node': 'selector.enchantments_of', 'player': self.sel(o.player)}]
        elif t is S.SlotOfSelector:
            c = [{'node': 'selector.slot_of', 'selector': self.sel(o.inner)}]
        elif t is S.MonsterInSlotSelector:
            c = [{'node': 'selector.monster_in_slot', 'selector': self.sel(o.slots)}]
        elif t is S.EnchantmentInSlotSelector:
            c = [{'node': 'selector.enchantment_in_slot', 'selector': self.sel(o.slots)}]
        elif t is V.SelectorAttrValue and o.attr == 'controller':
            c = [{'node': 'selector.controller_of', 'selector': self.sel(o.selector)}]
        elif t is S.ResolveEntitySelector and HAS_EXT and (self.event is None or not isinstance(o.entity_id, EV.EventValue)):
            c = [{'node': 'selector.by_id', 'value': self.val(o.entity_id)}]
        elif t in (S.ResolveEntitySelector, EV.EventSelector):
            if self.event is None:
                raise Untranslatable('selector:event outside a reaction')
            spec = IR._EVENTS[self.event]
            named = lambda rs: sorted(rs, key=lambda r: r == 'subject')  # 'attacker' reads better than 'subject'
            c = [{'node': 'selector.event_entity', 'role': r} for r in named(spec.live_roles)] + \
                [{'node': 'selector.event_snapshot', 'role': r} for r in named(spec.snapshot_roles)]
        elif t.__name__ == 'ArtifactsOfSelector' and HAS_EXT:
            c = [{'node': 'selector.artifacts_of', 'player': self.sel(o.player)}]
        elif t.__name__ == 'StartingDeckSelector' and HAS_EXT:
            c = [{'node': 'selector.starting_deck', 'player': self.sel(o.player)}]
        elif t.__name__ == 'CreatorSelector' and HAS_EXT:
            c = [{'node': 'selector.creator', 'selector': self.sel(o.selector)}]
        elif t.__name__ == 'CopyAsWasSelector' and HAS_EXT:
            c = [{'node': 'selector.copy_as_was', 'selector': self.sel(o.selector), 'controller': self.sel(o.controller)}]
        elif t is H.HistorySelector and HAS_EXT:
            c = [self.history(o)]
        elif t is H.HistorySelector:
            raise Untranslatable('GAP history: cards/events earlier this turn or game')
        elif t is VA.VarAttrValue and HAS_EXT and isinstance(o.var, VA.Var) and getattr(o.var, 'type', None) is E.StepResult:
            c = [{'node': 'selector.result_entity', 'variable': self.var_ref(o.var)['variable'], 'field': o.attr_name}]
        elif t is VA.VarAttrValue:
            raise Untranslatable('GAP stored result: reading a saved action result (card drawn, killed...)')
        else:
            raise Untranslatable(f'selector:{t.__name__}')
        return self.nid(self.pick('selector', o, c))

    def history(self, o):
        ev = next((n for n, spec in IR._EVENTS.items() if spec.result_type is o.result_type), None)
        if ev is None:
            raise Untranslatable(f'GAP history of {o.result_type.__name__} (no event block)')
        sc = o.scope
        raw = {'node': 'selector.history', 'event': ev, 'scopePlayer': None, 'whoField': 'player', 'who': None}
        if sc is H.THIS_GAME or type(sc) is H.AllHistoryScope:
            raw['scope'] = 'this_game'
        elif type(sc) is H.CurrentTurnScope:
            raw['scope'] = 'this_turn'
        elif type(sc) is H.LastTurnOfPlayerScope:
            raw['scope'] = 'last_turn_of'
            raw['scopePlayer'] = self.sel(sc.player)
        else:
            raise Untranslatable(f'GAP history scope {type(sc).__name__}')
        whos = [k for k in ('player', 'controller', 'killer_controller', 'turn_player', 'source', 'target', 'killer', 'attacker', 'defender')
                if getattr(o, k) is not None]
        for i, k in enumerate(whos):
            v = getattr(o, k)
            if not isinstance(v, D.TargetSelector):
                raise Untranslatable('GAP history filtered by a computed id')
            if i == 0:
                raw['whoField'], raw['who'] = k, self.sel(v)
            elif i == 1:  # wz_ir_ext 17f: a second filter
                raw['who2Field'], raw['who2'] = k, self.sel(v)
            else:
                raise Untranslatable('GAP history filtered three ways')
        if o.ability is not None or len(whos) > 1:
            raw['ability'] = o.ability.value if o.ability is not None else 'none'
            raw.setdefault('who2Field', 'none')
            raw.setdefault('who2', None)
        return raw

    def transformed(self, o):
        inner, tf = o.inner, o.transform
        tt = type(tf)
        s = lambda: self.sel(inner)
        if tt is TR.RandomTransform:
            return [{'node': 'selector.random', 'selector': s(), 'count': self.val(tf.n)}]
        if tt is TR.MinMaxTransform:
            node = 'selector.min' if str(tf.mode).lower().endswith('min') else 'selector.max'
            alt = 'selector.max' if node == 'selector.min' else 'selector.min'
            inn, key, cnt = s(), self.val(tf.key), self.val(tf.n)
            return [{'node': n, 'selector': inn, 'key': key, 'count': cnt} for n in (node, alt)]
        if tt is TR.LeftRightMostTransform:
            inn = s()
            return [{'node': n, 'selector': inn} for n in ('selector.leftmost', 'selector.rightmost')]
        if tt is TR.DistinctTransform:
            return [{'node': 'selector.distinct', 'selector': s(), 'key': self.val(tf.key)}]
        if tt is TR.SortByTransform:
            return [{'node': 'selector.sort_by', 'selector': s(), 'key': self.val(tf.key), 'reverse': bool(tf.reverse)}]
        if tt is TR.LimitPerTransform:
            return [{'node': 'selector.limit_per', 'selector': s(), 'key': self.val(tf.key), 'count': self.val(tf.n)}]
        if tt is TR.WeightedRandomTransform and HAS_EXT:
            return [{'node': 'selector.weighted_random', 'selector': s(),
                     'weights': [unlit(w) if type(unlit(w)) is int else self.val(w) for w in tf.weights]}]
        if tt is TR.GenerateCardsTransform and tf.creator is None and HAS_EXT:  # wz_ir_ext 18g: not "generated"
            return [{'node': 'selector.create', 'selector': s(), 'controller': self.sel(tf.controller), 'count': self.val(tf.count)}]
        if tt is TR.GenerateCardsTransform:
            n = unlit(tf.count)
            if not isinstance(n, int) and HAS_EXT:
                return [{'node': 'selector.generate_n', 'selector': s(), 'controller': self.sel(tf.controller), 'count': self.val(tf.count)}]
            if not isinstance(n, int):
                raise Untranslatable('selector:generate with a computed count')
            return [{'node': 'selector.generate', 'selector': s(), 'controller': self.sel(tf.controller), 'count': self.lit(n)}]
        if tt is TR.CopyTransform:
            from deltacards.dsl.api import COPY as _COPY
            dflt = _COPY()
            if norm(tf.controller) != norm(dflt.controller) and norm(tf.creator) == norm(dflt.creator) and HAS_EXT:
                return [{'node': 'selector.copy_for', 'selector': s(), 'controller': self.sel(tf.controller), 'exact': bool(tf.exact)}]
            if norm(tf.controller) != norm(dflt.controller) or norm(tf.creator) != norm(dflt.creator):
                raise Untranslatable('GAP copy for a chosen player/creator')
            return [{'node': 'selector.exact_copy' if tf.exact else 'selector.copy', 'selector': s()}]
        if tt is TR.AsTemplatesTransform and HAS_EXT:
            return [{'node': 'selector.as_templates', 'selector': s(), 'distinct': bool(tf.distinct)}]
        if tt is TR.AsCardsTransform and HAS_EXT:
            return [{'node': 'selector.as_cards', 'selector': s()}]
        if tt in (TR.AsCardsTransform, TR.AsTemplatesTransform):
            raise Untranslatable('GAP card templates <-> cards conversion')
        raise Untranslatable(f'selector:transform {tt.__name__}')

    # ---- predicates
    def pred(self, o):
        key = norm(o)
        if key in self.o.leaves['predicate']:
            return self.nid(dict(self.o.leaves['predicate'][key]))
        if type(o).__name__ == 'NewTribePredicate' and HAS_EXT:
            return self.nid(self.pick('predicate', o, [{'node': 'predicate.new_tribe', 'selector': self.sel(o.selector)}]))
        if type(o).__name__ == 'QuestCompletePredicate' and HAS_EXT:
            return self.nid(self.pick('predicate', o, [{'node': 'predicate.quest_complete'}]))
        if type(o).__name__ == 'MadeByThisPredicate' and HAS_EXT:
            return self.nid(self.pick('predicate', o, [{'node': 'predicate.made_by_this'}]))
        if type(o).__name__ == 'PrintedKeywordPredicate' and HAS_EXT:
            return self.nid(self.pick('predicate', o, [{'node': 'predicate.printed_keyword', 'keyword': o.keyword.name}]))
        if type(o).__name__ == 'PrintedTribePredicate' and HAS_EXT:
            return self.nid(self.pick('predicate', o, [{'node': 'predicate.printed_tribe', 'tribe': o.tribe.name}]))
        if type(o).__name__ == 'IsThisEventPredicate' and HAS_EXT:
            return self.nid(self.pick('predicate', o, [{'node': 'predicate.is_this_event'}]))
        t = type(o)
        c = []
        if t in (D.AndPredicate, D.OrPredicate):
            node = 'predicate.and' if t is D.AndPredicate else 'predicate.or'
            parts = []
            x = o
            while type(x) is t:
                parts.insert(0, x.right)
                x = x.left
            parts.insert(0, x)
            c = [{'node': node, 'predicates': [self.pred(p) for p in parts]}]
        elif t is D.NotPredicate:
            c = [{'node': 'predicate.not', 'predicate': self.pred(o.pred)}]
        elif t is D.ComparisonPredicate:
            c = self.compare(o)
        elif HAS_EXT and t.__name__ == 'InSelectorPredicate':
            c = [{'node': 'predicate.in_selector', 'selector': self.sel(o.selector)}]
        elif t is P.GeneratedByPredicate:
            c = [{'node': 'predicate.generated_by', 'creator': self.sel(o.creator)}]
        elif t is P.SlotHasEnchantmentPredicate:
            c = [{'node': 'predicate.slot_has_enchantment', 'name': o.name}]
        elif t is H.InHistoryPredicate and HAS_EXT:
            c = [{'node': 'predicate.in_history', 'history': self.sel(o.history), 'candidate': self.val(o.candidate_key),
                  'entry': self.val(o.history_key)}]
        elif t is H.OfSoulPredicate and HAS_EXT:
            c = [{'node': 'predicate.of_soul', 'soul': self.val(o.soul)}]
        elif t is H.AnotherSoulThanPredicate and HAS_EXT:
            c = [{'node': 'predicate.another_soul_than', 'player': self.sel(o.player)}]
        elif t is H.IsCombatKillPredicate and HAS_EXT:
            c = [{'node': 'predicate.combat_kill'}]
        elif t is H.KilledByMonsterPredicate and HAS_EXT:
            c = [{'node': 'predicate.killed_by_monster'}]
        elif t in (H.InHistoryPredicate, H.AnotherSoulThanPredicate, H.OfSoulPredicate):
            raise Untranslatable('GAP history: cards/events earlier this turn or game')
        else:
            raise Untranslatable(f'predicate:{t.__name__}')
        return self.nid(self.pick('predicate', o, c))

    def compare(self, o):
        c = []
        from deltacards.dsl.history import TEMPLATE_NAME
        if norm(o.left) == norm(TEMPLATE_NAME) and isinstance(unlit(o.right), str) and HAS_EXT:
            return [{'node': 'predicate.card_name', 'operator': op, 'name': unlit(o.right)} for op in ('eq', 'ne')]
        ops = [op for op in OPS]
        left = o.left
        if type(left) is H.HistoryAttrValue and HAS_EXT and left.attr in ('amount', 'reason', 'soul_id', 'is_played', 'card_id',
                                                                          'monster_id', 'cause', 'attacker_id', 'defender_id',
                                                                          'has_need_condition', 'need_fulfilled'):
            right = self.val(o.right)
            return [{'node': 'predicate.history_field', 'field': left.attr, 'operator': op, 'value': right} for op in ops]
        # has_artifact
        if isinstance(left, V.HasArtifactValue):
            c.append({'node': 'predicate.has_artifact', 'name': left.artifact_name})
        lk = norm(left)
        cand_attr = next((a for a, (v, _) in IR._CANDIDATE_VALUES.items() if norm(v) == lk), None)
        r = o.right
        if HAS_EXT and type(r) is V.SelectorAttrValue and r.selector is S.SELF:
            # plain-language forms first: "is this card", "is yours / the opponent's"
            if cand_attr == 'id' and r.attr == 'id':
                c.append({'node': 'predicate.is_this'})
            if cand_attr == 'controller' and r.attr == 'controller_id':
                c += [{'node': 'predicate.side', 'side': 'yours'}, {'node': 'predicate.side', 'side': 'opponents'}]
        try:
            right = self.val(o.right)
        except Untranslatable:
            right = None
        if cand_attr is not None and right is not None:
            c += [{'node': 'predicate.attribute_compare', 'attribute': cand_attr, 'operator': op, 'value': right} for op in ops]
        if right is None:
            try:
                self.val(o.right)
            except Untranslatable as e:
                if str(e).startswith('GAP'):
                    raise
        if right is not None:
            try:
                l = self.val(left)
                c += [{'node': 'predicate.compare', 'left': l, 'operator': op, 'right': right} for op in ops]
            except Untranslatable as e:
                if not c:
                    raise
        if not c:
            raise Untranslatable('predicate:compare')
        return c

    # ---- values
    def lit(self, v):
        return self.nid({'node': 'value.literal', 'value': v})

    def var_ref(self, o):
        name = self.var_names.get(id(o))
        if name is None:
            raise Untranslatable('variable not declared')
        return self.nid({'node': 'variable.reference', 'variable': name})

    def val(self, o):
        if isinstance(o, bool) or (isinstance(o, int) and not isinstance(o, enum.Enum)):
            return self.lit(o)
        if isinstance(o, D.LiteralValue) and (isinstance(o.value, (bool, int)) and not isinstance(o.value, enum.Enum)):
            return self.lit(o.value)
        if isinstance(o, VA.Var):
            return self.var_ref(o)
        if HAS_EXT and isinstance(o, D.LiteralValue) and o.value is None:
            return self.nid(self.pick('value', o, [{'node': 'value.nothing'}]))
        if HAS_EXT and type(o) is D.TransformedSelector and type(o.inner) is S.RangeSelector \
                and type(o.transform) is TR.RandomTransform and unlit(o.transform.n) == 1 and unlit(o.inner.step) == 1:
            raw = {'node': 'value.random_range', 'start': self.val(o.inner.start), 'stop': self.val(o.inner.stop)}
            return self.nid(self.pick('value', o, [raw]))
        key = norm(o)
        if key in self.o.leaves['value']:
            return self.nid(dict(self.o.leaves['value'][key]))
        raw_enum = o.value if isinstance(o, D.LiteralValue) else o
        if isinstance(raw_enum, (enum.Enum, str)):
            c = []
            for en, et in IR._VALUE_ENUMS.items():
                if isinstance(raw_enum, et):
                    c.append({'node': 'value.enum', 'enum': en, 'member': raw_enum.name})
            for en, ch in IR._VALUE_CHOICES.items():
                if isinstance(raw_enum, str) and raw_enum in ch:
                    c.append({'node': 'value.enum', 'enum': en, 'member': raw_enum})
            if isinstance(raw_enum, str) and HAS_EXT:
                c.append({'node': 'value.text', 'text': raw_enum})
            if c:
                return self.nid(self.pick('value', o, c))
            raise Untranslatable('GAP text constant (e.g. comparing a card name)' if isinstance(raw_enum, str) else f'value:constant {raw_enum!r}')
        t = type(o)
        c = []
        if t is D.BinaryValue:
            op = MATH.get(o.op) or MATH.get(getattr(o.op, '__name__', ''))
            ops = [op] if op else list(MATH.values())
            l, r = self.val(o.left), self.val(o.right)
            c = [{'node': 'value.math', 'operator': x, 'left': l, 'right': r} for x in ops]
        elif t is D.NegValue:
            c = [{'node': 'value.negate', 'value': self.val(o.value)}]
        elif t is AG.CountValue:
            c = [{'node': 'value.count', 'selector': self.sel(o.selector)}]
        elif t is AG.ExistsValue:
            c = [{'node': 'value.exists', 'selector': self.sel(o.selector)}]
        elif t is AG.SumValue:
            c = [{'node': 'value.sum', 'selector': self.sel(o.selector), 'value': self.val(o.value)}]
        elif t is AG.MinMaxValue:
            s_, v_ = self.sel(o.selector), self.val(o.value)
            c = [{'node': n, 'selector': s_, 'value': v_} for n in ('value.min', 'value.max')]
        elif t is AG.CountDistinctValue:
            c = [{'node': 'value.count_distinct', 'selector': self.sel(o.selector), 'value': self.val(o.key)}]
        elif t is AG.UniqueValuesValue:
            c = [{'node': 'value.unique_values', 'selector': self.sel(o.selector), 'value': self.val(o.key)}]
        elif t is AG.UniqueTribesValue:
            c = [{'node': 'value.unique_tribes', 'selector': self.sel(o.selector)}]
        elif t is AG.CountUniqueTribesValue:
            c = [{'node': 'value.count_unique_tribes', 'selector': self.sel(o.selector)}]
        elif t is V.SelectorAttrValue:
            if not any(x == o.attr for x, _ in IR._SELECTOR_ATTRIBUTES.values()):
                raise Untranslatable(f'GAP attribute "{o.attr}" has no block')
            s_ = self.sel(o.selector)
            c = [{'node': 'value.attribute', 'selector': s_, 'attribute': a} for a, (x, _) in IR._SELECTOR_ATTRIBUTES.items() if x == o.attr]
        elif t is V.SelectorBaseStatValue:
            c = [{'node': 'value.base_stat', 'selector': self.sel(o.selector), 'attribute': o.attr}]
        elif t is V.SelectorBuffValue:
            s_ = self.sel(o.selector)
            c = [{'node': 'value.buff', 'selector': s_, 'attribute': a} for a in ('cost', 'attack', 'maxHp')]
        elif t is V.SelectorStatusValue:
            c = [{'node': 'value.status', 'selector': self.sel(o.selector), 'status': o.status_id.name}]
        elif t is V.EmptySlotsValue:
            c = [{'node': 'value.empty_slots', 'selector': self.sel(o.selector)}]
        elif t is V.ClampValue:
            c = [{'node': 'value.clamp', 'value': self.val(o.value), 'lower': self.val(o.lower), 'upper': self.val(o.upper)}]
        elif t is V.LeastGreatestValue:
            a, b = self.val(o.a), self.val(o.b)
            c = [{'node': n, 'left': a, 'right': b} for n in ('value.least', 'value.greatest')]
        elif t in (V.BaseStatValue, V.TemplateIdValue, V.AttrValue):
            raise Untranslatable(f'GAP candidate attribute {getattr(o, "attr", t.__name__)!r} has no block')
        elif t is H.PlayerSoulValue:
            c = [{'node': 'value.player_soul', 'player': self.sel(o.player)}]
        elif t is EV.EventValue:
            if self.event is None:
                raise Untranslatable('value:event outside a reaction')
            c = [{'node': 'value.event', 'field': f} for f in IR._EVENTS[self.event].value_fields]
            if not any(tuple(o.path) == (f,) for f in IR._EVENTS[self.event].value_fields):
                raise Untranslatable(f'GAP event detail {".".join(o.path)!r} not exposed to blocks')
        elif t in (D.PredicateAsValueExpr, D.BooleanValue, D.NotValue):
            raise Untranslatable(f'value:{t.__name__} in a value slot')
        elif t is H.HistoryAttrValue and HAS_EXT:
            c = [{'node': 'value.history_field', 'field': o.attr}]
        elif t is H.HistoryAttrValue:
            raise Untranslatable('GAP history: cards/events earlier this turn or game')
        elif t is VA.VarAttrValue and HAS_EXT and isinstance(o.var, VA.Var) and getattr(o.var, 'type', None) is E.StepResult:
            c = [{'node': 'value.result_field', 'variable': self.var_ref(o.var)['variable'], 'field': o.attr_name}]
        elif t is VA.VarAttrValue and HAS_EXT and type(o.var) is VA.VarAttrValue and isinstance(o.var.var, VA.Var) \
                and getattr(o.var.var, 'type', None) is E.StepResult:
            c = [{'node': 'value.result_attribute', 'variable': self.var_ref(o.var.var)['variable'], 'field': o.var.attr_name,
                  'attribute': o.attr_name}]
        elif t is VA.StateVar and HAS_EXT:
            return self.var_ref(o)
        elif t is VA.VarAttrValue:
            raise Untranslatable('GAP stored result: reading a saved action result (card drawn, killed...)')
        elif t.__name__ == 'ResultTotalValue' and HAS_EXT:
            c = [{'node': 'value.result_total', 'variable': self.var_ref(o.var)['variable'], 'field': o.field}]
        elif t.__name__ == 'SharedValue' and HAS_EXT:
            c = [{'node': 'value.shared', 'player': self.sel(o.player), 'name': o.name}]
        elif t.__name__ == 'FatigueValue' and HAS_EXT:
            c = [{'node': 'value.fatigue', 'player': self.sel(o.player)}]
        elif t.__name__ == 'KillingBlowValue' and HAS_EXT:
            c = [{'node': 'value.killing_blow', 'field': o.field}]
        elif t.__name__ == 'PrintedStatusValue' and HAS_EXT:
            c = [{'node': 'value.printed_status', 'selector': self.sel(o.selector), 'status': o.status.name}]
        elif t.__name__ == 'CardDetailValue' and HAS_EXT:
            c = [{'node': 'value.card_detail', 'selector': self.sel(o.selector), 'detail': o.detail}]
        elif t is V.SelectorDeadValue and HAS_EXT:
            c = [{'node': 'value.is_dead', 'selector': self.sel(o.selector)}]
        elif t is V.SelectorDeadValue:
            raise Untranslatable('GAP "is dead" as a value (X.dead)')
        elif t is VA.StateVar:
            raise Untranslatable('GAP per-card state (StateVar)')
        else:
            raise Untranslatable(f'value:{t.__name__}')
        return self.nid(self.pick('value', o, c))

    # ---- conditions (Check / need / set_variable of a boolean)
    def cond(self, o):
        t = type(o)
        if isinstance(o, D.Predicate):
            if t in (D.AndPredicate, D.OrPredicate) or t is D.NotPredicate:
                pass
            return self.pred(o)
        if isinstance(o, D.TargetSelector) and not isinstance(o, VA.Var):
            return self.sel(o)
        if t in (D.PredicateAsValueExpr,):
            return self.cond(o.pred)
        if t is D.BooleanValue:
            return self.cond(o.value)
        if t is D.NotValue:
            raw = {'node': 'predicate.not', 'predicate': self.cond(o.value)}
            return self.nid(self.pick('condition', o, [raw]))
        if t is D.BinaryValue and getattr(o.op, '__name__', o.op) in ('and_', 'or_', '&', '|'):
            node = 'predicate.and' if getattr(o.op, '__name__', o.op) in ('and_', '&') else 'predicate.or'
            raw = {'node': node, 'predicates': [self.cond(o.left), self.cond(o.right)]}
            return self.nid(self.pick('condition', o, [raw]))
        raw = self.val(o)
        if HAS_EXT and raw.get('node') in INT_NODES:
            # a number used as yes/no ("if you spent gold"): the editor wants a yes/no block, so "x != 0"
            # (the same thing for whole numbers; norm() treats (x != 0) as x)
            return self.nid({'node': 'predicate.compare', 'left': raw, 'operator': 'ne', 'right': self.lit(0)})
        return raw

    # ---- effects
    def eff(self, o):
        t = type(o)
        if t is E.NoEffect:
            return self.nid({'node': 'effect.noop'})
        if t is E.Atomic:
            return self.action(o.action)
        if isinstance(o, Action):
            return self.action(o)
        if t is E.Seq:
            parts = []
            x = o
            while type(x) is E.Seq:
                parts.insert(0, x.right)
                x = x.left
            parts.insert(0, x)
            return self.nid({'node': 'effect.sequence', 'effects': [self.eff(p) for p in parts]})
        if t is E.Then:
            cnd = o.cond
            # Program(n).to(x)
            if type(cnd) is E.Atomic and type(cnd.action) is ST.SpendGold and cnd.action._exprs.get('reason') == 'program' and o.else_ is None:
                raw = {'node': 'effect.program', 'amount': self.val(cnd.action._exprs['amount']), 'effect': self.eff(o.then)}
                return self.nid(self.pick('effect', o, [raw]))
            els = self.eff(o.else_) if o.else_ is not None else None
            if type(cnd) is E.Check:
                raw = {'node': 'effect.if', 'condition': self.cond(cnd.cond), 'then': self.eff(o.then), 'else': els}
                cands = [raw]
                sw = self.switch(o)
                if sw:
                    cands.insert(0, sw)
                return self.nid(self.pick('effect', o, cands))
            raw = {'node': 'effect.then', 'effect': self.eff(cnd), 'then': self.eff(o.then), 'else': els}
            return self.nid(self.pick('effect', o, [raw]))
        if t is E.Check:
            raise Untranslatable('effect:bare Check')
        if t is E.For and not isinstance(unlit(o.count), int) and HAS_EXT:
            raw = {'node': 'effect.repeat', 'count': self.val(o.count), 'effect': None}
            if o.index_var is not None:
                raw['indexVariable'] = self.scoped(o.index_var, 'i')
            raw['effect'] = self.eff(o.effect)
            return self.nid(self.pick('effect', o, [raw]))
        if t is E.For:
            if not isinstance(unlit(o.count), int):
                raise Untranslatable('GAP repeat N times with a computed N')
            if getattr(o, 'success_mode', None) not in (None,) and str(o.success_mode).split('.')[-1].lower() not in ('any', 'default', 'none'):
                pass
            raw = {'node': 'effect.for', 'count': self.lit(unlit(o.count)), 'effect': None}
            if o.index_var is not None:
                name = self.scoped(o.index_var, 'i')
                raw['indexVariable'] = name
            raw['effect'] = self.eff(o.effect)
            return self.nid(self.pick('effect', o, [raw]))
        if t is E.ForEach:
            raw = {'node': 'effect.for_each', 'iterable': None, 'variable': self.scoped(o.var, 'item')}
            if o.index_var is not None:
                raw['indexVariable'] = self.scoped(o.index_var, 'i')
            it = o.iterable
            raw['iterable'] = self.sel(it) if isinstance(it, D.TargetSelector) else self.val(it)
            raw['effect'] = self.eff(o.effect)
            return self.nid(self.pick('effect', o, [raw]))
        if t is E.StoreResult:
            raw = {'node': 'effect.store_result', 'variable': self.var_ref(o.var)['variable'], 'action': self.eff(o.action)}
            return self.nid(self.pick('effect', o, [raw]))
        if t.__name__ == 'CappedWhile' and HAS_EXT:
            raw = {'node': 'effect.while', 'condition': self.cond(o.cond), 'effect': self.eff(o.effect)}
            return self.nid(self.pick('effect', o, [raw]))
        if t.__name__ == 'RandomOne' and HAS_EXT:
            raw = {'node': 'effect.random_one', 'effects': [self.eff(e) for e in o.effects]}
            return self.nid(self.pick('effect', o, [raw]))
        if t is E.While and HAS_EXT:
            raw = {'node': 'effect.while', 'condition': self.cond(o.cond), 'effect': self.eff(o.effect)}
            return self.nid(self.pick('effect', o, [raw]))
        if t is E.While:
            raise Untranslatable('effect:While (unbounded loop)')
        if t.__name__ == '_AddToHandOrDeckEffect' and HAS_EXT:
            raw = {'node': 'effect.add_to_hand_or_deck', 'target': self.sel(o.cards)}
            return self.nid(self.pick('effect', o, [raw]))
        raise Untranslatable(f'effect:{t.__name__}')

    def switch(self, o):
        try:
            inner = o.then
            if type(inner) is E.Then and type(inner.cond) is E.Check and o.else_ is None:
                return {'node': 'effect.switch', 'left': self.eff(inner.then), 'right': self.eff(inner.else_)}
        except Untranslatable:
            return None
        return None

    def scoped(self, var, prefix):
        name = self.var_names.get(id(var))
        if name is None:
            name = f'{prefix}{len(self.vars)}'
            self.vars[name] = var
            self.var_names[id(var)] = name
        return name

    def action(self, a):
        at = type(a)
        ex = {}
        for k, v in a._exprs.items():
            arg = next((c.__dict__[k] for c in at.__mro__ if isinstance(c.__dict__.get(k), Arg)), None)
            if arg is not None and not arg.required and norm(v) == norm(arg.default):
                continue
            ex[k] = v
        if at is ST.SetVar:
            var = ex['var']
            raw = {'node': 'action.set_variable', 'variable': self.var_ref(var)['variable']}
            val = ex['value']
            if isinstance(var, VA.SelectorVar):
                raw['value'] = self.sel(val)
            elif getattr(var, 'type', None) is bool:
                raw['value'] = self.cond(val)
            else:
                raw['value'] = self.val(val)
            return self.nid(self.pick('effect', a, [raw]))
        if at is ST.SetEntityState and HAS_EXT:
            sv, val = a._exprs['state_var'], a._exprs['value']
            raw = {'node': 'action.set_variable', 'variable': self.var_ref(sv)['variable']}
            raw['value'] = self.cond(val) if var_type(sv) == 'boolean' else self.val(val)
            return self.nid(self.pick('effect', a, [raw]))
        if at is ST.ReleaseCaughtCard:
            raw = {'node': 'action.release_caught_card', 'catcher': self.sel(ex['catcher']), 'var': self.var_ref(ex['var'])['variable']}
            return self.nid(self.pick('effect', a, [raw]))
        for node in ('action.draw_up_to', 'action.fill_board', 'action.fill_hand'):
            pass
        if at is ST.Move and ex.get('pos') is not None and HAS_EXT:
            # top / bottom of the deck, or "with N cards above it" (wz_ir_ext 13b)
            pos = ex['pos'].value if isinstance(ex['pos'], D.LiteralValue) else ex['pos']
            ex = dict(ex)
            if isinstance(pos, str):
                if pos not in ('top', 'bottom'):
                    raise Untranslatable(f'action:Move pos {pos!r}')
                ex['pos'] = pos
            else:
                del ex['pos']
                zone = ex['zone'].value if isinstance(ex['zone'], D.LiteralValue) else ex['zone']
                raw = {'node': 'action.move', 'target': self.sel(ex['target']), 'zone': zone.name if isinstance(zone, enum.Enum) else None,
                       'index': self.val(pos)}
                if raw['zone'] is None:
                    raise Untranslatable('action:Move.zone is computed')
                if ex.get('controller') is not None:
                    raw['controller'] = self.sel(ex['controller'])
                return self.nid(self.pick('effect', a, [raw]))
        specs = [(n, s) for n, s in IR._ACTIONS.items() if s.action_type is at]
        if not specs:
            raise Untranslatable(f'action:{at.__name__}')
        cands = []
        errors = []
        for node, spec in specs:
            fixed = dict(spec.fixed)
            if any(k in fixed and norm(ex.get(k)) != norm(fixed[k]) for k in fixed):
                continue
            allowed = set(spec.selectors) | set(spec.values) | {k for k, _ in spec.enums} | {k for k, _ in spec.choices} | set(fixed)
            extra = [k for k in ex if k not in allowed]
            if extra:
                errors.append(f'action:{at.__name__} uses {",".join(extra)}')
                continue
            raw = {'node': node}
            try:
                for k in spec.selectors:
                    if k in ex:
                        v = ex[k]
                        raw[k] = v if (node == 'action.cast' and k == 'effect_target' and v == 'random') else self.sel(v)
                for k in spec.values:
                    if k in ex:
                        raw[k] = self.val(ex[k])
                for k, en in spec.enums:
                    if k in ex:
                        v = ex[k]
                        if isinstance(v, D.LiteralValue):
                            v = v.value
                        if not isinstance(v, enum.Enum):
                            raise Untranslatable(f'action:{at.__name__}.{k} is computed')
                        raw[k] = v.name
                for k, ch in spec.choices:
                    if k in ex:
                        raw[k] = ex[k]
            except Untranslatable as e:
                errors.append(str(e))
                continue
            cands.append(raw)
        if not cands:
            raise Untranslatable(errors[0] if errors else f'action:{at.__name__}')
        return self.nid(self.pick('effect', a, cands))


# ---------------------------------------------------------------- a whole card
ABILITY_ATTRS = ['magic', 'dust', 'delay', 'turn_end', 'turn_start', 'shock', 'bullseye', 'synergy', 'support', 'turbo', 'game_start']


def find_vars(objs):
    found, seen = [], set()

    def walk(o, d=0):
        if d > 80 or id(o) in seen:
            return
        seen.add(id(o))
        if isinstance(o, (VA.Var, VA.StateVar)):
            if not any(f is o for f in found):
                found.append(o)
            return
        if isinstance(o, Action):
            for v in o._exprs.values():
                walk(v, d + 1)
            return
        if isinstance(o, (list, tuple, set, frozenset)):
            for v in o:
                walk(v, d + 1)
            return
        if isinstance(o, dict):
            for v in o.values():
                walk(v, d + 1)
            return
        if type(o).__module__.startswith('deltacards') or type(o).__module__ in ('wz_ir_ext', 'ports', 'wz_ports'):
            for c in type(o).__mro__:
                for s in getattr(c, '__slots__', ()):
                    if hasattr(o, s):
                        walk(getattr(o, s), d + 1)
            for v in (getattr(o, '__dict__', None) or {}).values():
                walk(v, d + 1)
    for o in objs:
        walk(o)
    return found


def var_type(v):
    if isinstance(v, VA.StateVar):
        d = v.default
        return 'boolean' if type(d) is bool else 'integer' if (d is VA._MISSING or d is None or type(d) is int) else None
    if isinstance(v, VA.SelectorVar):
        return 'selector'
    t = getattr(v, 'type', None)
    if t is bool:
        return 'boolean'
    if t is int:
        return 'integer'
    if t is E.StepResult:
        return 'result'
    return None


def handlers_of(cls):
    from deltacards.model.entity import EventHandler
    return [(k, v) for k, v in cls.__dict__.items() if isinstance(v, EventHandler)]


def definition_extras(cls):
    """Definition fields a translated entity needs besides name / rarity / counter: a quest's goal (wz_ir_ext 15).
    The meter picture stays the default (UC already has the engine quests' own meters)."""
    if any(c.__name__ == 'QuestArtifact' for c in cls.__mro__[1:]) and getattr(cls, 'quest_goal', None):
        return {'questGoal': cls.quest_goal, 'overlay': None}
    return {}


PORTS = None  # ports.py: Python cards rewritten in plain DSL (checked in seeded games)


def translate_card(tr, cls):
    """-> (implementation dict, None) or (None, reason)."""
    if PORTS is not None and not getattr(cls, '_wz_port', False) and PORTS.applies(cls):
        cls = PORTS.PORTS[cls.__name__]
    own = cls.__dict__
    if any(c.__name__ == 'QuestArtifact' for c in cls.__mro__[1:]) and not (HAS_EXT and getattr(cls, 'quest_goal', None)):
        return None, 'GAP quest artifact (scripted artifacts have no quest goal)'
    attrs = {a: own[a] for a in ABILITY_ATTRS if a in own and own[a] is not None}
    mro = [c.__name__ for c in cls.__mro__]
    kind = 'artifact' if 'Artifact' in mro else 'enchantment' if 'Enchantment' in mro else 'spell' if 'Spell' in mro else 'monster'
    allowed = {a.value for a in IR._ALLOWED_ABILITIES[kind]}
    bad = [a for a in attrs if a not in allowed]
    if bad:
        return None, f'GAP {kind}s can\'t have {", ".join(bad)} in blocks'
    handlers = handlers_of(cls)
    if PYREACT:  # function handlers are not left in the class dict; the class keeps every handler here
        handlers = [((h.function.__name__ if h.function is not None else next((k for k, v in own.items() if v is h), '?')), h)
                    for hs in cls.__dict__.get('post_event_handlers', {}).values() for h in hs]
    hfuncs = {id(h.function) for _, h in handlers if h.function is not None}
    methods = [k for k, v in own.items() if isinstance(v, (_types.FunctionType, classmethod, staticmethod, property))
               and not k.startswith('__') and not (PYREACT and id(v) in hfuncs) and not (AURAS and k == 'iter_modifiers')
               # private helpers (The Forbidden Path's _gain_progress): the handlers that call them are run symbolically
               and not (PYREACT and k.startswith('_') and isinstance(v, _types.FunctionType))
               # hooks made from the class's own wz_instead_of (translated below as insteadOf)
               and not getattr(v, '_wz_from_instead', False)]
    if methods:
        return None, 'PYTHON ' + ','.join(sorted(methods))[:80]
    if not PYREACT:
        for k, h in handlers:
            if h.function is not None:
                return None, 'PYTHON ' + k
    if any(isinstance(v, VA.StateVar) for v in own.values()) and not HAS_EXT:
        return None, 'GAP per-card state (StateVar)'
    targets, need = own.get('targets'), own.get('need')
    others = [k for k, v in own.items() if not k.startswith('__') and k not in ABILITY_ATTRS + ['targets', 'need']
              and not isinstance(v, (VA.Var,)) and k not in ('definition_id', 'name', 'rarity', 'content_kind', 'content_id')]
    instead = own.get('wz_instead_of') or ()  # a port's replacement powers (wz_ir_ext 18a)
    card_vars = find_vars(list(attrs.values()) + [targets, need] + [x for _, h in handlers for x in (h.condition, h.effect)]
                          + [x for i in instead for x in (i.condition, i.effect)]
                          + ([v for v in own.values() if isinstance(v, (VA.Var, VA.StateVar))] if hfuncs else []))
    for v in card_vars:
        if var_type(v) is None:
            return None, f'variable type {getattr(v, "type", None)}'
    if any(isinstance(v, VA.StateVar) for v in card_vars) and not HAS_EXT:
        return None, 'GAP per-card state (StateVar)'
    tr.start_card(card_vars)
    try:
        impl = {'irVersion': 1, 'variables': [{'name': n, 'type': var_type(v)} for n, v in tr.vars.items()],
                'targets': tr.sel(targets) if targets is not None else None,
                'need': tr.cond(need) if need is not None else None,
                'abilities': [], 'reactions': []}
        for a, v in attrs.items():
            impl['abilities'].append(tr.nid({'ability': a, 'effect': tr.eff(v)}))
        for k, h in handlers:
            ev = next((n for n, spec in IR._EVENTS.items() if spec.result_type is h.result_type), None)
            if ev is None:
                raise Untranslatable(f'GAP reaction to {h.result_type.__name__} has no event block')
            tr.event = ev
            try:
                if h.function is not None:
                    try:
                        got = PYREACT.handler_reactions(tr, cls, h, ev)
                        if not got:   # (a handler that does nothing on every path was misread)
                            raise PYREACT.Unsupported('does nothing on every path')
                        impl['reactions'].extend(got)
                    except PYREACT.Unsupported as e:
                        raise Untranslatable('PYHANDLER ' + str(e)[:110])
                    except Untranslatable:
                        raise
                    except Exception as e:  # noqa  (the handler did something we can't follow)
                        raise Untranslatable('PYHANDLER crash ' + type(e).__name__ + ': ' + str(e)[:90])
                else:
                    cond = None if h.condition is True else tr.cond(h.condition)
                    impl['reactions'].append(tr.nid({'event': ev, 'condition': cond, 'effect': tr.eff(h.effect)}))
            finally:
                tr.event = None
        if AURAS and 'iter_modifiers' in own:
            try:
                impl['auras'] = AURAS.translate_modifiers(tr, cls, kind)
            except AURAS.Unsupported as e:
                raise Untranslatable('AURA ' + str(e)[:110])
            except Untranslatable:
                raise
            except Exception as e:  # noqa
                raise Untranslatable('AURA crash ' + type(e).__name__ + ': ' + str(e)[:90])
        if instead:
            impl['insteadOf'] = [tr.nid({'event': i.event, 'condition': tr.cond(i.condition) if i.condition is not None else None,
                                         'effect': tr.eff(i.effect)}) for i in instead]
        if getattr(cls, 'wz_blocks_slot', False):  # (wz_ir_ext 19b) monsters can't be played or summoned here
            impl['blocksSlot'] = True
        rules = {}   # (wz_ir_ext 27) wz_lends, wz_pays_program, wz_locks_cards, wz_from_hand
        if own.get('wz_lends'):
            rules['lends'] = {'affects': tr.pred(own['wz_lends'][0]), 'keywords': [k.name for k in IR.CardKeyword if k.value and k in own['wz_lends'][1]]}
        if own.get('wz_pays_program'):
            rules['paysProgram'] = own['wz_pays_program']
        if own.get('wz_locks_cards') is not None:
            rules['locksCards'] = tr.cond(own['wz_locks_cards'])
        if own.get('wz_from_hand'):
            rules['fromHand'] = True
        if own.get('wz_overheal'):   # (wz_ir_ext 28)
            rules['overheal'] = True
        if own.get('wz_no_turn_draw'):
            rules['noTurnDraw'] = True
        if rules:
            impl['wzRules'] = rules
        # scoped variables declared during translation are not card variables
        impl['variables'] = []
        for n_, v in tr.vars.items():
            if not any(v is cv for cv in card_vars):
                continue
            decl = {'name': n_, 'type': var_type(v)}
            if isinstance(v, VA.StateVar):
                decl['remember'] = True
                if v.default is VA._MISSING:
                    raise Untranslatable('GAP remembered variable without a starting value')
                decl['initial'] = v.default
                impl['variables'].append(decl)
                continue
            d = getattr(v, 'default', VA._MISSING)
            if d is not VA._MISSING:
                d = unlit(d)
                if not HAS_EXT or not ((decl['type'] == 'integer' and type(d) is int) or (decl['type'] == 'boolean' and type(d) is bool)):
                    raise Untranslatable('GAP variable starting value')
                decl['initial'] = d
            impl['variables'].append(decl)
    except Untranslatable as e:
        return None, str(e)
    except RecursionError:
        return None, 'too deep'
    return impl, None

# Boss Mode (1.10.0): a copy of the DC Editor's block extensions (dc-editor-test.user.js WZ_IR_EXT_PY), so
# cards made in the editor load in the card test. Imported only when there are editor cards. Keep it in step
# with the editor's copy (WZ_EXT_VERSION).
# Wizascript extensions to Deltacards' scripted block format (IR). Imported after Deltacards loads,
# in Pyodide (the editor test) and in the CPython tests. Proposals for upstream, not upstream yet.
#
#  1. action.kill credits the card (killer=SELF), as the engine's own .kill() helper does. Before this,
#     kills made with blocks had no killer, so "after this kills…" effects never saw them.
#  2. predicate.card_name {operator: eq|ne, name}: "the card's name is / isn't X" (TEMPLATE_NAME == X).
#  3. value.result_field {variable, field} and selector.result_entity {variable, field}: read a saved
#     action result (damage dealt, excess damage, killed, card drawn, monster summoned...).
#  4. effect.repeat {count: value, effect, indexVariable?}: "repeat N times" with a calculated N,
#     capped at the pack limit (max_iteration_count, 128) for safety.
#  5. Damage and healing events expose who caused them: live role 'source' (the card or player that
#     dealt the damage / healing) and the value field 'source_id' (safe to compare when there is none).
#  6. action.remove_enchantment takes an optional reason ('removed' or 'expired'), so "this enchantment
#     expires" (the engine's .expire_enchantment()) can be made with blocks.
from deltacards.scripted import ir as IR
from deltacards.scripted.ir import IRCompiler, ActionSpec
from deltacards.actions.standard import Kill
from deltacards.dsl.selectors import SELF
from deltacards.dsl.history import TEMPLATE_NAME
from deltacards.dsl.values import ClampValue
from deltacards.dsl.core import LiteralValue
from deltacards.engine.effects import For, StepResult

WZ_EXT_VERSION = 13  # (14 at item 20, below)

# 6. removing an enchantment can say why
from deltacards.actions.standard import RemoveEnchantment
IR._ACTIONS['action.remove_enchantment'] = ActionSpec(RemoveEnchantment, selectors=('target',),
                                                      choices=(('reason', ('removed', 'expired')),))

# 5. "who caused it" for damage / healing reactions
for _ev in ('entity_damaged', 'entity_healed'):
    IR._EVENTS[_ev].live_roles.setdefault('source', ('source_id',))
    IR._EVENTS[_ev].value_fields.setdefault('source_id', int)

# 1. kills credit the card
IR._ACTIONS['action.kill'] = ActionSpec(Kill, selectors=('target',), fixed=(('killer', SELF),))

RESULT_VALUE_FIELDS = ('amount', 'excess_damage', 'killed', 'success', 'card_id', 'monster_id', 'damage')
RESULT_ENTITY_FIELDS = ('target', 'monster', 'card')
NAME_OPERATORS = ('eq', 'ne')

_orig_predicate = IRCompiler._predicate
_orig_value = IRCompiler._value
_orig_selector = IRCompiler._selector
_orig_effect = IRCompiler._effect


def _result_var(self, raw, path, node_id):
    var = self._variable(raw.get('variable'), path=f'{path}.variable', node_id=node_id)
    if getattr(var, 'type', None) is not StepResult:
        self._fail('EXPECTED_RESULT_VARIABLE', 'This block reads a variable that stores an action result.',
                   path=f'{path}.variable', node_id=node_id)
    return var


def _predicate(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'predicate.card_name':
        _, node_id = self._node(raw, path=path, depth=depth)
        op, name = raw.get('operator'), raw.get('name')
        if op not in NAME_OPERATORS:
            self._fail('UNKNOWN_OPERATOR', f'Unknown name operator {op!r}.', path=f'{path}.operator', node_id=node_id)
        if type(name) is not str or not name.strip() or len(name) > 100:
            self._fail('INVALID_NAME', 'A card name must be 1-100 characters.', path=f'{path}.name', node_id=node_id)
        return (TEMPLATE_NAME == name) if op == 'eq' else (TEMPLATE_NAME != name)
    return _orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


def _value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.result_field':
        _, node_id = self._node(raw, path=path, depth=depth)
        var = _result_var(self, raw, path, node_id)
        field = raw.get('field')
        if field not in RESULT_VALUE_FIELDS:
            self._fail('UNKNOWN_RESULT_FIELD', f'Unknown result field {field!r}.', path=f'{path}.field', node_id=node_id)
        return getattr(var, field)
    return _orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.result_entity':
        _, node_id = self._node(raw, path=path, depth=depth)
        var = _result_var(self, raw, path, node_id)
        field = raw.get('field')
        if field not in RESULT_ENTITY_FIELDS:
            self._fail('UNKNOWN_RESULT_FIELD', f'Unknown result field {field!r}.', path=f'{path}.field', node_id=node_id)
        return getattr(var, field)
    return _orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


def _effect(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'effect.repeat':
        _, node_id = self._node(raw, path=path, depth=depth)
        count = self._value_input(raw, 'count', path=path, depth=depth, allow_target=allow_target)
        cap = self.validation.limits.max_iteration_count
        count = ClampValue(count, LiteralValue(0), LiteralValue(cap))
        index_name = raw.get('indexVariable')
        if index_name is None:
            effect = self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=allow_target)
            return For(count=count, effect=effect)
        with self._scoped_variable(index_name, int, path=f'{path}.indexVariable', node_id=node_id) as index_variable:
            effect = self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=allow_target)
        return For(count=count, effect=effect, index_var=index_variable)
    return _orig_effect(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._predicate = _predicate
IRCompiler._value = _value
IRCompiler._selector = _selector
IRCompiler._effect = _effect

# 5. variable declarations may have a starting value: {name, type, initial} with an integer (within the
#    pack's integer limit) or true/false. Python cards use Var(int, default=0); without this, a block
#    variable read before it's set stops the effect ("Var ... is not set").
_orig_compile_variables = IRCompiler._compile_variables


def _compile_variables(self, raw_variables, *args, **kwargs):
    out = _orig_compile_variables(self, raw_variables, *args, **kwargs)
    if type(raw_variables) is list:
        for index, raw in enumerate(raw_variables):
            if type(raw) is not dict or 'initial' not in raw:
                continue
            var = self.variables.get(raw.get('name'))
            init = raw['initial']
            vtype = raw.get('type')
            ok = (vtype == 'integer' and type(init) is int and abs(init) <= self.validation.limits.max_integer_magnitude) \
                or (vtype == 'boolean' and type(init) is bool)
            if var is None or not ok:
                self._fail('INVALID_INITIAL_VALUE', 'A starting value must be a number (for integer variables) or true/false.',
                           path=f'$.variables[{index}].initial')
            var.default = init
    return out


IRCompiler._compile_variables = _compile_variables


# 7. History: things that happened earlier this turn / last turn / this game (Deltacards' HistorySelector).
#    selector.history {event, scope: this_game|this_turn|last_turn_of, scopePlayer?, whoField?, who?}
#      -> the recorded results of that event (cards played, gold spent, monsters killed...), optionally only
#         those whose <whoField> (player, controller, target, killer...) is <who>. Usable with count/sum/
#         filter/exists like any selector.
#    value.history_field {field}       one detail of a recorded result, inside a filter (amount, reason...)
#    predicate.history_field {field, operator, value}  filter recorded results: "its amount >= 3"
#    value.text {text}                 a piece of text to compare with (a card name, a gold reason)
#    predicate.in_history {history, candidate, entry}  the candidate's <candidate> value appears as some
#                                      entry's <entry> value ("a card with the same name was played")
#    predicate.of_soul {soul}, predicate.another_soul_than {player}, predicate.combat_kill,
#    predicate.killed_by_monster       the matching Deltacards predicates.
from deltacards.dsl import history as _H
import operator as _op
from deltacards.dsl.core import ComparisonPredicate
_OPS = {'eq': _op.eq, 'ne': _op.ne, 'lt': _op.lt, 'le': _op.le, 'gt': _op.gt, 'ge': _op.ge}

HISTORY_SCOPES = ('this_game', 'this_turn', 'last_turn_of')
HISTORY_WHO = ('player', 'controller', 'killer_controller', 'turn_player', 'source', 'target', 'killer', 'attacker', 'defender')
HISTORY_FIELDS = ('amount', 'reason', 'soul_id', 'is_played', 'card_id', 'monster_id', 'template_name', 'cause',
                  'attacker_id', 'defender_id', 'has_need_condition', 'need_fulfilled')
_SIMPLE_HISTORY_PREDICATES = {'predicate.combat_kill': _H.IS_COMBAT_KILL, 'predicate.killed_by_monster': _H.KILLED_BY_MONSTER}

_h_orig_predicate = IRCompiler._predicate
_h_orig_value = IRCompiler._value
_h_orig_selector = IRCompiler._selector


def _opt_selector(self, raw, key, path, depth, allow_target):
    if raw.get(key) is None:
        return None
    return self._selector_input(raw, key, path=path, depth=depth, allow_target=allow_target)


def _h_selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.history':
        _, node_id = self._node(raw, path=path, depth=depth)
        spec = IR._EVENTS.get(raw.get('event'))
        if spec is None:
            self._fail('UNKNOWN_EVENT', f"Unknown event {raw.get('event')!r}.", path=f'{path}.event', node_id=node_id)
        scope = raw.get('scope', 'this_game')
        if scope not in HISTORY_SCOPES:
            self._fail('UNKNOWN_SCOPE', f'Unknown history scope {scope!r}.', path=f'{path}.scope', node_id=node_id)
        if scope == 'last_turn_of':
            sp = _opt_selector(self, raw, 'scopePlayer', path, depth, allow_target)
            if sp is None:
                self._fail('MISSING_INPUT', '"last turn of" needs a player.', path=f'{path}.scopePlayer', node_id=node_id)
            scope_obj = _H.LAST_TURN_OF(sp)
        else:
            scope_obj = _H.THIS_GAME if scope == 'this_game' else _H.THIS_TURN
        kwargs = {}
        who = _opt_selector(self, raw, 'who', path, depth, allow_target)
        if who is not None:
            field = raw.get('whoField')
            if field not in HISTORY_WHO:
                self._fail('UNKNOWN_FIELD', f'Unknown history filter {field!r}.', path=f'{path}.whoField', node_id=node_id)
            kwargs[field] = who
        return _H.HistorySelector(spec.result_type, scope=scope_obj, **kwargs)
    return _h_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


def _h_value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.history_field':
        _, node_id = self._node(raw, path=path, depth=depth)
        field = raw.get('field')
        if field not in HISTORY_FIELDS:
            self._fail('UNKNOWN_FIELD', f'Unknown history detail {field!r}.', path=f'{path}.field', node_id=node_id)
        return _H.HistoryAttrValue(field)
    if type(raw) is dict and raw.get('node') == 'value.text':
        _, node_id = self._node(raw, path=path, depth=depth)
        text = raw.get('text')
        if type(text) is not str or len(text) > 100:
            self._fail('INVALID_TEXT', 'Text must be at most 100 characters.', path=f'{path}.text', node_id=node_id)
        return LiteralValue(text)
    return _h_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _h_predicate(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node in _SIMPLE_HISTORY_PREDICATES:
        self._node(raw, path=path, depth=depth)
        return _SIMPLE_HISTORY_PREDICATES[node]
    if node == 'predicate.of_soul':
        self._node(raw, path=path, depth=depth)
        return _H.OfSoulPredicate(self._value_input(raw, 'soul', path=path, depth=depth, allow_target=allow_target))
    if node == 'predicate.another_soul_than':
        self._node(raw, path=path, depth=depth)
        return _H.AnotherSoulThanPredicate(self._selector_input(raw, 'player', path=path, depth=depth, allow_target=allow_target))
    if node == 'predicate.history_field':  # filter recorded results by one detail: "its amount >= 3"
        _, node_id = self._node(raw, path=path, depth=depth)
        field, op = raw.get('field'), raw.get('operator')
        if field not in HISTORY_FIELDS:
            self._fail('UNKNOWN_FIELD', f'Unknown history detail {field!r}.', path=f'{path}.field', node_id=node_id)
        if op not in _OPS:
            self._fail('UNKNOWN_OPERATOR', f'Unknown operator {op!r}.', path=f'{path}.operator', node_id=node_id)
        return ComparisonPredicate(_H.HistoryAttrValue(field), _OPS[op],
                                   self._value_input(raw, 'value', path=path, depth=depth, allow_target=allow_target))
    if node == 'predicate.in_history':
        self._node(raw, path=path, depth=depth)
        return _H.InHistoryPredicate(
            history=self._selector_input(raw, 'history', path=path, depth=depth, allow_target=allow_target),
            candidate_key=self._value_input(raw, 'candidate', path=path, depth=depth, allow_target=allow_target),
            history_key=self._value_input(raw, 'entry', path=path, depth=depth, allow_target=allow_target))
    return _h_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._selector = _h_selector
IRCompiler._value = _h_value
IRCompiler._predicate = _h_predicate


# 8. Plain-language conditions for reactions (each compiles to what the longer block form compiles to):
#    condition.event_is {role, operator: is|is_not, who: this|you|opponent}
#        "the attacker is this card"     -> EXISTS(<role> & SELF)   (snapshot role when there is one)
#    condition.event_side {role, side: yours|opponents}
#        "the monster is yours"          -> EXISTS(<role> & (controller == SELF.controller))
#    condition.event_kind {role, operator: is|is_not, kind: monster|spell|player}
#        "the defender is a monster"     -> EXISTS(<role> & IS_MONSTER)
#    condition.turn {whose: yours|opponents}
#        "it's your turn"                -> TURN_PLAYER.id == SELF.controller
from deltacards.dsl.aggregates import ExistsValue
from deltacards.dsl.core import BooleanValue, NotValue
from deltacards.dsl.selectors import YOU, OPPONENT, TURN_PLAYER, RESOLVE_ENTITY
from deltacards.dsl.values import SelectorAttrValue
from deltacards.dsl.events import EVENT

EVENT_WHO = {'this': SELF, 'you': YOU, 'opponent': OPPONENT}
from deltacards.dsl.selectors import ALL_PLAYERS
from deltacards.dsl.predicates import IS_MONSTER, IS_SPELL
EVENT_KINDS = {'monster': IS_MONSTER, 'spell': IS_SPELL, 'player': ALL_PLAYERS}
_s_orig_condition = IRCompiler._condition


def event_role_selector(spec, role):
    """The selector a plain-language condition uses for an event role: its snapshot (None -> nobody) when
    the event keeps one under its own name, else the live entity."""
    snap = spec.snapshot_roles.get(role)
    if snap and snap != 'history_subject':
        return EVENT.select(snap)
    path = spec.live_roles.get(role)
    if path is None:
        return None
    value = EVENT
    for name in path:
        value = getattr(value, name)
    return RESOLVE_ENTITY(value)


def event_role_live(spec, role):
    """The live entity of an event role (what Python's game.entity(res.<role>_id) gives), else its snapshot."""
    path = spec.live_roles.get(role)
    if path is None:
        return event_role_selector(spec, role)
    value = EVENT
    for name in path:
        value = getattr(value, name)
    return RESOLVE_ENTITY(value)


def _s_condition(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node in ('condition.event_is', 'condition.event_side'):
        _, node_id = self._node(raw, path=path, depth=depth)
        spec = self._event_spec(path=path, node_id=node_id)
        sel = event_role_selector(spec, raw.get('role'))
        if sel is None or raw.get('role') == 'subject':
            self._fail('UNKNOWN_EVENT_ROLE', f"This event has no {raw.get('role')!r}.", path=f'{path}.role', node_id=node_id)
        if node == 'condition.event_is':
            who = EVENT_WHO.get(raw.get('who'))
            if who is None or raw.get('operator') not in ('is', 'is_not'):
                self._fail('INVALID_CONDITION', 'Pick who and is / is not.', path=path, node_id=node_id)
            out = ExistsValue(sel & who)
            return out if raw['operator'] == 'is' else NotValue(BooleanValue(out))
        side = raw.get('side')
        if side not in ('yours', 'opponents'):
            self._fail('INVALID_CONDITION', 'Pick yours or the opponent\'s.', path=f'{path}.side', node_id=node_id)
        cmp = ComparisonPredicate(IR._CANDIDATE_VALUES['controller'][0], _op.eq if side == 'yours' else _op.ne,
                                  SelectorAttrValue(SELF, 'controller_id'))
        return ExistsValue(sel & cmp)
    if node == 'condition.event_kind':
        _, node_id = self._node(raw, path=path, depth=depth)
        spec = self._event_spec(path=path, node_id=node_id)
        sel = event_role_live(spec, raw.get('role'))
        kind = raw.get('kind')
        if sel is None or raw.get('role') == 'subject' or kind not in EVENT_KINDS or raw.get('operator') not in ('is', 'is_not'):
            self._fail('INVALID_CONDITION', 'Pick a role, is / is not, and monster / spell / player.', path=path, node_id=node_id)
        k = EVENT_KINDS[kind]
        out = ExistsValue(sel & k)
        return out if raw['operator'] == 'is' else NotValue(BooleanValue(out))
    if node == 'condition.turn':
        _, node_id = self._node(raw, path=path, depth=depth)
        whose = raw.get('whose')
        if whose not in ('yours', 'opponents'):
            self._fail('INVALID_CONDITION', 'Pick your turn or the opponent\'s.', path=f'{path}.whose', node_id=node_id)
        return ComparisonPredicate(SelectorAttrValue(TURN_PLAYER, 'id'), _op.eq if whose == 'yours' else _op.ne,
                                   SelectorAttrValue(SELF, 'controller_id'))
    return _s_orig_condition(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._condition = _s_condition


# 9. Auras: lasting, self-updating effects (the engine's IntModifier, which Python cards make in
#    iter_modifiers). implementation.auras = [ {
#      stat: attack | max_hp | cost | damage | heal      what changes ("damage" = damage taken)
#      op: add | set | at_most | threshold | prevent    add N / becomes N / at most N / only N or more / none
#      amount: value | null (not for prevent)           recalculated every time it's needed
#      affects: predicate                               which card / monster / player it applies to
#      from: predicate | null                           damage / heal only: who deals it
#      damageKind: any | combat | spell | ability | fatigue
#      condition: condition | null                      "only while …"
#      while: board | hand | active | always            when this card's aura is on (monster on the board…)
#      unique: bool                                     copies of this card don't stack it
#    } ]
#  The modifier is built by the scripted card's iter_modifiers, like a Python card's.
from deltacards.engine import modifiers as _M
from deltacards.scripted import runtime as _RT
from deltacards.scripted.runtime import CompiledProgram
from deltacards.model.enums import CardZone, DamageKind
from deltacards.actions.base import ActionContext, evaluate_expr
from deltacards.dsl.core import TargetingError
from dataclasses import dataclass, fields as _dc_fields

AURA_STATS = {'attack': _M.ModKind.ATTACK, 'max_hp': _M.ModKind.MAX_HP, 'cost': _M.ModKind.COST,
              'damage': _M.ModKind.DAMAGE, 'heal': _M.ModKind.HEAL}
AURA_LAYERS = {
    'attack': {'add': _M.StatLayer.ADD, 'set': _M.StatLayer.SET},
    'max_hp': {'add': _M.StatLayer.ADD, 'set': _M.StatLayer.SET},
    'cost': {'add': _M.CostLayer.ADD, 'set': _M.CostLayer.SET},
    'damage': {'add': _M.DamageLayer.ADD, 'at_most': _M.DamageLayer.CAP, 'threshold': _M.DamageLayer.THRESHOLD,
               'prevent': _M.DamageLayer.PREVENT},
    'heal': {'add': _M.HealLayer.ADD, 'prevent': _M.HealLayer.PREVENT},
}
AURA_WHILE = {'monster': ('board', 'hand'), 'spell': ('hand',), 'artifact': ('active',), 'enchantment': ('always',)}
AURA_KINDS = {'any': None, 'combat': DamageKind.COMBAT, 'spell': DamageKind.SPELL, 'ability': DamageKind.ABILITY,
              'fatigue': DamageKind.FATIGUE}


@dataclass(frozen=True, slots=True)
class CompiledAura:
    stat: str
    op: str
    amount: object
    affects: object
    source: object
    damage_kind: object
    condition: object
    while_: str
    unique: bool
    index: int
    attacker: object = None  # (17q) damage only: who the combat attacker must be


@dataclass(frozen=True, slots=True)
class WzCompiledProgram(CompiledProgram):
    auras: tuple = ()
    instead: tuple = ()  # (18a) replacement powers: ('dying' | 'overdrawing', condition or None, effect)
    blocks_slot: bool = False  # (19b) an enchantment whose slot can't take monsters


_a_orig_compile = IRCompiler.compile


def _compile_auras(self, raw_auras, path):
    if type(raw_auras) is not list or len(raw_auras) > 8:
        self._fail('INVALID_AURAS', 'auras must be a list of at most 8.', path=path)
    out = []
    kind = self.entity.kind
    for i, raw in enumerate(raw_auras):
        p = f'{path}[{i}]'
        if type(raw) is not dict:
            self._fail('INVALID_AURA', 'An aura must be an object.', path=p)
        stat, op, wh = raw.get('stat'), raw.get('op'), raw.get('while')
        if stat not in AURA_LAYERS:
            self._fail('INVALID_AURA', f'Unknown aura stat {stat!r}.', path=f'{p}.stat')
        if op not in AURA_LAYERS[stat]:
            self._fail('INVALID_AURA', f'"{op}" can\'t be used for {stat}.', path=f'{p}.op')
        if wh not in AURA_WHILE.get(kind, ()):
            self._fail('INVALID_AURA', f'This kind of card can\'t have an aura "while {wh}".', path=f'{p}.while')
        dk = raw.get('damageKind', 'any')
        if dk not in AURA_KINDS or (dk != 'any' and stat != 'damage'):
            self._fail('INVALID_AURA', f'Unknown damage kind {dk!r}.', path=f'{p}.damageKind')
        amount = None
        if op != 'prevent':
            amount = self._value(raw.get('amount'), path=f'{p}.amount', depth=1, allow_target=False)
        affects = self._predicate(raw.get('affects'), path=f'{p}.affects', depth=1, allow_target=False)
        source = None
        if raw.get('from') is not None:
            if stat not in ('damage', 'heal'):
                self._fail('INVALID_AURA', '"from" is only for damage and healing.', path=f'{p}.from')
            source = self._predicate(raw['from'], path=f'{p}.from', depth=1, allow_target=False)
        cond = None
        if raw.get('condition') is not None:
            cond = self._condition(raw['condition'], path=f'{p}.condition', depth=1, allow_target=False)
        attacker = None
        if raw.get('attacker') is not None:
            if stat != 'damage':
                self._fail('INVALID_AURA', '"attacker" is only for damage.', path=f'{p}.attacker')
            attacker = self._predicate(raw['attacker'], path=f'{p}.attacker', depth=1, allow_target=False)
        out.append(CompiledAura(stat, op, amount, affects, source, AURA_KINDS[dk], cond, wh, bool(raw.get('unique')), i, attacker))
    return tuple(out)


def _a_compile(self):
    prog = _a_orig_compile(self)
    raw = self.entity.implementation
    if prog is None or type(raw) is not dict or not raw.get('auras'):
        return prog
    try:
        auras = _compile_auras(self, raw['auras'], f'{self.entity.path}.implementation.auras')
    except _CompileAbort:
        return None
    return WzCompiledProgram(**{f.name: getattr(prog, f.name) for f in _dc_fields(CompiledProgram)}, auras=auras)


IRCompiler.compile = _a_compile


def _aura_modifiers(auras, key_base):
    busy = set()  # an aura reading a stat it changes would ask itself again: it doesn't apply then

    def iter_modifiers(self, game):
        for a in auras:
            if a.while_ == 'board' and self.zone is not CardZone.BOARD:
                continue
            if a.while_ == 'hand' and self.zone is not CardZone.HAND:
                continue
            if a.while_ == 'active' and not getattr(self, 'active', True):
                continue
            yield _make_modifier(self, game, a, key_base, busy)

    return iter_modifiers


def _make_modifier(entity, game, a, key_base, busy):
    tag = (entity.id, a.index)

    def subject(q):
        return q.card if a.stat == 'cost' else q.monster if a.stat in ('attack', 'max_hp') else q.target

    def applies(q):
        if tag in busy:
            return False
        busy.add(tag)
        try:
            ctx = ActionContext(game=game, source=entity)
            if a.damage_kind is not None and q.kind is not a.damage_kind:
                return False
            if not a.affects.test(subject(q), ctx=ctx):
                return False
            if a.source is not None:
                src = getattr(q, 'source', None)
                if src is None or not a.source.test(src, ctx=ctx):
                    return False
            if a.attacker is not None:
                att = getattr(q, 'combat_attacker', None)
                if att is None or not a.attacker.test(att, ctx=ctx):
                    return False
            if a.condition is not None and not bool(evaluate_expr(a.condition, ctx=ctx)):
                return False
            return True
        except TargetingError:
            return False
        finally:
            busy.discard(tag)

    def apply(value, q):
        if a.op == 'prevent':
            return 0
        ctx = ActionContext(game=game, source=entity)
        n = a.amount.eval(ctx=ctx)
        if a.op == 'add':
            return value + n
        if a.op == 'set':
            return n
        if a.op == 'at_most':
            return min(value, n)
        return value if value >= n else 0  # threshold

    return _M.IntModifier(kind=AURA_STATS[a.stat], layer=AURA_LAYERS[a.stat][a.op], source=entity,
                          description=f'aura {a.index}', applies=applies, apply=apply,
                          unique=a.unique, key=f'{key_base}:aura{a.index}' if a.unique else None)


_a_orig_make = _RT.make_scripted_type


def _a_make_scripted_type(base, definition, *, attributes=None):
    cls = _a_orig_make(base, definition, attributes=attributes)
    auras = getattr(definition.program, 'auras', ())
    if auras:
        cls.iter_modifiers = _aura_modifiers(auras, definition.content_id)
    return cls


_RT.make_scripted_type = _a_make_scripted_type
import deltacards.scripted.builder as _BLD  # noqa: E402
_BLD.make_scripted_type = _a_make_scripted_type


# 10. predicate.in_selector {selector}: "is one of [selector]" (e.g. a monster adjacent to this, a card in
#     either hand). Tests the candidate's id against the selector's cards.
from deltacards.dsl.core import Predicate as _Pred


@dataclass(frozen=True, slots=True, eq=False)
class InSelectorPredicate(_Pred):
    selector: object

    def test(self, entity, ctx, **kwargs):
        eid = getattr(entity, 'id', None)
        return eid is not None and any(getattr(x, 'id', None) == eid for x in self.selector.eval(ctx=ctx))

    def __repr__(self):
        return f'IN({self.selector!r})'


_i_orig_predicate = IRCompiler._predicate


def _i_predicate(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'predicate.in_selector':
        self._node(raw, path=path, depth=depth)
        return InSelectorPredicate(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target))
    return _i_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._predicate = _i_predicate


# 11. Plain-language card checks (compile to exactly what the longer forms do):
#     predicate.is_this              "is this card"          ID == SELF.id
#     predicate.side {side}          "is yours / the opponent's"   controller ==/!= SELF.controller
_c_orig_predicate = IRCompiler._predicate


def _c_predicate(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'predicate.is_this':
        self._node(raw, path=path, depth=depth)
        return ComparisonPredicate(IR._CANDIDATE_VALUES['id'][0], _op.eq, SelectorAttrValue(SELF, 'id'))
    if node == 'predicate.side':
        _, node_id = self._node(raw, path=path, depth=depth)
        side = raw.get('side')
        if side not in ('yours', 'opponents'):
            self._fail('INVALID_SIDE', 'Pick yours or the opponent\'s.', path=f'{path}.side', node_id=node_id)
        return ComparisonPredicate(IR._CANDIDATE_VALUES['controller'][0], _op.eq if side == 'yours' else _op.ne,
                                   SelectorAttrValue(SELF, 'controller_id'))
    return _c_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._predicate = _c_predicate


# 12. Variables, Scratch style.
#   a. Variable declarations may say {"remember": true}: the card keeps the value between turns and
#      effects (Deltacards' StateVar, stored on the card), e.g. "once per turn", "the Cake this made".
#      Remembered variables are integer or boolean; their starting value may also be null.
#      Setting one (action.set_variable) stores it on the card (SetEntityState).
#   b. selector.result_entity fields add card_id / monster_id / target_id (the live card by id, as Python's
#      Buff(target=draw_result.card_id) does); value.result_attribute {variable, field, attribute}: a stat of a
#      card in a saved result ("the cost of the monster it killed").
#   c. selector.by_id {value}: the card whose id is the value ("the card I remembered").
from deltacards.dsl.vars import StateVar as _StateVar, _MISSING as _VMISSING, VarAttrValue as _VarAttr
from deltacards.actions.standard import SetVar as _SetVar, SetEntityState as _SetEntityState
from deltacards.engine.effects import Atomic as _Atomic

RESULT_ENTITY_FIELDS = RESULT_ENTITY_FIELDS + ('card_id', 'monster_id', 'target_id')
RESULT_ATTRIBUTES = ('cost', 'attack', 'hp', 'max_hp', 'id', 'controller_id', 'template_id', 'pos', 'rarity')


class RememberedVar(_StateVar):
    """A block variable the card remembers (a StateVar that also knows its type, like Var)."""
    __slots__ = ('type', '_orig')

    def __init__(self, type_, default=_VMISSING):
        _StateVar.__init__(self, default=default)
        self.type = type_
        self.owner = None


_v_prev_compile_variables = IRCompiler._compile_variables


def _v_compile_variables(self, raw_variables, *args, **kwargs):
    # declare remembered ones as ordinary first (name/type checks), then swap in a RememberedVar
    clean = []
    remembered = {}
    if type(raw_variables) is list:
        for i, raw in enumerate(raw_variables):
            if type(raw) is dict and raw.get('remember'):
                if raw.get('type') not in ('integer', 'boolean'):
                    self._fail('INVALID_VARIABLE_TYPE', 'Only number and true/false variables can be remembered.',
                               path=f'$.variables[{i}].type')
                remembered[raw.get('name')] = (i, raw)
                raw = {k: v for k, v in raw.items() if k not in ('remember', 'initial')}
            clean.append(raw)
    out = _v_prev_compile_variables(self, clean if type(raw_variables) is list else raw_variables, *args, **kwargs)
    for name, (i, raw) in remembered.items():
        t = int if raw.get('type') == 'integer' else bool
        init = raw.get('initial', None)  # no starting value: empty (None), as the editor writes it
        ok = init is None or (t is int and type(init) is int and abs(init) <= self.validation.limits.max_integer_magnitude) \
            or (t is bool and type(init) is bool)
        if not ok:
            self._fail('INVALID_INITIAL_VALUE', 'A starting value must match the variable type (or be empty).',
                       path=f'$.variables[{i}].initial')
        rv = RememberedVar(t, default=init)
        rv.name = f'_scripted_state_{i}'
        self.variables[name] = rv
    return out


IRCompiler._compile_variables = _v_compile_variables

_v_orig_effect = IRCompiler._effect


def _v_effect(self, raw, *, path, depth, allow_target):
    out = _v_orig_effect(self, raw, path=path, depth=depth, allow_target=allow_target)
    act = out.action if isinstance(out, _Atomic) else out
    if isinstance(act, _SetVar) and isinstance(act._exprs.get('var'), RememberedVar):
        return _SetEntityState(state_var=act._exprs['var'], value=act._exprs['value'])
    return out


IRCompiler._effect = _v_effect

_v_orig_value = IRCompiler._value
_v_orig_selector = IRCompiler._selector


def _v_value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.result_attribute':
        _, node_id = self._node(raw, path=path, depth=depth)
        var = _result_var(self, raw, path, node_id)
        field, attr = raw.get('field'), raw.get('attribute')
        if field not in ('target', 'monster', 'card'):
            self._fail('UNKNOWN_RESULT_FIELD', f'Unknown result field {field!r}.', path=f'{path}.field', node_id=node_id)
        if attr not in RESULT_ATTRIBUTES:
            self._fail('UNKNOWN_ATTRIBUTE', f'Unknown attribute {attr!r}.', path=f'{path}.attribute', node_id=node_id)
        return _VarAttr(_VarAttr(var, field), attr)
    return _v_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _v_selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.by_id':
        self._node(raw, path=path, depth=depth)
        return RESOLVE_ENTITY(self._value_input(raw, 'value', path=path, depth=depth, allow_target=allow_target))
    if type(raw) is dict and raw.get('node') == 'selector.result_entity' and raw.get('field') in ('card_id', 'monster_id', 'target_id'):
        _, node_id = self._node(raw, path=path, depth=depth)
        var = _result_var(self, raw, path, node_id)
        return getattr(var, raw['field'])
    return _v_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._value = _v_value
IRCompiler._selector = _v_selector

_v_orig_variable = IRCompiler._variable


def _v_variable(self, raw, *, path, node_id, expected_type=None):
    # a remembered variable reads like a number / true-false variable
    v = self.variables.get(raw) if type(raw) is str else None
    if isinstance(v, RememberedVar) and expected_type is not None and expected_type is not RememberedVar:
        return _v_orig_variable(self, raw, path=path, node_id=node_id, expected_type=None)
    return _v_orig_variable(self, raw, path=path, node_id=node_id, expected_type=expected_type)


IRCompiler._variable = _v_variable


# 13. Engine features the block format left out (each is a plain argument the engine already has):
#   a. Powers on more kinds, matching what the engine's own Python cards use: spells may have Delay and
#      Bullseye, monsters Game start, artifacts Shock and Support. (Abilities are generic in the engine:
#      a spell's "Delay" is scheduled by its Magic with action.schedule_delay, like a monster's.)
#   b. action.move takes pos "top" | "bottom" (top / bottom of the deck), or index: value (put it in the
#      deck with that many cards above it). Without either, a card moved to a deck goes to a random place.
#   c. action.summon takes attack / hp values: the monster is summoned with those base stats.
#   d. action.buff takes min_cost / min_attack / min_hp: the stat doesn't go below that ("at least 1 HP").
#   e. action.spend_gold takes allow_partial (true/false): spend as much as the player has, up to amount.
from deltacards.model.enums import Ability as _Ab
from deltacards.actions.standard import Move as _Move, Summon as _Summon, Buff as _Buff, SpendGold as _SpendGold
from deltacards.model.enums import CardZone as _CardZone

_MORE_ABILITIES = {'spell': (_Ab.DELAY, _Ab.BULLSEYE), 'monster': (_Ab.GAME_START,),
                   'artifact': (_Ab.SHOCK, _Ab.SUPPORT)}
for _k, _abs in _MORE_ABILITIES.items():
    IR._ALLOWED_ABILITIES[_k] = frozenset(IR._ALLOWED_ABILITIES[_k] | set(_abs))

IR._ACTIONS['action.summon'] = ActionSpec(_Summon, selectors=('card', 'controller'), values=('pos', 'attack', 'hp'))
IR._ACTIONS['action.buff'] = ActionSpec(_Buff, selectors=('target',),
                                        values=('cost', 'attack', 'hp', 'min_cost', 'min_attack', 'min_hp'))
IR._ACTIONS['action.spend_gold'] = ActionSpec(_SpendGold, selectors=('player',), values=('amount', 'allow_partial'))
IR._ACTIONS['action.move'] = ActionSpec(_Move, selectors=('target', 'controller'), enums=(('zone', _CardZone),),
                                        choices=(('pos', ('top', 'bottom')),))
MOVE_POSITIONS = ('top', 'bottom')

_m_orig_action = IRCompiler._action


def _m_action(self, node, raw, *, path, depth, node_id, allow_target):
    if node == 'action.move' and 'index' in raw:
        if 'pos' in raw:
            self._fail('INVALID_ACTION_ARGUMENT', 'Give either pos (top / bottom) or index, not both.',
                       path=f'{path}.index', node_id=node_id)
        index = self._value(raw['index'], path=f'{path}.index', depth=depth + 1, allow_target=allow_target)
        rest = {k: v for k, v in raw.items() if k != 'index'}
        act = _m_orig_action(self, node, rest, path=path, depth=depth, node_id=node_id, allow_target=allow_target)
        kw = {k: act._exprs[k] for k in ('target', 'zone', 'controller') if k in act._exprs}
        return _Move(**kw, pos=index)
    return _m_orig_action(self, node, raw, path=path, depth=depth, node_id=node_id, allow_target=allow_target)


IRCompiler._action = _m_action


# 14. Small readers the engine's cards use (each reads something the engine already keeps):
#   a. Candidate base stats for filters / compares: predicate.attribute_compare and value.candidate_attribute
#      accept baseCost / baseAttack / baseHp (BASE_COST...: the card's printed stat, before buffs).
#   b. value.attribute accepts hasAttacked, isGenerated, active (true / false) and templateName (text):
#      "this has attacked this turn", "this was generated", "the artifact is active", "its card name".
#   c. value.is_dead {selector}: true once the selected monster has died this game (X.dead).
#   d. attack_resolved exposes attacker_id, attacker_excess_damage and defender_excess_damage;
#      attack_declared exposes attacker_id ("the excess damage this dealt", "the attacker is this").
from deltacards.dsl.values import BASE_COST as _BC, BASE_ATTACK as _BA, BASE_HP as _BH, SelectorDeadValue as _Dead

IR._CANDIDATE_VALUES.update({'baseCost': (_BC, int), 'baseAttack': (_BA, int), 'baseHp': (_BH, int)})
IR._SELECTOR_ATTRIBUTES.update({'hasAttacked': ('has_attacked', bool), 'isGenerated': ('is_generated', bool),
                                'active': ('active', bool), 'templateName': ('template_name', str)})
IR._EVENTS['attack_resolved'].value_fields.update({'attacker_id': int, 'attacker_excess_damage': int,
                                                   'defender_excess_damage': int})
IR._EVENTS['attack_declared'].value_fields.setdefault('attacker_id', int)

_d_orig_value = IRCompiler._value
_d_orig_infer = IRCompiler._inferred_value_type


def _d_value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.is_dead':
        self._node(raw, path=path, depth=depth)
        return _Dead(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target))
    return _d_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _d_infer(self, raw):
    if type(raw) is dict and raw.get('node') == 'value.is_dead':
        return bool
    return _d_orig_infer(self, raw)


IRCompiler._value = _d_value
IRCompiler._inferred_value_type = _d_infer


# 15. Quests. An artifact definition may say {"questGoal": 1..999, "overlay": image | null}: the artifact is
#     then a quest (Deltacards' QuestArtifact), like the engine's Doki-Meter / The Dragon:
#       - progress is its counter (the existing counter blocks); its goal reads as "quest goal";
#       - UC shows it as a quest meter: the picture as the icon, the overlay over the progress bar;
#       - overlay null = Deltacards' default (the artifact's own picture);
#       - quests are always given by cards, so their rarity must be TOKEN.
import dataclasses as _dcs
from deltacards.scripted import validation as _VAL
from deltacards.model.artifacts import QuestArtifact as _QuestArtifact
from deltacards.scripted.runtime import ScriptedArtifact as _ScriptedArtifact, ScriptedDefinition as _SDef

QUEST_GOAL_MAX = 999  # was 99; Roots Prophecy's goal is 110 since Mid Season 125 (Deltacards' counter limit is 999)


class ScriptedQuestArtifact(_ScriptedArtifact, _QuestArtifact):
    __slots__ = ()


_q_orig_parse_definition = _VAL._parse_definition


def _q_parse_definition(raw, kind, *, limits, base):
    out = _q_orig_parse_definition(raw, kind, limits=limits, base=base)
    if kind == 'artifact' and type(raw) is dict and raw.get('questGoal') is not None:
        out['questGoal'] = _VAL._integer(raw['questGoal'], name='questGoal', minimum=1, maximum=QUEST_GOAL_MAX)
        out['overlay'] = _VAL._image(raw.get('overlay'))
        if out.get('rarity') != 'TOKEN':
            raise ValueError('A quest is given by cards, so its rarity must be TOKEN.')
    return out


_VAL._parse_definition = _q_parse_definition

_q_orig_build_artifact = _BLD._build_artifact_registration


def _q_build_artifact(entity, assigned_id, program):
    reg = _q_orig_build_artifact(entity, assigned_id, program)
    d = entity.definition
    if d.get('questGoal') is None:
        return reg
    from deltacards.model.artifacts import ArtifactRarity as _AR
    impl = _BLD.make_scripted_type(
        ScriptedQuestArtifact,
        _SDef(content_id=entity.content_id, kind=entity.kind, program=program),
        attributes={'definition_id': assigned_id, 'name': d['name'], 'rarity': _AR[d['rarity']],
                    'initial_counter': d['initialCounter'], 'quest_goal': d['questGoal']})
    pres = reg.presentation
    if d.get('overlay') is not None:
        pres = _dcs.replace(pres, overlay=_BLD._scripted_image(d['overlay']))
    return _dcs.replace(reg, implementation=impl, presentation=pres)


_BLD._build_artifact_registration = _q_build_artifact

# 15b. The quest's own meter picture reaches the page: views of a quest whose overlay is an uploaded picture also
#      carry 'overlayClientAssetId', so the page can show that picture as /images/artifacts/overlays/<image>.png
#      (the bridge's asset replacement, as it does for 'clientAssetId'; a proposal for rashidsh's bridge).
from deltacards.content import frontend as _FE
from deltacards.content.registry import ClientImage as _ClientImage


def _overlay_asset(presentation_registry, artifact_id):
    try:
        p = presentation_registry.presentation('artifact', artifact_id)
    except Exception:  # noqa: BLE001
        return None
    ov = getattr(p, 'overlay', None) if p is not None else None
    return ov.asset_id if isinstance(ov, _ClientImage) else None


_q_orig_view = _FE.custom_artifact_view


def _q_view(artifact_id, artifact_type, presentation):
    out = _q_orig_view(artifact_id, artifact_type, presentation)
    asset = _overlay_asset(presentation, artifact_id) if out.get('artifactType') == 1 else None
    if asset:
        out['overlayClientAssetId'] = asset
    return out


_FE.custom_artifact_view = _q_view
try:
    from deltacards.app.websocket import serializers as _SER
    _q_orig_aview = _SER.ViewSerializer.artifact_view

    def _q_aview(self, artifact):
        out = _q_orig_aview(self, artifact)
        asset = _overlay_asset(self.game.content.presentation, artifact.definition_id) if out.get('artifactType') == 1 else None
        if asset:
            out['overlayClientAssetId'] = asset
        return out

    _SER.ViewSerializer.artifact_view = _q_aview
except Exception:  # noqa: BLE001  (the websocket app isn't loaded everywhere)
    pass


# 16. More engine pieces the block format left out:
#   a. action.spend_gold takes reason 'effect' (default) or 'program' (a Program cost, which history and
#      "gold spent on Program" checks tell apart).
#   b. selector.as_templates {selector, distinct}: the base cards of the selected cards (AS_TEMPLATES), e.g. to make
#      fresh copies of "the monsters you played"; distinct = each card once.
#      selector.as_cards {selector}: the live cards behind recorded or remembered ones (AS_CARDS).
from deltacards.dsl.transforms import AS_TEMPLATES as _AS_TEMPLATES, AS_CARDS as _AS_CARDS

IR._ACTIONS['action.spend_gold'] = ActionSpec(_SpendGold, selectors=('player',), values=('amount', 'allow_partial'),
                                              choices=(('reason', ('effect', 'program')),))

_t_orig_selector = IRCompiler._selector


def _t_selector(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'selector.as_templates':
        _, node_id = self._node(raw, path=path, depth=depth)
        distinct = raw.get('distinct', False)
        if type(distinct) is not bool:
            self._fail('INVALID_FIELD', 'distinct must be true or false.', path=f'{path}.distinct', node_id=node_id)
        return self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target) >> _AS_TEMPLATES(distinct=distinct)
    if node == 'selector.as_cards':
        self._node(raw, path=path, depth=depth)
        return self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target) >> _AS_CARDS()
    return _t_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._selector = _t_selector


# 17. More blocks for the cards that didn't convert (block-gaps.md groups 1-3):
#   a. selector.weighted_random {selector, weights: [int | value]}: one of the selected, by weight (WEIGHTED_RANDOM).
#   b. selector.generate_n {selector, controller, count: value}: generate a calculated number of cards.
#   c. value.random_range {start, stop}: a random whole number from start up to (not including) stop
#      (RANGE(start, stop) >> RANDOM(1)), e.g. a random place in the deck.
#   d. value.nothing: "none", to compare with (a card with no soul: CARD_SOUL != none).
#   e. selector.copy_for {selector, controller, exact}: copies that go to <controller> (COPY(controller=…)).
#   f. selector.history takes ability ('none' or an ability: only that ability's triggers) and a second filter
#      who2Field ('none' or a field) + who2 (more than one "whose" filter at once).
#   g. effect.add_to_hand_or_deck {target}: to the owner's hand, or deck when the hand is full.
#   h. selector.index0 {selector, index}: the selected card at a calculated place, counting from 0.
#   i. selector.starting_deck {player}: the base cards of the player's starting deck.
#   j. value.result_total {variable, field}: a saved damage result summed over every target: amount, excess_damage,
#      or killed (how many it killed).
#   k. value.killing_blow {field}: the hit that killed this card (its excess damage / amount).
#   l. value.card_detail {selector, detail}: printedCost | printedAttack | printedHp (the card as printed),
#      bonusAttack | bonusHp (what buffs added), soul (the card's soul name or none). With no card selected: 0 (soul: none).
#   m. effect.random_one {effects: [effect]}: do one of these at random.
#   n. effect.once_per_turn {variable, effect}: do it at most once per turn (a "remember" variable keeps
#      the turn; Deltacards' OncePerTurn).
#   o. effect.while {condition, effect}: repeat while the condition holds, at most 128 rounds.
#   p. value.math accepts operator ceil_divide (rounded up).
#   q. Auras on damage take attacker: predicate ("while this is attacking": the combat attacker is this).
#   r. predicate.new_tribe {selector}: the card has a tribe (not "every tribe") that none of the selected have.
#   s. predicate.is_this_event: a history entry is the very result this reaction is reacting to (to leave it out).
from deltacards.dsl import transforms as _TR
from deltacards.dsl.selectors import RANGE as _RANGE
from deltacards.dsl.macros import AddToHandOrDeck as _AddToHandOrDeck, OncePerTurn as _OncePerTurn
from deltacards.dsl.core import ValueExpr as _VE, TargetSelector as _TS, BinaryValue as _BV
from deltacards.engine.effects import While as _While, EffectBase as _EB, EffectResult as _ER, EffectStep as _ES, effectify as _effectify
from deltacards.model.enums import Ability as _Ability
WZ_WHILE_CAP = 128


@dataclass(frozen=True, slots=True, eq=False)
class CappedWhile(_While):
    """While, but at most WZ_WHILE_CAP rounds (a block card can't loop forever)."""
    cap: int = WZ_WHILE_CAP

    def __call__(self, *, ctx, **kwargs):
        successes, results, n = [], [], 0
        while n < self.cap and bool(evaluate_expr(self.cond, ctx=ctx, **kwargs)):
            n += 1
            res = yield from self.effect(ctx=ctx, **kwargs)
            successes.append(bool(res.success))
            results.extend(res.results)
        return _ER(success=(all(successes) if successes else True), results=tuple(results))


@dataclass(frozen=True, slots=True, eq=False)
class RandomOne(_EB):
    effects: tuple

    def __post_init__(self):
        object.__setattr__(self, 'effects', tuple(_effectify(e) for e in self.effects))

    def __call__(self, *, ctx, **kwargs):
        effect = ctx.game.rng.choice(self.effects)
        res = yield from effect(ctx=ctx, **kwargs)
        return _ER(success=res.success, results=tuple(res.results))


@dataclass(frozen=True, slots=True, eq=False)
class StartingDeckSelector(_TS):
    player: object

    def eval(self, ctx, **kwargs):
        cards = ctx.game.content.cards
        out = []
        for p in self.player.eval(ctx=ctx, **kwargs):
            for tid in getattr(p, 'starting_deck_card_ids', ()):
                out.append(cards.get(tid))
        return out

    def __repr__(self):
        return f'STARTING_DECK({self.player!r})'


@dataclass(frozen=True, slots=True, eq=False)
class ResultTotalValue(_VE):
    var: object
    field: str

    def eval(self, ctx, entity=None, **kwargs):
        from deltacards.actions.results import EntityDamagedResult
        res = self.var.eval(ctx=ctx, entity=entity, **kwargs)
        return sum(int(getattr(r, self.field) or 0) for r in getattr(res, 'results', ()) if isinstance(r, EntityDamagedResult))

    def __repr__(self):
        return f'TOTAL({self.var!r}.{self.field})'


@dataclass(frozen=True, slots=True, eq=False)
class KillingBlowValue(_VE):
    field: str

    def eval(self, ctx, entity=None, **kwargs):
        from deltacards.actions.results import EntityDamagedResult
        me = ctx.source
        for r in reversed(ctx.game.log):
            if isinstance(r, EntityDamagedResult) and r.target_id == getattr(me, 'id', None) and r.killed:
                return getattr(r, self.field)
        return 0

    def __repr__(self):
        return f'KILLING_BLOW.{self.field}'


RESULT_TOTAL_FIELDS = ('amount', 'excess_damage', 'killed')  # over the damage dealt; killed = how many it killed
CARD_DETAILS = ('printedCost', 'printedAttack', 'printedHp', 'bonusAttack', 'bonusHp', 'soul')


@dataclass(frozen=True, slots=True, eq=False)
class CardDetailValue(_VE):
    selector: object
    detail: str

    def eval(self, ctx, entity=None, **kwargs):
        cards = self.selector.eval(ctx=ctx, **kwargs)  # (like SelectorAttrValue: the candidate is not passed on)
        if not cards:  # nothing selected (e.g. the played card has already left): no soul, numbers are 0
            return None if self.detail == 'soul' else 0
        c = cards[0]
        t = getattr(c, 'template', c)
        d = self.detail
        if d == 'printedCost':
            return t.cost
        if d == 'printedAttack':
            return getattr(t, 'attack', None)
        if d == 'printedHp':
            return getattr(t, 'hp', None)
        if d == 'bonusAttack':
            return c.buffs.attack
        if d == 'bonusHp':
            return c.buffs.max_hp
        if d == 'soul':
            return getattr(t, 'soul_id', None)
        return None

    def __repr__(self):
        return f'{self.selector!r}.{self.detail}'


_q17_orig_selector = IRCompiler._selector
_q17_orig_value = IRCompiler._value
_q17_orig_effect = IRCompiler._effect


def _q17_selector(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'selector.weighted_random':
        _, node_id = self._node(raw, path=path, depth=depth)
        ws = raw.get('weights')
        if type(ws) is not list or not 1 <= len(ws) <= 16:
            self._fail('INVALID_WEIGHTS', 'Give 1 to 16 weights.', path=f'{path}.weights', node_id=node_id)
        sel = self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target)
        weights = tuple(LiteralValue(w) if type(w) is int and 0 <= w <= 10000 else
                        self._value(w, path=f'{path}.weights[{i}]', depth=depth + 1, allow_target=allow_target) for i, w in enumerate(ws))
        return sel >> _TR.WeightedRandomTransform(weights=weights)
    if node == 'selector.generate_n':
        self._node(raw, path=path, depth=depth)
        sel = self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target)
        ctl = self._selector_input(raw, 'controller', path=path, depth=depth, allow_target=allow_target)
        count = self._value_input(raw, 'count', path=path, depth=depth, allow_target=allow_target)
        return _TR.GENERATE_CARD(sel, controller=ctl, count=count)
    if node == 'selector.copy_for':
        _, node_id = self._node(raw, path=path, depth=depth)
        exact = raw.get('exact', False)
        if type(exact) is not bool:
            self._fail('INVALID_FIELD', 'exact must be true or false.', path=f'{path}.exact', node_id=node_id)
        sel = self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target)
        ctl = self._selector_input(raw, 'controller', path=path, depth=depth, allow_target=allow_target)
        return sel >> _TR.CopyTransform(exact=exact, controller=ctl, creator=SELF)
    if node == 'selector.index0':
        self._node(raw, path=path, depth=depth)
        sel = self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target)
        return sel[self._value_input(raw, 'index', path=path, depth=depth, allow_target=allow_target)]
    if node == 'selector.starting_deck':
        self._node(raw, path=path, depth=depth)
        return StartingDeckSelector(self._selector_input(raw, 'player', path=path, depth=depth, allow_target=allow_target))
    if node == 'selector.history' and any(k in raw for k in ('ability', 'who2Field', 'who2')):
        _, node_id = self._node(dict(raw, node='selector.history'), path=path, depth=depth)
        base = {k: v for k, v in raw.items() if k not in ('ability', 'who2Field', 'who2')}
        h = _q17_orig_selector(self, base, path=path, depth=depth, allow_target=allow_target)
        extra = {}
        ability = raw.get('ability', 'none')
        if ability not in (None, 'none'):
            try:
                extra['ability'] = _Ability(ability)
            except ValueError:
                self._fail('UNKNOWN_ABILITY', f'Unknown ability {ability!r}.', path=f'{path}.ability', node_id=node_id)
        fld = raw.get('who2Field', 'none')
        if fld not in (None, 'none'):
            if fld not in HISTORY_WHO or getattr(h, fld) is not None:
                self._fail('UNKNOWN_FIELD', f'Bad second history filter {fld!r}.', path=f'{path}.who2Field', node_id=node_id)
            if raw.get('who2') is None:
                self._fail('MISSING_INPUT', 'The second filter needs who.', path=f'{path}.who2', node_id=node_id)
            extra[fld] = self._selector(raw['who2'], path=f'{path}.who2', depth=depth + 1, allow_target=allow_target)
        return _dcs.replace(h, **extra) if extra else h
    return _q17_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


def _q17_value(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'value.random_range':
        self._node(raw, path=path, depth=depth)
        a = self._value_input(raw, 'start', path=path, depth=depth, allow_target=allow_target)
        b = self._value_input(raw, 'stop', path=path, depth=depth, allow_target=allow_target)
        return _RANGE(a, b) >> _TR.RandomTransform(n=LiteralValue(1))
    if node == 'value.nothing':
        self._node(raw, path=path, depth=depth)
        return LiteralValue(None)
    if node == 'value.result_total':
        _, node_id = self._node(raw, path=path, depth=depth)
        var = _result_var(self, raw, path, node_id)
        field = raw.get('field')
        if field not in RESULT_TOTAL_FIELDS:
            self._fail('UNKNOWN_RESULT_FIELD', f'Unknown total {field!r}.', path=f'{path}.field', node_id=node_id)
        return ResultTotalValue(var, field)
    if node == 'value.killing_blow':
        _, node_id = self._node(raw, path=path, depth=depth)
        field = raw.get('field')
        if field not in ('excess_damage', 'amount'):
            self._fail('UNKNOWN_FIELD', f'Unknown field {field!r}.', path=f'{path}.field', node_id=node_id)
        return KillingBlowValue(field)
    if node == 'value.card_detail':
        _, node_id = self._node(raw, path=path, depth=depth)
        d = raw.get('detail')
        if d not in CARD_DETAILS:
            self._fail('UNKNOWN_DETAIL', f'Unknown card detail {d!r}.', path=f'{path}.detail', node_id=node_id)
        return CardDetailValue(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target), d)
    if node == 'value.math' and raw.get('operator') == 'ceil_divide':
        self._node(raw, path=path, depth=depth)
        a = self._value_input(raw, 'left', path=path, depth=depth, allow_target=allow_target)
        b = self._value_input(raw, 'right', path=path, depth=depth, allow_target=allow_target)
        return -((-a) // b)
    return _q17_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _q17_effect(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'effect.add_to_hand_or_deck':
        self._node(raw, path=path, depth=depth)
        return _AddToHandOrDeck(self._selector_input(raw, 'target', path=path, depth=depth, allow_target=allow_target))
    if node == 'effect.random_one':
        _, node_id = self._node(raw, path=path, depth=depth)
        es = raw.get('effects')
        if type(es) is not list or not 2 <= len(es) <= 8:
            self._fail('INVALID_EFFECTS', 'Give 2 to 8 effects.', path=f'{path}.effects', node_id=node_id)
        return RandomOne(tuple(self._effect(e, path=f'{path}.effects[{i}]', depth=depth + 1, allow_target=allow_target) for i, e in enumerate(es)))
    if node == 'effect.once_per_turn':
        _, node_id = self._node(raw, path=path, depth=depth)
        var = self._variable(raw.get('variable'), path=f'{path}.variable', node_id=node_id)
        if not isinstance(var, _StateVar):
            self._fail('EXPECTED_REMEMBERED_VARIABLE', '"Once per turn" needs a variable the card remembers.', path=f'{path}.variable', node_id=node_id)
        return _OncePerTurn(var, self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=allow_target))
    if node == 'effect.while':
        self._node(raw, path=path, depth=depth)
        cond = self._condition(raw['condition'], path=f'{path}.condition', depth=depth + 1, allow_target=allow_target)
        return CappedWhile(cond, self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=allow_target))
    return _q17_orig_effect(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._selector = _q17_selector
IRCompiler._value = _q17_value
IRCompiler._effect = _q17_effect


@dataclass(frozen=True, slots=True, eq=False)
class NewTribePredicate(_Pred):
    selector: object

    def test(self, entity, ctx, **kwargs):
        from deltacards.dsl.inspection import tribes_of, has_tribe
        from deltacards.model.enums import Tribe
        mine = [t for t in (tribes_of(entity, default=()) or ()) if t is not Tribe.ALL]
        if not mine:
            return False
        others = self.selector.eval(ctx=ctx)
        return any(not any(has_tribe(o, t, default=False) for o in others) for t in mine)

    def __repr__(self):
        return f'NEW_TRIBE({self.selector!r})'


@dataclass(frozen=True, slots=True, eq=False)
class IsThisEventPredicate(_Pred):
    def test(self, entity, ctx, **kwargs):
        return entity is (ctx.env or {}).get('event_result')

    def __repr__(self):
        return 'IS_THIS_EVENT'


_q17b_orig_predicate = IRCompiler._predicate


def _q17b_predicate(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'predicate.new_tribe':
        self._node(raw, path=path, depth=depth)
        return NewTribePredicate(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target))
    if node == 'predicate.is_this_event':
        self._node(raw, path=path, depth=depth)
        return IsThisEventPredicate()
    return _q17b_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._predicate = _q17b_predicate



# 18. Block-gaps groups 4-9 (DC Editor 0.17.0):
#   a. implementation.insteadOf: [{event: 'dying' | 'overdrawing', condition: condition | null, effect}] (at most 2,
#      one per event): replacement powers, the engine's on_would_die / on_would_overdraw hooks.
#      'dying': instead of THIS monster dying (monsters only). 'overdrawing': instead of you overdrawing (any kind).
#      The effect runs in place of the death / overdraw; the condition (optional) is checked first.
#   b. action.reset_card {target}: the card goes back to its starting state (base stats from the card, no
#      buffs, no keywords or statuses it gained) where it is: the engine's _reset (The Heroine's revival).
#   c. action.save_board / action.load_board: remember both boards / put them back (Omega Flowey, Load).
#   d. selector.artifacts_of {player}: all of the player's artifacts.
#      predicate.quest_complete: the candidate is a quest that has reached its goal.
#   e. predicate.made_by_this: the candidate was made by this card or a copy of it (creator_base_identity).
#   f. Bullseye may use TARGET (the monster it just brought to exactly 0 HP); see below.
#   g. selector.create {selector, controller, count}: new cards like generate, but with no creator, so they don't
#      count as generated (Big Bob's new Big Bob; GENERATE_CARD(creator=None)).
from deltacards.actions.base import Action as _Action, Arg as _Arg, ActionOutcome as _AO
try:  # Deltacards has them since 3a6effc (the user's first content pull request)
    from deltacards.actions.standard import SaveBoard as _SaveBoard, LoadBoard as _LoadBoard
except ImportError:
  try:  # older engines with Boss Mode's live patch (cards_live.py)
    from deltacards.content.cards.cards_live import SaveBoard as _SaveBoard, LoadBoard as _LoadBoard
  except ImportError:  # rashidsh's engine as it is: the same two actions, copied from the pull request
    from deltacards.actions.base import Action, ActionOutcome  # noqa: F811
    from deltacards.actions.results import BoardSlotEnchantedResult, EnchantmentRemovedResult
    from deltacards.model.enums import CardZone  # noqa: F811

    class SaveBoard(Action):
        """Remember both boards as they are now (Omega Flowey). One save per game, shared by both players."""

        def execute(self, *, ctx, **kwargs):
            from dataclasses import replace

            game = ctx.game
            saved = []
            for player in game.players.values():
                for pos in range(player.board.MAX_CARDS):
                    card = player.board[pos]
                    if card is None:
                        continue
                    saved.append(dict(
                        template_id=card.template.id,
                        controller_id=card.controller_id,
                        owner_id=card.owner_id,
                        pos=pos,
                        base=replace(card.base),
                        buffs=replace(card.buffs),
                        keywords=card.keywords,
                        statuses=dict(card.statuses),
                        active_abilities=set(card.active_abilities),
                        caught_card=card.caught_card,
                        hp_missing=card.hp_missing,
                        age=card.age,
                        has_attacked=card.has_attacked,
                        creator_id=card.creator_id,
                        creator_base_identity=card.creator_base_identity,
                        state=dict(card.state),
                    ))

            saved_enchantments = []
            for player in game.players.values():
                for pos in range(player.board.MAX_CARDS):
                    enchantment = game.enchantment_on_slot(game.board_slot(player, pos))
                    if enchantment is None:
                        continue
                    saved_enchantments.append(dict(
                        type=type(enchantment),
                        controller_id=player.id,
                        pos=pos,
                        counter=enchantment.counter,
                        active=enchantment.active,
                        creator_id=enchantment.creator_id,
                        creator_base_identity=enchantment.creator_base_identity,
                        state=dict(enchantment.state),
                    ))

            game.saved_board = (saved, saved_enchantments)
            return ActionOutcome(success=True)


    # upstream: deltacards/actions/standard.py
    class LoadBoard(Action):
        """Replace both boards with the last SaveBoard (Load). Removed monsters don't die; nothing replays."""

        def execute(self, *, ctx, **kwargs):
            from dataclasses import replace

            game = ctx.game
            if getattr(game, 'saved_board', None) is None:
                return ActionOutcome(success=False)
            saved, saved_enchantments = game.saved_board

            for player in game.players.values():
                for pos in range(player.board.MAX_CARDS):
                    card = player.board[pos]
                    if card is not None:
                        game.move_card(card, card.controller_id, CardZone.ERASED)

            for s in saved:
                card = game.create_card(
                    s['template_id'],
                    controller_id=s['controller_id'],
                    creator_id=s['creator_id'],
                    creator_base_identity=s['creator_base_identity'],
                )
                game.move_card(card, s['controller_id'], CardZone.BOARD, pos=s['pos'])
                card.owner_id = s['owner_id']
                card.base = replace(s['base'])
                card.buffs = replace(s['buffs'])
                card.keywords = s['keywords']
                card.statuses = dict(s['statuses'])
                card.active_abilities = set(s['active_abilities'])
                card.caught_card = s['caught_card']
                card.hp_missing = s['hp_missing']
                card.age = s['age']
                card.has_attacked = s['has_attacked']
                card.state = dict(s['state'])

            results = []
            for player in game.players.values():
                for pos in range(player.board.MAX_CARDS):
                    slot = game.board_slot(player, pos)
                    enchantment = game.enchantment_on_slot(slot)
                    if enchantment is None:
                        continue
                    snapshot = enchantment.to_snapshot()
                    game.remove_enchantment(enchantment)
                    results.append(EnchantmentRemovedResult(
                        source_id=ctx.source.id, player_id=player.id, slot_id=slot.id,
                        slot=slot.to_snapshot(), enchantment_id=enchantment.id, enchantment=snapshot,
                        reason='replaced',
                    ))

            for s in saved_enchantments:
                slot = game.board_slot(s['controller_id'], s['pos'])
                enchantment = game.create_enchantment(
                    s['type'],
                    slot,
                    creator_id=s['creator_id'],
                    creator_base_identity=s['creator_base_identity'],
                )
                enchantment.counter = s['counter']
                enchantment.active = s['active']
                enchantment.state = dict(s['state'])
                results.append(BoardSlotEnchantedResult(
                    source_id=ctx.source.id, player_id=slot.controller_id, slot_id=slot.id,
                    slot=slot.to_snapshot(), enchantment_id=enchantment.id,
                    enchantment=enchantment.to_snapshot(), replaced_enchantment=None,
                ))

            game.rules.invalidate()
            return ActionOutcome(success=True, results=results)

    _SaveBoard, _LoadBoard = SaveBoard, LoadBoard
INSTEAD_EVENTS = ('dying', 'overdrawing')


class ResetCard(_Action):
    target: _Arg['Card'] = _Arg()

    def execute(self, target, *, ctx, **kwargs):
        target._reset()
        return _AO(success=True, affected=[target])


IR._ACTIONS['action.reset_card'] = ActionSpec(ResetCard, selectors=('target',))
IR._ACTIONS['action.save_board'] = ActionSpec(_SaveBoard)
IR._ACTIONS['action.load_board'] = ActionSpec(_LoadBoard)


@dataclass(frozen=True, slots=True, eq=False)
class ArtifactsOfSelector(_TS):
    player: object

    def eval(self, ctx, **kwargs):
        out = []
        for p in self.player.eval(ctx=ctx, **kwargs):
            out.extend(getattr(p, 'artifacts', ()))
        return out

    def __repr__(self):
        return f'ARTIFACTS_OF({self.player!r})'


@dataclass(frozen=True, slots=True, eq=False)
class QuestCompletePredicate(_Pred):
    def test(self, entity, ctx, **kwargs):
        if not getattr(entity, 'is_quest', False):
            return False
        goal = getattr(type(entity), 'quest_goal', None)
        return goal is not None and entity.counter >= goal

    def __repr__(self):
        return 'QUEST_COMPLETE'


@dataclass(frozen=True, slots=True, eq=False)
class MadeByThisPredicate(_Pred):
    def test(self, entity, ctx, **kwargs):
        mine = getattr(ctx.source, 'base_identity', None)
        return mine is not None and getattr(entity, 'creator_base_identity', None) == mine

    def __repr__(self):
        return 'MADE_BY_THIS'


@dataclass(frozen=True, slots=True, eq=False)
class InsteadOf:
    """A port's replacement power: `wz_instead_of = (InsteadOf('dying', condition, effect), ...)`."""
    event: str
    condition: object
    effect: object


_r_orig_selector = IRCompiler._selector
_r_orig_predicate = IRCompiler._predicate


def _r_selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.artifacts_of':
        self._node(raw, path=path, depth=depth)
        return ArtifactsOfSelector(self._selector_input(raw, 'player', path=path, depth=depth, allow_target=allow_target))
    return _r_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


def _r_predicate(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'predicate.quest_complete':
        self._node(raw, path=path, depth=depth)
        return QuestCompletePredicate()
    if node == 'predicate.made_by_this':
        self._node(raw, path=path, depth=depth)
        return MadeByThisPredicate()
    return _r_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._selector = _r_selector
IRCompiler._predicate = _r_predicate

_r_orig_compile = IRCompiler.compile


def _r_compile(self):
    prog = _r_orig_compile(self)
    raw = self.entity.implementation
    if prog is None or type(raw) is not dict or not raw.get('insteadOf'):
        return prog
    p = f'{self.entity.path}.implementation.insteadOf'
    try:
        items = raw['insteadOf']
        if type(items) is not list or len(items) > len(INSTEAD_EVENTS):
            self._fail('INVALID_INSTEAD', 'insteadOf must be a list of at most 2.', path=p)
        out, seen = [], set()
        for i, it in enumerate(items):
            ip = f'{p}[{i}]'
            if type(it) is not dict or it.get('event') not in INSTEAD_EVENTS:
                self._fail('INVALID_INSTEAD', 'Each "instead of" needs event "dying" or "overdrawing".', path=f'{ip}.event')
            ev = it['event']
            if ev in seen:
                self._fail('INVALID_INSTEAD', f'Only one "instead of {ev}".', path=f'{ip}.event')
            seen.add(ev)
            if ev == 'dying' and self.entity.kind not in ('monster', 'artifact'):  # (19c) artifact: you dying
                self._fail('INVALID_INSTEAD', '"Instead of dying" is for monsters and artifacts.', path=f'{ip}.event')
            cond = None
            if it.get('condition') is not None:
                cond = self._condition(it['condition'], path=f'{ip}.condition', depth=1, allow_target=False)
            if it.get('effect') is None:
                self._fail('MISSING_INPUT', '"Instead of" needs something to do.', path=f'{ip}.effect')
            eff = self._effect(it['effect'], path=f'{ip}.effect', depth=1, allow_target=False)
            out.append((ev, cond, eff))
    except _CompileAbort:
        return None
    base = {f.name: getattr(prog, f.name) for f in _dc_fields(type(prog))}
    base['instead'] = tuple(out)
    return WzCompiledProgram(**base)


IRCompiler.compile = _r_compile


def _instead_hooks(cls, instead):
    for ev, cond, eff in instead:
        if ev == 'dying':
            def on_would_die(self, entity, game, _c=cond, _e=eff, **kwargs):
                mine = getattr(entity, 'id', None) == self.id or (  # (19c) an artifact's: instead of you dying
                    isinstance(self, (_Artifact19, _Soul26)) and isinstance(entity, _Player19) and entity.id == self.controller_id)
                if not mine:
                    return None
                if _c is not None and not bool(evaluate_expr(_c, ctx=ActionContext(game=game, source=self))):
                    return None
                return [_e]
            on_would_die._wz_from_instead = True
            cls.on_would_die = on_would_die
        else:
            def on_would_overdraw(self, player, game, _c=cond, _e=eff, **kwargs):
                if getattr(player, 'id', None) != self.controller_id:
                    return None
                if _c is not None and not bool(evaluate_expr(_c, ctx=ActionContext(game=game, source=self))):
                    return None
                return [_e]
            on_would_overdraw._wz_from_instead = True
            cls.on_would_overdraw = on_would_overdraw


_r_orig_make = _RT.make_scripted_type


def _r_make_scripted_type(base, definition, *, attributes=None):
    cls = _r_orig_make(base, definition, attributes=attributes)
    instead = getattr(definition.program, 'instead', ())
    if instead:
        _instead_hooks(cls, instead)
    return cls


_RT.make_scripted_type = _r_make_scripted_type
_BLD.make_scripted_type = _r_make_scripted_type


# 18f. Bullseye may use TARGET: the monster it just brought to exactly 0 HP (the engine passes it as the
#      target; Vengeful Virgil, Zoot Susie). The engine's IR only allows TARGET in Magic/Synergy/Delay/Shock.
_r_orig_compile_abilities = IRCompiler._compile_abilities


def _r_compile_abilities(self, raw_abilities, *, path, target_available):
    if type(raw_abilities) is not list:
        return _r_orig_compile_abilities(self, raw_abilities, path=path, target_available=target_available)
    bulls = [(i, a) for i, a in enumerate(raw_abilities) if type(a) is dict and a.get('ability') == 'bullseye']
    if len(bulls) != 1:
        return _r_orig_compile_abilities(self, raw_abilities, path=path, target_available=target_available)
    i, raw = bulls[0]
    rest = [a for j, a in enumerate(raw_abilities) if j != i]
    abilities = _r_orig_compile_abilities(self, rest, path=path, target_available=target_available)
    if _Ab.BULLSEYE not in IR._ALLOWED_ABILITIES[self.entity.kind]:
        self._fail('ABILITY_NOT_ALLOWED', f"'bullseye' is not available to {self.entity.kind} scripted content.",
                   path=f'{path}[{i}].ability', node_id=self._node_id(raw, path=f'{path}[{i}]'))
    self._node_id(raw, path=f'{path}[{i}]')
    abilities[_Ab.BULLSEYE] = self._effect(raw.get('effect'), path=f'{path}[{i}].effect', depth=1, allow_target=True)
    return abilities


IRCompiler._compile_abilities = _r_compile_abilities


def _g_selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.create':
        self._node(raw, path=path, depth=depth)
        sel = self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target)
        ctl = self._selector_input(raw, 'controller', path=path, depth=depth, allow_target=allow_target)
        count = self._value_input(raw, 'count', path=path, depth=depth, allow_target=allow_target)
        return _TR.GENERATE_CARD(sel, controller=ctl, creator=None, count=count)
    return _g_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


_g_orig_selector = IRCompiler._selector
IRCompiler._selector = _g_selector



# 19. The event and story cards (DC Editor 0.18.0):
#  19a. "Damage blocked": when a lasting effect (an aura, an enchantment, an artifact...) lowers damage, a
#       DamageBlockedResult follows the hit: blocker = what lowered it, target = what was hit, amount = how much
#       it took off. Event 'damage_blocked' (Respite: "after Spear of Courage blocks DMG").
#  19b. Slot blockers: an enchantment with wz_blocks_slot (block cards: implementation.blocksSlot = true) makes its
#       slot unusable: monsters can't be played or summoned there (Splitting Slash).
#  19c. "Instead of dying" on an artifact means instead of its player dying (Undying Soul).
from deltacards.model.artifacts import Artifact as _Artifact19
from deltacards.model.player import Player as _Player19
from deltacards.model.enchantments import Enchantment as _Ench19
from deltacards.actions.results import ActionResult as _AR19
from deltacards.engine import game as _G19
from deltacards.engine.game import Game as _Game19
from dataclasses import dataclass as _dc19


@_dc19(slots=True, kw_only=True)
class DamageBlockedResult(_AR19):
    history_subject_attr = 'target'
    history_target_id_attr = 'target_id'
    blocker_id: int
    target_id: object
    target: object
    amount: int


IR._EVENTS['damage_blocked'] = IR.EventSpec(
    DamageBlockedResult,
    live_roles={'subject': ('target_id',), 'target': ('target_id',), 'blocker': ('blocker_id',)},
    snapshot_roles={'subject': 'history_subject', 'target': 'target'},
    value_fields={'amount': int, 'blocker_id': int},
)


def _rules_damage19(self, q):
    self._ensure_compiled()
    value, seen = q.amount, set()
    log = getattr(self.game, '_wz_blocked', None)
    for mod in self._compiled_modifiers[_M.ModKind.DAMAGE]:
        if not mod.applies(q):
            continue
        if mod.unique:
            if mod.key in seen:
                continue
            seen.add(mod.key)
        new = mod.apply(value, q)
        if log is not None and new < value and value > 0 and getattr(mod.source, 'id', None) is not None:
            log.append((mod.source.id, min(value, value - new)))
        value = new
    return max(value, 0)


_M.RulesEngine.damage = _rules_damage19
_orig_apply_damage19 = _Game19.apply_damage


def _apply_damage19(self, target, damage, source, kind, **kw):
    outer = getattr(self, '_wz_blocked', None)
    self._wz_blocked = []
    try:
        res = _orig_apply_damage19(self, target, damage, source, kind, **kw)
        blocked = self._wz_blocked
    finally:
        self._wz_blocked = outer
    if blocked and res.prevented_by not in ('zero', 'invalid_target', 'invulnerable', 'darkspawn'):
        tid = getattr(target, 'id', None)
        res.results = list(res.results) + [
            DamageBlockedResult(source_id=bid, blocker_id=bid, target_id=tid, target=target.to_snapshot(), amount=n)
            for bid, n in blocked]
    return res


_Game19.apply_damage = _apply_damage19


def _slot_blocked19(game, controller, pos):
    try:
        slot = controller.board_slots[pos]
    except (IndexError, AttributeError):
        return False
    eid = getattr(slot, 'enchantment_id', None)
    if eid is None:
        return False
    try:
        ench = game.entity(eid)
    except KeyError:
        return False
    return bool(getattr(type(ench), 'wz_blocks_slot', False))


def _resolve_summon_position19(self, controller, pos):
    n = controller.board.MAX_CARDS
    if pos is None:
        for i in range(n):
            if controller.board[i] is None and not _slot_blocked19(self, controller, i):
                return True, i, 'ok'
        return False, None, 'board_full'
    if not (0 <= pos < n):
        return False, None, 'invalid_slot'
    if controller.board[pos] is not None:
        return False, None, 'slot_occupied'
    if _slot_blocked19(self, controller, pos):
        return False, None, 'slot_blocked'
    return True, pos, 'ok'


_Game19.resolve_summon_position = _resolve_summon_position19

_s19_orig_compile = IRCompiler.compile


def _s19_compile(self):
    prog = _s19_orig_compile(self)
    raw = self.entity.implementation
    if prog is None or type(raw) is not dict or 'blocksSlot' not in raw:
        return prog
    if type(raw['blocksSlot']) is not bool:
        self._fail('INVALID_BLOCKS_SLOT', 'blocksSlot must be true or false.', path=f'{self.entity.path}.implementation.blocksSlot')
        return None
    if raw['blocksSlot'] and self.entity.kind != 'enchantment':
        self._fail('INVALID_BLOCKS_SLOT', 'Only enchantments can block their slot.', path=f'{self.entity.path}.implementation.blocksSlot')
        return None
    base = {f.name: getattr(prog, f.name) for f in _dc_fields(type(prog))}
    base['blocks_slot'] = raw['blocksSlot']
    return WzCompiledProgram(**base)


IRCompiler.compile = _s19_compile
_s19_orig_make = _RT.make_scripted_type


def _s19_make_scripted_type(base, definition, *, attributes=None):
    cls = _s19_orig_make(base, definition, attributes=attributes)
    if getattr(definition.program, 'blocks_slot', False):
        cls.wz_blocks_slot = True
    return cls


_RT.make_scripted_type = _s19_make_scripted_type
_BLD.make_scripted_type = _s19_make_scripted_type


# 19d. Packs that stand in for existing content (the live card pack): a pack entity may say
#      "replaces": <card id | artifact id | enchantment key>. Its block version then takes that id, so the game's
#      own card data (name, stats, art) stays and every by-name reference finds the block version. Its definition
#      name must be the replaced content's name.
import dataclasses as _dcs19
from deltacards.scripted import builder as _B19
from deltacards.content.catalog import ContentBuilder as _CB19
from deltacards.content.library import normalize_content_name as _norm19


def _replaced_names19(pack_data):
    out = set()
    for e in (pack_data or {}).get('entities') or ():
        if type(e) is dict and e.get('replaces') is not None:
            out.add(_norm19(str((e.get('definition') or {}).get('name', ''))))
    return out


def build_override_catalog(pack_data, *, base, limits=None):
    """Like build_scripted_catalog, but entities with "replaces" take over that content's id."""
    limits = limits or _B19.DEFAULT_SCRIPTED_CONTENT_LIMITS
    replaced = _replaced_names19(pack_data)
    orig_unique = _B19._validate_unique_names

    def _unique(pack, base_, validation):
        class _Base:  # base names minus the ones this pack replaces
            pass
        b = _Base()
        b.cards = type('L', (), {'templates': [t for t in base_.cards.templates if _norm19(t.name) not in replaced]})()
        b.artifacts = {k: v for k, v in base_.artifacts.items() if _norm19(v.name) not in replaced}
        b.enchantments = {k: v for k, v in base_.enchantments.items() if _norm19(v.name) not in replaced}
        return orig_unique(pack, b, validation)

    _B19._validate_unique_names = _unique
    try:
        comp = _B19._compile_pack(pack_data, base=base, limits=limits)
    finally:
        _B19._validate_unique_names = orig_unique
    if not comp.validation.valid:
        raise _B19.ScriptedContentValidationError(comp.validation.diagnostics)
    regs = _B19._build_registrations(comp.pack, comp.validation.assigned_ids, comp.programs)
    by_cid = {e['contentId']: e.get('replaces') for e in pack_data['entities'] if type(e) is dict}
    assigned = dict(comp.validation.assigned_ids)
    cid_of = {v: k for k, v in assigned.items()}
    builder = _CB19(base=base)
    rt = limits.runtime_limits
    if base.runtime_limits is not None:
        rt = base.runtime_limits.restricted_by(rt)
    builder.set_runtime_limits(rt)
    for reg in regs:
        rep = by_cid.get(cid_of.get(reg.content_id))
        if rep is None:
            builder.add_registration(reg)
            continue
        if reg.kind == 'card':
            if base.cards.get(int(rep)) is None:
                raise ValueError(f'replaces: no card {rep}')
            builder._card_implementations.pop(int(rep), None)
            builder.add_registration(_dcs19.replace(reg, content_id=int(rep), template=None, presentation=None))
        elif reg.kind == 'artifact':
            builder._artifacts.pop(int(rep), None)
            builder.add_registration(_dcs19.replace(reg, content_id=int(rep), presentation=None))
        else:
            builder._enchantments.pop(str(rep), None)
            builder.add_registration(_dcs19.replace(reg, content_id=str(rep), presentation=None))
        assigned[cid_of[reg.content_id]] = rep
    return _B19.ScriptedCatalogBuild(catalog=builder.finalize(), pack_id=comp.pack.pack_id,
                                     pack_name=comp.pack.name, assigned_ids=assigned)


# ---------------------------------------------------------------------------------------------------------------
# 20. Printed keywords, tribes and statuses (Mid Season 125: Echo Fish copies printed keywords, Temmie Statue and
#     Blade Prophecy check the card as printed).
#   a. predicate.printed_keyword {keyword}: the candidate's card has this keyword as printed (even if it lost it).
#   b. predicate.printed_tribe {tribe}: the candidate's card has this tribe as printed.
#   c. value.printed_status {selector, status}: the first selected card's printed status number (0 if none).
WZ_EXT_VERSION = 14
from deltacards.model.enums import CardKeyword as _KW20, Tribe as _Tribe20, CardStatusId as _St20


def _tmpl20(e):
    return getattr(e, 'template', e)


@dataclass(frozen=True, slots=True, eq=False)
class PrintedKeywordPredicate(_Pred):
    keyword: object

    def test(self, entity, ctx, **kwargs):
        t = _tmpl20(entity)
        return bool(getattr(t, 'has_keyword', None)) and t.has_keyword(self.keyword)

    def __repr__(self):
        return f'PRINTED_KEYWORD({self.keyword})'


@dataclass(frozen=True, slots=True, eq=False)
class PrintedTribePredicate(_Pred):
    tribe: object

    def test(self, entity, ctx, **kwargs):
        t = _tmpl20(entity)
        return bool(getattr(t, 'has_tribe', None)) and t.has_tribe(self.tribe)

    def __repr__(self):
        return f'PRINTED_TRIBE({self.tribe})'


@dataclass(frozen=True, slots=True, eq=False)
class PrintedStatusValue(_VE):
    selector: object
    status: object

    def eval(self, ctx, entity=None, **kwargs):
        cards = self.selector.eval(ctx=ctx, **kwargs)
        if not cards:
            return 0
        t = _tmpl20(cards[0])
        return t.get_status(self.status) if hasattr(t, 'get_status') else 0

    def __repr__(self):
        return f'{self.selector!r}.printed_status({self.status})'


_p20_orig_predicate = IRCompiler._predicate
_p20_orig_value = IRCompiler._value
_p20_orig_infer = IRCompiler._inferred_value_type


def _p20_predicate(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'predicate.printed_keyword':
        _, node_id = self._node(raw, path=path, depth=depth)
        return PrintedKeywordPredicate(self._enum(raw.get('keyword'), _KW20, path=f'{path}.keyword', node_id=node_id))
    if node == 'predicate.printed_tribe':
        _, node_id = self._node(raw, path=path, depth=depth)
        return PrintedTribePredicate(self._enum(raw.get('tribe'), _Tribe20, path=f'{path}.tribe', node_id=node_id))
    return _p20_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


def _p20_value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.printed_status':
        _, node_id = self._node(raw, path=path, depth=depth)
        sel = self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target)
        return PrintedStatusValue(sel, self._enum(raw.get('status'), _St20, path=f'{path}.status', node_id=node_id))
    return _p20_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _p20_infer(self, raw):
    if type(raw) is dict and raw.get('node') == 'value.printed_status':
        return int
    return _p20_orig_infer(self, raw)


IRCompiler._predicate = _p20_predicate
IRCompiler._value = _p20_value
IRCompiler._inferred_value_type = _p20_infer


# 21. Tribes on spells and custom tribes (DC Editor 0.24.0, 2026-12-21: the powers & tribes checklist).
#   a. A spell's definition may have "tribes" (the game's own tribe names), like a monster's: the engine's spells
#      have tribes (the Chaos weapons are CHAOS_WEAPON), only the block format left them out.
#   b. A monster's or spell's definition may have "wzCustomTribes": [{"name": "Gizmo", "icon": "data:image/png..."}]
#      (up to 8, names 1-24 characters; the editor keeps each card's own copy of the icon). The engine's tribe list
#      is fixed, so custom tribes are kept beside it, by card id (copies and generated cards share the id).
#   c. predicate.custom_tribe {name}: the candidate's card has this custom tribe (names match ignoring case).
WZ_EXT_VERSION = 15
import deltacards.scripted.validation as _val21
import deltacards.scripted.builder as _bld21
from deltacards.model.enums import Tribe as _Tribe21

CUSTOM_TRIBES = {}  # card template id -> frozenset of custom tribe names (lower case)
_CUSTOM_TRIBE_NAMES = {}  # lower case -> the name as written
_p21_orig_parse = _val21._parse_definition


def _custom_tribe_names(raw):
    items = raw.get('wzCustomTribes') if type(raw) is dict else None
    if items is None:
        return []
    if type(items) is not list or len(items) > 8:
        raise ValueError('wzCustomTribes must be a list of up to 8 custom tribes.')
    out = []
    for it in items:
        name = it.get('name') if type(it) is dict else it
        if type(name) is not str or not (1 <= len(name.strip()) <= 24) or any(ch in name for ch in '<>{}'):
            raise ValueError('A custom tribe needs a name of 1 to 24 characters (no < > { }).')
        out.append(name.strip())
    return out


def _p21_parse(raw, kind, **kwargs):
    result = _p21_orig_parse(raw, kind, **kwargs)
    if kind == 'spell' and type(raw) is dict and raw.get('tribes'):
        tribes = raw['tribes']
        if type(tribes) is not list or any(type(t) is not str or t not in _Tribe21.__members__ for t in tribes):
            raise ValueError('tribes must be a list of tribe names.')
        result['tribes'] = list(tribes)
    if kind in ('monster', 'spell'):
        names = _custom_tribe_names(raw)
        if names:
            result['wzCustomTribes'] = names
    return result


_val21._parse_definition = _p21_parse
_p21_orig_card_reg = _bld21._build_card_registration


def _p21_card_reg(entity, assigned_id, program):
    reg = _p21_orig_card_reg(entity, assigned_id, program)
    d = entity.definition
    if entity.kind == 'spell' and d.get('tribes'):
        reg = _dcs.replace(reg, template=_dcs.replace(reg.template, tribes=tuple(_Tribe21[t] for t in d['tribes'])))
    names = d.get('wzCustomTribes') or ()
    if names:
        CUSTOM_TRIBES[assigned_id] = frozenset(n.lower() for n in names)
        for n in names:
            _CUSTOM_TRIBE_NAMES.setdefault(n.lower(), n)
    else:
        CUSTOM_TRIBES.pop(assigned_id, None)
    return reg


_bld21._build_card_registration = _p21_card_reg


def custom_tribes_of(entity):
    t = getattr(entity, 'template', entity)
    return CUSTOM_TRIBES.get(getattr(t, 'id', None), frozenset())


@dataclass(frozen=True, slots=True, eq=False)
class CustomTribePredicate(_Pred):
    name: str

    def test(self, entity, ctx, **kwargs):
        return self.name.lower() in custom_tribes_of(entity)

    def __repr__(self):
        return f'CUSTOM_TRIBE({self.name!r})'


_p21_orig_predicate = IRCompiler._predicate


def _p21_predicate(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'predicate.custom_tribe':
        _, node_id = self._node(raw, path=path, depth=depth)
        name = raw.get('name')
        if type(name) is not str or not (1 <= len(name.strip()) <= 24):
            self._fail('INVALID_IR_FIELD', 'A custom tribe name needs 1 to 24 characters.', path=f'{path}.name', node_id=node_id)
        return CustomTribePredicate(name.strip())
    return _p21_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._predicate = _p21_predicate


# 22. Custom keywords (DC Editor 0.25.0, 2026-12-21). A keyword the player makes in the editor has its own blocks;
#     the editor merges them into every card that has the keyword when the card is saved, so the engine never
#     needs to know a keyword's rules. What it does need to know is which cards have one (for blocks like "for
#     each ally with Gizmo Power"):
#   a. A monster's or spell's definition may have "wzKeywords": [{"name": "Gizmo Power", "x": 2 | null, ...}] (up to
#      8; names 1-24 characters, no < > { }; x 0-99 or null; the editor also keeps the icon, text and blocks there).
#   b. predicate.custom_keyword {name}: the candidate's card has this custom keyword (names match ignoring case).
WZ_EXT_VERSION = 16
CUSTOM_KEYWORDS = {}  # card template id -> {lower case name: x or None}
_p22_orig_parse = _val21._parse_definition


def _custom_keywords(raw):
    items = raw.get('wzKeywords') if type(raw) is dict else None
    if items is None:
        return []
    if type(items) is not list or len(items) > 8:
        raise ValueError('wzKeywords must be a list of up to 8 custom keywords.')
    out, seen = [], set()
    for it in items:
        name = it.get('name') if type(it) is dict else None
        if type(name) is not str or not (1 <= len(name.strip()) <= 24) or any(ch in name for ch in '<>{}'):
            raise ValueError('A custom keyword needs a name of 1 to 24 characters (no < > { }).')
        x = it.get('x')
        if x is not None and (type(x) is not int or not 0 <= x <= 99):
            raise ValueError('A custom keyword\'s number must be 0 to 99.')
        if name.strip().lower() in seen:
            raise ValueError(f'The keyword {name.strip()!r} is on this card twice.')
        seen.add(name.strip().lower())
        out.append((name.strip(), x))
    return out


def _p22_parse(raw, kind, **kwargs):
    result = _p22_orig_parse(raw, kind, **kwargs)
    if kind in ('monster', 'spell'):
        kws = _custom_keywords(raw)
        if kws:
            result['wzKeywords'] = kws
    return result


_val21._parse_definition = _p22_parse
_p22_orig_card_reg = _bld21._build_card_registration


def _p22_card_reg(entity, assigned_id, program):
    reg = _p22_orig_card_reg(entity, assigned_id, program)
    kws = entity.definition.get('wzKeywords') or ()
    if kws:
        CUSTOM_KEYWORDS[assigned_id] = {n.lower(): x for n, x in kws}
    else:
        CUSTOM_KEYWORDS.pop(assigned_id, None)
    return reg


_bld21._build_card_registration = _p22_card_reg


def custom_keywords_of(entity):
    t = getattr(entity, 'template', entity)
    return CUSTOM_KEYWORDS.get(getattr(t, 'id', None), {})


@dataclass(frozen=True, slots=True, eq=False)
class CustomKeywordPredicate(_Pred):
    name: str

    def test(self, entity, ctx, **kwargs):
        return self.name.lower() in custom_keywords_of(entity)

    def __repr__(self):
        return f'CUSTOM_KEYWORD({self.name!r})'


_p22_orig_predicate = IRCompiler._predicate


def _p22_predicate(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'predicate.custom_keyword':
        _, node_id = self._node(raw, path=path, depth=depth)
        name = raw.get('name')
        if type(name) is not str or not (1 <= len(name.strip()) <= 24):
            self._fail('INVALID_IR_FIELD', 'A custom keyword name needs 1 to 24 characters.', path=f'{path}.name', node_id=node_id)
        return CustomKeywordPredicate(name.strip())
    return _p22_orig_predicate(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._predicate = _p22_predicate


# 23. DC Editor 0.27.0 (control flow and data):
#   a. value.if {condition, then, else}: "[A] if [condition] otherwise [B]", a value chosen by a condition (only the
#      chosen side is worked out). Its type is the then-side's; both sides must be the same kind of value.
#   b. selector.empty: no cards at all ("empty the list": set a card-list variable to it).
@dataclass(frozen=True, slots=True, eq=False)
class IfValue(_VE):
    cond: object
    then: object
    other: object

    def eval(self, ctx, **kwargs):
        pick = self.then if bool(evaluate_expr(self.cond, ctx=ctx, **kwargs)) else self.other
        return evaluate_expr(pick, ctx=ctx, **kwargs)

    def __repr__(self):
        return f'IF({self.cond!r}, {self.then!r}, {self.other!r})'


@dataclass(frozen=True, slots=True, eq=False)
class EmptySelector(_TS):
    def eval(self, ctx, **kwargs):
        return []

    def __repr__(self):
        return 'EMPTY'


_i23_orig_value = IRCompiler._value
_i23_orig_selector = IRCompiler._selector
_i23_orig_infer = IRCompiler._inferred_value_type


def _i23_value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.if':
        _, node_id = self._node(raw, path=path, depth=depth)
        for k in ('condition', 'then', 'else'):
            if k not in raw:
                self._fail('MISSING_IR_FIELD', f'value.if needs {k!r}.', path=f'{path}.{k}', node_id=node_id)
        cond = self._boolean_condition(self._condition(raw['condition'], path=f'{path}.condition', depth=depth + 1,
                                                       allow_target=allow_target))
        then = self._value_input(raw, 'then', path=path, depth=depth, allow_target=allow_target)
        other = self._value_input(raw, 'else', path=path, depth=depth, allow_target=allow_target)
        t1, t2 = self._inferred_value_type(raw['then']), self._inferred_value_type(raw['else'])
        if t1 is not t2 and object not in (t1, t2) and {t1, t2} != {int, bool}:
            self._fail('VALUE_TYPE_MISMATCH', 'Both sides of "… if … otherwise …" must be the same kind of value.',
                       path=path, node_id=node_id)
        return IfValue(cond, then, other)
    return _i23_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


def _i23_selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.empty':
        self._node(raw, path=path, depth=depth)
        return EmptySelector()
    return _i23_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


def _i23_infer(self, raw):
    if type(raw) is dict and raw.get('node') == 'value.if':
        return self._inferred_value_type(raw.get('then'))
    return _i23_orig_infer(self, raw)


IRCompiler._value = _i23_value
IRCompiler._selector = _i23_selector
IRCompiler._inferred_value_type = _i23_infer
WZ_EXT_VERSION = 17


# 24. DC Editor 0.28.0 (new mechanics). Each piece reads or changes only what the game already has, and all of it
#     is ordinary card logic on the local engine.
#   a. effect.stop: the rest of this power doesn't run. effect.break / effect.continue: leave the loop / go on
#      with its next round (only inside a loop). Wrappers are added only to powers / loops that use them.
#   b. effect.for_range {start, end, indexVariable, effect}: for every whole number from start to end (both
#      included, at most 128 rounds), with the number in indexVariable.
#   c. action.copy_keywords {target, source, which: all | positive}: the target gets every keyword the source has.
#   d. action.buff_for {target, attack, hp, turns} / action.keyword_for {target, keyword, turns}: until the end of
#      this turn (turns = 1) or of the Nth turn from now (both players' turns count). Undone then, if it's still there.
#   e. effect.later {when: turn_end | next_turn_start | my_next_turn_start, effect}: once, at that time, with this
#      card as its source (whatever zone it's in by then).
#   f. action.send_signal {name, value}: event 'wz_signal' (fields name, value, sender) for "When signal … is sent".
#   g. Text: variables of type "text" (start as ""); value.join {parts}: the parts as one text; selector.card_named
#      {value}: the card with that name, for new copies.
#   h. Card memory: action.set_tag {target, tag, value, visible}; value.tag {selector, tag} (0 when unmarked);
#      predicate.tag_compare {tag, operator, value} for filters. A visible tag shows on the card as a counter.
#   i. Shared numbers: action.set_shared {player, name, value}; value.shared {player, name}: one number all of a
#      player's cards read and change (0 at first).
#   j. insteadOf events 'damaged' (this monster), 'healed' (this card), 'drawing' (you draw): value.instead_amount
#      (the damage or healing) and selector.instead_source (who dealt / healed it; the card for drawing). Inside the
#      replacement the same thing happens normally (no loop).
#   k. implementation.watchers [{condition, effect}]: "When … becomes true": checked after every step while the
#      card is in play; runs once each time the condition turns from false to true.
#   l. action.say {text}: the card says a line (Boss Mode shows UC's dialogue box; elsewhere it's only logged).
#   m. action.cost_change {player, predicate, amount, mode: reduce | set, scope: next_one | this_turn}: the next
#      matching card(s) that player plays cost less (or exactly amount). In hand only.
#   n. value.fatigue {player} (fatigue damage taken so far); selector.creator {selector} (the card that made it).
#   o. action.grant_power {target, ability, effect}: the target gains the power (after its own, if it has one).
#   p. action.shuffle_deck {player}; action.move_slot {target, slot}: to that board slot (0-4) if it's free.
#   q. action.change_tribe {target, tribe, mode: add | remove | clear} (on that card only).
#   r. action.transform_keep {target, card, keep: none | buffs}: transform; "buffs" keeps the ATK / HP buffs.
#   s. action.remove_artifact {artifact}: the artifact is gone (turn off stays action.toggle_artifact).
#   t. action.take_control {target, player}: the monster moves to that player's first free board slot.
import dataclasses as _dcs24
from dataclasses import dataclass as _dc24
from deltacards.scripted.ir import _CompileAbort as _Abort24
from deltacards.actions.base import Action as _A24, Arg as _Arg24, ActionOutcome as _AO24, ActionCall as _AC24, bind_ctx_var as _bind24
from deltacards.actions.results import ActionResult as _AR24
from deltacards.actions import standard as _STD24
from deltacards.engine import timing_windows as _TW24, modifiers as _M24
from deltacards.engine.game import Game as _Game24
from deltacards.engine.effects import EffectBase as _EB24, EffectResult as _ER24, effectify as _fx24
from deltacards.model.entity import Entity as _Ent24
from deltacards.model.cards import Card as _Card24, Monster as _Mon24
from deltacards.model.player import Player as _P24
from deltacards.model.enums import CardKeyword as _KW24, Ability as _Ab24, CardZone as _Z24, Tribe as _Tribe24
from deltacards.dsl.vars import Var as _Var24
import json as _json24
import operator as _op24

WZ_LOOP_CAP = 128
_POSITIVE_KW24 = ('CHARGE', 'HASTE', 'TAUNT', 'KR', 'CANDY', 'ARMOR', 'TRANSPARENCY', 'INVULNERABLE', 'DARKSPAWN', 'FLOWERY_POWER')


class _Stop24(Exception):
    pass


class _Break24(Exception):
    pass


class _Continue24(Exception):
    pass


_SIGNALS24 = {'effect.stop': _Stop24, 'effect.break': _Break24, 'effect.continue': _Continue24}


@_dc24(frozen=True, slots=True, eq=False)
class JumpEffect(_EB24):
    kind: str

    def __call__(self, *, ctx, **kwargs):
        yield from ()
        raise _SIGNALS24[self.kind]()

    def __repr__(self):
        return self.kind.split('.')[1].upper()


@_dc24(frozen=True, slots=True, eq=False)
class Catch24(_EB24):
    """Runs an effect; the jump it catches ends it quietly (stop: the power; break: the loop; continue: a round)."""
    effect: object
    catches: type

    def __post_init__(self):
        object.__setattr__(self, 'effect', _fx24(self.effect))

    def __call__(self, *, ctx, **kwargs):
        try:
            return (yield from self.effect(ctx=ctx, **kwargs))
        except self.catches:
            return _ER24(success=True)


@_dc24(frozen=True, slots=True, eq=False)
class ForRange(_EB24):
    start: object
    end: object
    effect: object
    index_var: object = None

    def __post_init__(self):
        object.__setattr__(self, 'effect', _fx24(self.effect))

    def __call__(self, *, ctx, **kwargs):
        a = int(evaluate_expr(self.start, ctx=ctx, **kwargs))
        b = int(evaluate_expr(self.end, ctx=ctx, **kwargs))
        results, oks = [], []
        for n, i in enumerate(range(a, b + 1)):
            if n >= WZ_LOOP_CAP:
                break
            if self.index_var is not None:
                with _bind24(ctx, self.index_var.name, i):
                    res = yield from self.effect(ctx=ctx, **kwargs)
            else:
                res = yield from self.effect(ctx=ctx, **kwargs)
            oks.append(bool(res.success))
            results.extend(res.results)
        return _ER24(success=any(oks) if oks else True, results=tuple(results))


def _has_node24(raw, names, stop_at=()):
    if isinstance(raw, list):
        return any(_has_node24(x, names, stop_at) for x in raw)
    if isinstance(raw, dict):
        if raw.get('node') in names:
            return True
        if raw.get('node') in stop_at:
            return False
        return any(_has_node24(v, names, stop_at) for k, v in raw.items() if k != 'nodeId')
    return False


_LOOP_NODES24 = ('effect.for', 'effect.for_each', 'effect.repeat', 'effect.while', 'effect.for_range')


# ---- per-game lists: "later" effects, timed buffs / keywords, cost changes
def _g24(game):
    st = getattr(game, '_wz24', None)
    if st is None:
        st = {'later': [], 'timed': [], 'turn_ends': 0}
        try:
            game._wz24 = st
        except AttributeError:
            pass
    return st


@_dc24(frozen=True, slots=True, eq=False)
class LaterEffect(_EB24):
    when: str
    effect: object

    def __post_init__(self):
        object.__setattr__(self, 'effect', _fx24(self.effect))

    def __call__(self, *, ctx, **kwargs):
        yield from ()
        src = ctx.source
        me = getattr(src, 'controller_id', getattr(src, 'id', None))
        _g24(ctx.game)['later'].append({'when': self.when, 'source_id': src.id, 'player_id': me, 'effect': self.effect,
                                         'env': dict(ctx.env), 'vars': dict(ctx.vars), 'turn': ctx.game.turn,
                                         'turn_player': ctx.game.turn_player.id})
        return _ER24(success=True)


class BuffFor(_A24):
    target: _Arg24['Card | Player'] = _Arg24(many=True)
    attack: _Arg24[int] = _Arg24(default=0)
    hp: _Arg24[int] = _Arg24(default=0)
    turns: _Arg24[int] = _Arg24(default=1)

    def execute(self, target, attack, hp, turns, *, ctx, **kwargs):
        if not isinstance(target, _Mon24) or target.zone is not _Z24.BOARD or (not attack and not hp):
            return _AO24(success=False)
        _g24(ctx.game)['timed'].append({'kind': 'buff', 'id': target.id, 'attack': attack, 'hp': hp,
                                         'left': max(1, min(int(turns), 20))})
        return _AO24(success=True, action_calls=[_AC24(_STD24.Buff(target=target, attack=attack, hp=hp), source=ctx.source)])


class KeywordFor(_A24):
    target: _Arg24['Card'] = _Arg24(many=True)
    keyword: _Arg24[_KW24] = _Arg24()
    turns: _Arg24[int] = _Arg24(default=1)

    def execute(self, target, keyword, turns, *, ctx, **kwargs):
        if not isinstance(target, _Card24) or target.has_keyword(keyword):
            return _AO24(success=False)
        _g24(ctx.game)['timed'].append({'kind': 'keyword', 'id': target.id, 'keyword': keyword, 'left': max(1, min(int(turns), 20))})
        return _AO24(success=True, action_calls=[_AC24(_STD24.AddKeyword(target=target, keyword=keyword), source=ctx.source)])


def _turn_end24(ctx, player):
    """At each turn end: timed buffs / keywords count down and undo; "at the end of this turn" effects run."""
    game = ctx.game
    st = _g24(game)
    keep = []
    for t in st['timed']:
        t['left'] -= 1
        if t['left'] > 0:
            keep.append(t)
            continue
        try:
            ent = game.entity(t['id'])
        except KeyError:
            continue
        if t['kind'] == 'buff':
            if isinstance(ent, _Mon24) and ent.zone is _Z24.BOARD:
                yield _STD24.Buff(target=ent, attack=-t['attack'], hp=-t['hp'], min_hp=1 if t['hp'] > 0 else None)
        elif isinstance(ent, _Card24) and ent.has_keyword(t['keyword']):
            yield _STD24.RemoveKeyword(target=ent, keyword=t['keyword'])
    st['timed'] = keep
    yield from _run_later24(game, 'turn_end', player)
    # cost changes that last "this turn"
    changed = False
    for p in game.players.values():
        lst = p.state.get('wz:costs')
        if lst:
            p.state['wz:costs'] = [c for c in lst if c['scope'] != 'this_turn']
            changed = True
    if changed:
        game.rules.invalidate()


def _run_later24(game, when, player):
    st = _g24(game)
    due, keep = [], []
    for it in st['later']:
        ok = (it['when'] == when and (when != 'my_next_turn_start' or player.id == it['player_id'])
              and (when != 'next_turn_start' or game.turn != it['turn'] or player.id != it['turn_player']))
        (due if ok else keep).append(it)
    st['later'] = keep
    for it in due:
        yield _RunLater24(item=it)


class _RunLater24(_A24):
    item: _Arg24[object] = _Arg24(raw=True)

    def execute(self, item, *, ctx, **kwargs):
        try:
            src = ctx.game.entity(item['source_id'])
        except KeyError:
            return _AO24(success=False)
        return _AO24(success=True, action_calls=[_AC24(item['effect'], source=src, env=item['env'], vars=item['vars'])])


def _wrap_window24(orig, at_start):
    def window(ctx, player, **kw):
        gen = orig(ctx=ctx, player=player, **kw)
        if at_start:
            yield from _run_later24(ctx.game, 'next_turn_start', player)
            yield from _run_later24(ctx.game, 'my_next_turn_start', player)
        sent = None
        try:
            item = gen.send(None)
            while True:
                if not at_start and isinstance(item, _STD24.AdvanceTurn):
                    yield from _turn_end24(ctx, player)
                sent = yield item
                item = gen.send(sent)
        except StopIteration as e:
            return e.value
    window._wz24 = True
    return window


if not getattr(_TW24.run_player_end_turn_window, '_wz24', False):
    _TW24.run_player_end_turn_window = _wrap_window24(_TW24.run_player_end_turn_window, False)
    _TW24.run_player_start_turn_window = _wrap_window24(_TW24.run_player_start_turn_window, True)


# ---- signals
@_dc24(slots=True, kw_only=True)
class SignalResult(_AR24):
    history_subject_attr = 'sender'
    sender_id: object = None
    sender: object = None
    player_id: object = None
    name: str = ''
    value: int = 0


IR._EVENTS['wz_signal'] = IR.EventSpec(
    SignalResult,
    live_roles={'subject': ('sender_id',), 'sender': ('sender_id',), 'player': ('player_id',)},
    snapshot_roles={'subject': 'history_subject', 'sender': 'sender'},
    value_fields={'name': str, 'value': int, 'sender_id': int},
)


class SendSignal(_A24):
    name: _Arg24[str] = _Arg24()
    value: _Arg24[int] = _Arg24(default=0)

    def execute(self, name, value, *, ctx, **kwargs):
        src = ctx.source
        pid = getattr(src, 'controller_id', getattr(src, 'id', None))
        return _AO24(success=True, results=(SignalResult(source_id=src.id, sender_id=src.id, sender=src.to_snapshot() if hasattr(src, 'to_snapshot') else None,
                                                         player_id=pid, name=str(name), value=int(value or 0)),))


# ---- text
@_dc24(frozen=True, slots=True, eq=False)
class JoinValue(_VE):
    parts: tuple

    def eval(self, ctx, **kwargs):
        out = []
        for p in self.parts:
            v = evaluate_expr(p, ctx=ctx, **kwargs)
            if isinstance(v, list):
                v = v[0] if v else ''
            out.append(str(getattr(v, 'name', v)) if v is not None else '')
        return ''.join(out)[:200]

    def __repr__(self):
        return f'JOIN{self.parts!r}'


@_dc24(frozen=True, slots=True, eq=False)
class CardNamedSelector(_TS):
    name: object

    def eval(self, ctx, **kwargs):
        n = evaluate_expr(self.name, ctx=ctx, **kwargs)
        try:
            return [ctx.game.content.cards.get_by_name(str(n))]
        except (KeyError, LookupError, ValueError):
            return []

    def __repr__(self):
        return f'CARD_NAMED({self.name!r})'


# ---- card memory (tags) and shared numbers
def _tag_key24(tag):
    return f'wz:tag:{str(tag).strip().lower()[:24]}'


class SetTag(_A24):
    target: _Arg24['Entity'] = _Arg24(many=True)
    tag: _Arg24[str] = _Arg24()
    value: _Arg24[int] = _Arg24()
    visible: _Arg24[bool] = _Arg24(default=False)

    def execute(self, target, tag, value, visible, *, ctx, **kwargs):
        if not hasattr(target, 'state'):
            return _AO24(success=False)
        k = _tag_key24(tag)
        target.state[k] = int(value)
        shown = dict(target.state.get('wz:shown') or {})
        if visible:
            shown[str(tag).strip()[:24]] = k
            target.state['wz:shown'] = shown
        return _AO24(success=True, affected=[target])


@_dc24(frozen=True, slots=True, eq=False)
class TagValue(_VE):
    selector: object
    tag: str

    def eval(self, ctx, **kwargs):
        ents = self.selector.eval(ctx=ctx, **kwargs) if hasattr(self.selector, 'eval') else []
        for e in ents or ():
            st = getattr(e, 'state', None)
            if st is not None:
                return int(st.get(_tag_key24(self.tag), 0))
        return 0

    def __repr__(self):
        return f'TAG({self.selector!r}, {self.tag!r})'


@_dc24(frozen=True, slots=True, eq=False)
class TagPredicate(_Pred):
    tag: str
    op: object
    value: object

    def test(self, entity, ctx, **kwargs):
        st = getattr(entity, 'state', None)
        v = int(st.get(_tag_key24(self.tag), 0)) if st is not None else 0
        return bool(self.op(v, evaluate_expr(self.value, ctx=ctx)))

    def __repr__(self):
        return f'TAG({self.tag!r}) {self.op.__name__} {self.value!r}'


def _player_of24(ent, game):
    if isinstance(ent, _P24):
        return ent
    cid = getattr(ent, 'controller_id', None)
    return game.player(cid) if cid is not None else None


class SetShared(_A24):
    player: _Arg24['Player'] = _Arg24()
    name: _Arg24[str] = _Arg24()
    value: _Arg24[int] = _Arg24()

    def execute(self, player, name, value, *, ctx, **kwargs):
        p = _player_of24(player, ctx.game)
        if p is None:
            return _AO24(success=False)
        p.state[f'wz:shared:{str(name).strip().lower()[:24]}'] = int(value)
        return _AO24(success=True)


@_dc24(frozen=True, slots=True, eq=False)
class SharedValue(_VE):
    player: object
    name: str

    def eval(self, ctx, **kwargs):
        ps = self.player.eval(ctx=ctx, **kwargs)
        p = _player_of24(ps[0], ctx.game) if ps else None
        return int(p.state.get(f'wz:shared:{self.name.strip().lower()[:24]}', 0)) if p is not None else 0

    def __repr__(self):
        return f'SHARED({self.player!r}, {self.name!r})'


# ---- small readers
@_dc24(frozen=True, slots=True, eq=False)
class FatigueValue(_VE):
    player: object

    def eval(self, ctx, **kwargs):
        ps = self.player.eval(ctx=ctx, **kwargs)
        p = _player_of24(ps[0], ctx.game) if ps else None
        # fatigue_counter is the next fatigue hit; the damage so far is 1 + 2 + … + (counter)
        n = int(getattr(p, 'fatigue_counter', 0) or 0) if p is not None else 0
        return n * (n + 1) // 2

    def __repr__(self):
        return f'FATIGUE({self.player!r})'


@_dc24(frozen=True, slots=True, eq=False)
class CreatorSelector(_TS):
    selector: object

    def eval(self, ctx, **kwargs):
        out = []
        for c in self.selector.eval(ctx=ctx, **kwargs):
            cid = getattr(c, 'creator_id', None)
            if cid is None:
                continue
            try:
                out.append(ctx.game.entity(cid))
            except KeyError:
                pass
        return out

    def __repr__(self):
        return f'CREATOR({self.selector!r})'


# ---- insteadOf: damaged, healed, drawing
_INSTEAD24 = ('damaged', 'healed', 'drawing')


class _ClearBusy24(_A24):
    holder: _Arg24[object] = _Arg24(raw=True)
    key: _Arg24[str] = _Arg24(raw=True)

    def execute(self, holder, key, *, ctx, **kwargs):
        holder.state.pop(key, None)
        return _AO24(success=True)


def _instead_of24(game, event, subject, amount, other):
    """The first card in play with an "instead of <event>" power that applies: [ActionCall…] or None."""
    for ent in game._iter_event_sources():
        for ev, cond, eff in getattr(type(ent), 'wz_instead24', ()):
            if ev != event:
                continue
            mine = (ent.id == getattr(subject, 'id', None)) if event != 'drawing' else (getattr(subject, 'id', None) == getattr(ent, 'controller_id', None))
            if not mine:
                continue
            key = f'wz:busy:{event}'
            if ent.state.get(key):
                return None  # inside its own replacement: this one happens normally
            vars_ = {'_wz_instead_amount': amount, '_wz_instead_source': [other] if other is not None else []}
            if cond is not None and not bool(evaluate_expr(cond, ctx=ActionContext(game=game, source=ent, vars=dict(vars_)))):
                continue
            ent.state[key] = True
            return [_AC24(eff, source=ent, vars=vars_), _AC24(_ClearBusy24(holder=ent, key=key), source=ent)]
    return None


_i24_orig_apply_damage = _Game24.apply_damage


def _i24_apply_damage(self, target, damage, source, kind, **kw):
    if damage > 0 and isinstance(target, _Mon24) and target.zone is _Z24.BOARD:
        calls = _instead_of24(self, 'damaged', target, damage, source)
        if calls:
            return _G19.DamageApplyResult(prevented_by='instead', extra_actions=calls)
    return _i24_orig_apply_damage(self, target, damage, source, kind, **kw)


_Game24.apply_damage = _i24_apply_damage
_i24_orig_heal = _STD24.Heal.execute


def _i24_heal(self, target, amount, *, ctx, **kwargs):
    if amount > 0 and isinstance(target, (_Mon24, _P24)):
        calls = _instead_of24(ctx.game, 'healed', target, amount, ctx.source)
        if calls:
            return _AO24(success=True, action_calls=calls)
    return _i24_orig_heal(self, target, amount, ctx=ctx, **kwargs)


_STD24.Heal.execute = _i24_heal
_i24_orig_draw = _STD24.perform_card_draw


def _i24_draw(player, card, reason, *, ctx):
    if reason not in ('game_start', 'mulligan') and getattr(card, 'zone', None) is _Z24.DECK:
        calls = _instead_of24(ctx.game, 'drawing', player, 1, card)
        if calls:
            return _AO24(success=True, action_calls=calls)
    return _i24_orig_draw(player, card, reason, ctx=ctx)


_STD24.perform_card_draw = _i24_draw


@_dc24(frozen=True, slots=True, eq=False)
class InsteadAmount(_VE):
    def eval(self, ctx, **kwargs):
        return int(ctx.vars.get('_wz_instead_amount', 0) or 0)

    def __repr__(self):
        return 'INSTEAD_AMOUNT'


@_dc24(frozen=True, slots=True, eq=False)
class InsteadSource(_TS):
    def eval(self, ctx, **kwargs):
        return list(ctx.vars.get('_wz_instead_source') or [])

    def __repr__(self):
        return 'INSTEAD_SOURCE'


# ---- watchers ("When … becomes true")
_W24 = {'any': False}
_i24_orig_resolve_one = _Game24._resolve_one


def _i24_resolve_one(self, pending):
    res = _i24_orig_resolve_one(self, pending)
    if _W24['any']:
        try:
            sources = list(self._iter_event_sources())
        except Exception:  # noqa: BLE001
            sources = []
        for ent in sources:
            for i, (cond, eff) in enumerate(getattr(type(ent), 'wz_watchers24', ())):
                try:
                    now = bool(evaluate_expr(cond, ctx=ActionContext(game=self, source=ent)))
                except Exception:  # noqa: BLE001
                    now = False
                key = f'wz:watch:{i}'
                before = ent.state.get(key)
                ent.state[key] = now
                if now and before is False:
                    self.enqueue_actions(eff, source=ent)
    return res


_Game24._resolve_one = _i24_resolve_one


# ---- say
class Say(_A24):
    text: _Arg24[str] = _Arg24()

    def execute(self, text, *, ctx, **kwargs):
        line = str(text or '').strip()[:200]
        if not line:
            return _AO24(success=False)
        game = ctx.game
        n = getattr(game, '_wz_say_n', 0) + 1
        try:
            game._wz_say_n = n
        except AttributeError:
            pass
        key = f'wz-say-{n}'
        try:
            import wz_text  # Boss Mode: UC's dialogue box shows the line
            wz_text.ENTRIES[key] = line
        except ImportError:
            pass
        q = getattr(game, 'wz_dialogs', None)
        if q is None:
            q = []
            try:
                game.wz_dialogs = q
            except AttributeError:
                pass
        q.append({'translationId': key, 'avatar': None, 'sound': None, 'force': False})
        return _AO24(success=True)


# ---- cost changes
class CostChange(_A24):
    player: _Arg24['Player'] = _Arg24()
    predicate: _Arg24[object] = _Arg24(raw=True)
    amount: _Arg24[int] = _Arg24()
    mode: _Arg24[str] = _Arg24(default='reduce')
    scope: _Arg24[str] = _Arg24(default='next_one')

    def execute(self, player, predicate, amount, mode, scope, *, ctx, **kwargs):
        p = _player_of24(player, ctx.game)
        if p is None:
            return _AO24(success=False)
        p.state['wz:costs'] = list(p.state.get('wz:costs') or []) + [{'pred': predicate, 'amount': int(amount), 'mode': mode, 'scope': scope,
                                                                    'from': getattr(ctx.source, 'id', None)}]
        ctx.game.rules.invalidate()
        return _AO24(success=True)


class _CostSource24:
    __slots__ = ('id', 'player')

    def __init__(self, player):
        self.player = player
        self.id = 2_000_000_000 + int(player.id)

    def _ok(self, c, card, game):
        if getattr(card, 'controller_id', None) != self.player.id or getattr(card, 'zone', None) is not _Z24.HAND:
            return False
        pred = c['pred']
        if pred is None:
            return True
        try:
            return bool(pred.test(entity=card, ctx=ActionContext(game=game, source=self.player)))
        except Exception:  # noqa: BLE001
            return False

    def iter_modifiers(self, game):
        for i, c in enumerate(self.player.state.get('wz:costs') or ()):
            layer = _M24.CostLayer.SET if c['mode'] == 'set' else _M24.CostLayer.ADD
            n = c['amount']
            yield _M24.IntModifier(kind=_M24.ModKind.COST, layer=layer, source=self, description=f'wz cost change {i}',
                                   applies=lambda q, _c=c: self._ok(_c, q.card, q.game),
                                   apply=(lambda v, q, _n=n: _n) if c['mode'] == 'set' else (lambda v, q, _n=n: v - _n))


_i24_orig_sources = _M24.RulesEngine.iter_modifier_sources


def _i24_sources(self):
    yield from _i24_orig_sources(self)
    for p in self.game.players.values():
        if p.state.get('wz:costs'):
            yield _CostSource24(p)


_M24.RulesEngine.iter_modifier_sources = _i24_sources


def _i24_used_costs(game, results):
    for r in results or ():
        if type(r).__name__ != 'CardPlayedResult':
            continue
        try:
            card = game.entity(r.card_id)
            p = game.player(card.controller_id)
        except (KeyError, AttributeError):
            continue
        lst = p.state.get('wz:costs')
        if not lst:
            continue
        src = _CostSource24(p)
        for i, c in enumerate(lst):
            if c['scope'] != 'next_one' or c.get('from') == card.id:  # (the card that made it doesn't use it up)
                continue
            pred = c['pred']
            ok = True
            if pred is not None:
                try:
                    ok = bool(pred.test(entity=card, ctx=ActionContext(game=game, source=p)))
                except Exception:  # noqa: BLE001
                    ok = False
            if ok:
                p.state['wz:costs'] = lst[:i] + lst[i + 1:]
                game.rules.invalidate()
                break


_i24_prev_resolve = _Game24._resolve_one


def _i24_resolve_costs(self, pending):
    res = _i24_prev_resolve(self, pending)
    if res:
        _i24_used_costs(self, res)
    return res


_Game24._resolve_one = _i24_resolve_costs


# ---- grant a power
_i24_orig_get_ability = _Ent24.get_ability
_i24_orig_has_ability = _Ent24.has_ability


def _i24_get_ability(self, ability):
    own = _i24_orig_get_ability(self, ability)
    extra = (self.state.get('wz:grants') or {}).get(getattr(ability, 'value', ability)) if hasattr(self, 'state') else None
    if not extra:
        return own
    effs = ([own] if own is not None else []) + list(extra)
    out = effs[0]
    for e in effs[1:]:
        out = _fx24(out) >> _fx24(e)
    return out


def _i24_has_ability(self, ability):
    if _i24_orig_has_ability(self, ability):
        return True
    return bool((self.state.get('wz:grants') or {}).get(getattr(ability, 'value', ability))) if hasattr(self, 'state') else False


_Ent24.get_ability = _i24_get_ability
_Ent24.has_ability = _i24_has_ability


class GrantPower(_A24):
    target: _Arg24['Entity'] = _Arg24(many=True)
    ability: _Arg24[str] = _Arg24(raw=True)
    effect: _Arg24[object] = _Arg24(raw=True)

    def execute(self, target, ability, effect, *, ctx, **kwargs):
        if not hasattr(target, 'state'):
            return _AO24(success=False)
        g = dict(target.state.get('wz:grants') or {})
        g[ability] = list(g.get(ability) or []) + [effect]
        target.state['wz:grants'] = g
        return _AO24(success=True, affected=[target])


# ---- deck, board, tribes, transform, artifacts
class ShuffleDeck(_A24):
    player: _Arg24['Player'] = _Arg24()

    def execute(self, player, *, ctx, **kwargs):
        p = _player_of24(player, ctx.game)
        cards = list(p.deck.cards) if p is not None else []
        if len(cards) < 2:
            return _AO24(success=bool(cards))
        ctx.game.rng.shuffle(cards)
        for i, c in enumerate(cards):
            p.deck.put(c.id, i)
        return _AO24(success=True)


class MoveSlot(_A24):
    target: _Arg24['Monster'] = _Arg24()
    slot: _Arg24[int] = _Arg24()

    def execute(self, target, slot, *, ctx, **kwargs):
        if not isinstance(target, _Mon24) or target.zone is not _Z24.BOARD:
            return _AO24(success=False)
        p = ctx.game.player(target.controller_id)
        n = p.board.MAX_CARDS
        slot = int(slot)
        if not (0 <= slot < n) or p.board[slot] is not None or slot == target.pos or _slot_blocked19(ctx.game, p, slot):
            return _AO24(success=False)
        ctx.game.move_card(target, target.controller_id, _Z24.BOARD, pos=slot)
        ctx.game.rules.invalidate()
        return _AO24(success=True, affected=[target])


_i24_orig_tribes = _Card24.tribes
_i24_orig_has_tribe = _Card24.has_tribe


def _i24_tribes_of(card):
    base = tuple(_i24_orig_tribes.fget(card))
    ch = card.state.get('wz:tribes') if hasattr(card, 'state') else None
    if not ch:
        return base
    if ch.get('clear'):
        base = ()
    out = [t for t in base if t not in ch.get('removed', ())]
    out += [t for t in ch.get('added', ()) if t not in out]
    return tuple(out)


def _i24_has_tribe(self, tribe):
    if not (hasattr(self, 'state') and self.state.get('wz:tribes')):
        return _i24_orig_has_tribe(self, tribe)
    ts = _i24_tribes_of(self)
    return tribe in ts or _Tribe24.ALL in ts


_Card24.tribes = property(_i24_tribes_of)
_Card24.has_tribe = _i24_has_tribe


class ChangeTribe(_A24):
    target: _Arg24['Card'] = _Arg24(many=True)
    tribe: _Arg24[object] = _Arg24(default=None)
    mode: _Arg24[str] = _Arg24(default='add')

    def execute(self, target, tribe, mode, *, ctx, **kwargs):
        if not isinstance(target, _Card24):
            return _AO24(success=False)
        ch = dict(target.state.get('wz:tribes') or {'added': (), 'removed': ()})
        if mode == 'clear':
            ch = {'clear': True, 'added': (), 'removed': ()}
        elif tribe is not None:
            t = tribe if isinstance(tribe, _Tribe24) else _Tribe24[str(tribe)]
            if mode == 'add':
                ch['added'] = tuple(x for x in ch.get('added', ()) if x != t) + (t,)
                ch['removed'] = tuple(x for x in ch.get('removed', ()) if x != t)
            else:
                ch['removed'] = tuple(x for x in ch.get('removed', ()) if x != t) + (t,)
                ch['added'] = tuple(x for x in ch.get('added', ()) if x != t)
        target.state['wz:tribes'] = ch
        ctx.game.rules.invalidate()
        return _AO24(success=True, affected=[target])


class TransformKeep(_A24):
    target: _Arg24['Card'] = _Arg24(many=True)
    new_card: _Arg24['Card'] = _Arg24()
    keep: _Arg24[str] = _Arg24(default='none')

    def execute(self, target, new_card, keep, *, ctx, **kwargs):
        calls = [_AC24(_STD24.TransformCard(target=target, new_card=new_card), source=ctx.source)]
        if keep == 'buffs' and isinstance(target, _Mon24) and isinstance(new_card, _Mon24):
            b = target.buffs
            if b.attack or b.max_hp or b.cost:
                calls.append(_AC24(_STD24.Buff(target=new_card, attack=b.attack, hp=b.max_hp, cost=b.cost), source=ctx.source))
        return _AO24(success=True, action_calls=calls)


class TakeControl(_A24):
    target: _Arg24['Monster'] = _Arg24(many=True)
    player: _Arg24['Player'] = _Arg24()

    def execute(self, target, player, *, ctx, **kwargs):
        p = _player_of24(player, ctx.game)
        if not isinstance(target, _Mon24) or target.zone is not _Z24.BOARD or p is None or target.controller_id == p.id:
            return _AO24(success=False)
        ok, pos, _why = ctx.game.resolve_summon_position(p, None)
        if not ok:
            return _AO24(success=False)
        ctx.game.move_card(target, p.id, _Z24.BOARD, pos=pos)
        ctx.game.rules.invalidate()
        return _AO24(success=True, affected=[target])


class RemoveArtifact(_A24):
    artifact: _Arg24['Entity'] = _Arg24(many=True)

    def execute(self, artifact, *, ctx, **kwargs):
        try:
            p = ctx.game.player(artifact.controller_id)
        except (KeyError, AttributeError):
            return _AO24(success=False)
        if artifact not in (p.artifacts or []):
            return _AO24(success=False)
        artifact.active = False
        p.artifacts = [a for a in p.artifacts if a is not artifact]
        ctx.game.rules.invalidate()
        return _AO24(success=True, affected=[artifact])


class CopyKeywords(_A24):
    target: _Arg24['Card'] = _Arg24(many=True)
    source: _Arg24['Card'] = _Arg24(preserve_list=True)
    which: _Arg24[str] = _Arg24(default='positive')

    def execute(self, target, source, which, *, ctx, **kwargs):
        srcs = source if isinstance(source, list) else [source]
        if not isinstance(target, _Card24):
            return _AO24(success=False)
        calls = []
        for kw in _KW24:
            if kw is _KW24.NONE or (which == 'positive' and kw.name not in _POSITIVE_KW24):
                continue
            if any(isinstance(s, _Card24) and s is not target and s.has_keyword(kw) for s in srcs) and not target.has_keyword(kw):
                calls.append(_AC24(_STD24.AddKeyword(target=target, keyword=kw), source=ctx.source))
        return _AO24(success=bool(calls), action_calls=calls)


for _n24, _spec24 in {
    'action.copy_keywords': ActionSpec(CopyKeywords, selectors=('target', 'source'), choices=(('which', ('all', 'positive')),)),
    'action.buff_for': ActionSpec(BuffFor, selectors=('target',), values=('attack', 'hp', 'turns')),
    'action.keyword_for': ActionSpec(KeywordFor, selectors=('target',), values=('turns',), enums=(('keyword', _KW24),)),
    'action.send_signal': ActionSpec(SendSignal, values=('name', 'value')),
    'action.set_tag': ActionSpec(SetTag, selectors=('target',), values=('tag', 'value', 'visible')),
    'action.set_shared': ActionSpec(SetShared, selectors=('player',), values=('name', 'value')),
    'action.say': ActionSpec(Say, values=('text',)),
    'action.shuffle_deck': ActionSpec(ShuffleDeck, selectors=('player',)),
    'action.move_slot': ActionSpec(MoveSlot, selectors=('target',), values=('slot',)),
    'action.change_tribe': ActionSpec(ChangeTribe, selectors=('target',), enums=(('tribe', _Tribe24),), choices=(('mode', ('add', 'remove', 'clear')),)),
    'action.transform_keep': ActionSpec(TransformKeep, selectors=('target', 'new_card'), choices=(('keep', ('none', 'buffs')),)),
    'action.remove_artifact': ActionSpec(RemoveArtifact, selectors=('artifact',)),
    'action.take_control': ActionSpec(TakeControl, selectors=('target', 'player')),
}.items():
    IR._ACTIONS[_n24] = _spec24


# ---- the compiler
_i24_orig_effect = IRCompiler._effect
_i24_orig_value24 = IRCompiler._value
_i24_orig_selector24 = IRCompiler._selector
_i24_orig_predicate24 = IRCompiler._predicate
_i24_orig_infer24 = IRCompiler._inferred_value_type
_OPS24 = {'eq': _op24.eq, 'ne': _op24.ne, 'lt': _op24.lt, 'le': _op24.le, 'gt': _op24.gt, 'ge': _op24.ge}
_GRANT_ABILITIES24 = ('magic', 'dust', 'turn_start', 'turn_end', 'support', 'shock', 'bullseye', 'delay')


def _txt24(self, raw, key, path, node_id, n=24):
    v = raw.get(key)
    if type(v) is not str or not v.strip() or len(v) > n:
        self._fail('INVALID_IR_FIELD', f'{key!r} needs 1 to {n} characters.', path=f'{path}.{key}', node_id=node_id)
    return v.strip()


def _i24_effect(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node in _SIGNALS24:
        self._node(raw, path=path, depth=depth)
        return JumpEffect(node)
    if node == 'effect.for_range':
        _, node_id = self._node(raw, path=path, depth=depth)
        a = self._value_input(raw, 'start', path=path, depth=depth, allow_target=allow_target)
        b = self._value_input(raw, 'end', path=path, depth=depth, allow_target=allow_target)
        idx = None
        if raw.get('indexVariable') is not None:
            idx = self._variable(raw['indexVariable'], path=f'{path}.indexVariable', node_id=node_id)
        out = ForRange(a, b, self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=allow_target), idx)
        return _loop_jumps24(raw, out)
    if node == 'effect.later':
        _, node_id = self._node(raw, path=path, depth=depth)
        when = raw.get('when')
        if when not in ('turn_end', 'next_turn_start', 'my_next_turn_start'):
            self._fail('INVALID_IR_FIELD', 'when must be turn_end, next_turn_start or my_next_turn_start.', path=f'{path}.when', node_id=node_id)
        return LaterEffect(when, self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=False))
    if node == 'action.cost_change':
        _, node_id = self._node(raw, path=path, depth=depth)
        pred = None
        if raw.get('predicate') is not None:
            pred = self._predicate(raw['predicate'], path=f'{path}.predicate', depth=depth + 1, allow_target=allow_target)
        if raw.get('mode', 'reduce') not in ('reduce', 'set') or raw.get('scope', 'next_one') not in ('next_one', 'this_turn'):
            self._fail('INVALID_IR_FIELD', 'mode is reduce or set; scope is next_one or this_turn.', path=path, node_id=node_id)
        act = CostChange(player=self._selector_input(raw, 'player', path=path, depth=depth, allow_target=allow_target),
                         predicate=pred, amount=self._value_input(raw, 'amount', path=path, depth=depth, allow_target=allow_target),
                         mode=raw.get('mode', 'reduce'), scope=raw.get('scope', 'next_one'))
        return _Atomic(act)
    if node == 'action.grant_power':
        _, node_id = self._node(raw, path=path, depth=depth)
        ab = raw.get('ability')
        if ab not in _GRANT_ABILITIES24:
            self._fail('INVALID_IR_FIELD', f'ability must be one of {", ".join(_GRANT_ABILITIES24)}.', path=f'{path}.ability', node_id=node_id)
        eff = self._effect_input(raw, 'effect', path=path, depth=depth, allow_target=False)
        return _Atomic(GrantPower(target=self._selector_input(raw, 'target', path=path, depth=depth, allow_target=allow_target), ability=ab, effect=eff))
    out = _i24_orig_effect(self, raw, path=path, depth=depth, allow_target=allow_target)
    if node in _LOOP_NODES24:
        out = _loop_jumps24(raw, out)
    return out


def _loop_jumps24(raw, out):
    body = raw.get('effect')
    uses_c = _has_node24(body, ('effect.continue',), stop_at=_LOOP_NODES24)
    uses_b = _has_node24(body, ('effect.break',), stop_at=_LOOP_NODES24)
    if not (uses_b or uses_c):
        return out
    if uses_c and hasattr(out, 'effect'):
        out = _dcs24.replace(out, effect=Catch24(out.effect, _Continue24))
    return Catch24(out, _Break24) if uses_b else out


def _i24_value(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'value.join':
        _, node_id = self._node(raw, path=path, depth=depth)
        parts = raw.get('parts')
        if type(parts) is not list or not 1 <= len(parts) <= 8:
            self._fail('INVALID_IR_FIELD', 'join needs 1 to 8 parts.', path=f'{path}.parts', node_id=node_id)
        return JoinValue(tuple(self._value(p, path=f'{path}.parts[{i}]', depth=depth + 1, allow_target=allow_target) for i, p in enumerate(parts)))
    if node == 'value.tag':
        _, node_id = self._node(raw, path=path, depth=depth)
        return TagValue(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target), _txt24(self, raw, 'tag', path, node_id))
    if node == 'value.shared':
        _, node_id = self._node(raw, path=path, depth=depth)
        return SharedValue(self._selector_input(raw, 'player', path=path, depth=depth, allow_target=allow_target), _txt24(self, raw, 'name', path, node_id))
    if node == 'value.fatigue':
        self._node(raw, path=path, depth=depth)
        return FatigueValue(self._selector_input(raw, 'player', path=path, depth=depth, allow_target=allow_target))
    if node == 'value.instead_amount':
        self._node(raw, path=path, depth=depth)
        return InsteadAmount()
    return _i24_orig_value24(self, raw, path=path, depth=depth, allow_target=allow_target)


def _i24_infer(self, raw):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'value.join':
        return str
    if node in ('value.tag', 'value.shared', 'value.fatigue', 'value.instead_amount'):
        return int
    return _i24_orig_infer24(self, raw)


def _i24_selector(self, raw, *, path, depth, allow_target):
    node = raw.get('node') if type(raw) is dict else None
    if node == 'selector.card_named':
        self._node(raw, path=path, depth=depth)
        return CardNamedSelector(self._value_input(raw, 'value', path=path, depth=depth, allow_target=allow_target))
    if node == 'selector.creator':
        self._node(raw, path=path, depth=depth)
        return CreatorSelector(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target))
    if node == 'selector.instead_source':
        self._node(raw, path=path, depth=depth)
        return InsteadSource()
    return _i24_orig_selector24(self, raw, path=path, depth=depth, allow_target=allow_target)


def _i24_predicate(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'predicate.tag_compare':
        _, node_id = self._node(raw, path=path, depth=depth)
        op = _OPS24.get(raw.get('operator'))
        if op is None:
            self._fail('INVALID_IR_FIELD', 'Unknown operator.', path=f'{path}.operator', node_id=node_id)
        return TagPredicate(_txt24(self, raw, 'tag', path, node_id), op,
                            self._value_input(raw, 'value', path=path, depth=depth, allow_target=allow_target))
    return _i24_orig_predicate24(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._effect = _i24_effect
IRCompiler._value = _i24_value
IRCompiler._inferred_value_type = _i24_infer
IRCompiler._selector = _i24_selector
IRCompiler._predicate = _i24_predicate

# text variables
_i24_orig_vars = IRCompiler._compile_variables


def _i24_compile_variables(self, raw_variables, *args, **kwargs):
    texts = []
    if type(raw_variables) is list:
        fixed = []
        for raw in raw_variables:
            if type(raw) is dict and raw.get('type') == 'text':
                texts.append((raw.get('name'), raw.get('initial')))
                raw = dict(raw, type='integer')
                raw.pop('initial', None)
            fixed.append(raw)
        raw_variables = fixed
    out = _i24_orig_vars(self, raw_variables, *args, **kwargs)
    for name, init in texts:
        old = self.variables.get(name)
        if old is None:
            continue
        v = _Var24(str, default=str(init) if type(init) is str else '')
        v.name = old.name
        self.variables[name] = v
    return out


IRCompiler._compile_variables = _i24_compile_variables


# programs: stop catchers, break / continue only inside loops, insteadOf 24 events, watchers
_i24_orig_compile = IRCompiler.compile


def _jumps_ok24(self, raw, path, in_loop=False):
    if isinstance(raw, list):
        for i, x in enumerate(raw):
            _jumps_ok24(self, x, f'{path}[{i}]', in_loop)
        return
    if not isinstance(raw, dict):
        return
    node = raw.get('node')
    if node in ('effect.break', 'effect.continue') and not in_loop:
        self._fail('JUMP_OUTSIDE_LOOP', f'"{node.split(".")[1]}" only works inside a repeat or for-every loop.', path=path, node_id=raw.get('nodeId'))
    for k, v in raw.items():
        if k != 'nodeId':
            _jumps_ok24(self, v, f'{path}.{k}', in_loop or (node in _LOOP_NODES24 and k == 'effect'))


def _i24_compile(self):
    raw = self.entity.implementation
    extra_instead, watchers_raw = [], []
    if type(raw) is dict:
        try:
            _jumps_ok24(self, {k: raw.get(k) for k in ('abilities', 'reactions', 'insteadOf', 'watchers')}, f'{self.entity.path}.implementation')
        except _Abort24:
            return None
        all_instead = raw.get('insteadOf')
        if type(all_instead) is list:
            extra_instead = [it for it in all_instead if type(it) is dict and it.get('event') in _INSTEAD24]
            if extra_instead:
                raw['insteadOf'] = [it for it in all_instead if it not in extra_instead]
        watchers_raw = raw.get('watchers') or []
    try:
        prog = _i24_orig_compile(self)
    finally:
        if extra_instead:
            raw['insteadOf'] = all_instead
    if prog is None or type(raw) is not dict:
        return prog
    p = f'{self.entity.path}.implementation'
    try:
        inst = []
        seen = set()
        for i, it in enumerate(extra_instead):
            ev = it['event']
            if ev in seen:
                self._fail('INVALID_INSTEAD', f'Only one "instead of {ev}".', path=f'{p}.insteadOf')
            seen.add(ev)
            if ev == 'damaged' and self.entity.kind != 'monster':
                self._fail('INVALID_INSTEAD', '"Instead of being damaged" is for monsters.', path=f'{p}.insteadOf')
            cond = None
            if it.get('condition') is not None:
                cond = self._condition(it['condition'], path=f'{p}.insteadOf.condition', depth=1, allow_target=False)
            if it.get('effect') is None:
                self._fail('MISSING_INPUT', '"Instead of" needs something to do.', path=f'{p}.insteadOf.effect')
            inst.append((ev, cond, self._effect(it['effect'], path=f'{p}.insteadOf.effect', depth=1, allow_target=False)))
        if type(watchers_raw) is not list or len(watchers_raw) > 4:
            self._fail('INVALID_WATCHERS', 'watchers must be a list of at most 4.', path=f'{p}.watchers')
        watchers = []
        for i, w in enumerate(watchers_raw):
            if type(w) is not dict or w.get('condition') is None or w.get('effect') is None:
                self._fail('INVALID_WATCHERS', 'A "when … becomes true" needs a condition and something to do.', path=f'{p}.watchers[{i}]')
            watchers.append((self._condition(w['condition'], path=f'{p}.watchers[{i}].condition', depth=1, allow_target=False),
                             self._effect(w['effect'], path=f'{p}.watchers[{i}].effect', depth=1, allow_target=False)))
    except _Abort24:
        return None
    if _has_node24(raw, ('effect.stop',)):
        abilities = {k: Catch24(v, _Stop24) for k, v in prog.abilities.items()}
        reactions = tuple(_dcs24.replace(r, effect=Catch24(r.effect, _Stop24)) for r in prog.reactions)
        changes = {'abilities': abilities, 'reactions': reactions}
        if hasattr(prog, 'instead'):
            changes['instead'] = tuple((ev, c, Catch24(e, _Stop24)) for ev, c, e in prog.instead)
        prog = _dcs24.replace(prog, **changes)
        inst = [(ev, c, Catch24(e, _Stop24)) for ev, c, e in inst]
        watchers = [(c, Catch24(e, _Stop24)) for c, e in watchers]
    if inst or watchers:
        base = {f.name: getattr(prog, f.name) for f in _dc_fields(type(prog))}
        prog = WzProgram24(**base, instead24=tuple(inst), watchers=tuple(watchers))
    return prog


@_dc24(frozen=True, slots=True)
class WzProgram24(WzCompiledProgram):
    instead24: tuple = ()
    watchers: tuple = ()


IRCompiler.compile = _i24_compile
_i24_orig_make = _RT.make_scripted_type


def _i24_make_scripted_type(base, definition, *, attributes=None):
    cls = _i24_orig_make(base, definition, attributes=attributes)
    prog = definition.program
    if getattr(prog, 'instead24', ()):
        cls.wz_instead24 = prog.instead24
    if getattr(prog, 'watchers', ()):
        cls.wz_watchers24 = prog.watchers
        _W24['any'] = True
    return cls


_RT.make_scripted_type = _i24_make_scripted_type
_BLD.make_scripted_type = _i24_make_scripted_type


# A visible card memory shows on the card as a counter ("WzCounter" power icon with its number). The match page
# (Boss Mode) draws that icon; the serializer is only there when the bridge is loaded.
def _i24_counters():
    try:
        from deltacards.app.websocket import serializers as _SER
    except Exception:  # noqa: BLE001  (the editor's engine has no bridge)
        return
    cls = getattr(_SER, 'ViewSerializer', None)
    if cls is None or getattr(cls, '_wz24', False):
        return
    orig = cls.__dict__.get('_status_views')
    orig_fn = orig.__func__ if isinstance(orig, staticmethod) else orig

    def _status_views(card):
        out = list(orig_fn(card))
        st = getattr(card, 'state', None)
        if isinstance(st, dict):
            for label, key in (st.get('wz:shown') or {}).items():
                out.append({'name': 'WzCounter', 'counter': int(st.get(key, 0)), 'displayCounter': True, 'wzLabel': label})
        return out

    cls._status_views = staticmethod(_status_views)
    cls._wz24 = True


_i24_counters()
WZ_EXT_VERSION = 18


# 25. DC Editor 0.29.0: block tracing in Test my Card. Off unless TRACE['on'] is set before a pack is compiled
#     (Boss Mode's card test does it for DC Editor cards only). It changes nothing that's compiled: the compiler
#     notes which engine action each block (nodeId) became, and running that action appends
#     (content id, nodeId, turn) to TRACE['log'], which the page takes with trace_take(). Only actions are noted.
from deltacards.actions.base import Action as _Act25
from deltacards.scripted.ir import _CompileAbort  # noqa: F401  (items 9 and 18 catch it by this name; it was never imported)
from deltacards.engine.effects import Atomic as _Atom25

TRACE = {'on': False, 'log': [], 'max': 400}
_TRACE_MAP25 = {}  # id(action) -> (content id, nodeId)
_TRACE_KEEP25 = []  # the noted actions, kept alive so their ids stay theirs

_i25_orig_effect = IRCompiler._effect


def _i25_note(obj, cid, node_id):
    if isinstance(obj, _Act25):
        act = obj
    else:
        act = getattr(obj, 'action', None)
        if not isinstance(act, _Act25):
            return
    if id(act) not in _TRACE_MAP25:
        _TRACE_MAP25[id(act)] = (cid, node_id)
        _TRACE_KEEP25.append(act)


def _i25_effect(self, raw, *, path, depth, allow_target):
    out = _i25_orig_effect(self, raw, path=path, depth=depth, allow_target=allow_target)
    if TRACE['on'] and type(raw) is dict and isinstance(raw.get('nodeId'), str) and str(raw.get('node', '')).startswith('action.'):
        try:
            _i25_note(out, getattr(self.entity, 'content_id', None), raw['nodeId'])
        except Exception:  # noqa: BLE001  (tracing never stops a card from compiling)
            pass
    return out


IRCompiler._effect = _i25_effect
_i25_orig_atomic = _Game24._resolve_atomic_action


def _i25_resolve_atomic(self, pending, *args, **kwargs):
    hit = _TRACE_MAP25.get(id(pending.action)) if _TRACE_MAP25 else None
    if hit is None:
        return _i25_orig_atomic(self, pending, *args, **kwargs)
    before = len(self.action_log)
    out = _i25_orig_atomic(self, pending, *args, **kwargs)
    if len(self.action_log) > before:  # it ran (not only split into one step per target, nor fizzled)
        log = TRACE['log']
        log.append({'cid': hit[0], 'node': hit[1], 'turn': getattr(self, 'turn', None)})
        if len(log) > TRACE['max']:
            del log[:len(log) - TRACE['max']]
    return out


_Game24._resolve_atomic_action = _i25_resolve_atomic


def trace_take():
    """The steps since the last call (and forgets them)."""
    out = list(TRACE['log'])
    TRACE['log'].clear()
    return out


def trace_reset():
    TRACE['log'].clear()
    _TRACE_MAP25.clear()
    _TRACE_KEEP25.clear()


WZ_EXT_VERSION = 19


# 26. Custom souls and spells of several souls (Wizascript 1.10.0, 2026-12-24).
#   a. A spell's definition may have "wzSouls": the souls it belongs to, by name ("PATIENCE") or by the UUID of a custom
#      soul (its "soulId" may be such a UUID too). A spell of several souls counts as a spell of each of them, everywhere
#      the game compares souls (deck building, "a spell of your soul", "another soul's spell"); it's drawn as the first one.
#   b. An artifact whose definition has "wzSoul": {"spells": [soul, ...]} becomes a Soul: its blocks run as the soul's
#      passive. Its id is soul_key(uuid). "spells" = other souls whose spells its decks may also have. Those spells still
#      belong to their own soul, so effects that ask for a card's soul don't change. Its counter is shown by the player's name.
import re as _re26
from deltacards.model.souls import Soul as _Soul26

_SOUL_UUID26 = _re26.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')


def soul_key(soul):
    """The engine's (and the page's) name of a soul: a custom soul's UUID -> WZS..., others as they are."""
    return 'WZS' + soul.replace('-', '').upper() if _SOUL_UUID26.match(soul) else soul


class MultiSoul(str):
    """The soul of a spell that belongs to several: reads as the first one, equals each of them."""

    def __new__(cls, first, souls=()):
        self = str.__new__(cls, first)
        self.souls = frozenset(str(s) for s in souls) | {str.__str__(self)}
        return self

    def __getnewargs__(self):
        return str.__str__(self), tuple(self.souls)

    def __eq__(self, other):
        if isinstance(other, MultiSoul):
            return bool(self.souls & other.souls)
        return isinstance(other, str) and other in self.souls

    def __ne__(self, other):
        return not self == other

    __hash__ = str.__hash__


def _souls26(raw, what):
    if type(raw) is not list or len(raw) > 60 or any(type(s) is not str or not (_SOUL_UUID26.match(s) or _re26.match(r'^[A-Z][A-Z_]{1,40}$', s)) for s in raw):
        raise ValueError(f'{what} must be a list of souls.')
    return list(dict.fromkeys(soul_key(s) for s in raw))


_i26_orig_parse = _VAL._parse_definition


def _i26_parse(raw, kind, *, limits, base):
    if type(raw) is dict and kind == 'spell':
        souls = raw.get('wzSouls')
        if souls is None and type(raw.get('soulId')) is str and _SOUL_UUID26.match(raw['soulId']):
            souls = [raw['soulId']]
        if souls:
            souls = _souls26(souls, 'wzSouls')
            for s in souls:
                if not s.startswith('WZS') and s not in base.souls:
                    raise ValueError('Spell uses an unknown Soul.')
            out = _i26_orig_parse(dict(raw, soulId=None), kind, limits=limits, base=base)
            out['soulId'] = souls[0] if len(souls) == 1 else MultiSoul(souls[0], souls)
            return out
    if type(raw) is dict and kind == 'artifact' and raw.get('wzSoul') is not None:
        spells = _souls26((raw['wzSoul'].get('spells') if type(raw['wzSoul']) is dict else None) or [], 'wzSoul.spells')
        out = _i26_orig_parse(dict(raw, rarity='LEGENDARY', questGoal=None, initialCounter=raw.get('initialCounter') or 0), kind, limits=limits, base=base)
        out['wzSoul'] = tuple(spells)
        return out
    return _i26_orig_parse(raw, kind, limits=limits, base=base)


_VAL._parse_definition = _i26_parse


class ScriptedSoul(_Soul26):
    __slots__ = ('counter', 'active')
    initial_counter = 0
    wz_spell_souls = ()

    def __init__(self, id, controller_id):
        super().__init__(id, controller_id)
        self.counter = self.initial_counter
        self.active = True


_i26_orig_build_artifact = _BLD._build_artifact_registration


def _i26_build_artifact(entity, assigned_id, program):
    reg = _i26_orig_build_artifact(entity, assigned_id, program)
    d = entity.definition
    if d.get('wzSoul') is None:
        return reg
    key = soul_key(entity.content_id)
    impl = _BLD.make_scripted_type(
        ScriptedSoul, _SDef(content_id=entity.content_id, kind=entity.kind, program=program),
        attributes={'definition_id': key, 'name': d['name'], 'initial_counter': d['initialCounter'], 'wz_spell_souls': d['wzSoul']})
    return _dcs.replace(reg, kind='soul', content_id=key, implementation=impl,
                        presentation=_BLD._presentation(kind='soul', content_id=key, definition=d, image=_BLD._scripted_image(d['image'])))


_BLD._build_artifact_registration = _i26_build_artifact


# c. value.soul {soul}: a soul, to compare a card's or a player's soul with (a name, or a custom soul's UUID).
_i26_orig_value = IRCompiler._value


def _i26_value(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'value.soul':
        _, node_id = self._node(raw, path=path, depth=depth)
        try:
            return LiteralValue(_souls26([raw.get('soul')], 'soul')[0])
        except ValueError:
            self._fail('UNKNOWN_SOUL', 'Pick a soul.', path=f'{path}.soul', node_id=node_id)
    return _i26_orig_value(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._value = _i26_value


def soul_takes(soul_type, card_soul):
    """Whether a deck of this soul may have a spell of card_soul: its own, or one of a soul it lists."""
    return card_soul == soul_type.definition_id or any(card_soul == s for s in getattr(soul_type, 'wz_spell_souls', ()))


WZ_EXT_VERSION = 20

# 27. More for the Card Gallery's cards (Wizascript 1.10.0, 2026-12-25). The first part is the same as in gallery-boss/cards.py:
#     both can be loaded in a match, and whichever comes first installs it (deltacards.actions.results._wz27).
#   a. Events: wz_turn_ended (a player's turn ends, after their Turn end effects), wz_program (a Program effect was paid;
#      amount), wz_candy_healed (Candy healed a monster; amount).
#   b. action.take_less {target, amount}: takes that much less DMG from all sources, until Silenced or off the board.
#      action.random_magic {}: a random non-TOKEN monster's Magic, with this as its source and a random target.
#   c. implementation.wzRules: lends {affects: predicate, keywords: [..]} (ally monsters that fit have them while this is on
#      the board); paysProgram n (ally Program effects costing up to n deal DMG to this instead of spending G); locksCards
#      condition (this card's player can't play cards while it's true); fromHand true (its reactions work from the hand too).
# ---- shared engine pieces (batch 4; the same block is item 27 of Wizascript's wz_ir_ext.py: whichever loads first installs it)
import deltacards.engine.timing_windows as _tw27
import deltacards.actions.results as _res27
from deltacards.actions.base import ActionContext as _Ctx27, evaluate_expr as _eval27, Action as _Action27, ActionCall as _Call27, ActionOutcome as _Outcome27, Arg as _Arg27
from deltacards.actions.standard import SpendGold as _Spend27, Hit as _Hit27, AdvanceTurn as _Advance27, TriggerAbility as _Trigger27
from deltacards.engine.game import Game as _Game27
from deltacards.engine.modifiers import RulesEngine as _Rules27, IntModifier as _Mod27, ModKind as _Kind27, DamageLayer as _DLayer27
from deltacards.model.cards import Card as _Card27, Monster as _Monster27
from deltacards.model.enums import Ability as _Ab27, CardKeyword as _Kw27, CardStatusId as _St27, CardZone as _Zone27


def _install27():
    from dataclasses import dataclass
    from typing import ClassVar
    from deltacards.model.entity import Entity

    # "a turn ends" (either player's; after their Turn end effects) and "a Program effect is triggered", as events
    @dataclass(slots=True, kw_only=True)
    class TurnEndedResult(_res27.ActionResult):
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        player_id: object

    @dataclass(slots=True, kw_only=True)
    class ProgramTriggeredResult(_res27.ActionResult):
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        player_id: object
        amount: int

    # Candy heals its monster directly at the end of its owner's turn (no healing event): told here, for "whenever this is healed"
    @dataclass(slots=True, kw_only=True)
    class CandyHealedResult(_res27.ActionResult):
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        player_id: object
        monster_id: int
        amount: int

    class AnnounceCandy(_Action27):
        healed: _Arg27[object] = _Arg27(raw=True)

        def execute(self, healed, *, ctx, **kwargs):
            return _Outcome27(success=True, presentation_results=(), results=[
                CandyHealedResult(source_id=m.id, player_id=m.controller_id, monster_id=m.id, amount=n) for m, n in healed])

    class AnnounceTurnEnd(_Action27):
        player: _Arg27['Player'] = _Arg27()

        def execute(self, player, *, ctx, **kwargs):
            return _Outcome27(success=True, results=[TurnEndedResult(source_id=player.id, player_id=player.id)], presentation_results=())

    orig_end = _tw27.run_player_end_turn_window

    def end_window(ctx, player):
        candy = [(m, m.hp_missing) for m in player.board.cards if m.keywords & _Kw27.CANDY]
        gen, sent, first = orig_end(ctx, player), None, True
        while True:
            try:
                item = gen.send(sent)
            except StopIteration:
                return
            if first:
                first = False
                healed = [(m, before - m.hp_missing) for m, before in candy if before > m.hp_missing]
                if healed:
                    yield AnnounceCandy(healed=healed)
            if isinstance(item, _Advance27):
                yield AnnounceTurnEnd(player=player)
            sent = yield item

    _tw27.run_player_end_turn_window = end_window
    import deltacards.actions.standard as std
    if hasattr(std, 'run_player_end_turn_window'):
        std.run_player_end_turn_window = end_window

    # Rules a card's class can carry (blocks: implementation "wzRules"):
    #   wz_pays_program = 5             ally Program effects costing up to that deal DMG to this instead of spending G
    #   wz_lends = (predicate, keywords)  ally monsters the predicate fits have these keywords while this is on the board
    #   wz_locks_cards = condition      while it's true, this card's player can't play cards
    #   wz_from_hand = True             its event reactions also work from its owner's hand
    for name, value in (('wz_pays_program', 0), ('wz_lends', None), ('wz_locks_cards', None), ('wz_from_hand', False)):
        setattr(Entity, name, value)
    orig_spend = _Spend27.execute

    def spend(self, player, amount, allow_partial, reason, card, is_generated, *, ctx, **kwargs):
        if reason != 'program':
            return orig_spend(self, player, amount, allow_partial, reason, card, is_generated, ctx=ctx, **kwargs)
        paid = next((m for m in player.board.cards if 0 < amount <= m.wz_pays_program and not m.silenced), None)
        note = lambda: ProgramTriggeredResult(source_id=ctx.source.id, player_id=player.id, amount=amount)
        if paid is not None:
            return _Outcome27(success=True, results=[note()], presentation_results=(), affected=[player],
                              action_calls=[_Call27(_Hit27(target=paid, damage=amount), source=ctx.source)])
        out = orig_spend(self, player, amount, allow_partial, reason, card, is_generated, ctx=ctx, **kwargs)
        if out.success:
            shown = list(out.results)
            out.results = [*shown, note()]
            out.presentation_results = shown
        return out

    _Spend27.execute = spend

    # "takes N less DMG": a status, so Silence and leaving the board end it and exact copies keep it. It shows as a number on the card.
    tough = object.__new__(_St27)
    tough._name_, tough._value_, tough.__objclass__, tough._sort_order_ = 'WZ_TOUGH', 'wz_tough', _St27, 99   # (shown as the Armor icon with its number)
    try:
        import wz_text   # Boss Mode's own texts: what hovering the icon says
        wz_text.ENTRIES['status-wz-tough'] = "This monster takes that much less {{DMG}} from all sources. (Positive status effect)"
    except ImportError:
        pass

    class ToughMods:
        def __init__(self, card, n):
            self.id, self.card, self.n = card.id, card, n

        def iter_modifiers(self, game):
            card, n = self.card, self.n
            yield _Mod27(kind=_Kind27.DAMAGE, layer=_DLayer27.ADD, source=card, description=f'Takes {n} less DMG',
                         applies=lambda q: q.target is card, apply=lambda dmg, q: dmg - n)

    orig_sources = _Rules27.iter_modifier_sources

    def sources(self):
        yield from orig_sources(self)
        for player in self.game.players.values():
            for card in player.board.cards:
                n = card.statuses.get(tough, 0)
                if n:
                    yield ToughMods(card, n)

    _Rules27.iter_modifier_sources = sources

    class TakeLess(_Action27):
        target: _Arg27['Monster'] = _Arg27(many=True)
        amount: _Arg27[int] = _Arg27()

        def execute(self, target, amount, *, ctx, **kwargs):
            if not isinstance(target, _Monster27) or target.zone is not _Zone27.BOARD or amount <= 0:
                return _Outcome27(success=False)
            target.set_status(tough, target.statuses.get(tough, 0) + amount)
            return _Outcome27(success=True, affected=[target])

    # keywords a card lends its allies
    def aura_of(card):
        out = _Kw27.NONE
        if isinstance(card, _Monster27) and card.zone is _Zone27.BOARD and card.game is not None:
            for o in card.game.players[card.controller_id].board.cards:
                lends = o.wz_lends
                if lends is not None and not o.__dict__.get('_wz_kw', _Kw27.NONE) & _Kw27.SILENCED \
                        and lends[0].test(entity=card, ctx=_Ctx27(game=card.game, source=o)):
                    out |= lends[1]
        return out

    def get_kw(self):
        own = self.__dict__.get('_wz_kw', _Kw27.NONE)
        return own | aura_of(self)

    def set_kw(self, value):
        own = self.__dict__.get('_wz_kw', _Kw27.NONE)
        lent = aura_of(self) & ~own if hasattr(self, '_zone') and hasattr(self, 'game') else _Kw27.NONE
        self.__dict__['_wz_kw'] = value & ~lent

    _Card27.keywords = property(get_kw, set_kw)
    orig_add = _Card27.add_keyword

    def add_keyword(self, keyword):
        self.__dict__['_wz_kw'] = self.__dict__.get('_wz_kw', _Kw27.NONE) | keyword   # really its own, aura or not
        self._invalidate_rules()

    _Card27.add_keyword = add_keyword

    orig_exact = _Card27.copy_exact_state_from

    def copy_exact(self, other):
        orig_exact(self, other)
        self.__dict__['_wz_kw'] = other.__dict__.get('_wz_kw', _Kw27.NONE) & ~_Kw27.HASTE   # not what an aura lent it
        self._invalidate_rules()

    _Card27.copy_exact_state_from = copy_exact

    orig_can = _Game27.can_play_from_hand

    def can_play(self, player, card_id, pos=None):
        for e in (*player.artifacts, *player.board.cards):
            if e.wz_locks_cards is not None and getattr(e, 'active', True) and not getattr(e, 'silenced', False) \
                    and bool(_eval27(e.wz_locks_cards, ctx=_Ctx27(game=self, source=e))):
                return False, 'cannot_play'
        return orig_can(self, player, card_id, pos)

    _Game27.can_play_from_hand = can_play

    orig_events = _Game27._iter_event_sources_of_player

    def event_sources(self, player, board_only=False):
        yield from orig_events(self, player, board_only)
        if not board_only:
            for c in list(player.hand.cards):
                if c.wz_from_hand:
                    yield c

    _Game27._iter_event_sources_of_player = event_sources

    # a random monster's Magic, as if `source` had it: random target, random choices
    class RandomMagic(_Action27):
        def execute(self, *, ctx, **kwargs):
            game, me = ctx.game, ctx.source
            if not isinstance(me, _Card27):
                return _Outcome27(success=False)
            player = game.player(me.controller_id)
            pool = []
            for t in game.content.cards.templates:
                if t.id >= 1_000_000 or t.type.name != 'MONSTER' or t.rarity.name == 'TOKEN':
                    continue
                pool.append(t)
            rng = game.rng
            for _ in range(200):
                t = rng.choice(pool)
                donor = game.create_card(t.id, controller_id=player.id, creator_id=me.id, creator_base_identity=me.base_identity)
                effect = donor.get_ability(_Ab27.MAGIC)
                if effect is None:
                    continue
                target = None
                if donor.targets is not None:
                    options = [o for o in game.play_target_options(card=donor, player=player) if o is not me]
                    if not options:
                        continue
                    target = rng.choice(options)
                return _Outcome27(success=True, affected=[me], action_calls=[
                    _Call27(effect, source=me, env={'target': target, 'loop_copy': None, '_auto_choose': True, 'wz_magic_of': t.name})])
            return _Outcome27(success=False)

    # a spell of several souls: its soul reads as the first one and equals each of them (like wz_ir_ext 26)
    class MultiSoul(str):
        def __new__(cls, first, souls=()):
            self = str.__new__(cls, first)
            self.souls = frozenset(str.__str__(s) for s in souls) | {str.__str__(self)}
            return self

        def __getnewargs__(self):
            return str.__str__(self), tuple(self.souls)

        def __eq__(self, other):
            if hasattr(other, 'souls'):
                return bool(self.souls & other.souls)
            return isinstance(other, str) and other in self.souls

        def __ne__(self, other):
            return not self == other

        __hash__ = str.__hash__

    class Wz27:
        pass
    api = Wz27()
    api.MultiSoul, api.CandyHealed = MultiSoul, CandyHealedResult
    api.TurnEnded, api.ProgramTriggered, api.TOUGH, api.TakeLess, api.RandomMagic = \
        TurnEndedResult, ProgramTriggeredResult, tough, TakeLess, RandomMagic
    _res27._wz27 = api


if not hasattr(_res27, '_wz27'):
    _install27()
WZ27 = _res27._wz27

# the blocks for the pieces above
IR._EVENTS['wz_turn_ended'] = IR.EventSpec(WZ27.TurnEnded, live_roles={'subject': ('player_id',), 'player': ('player_id',)}, snapshot_roles={}, value_fields={})
IR._EVENTS['wz_program'] = IR.EventSpec(WZ27.ProgramTriggered, live_roles={'subject': ('player_id',), 'player': ('player_id',)}, snapshot_roles={}, value_fields={'amount': int})
IR._EVENTS['wz_candy_healed'] = IR.EventSpec(WZ27.CandyHealed, live_roles={'subject': ('monster_id',), 'monster': ('monster_id',), 'player': ('player_id',)}, snapshot_roles={}, value_fields={'amount': int, 'monster_id': int})
IR._ACTIONS['action.take_less'] = ActionSpec(WZ27.TakeLess, selectors=('target',), values=('amount',))
IR._ACTIONS['action.random_magic'] = ActionSpec(WZ27.RandomMagic)
_RULES27 = {'lends': ('monster',), 'paysProgram': ('monster',), 'locksCards': ('monster', 'artifact'), 'fromHand': ('monster', 'spell')}
_i27_orig_compile = IRCompiler.compile


def _i27_compile(self):
    prog = _i27_orig_compile(self)
    raw = self.entity.implementation
    rules = raw.get('wzRules') if type(raw) is dict else None
    if prog is None or rules is None:
        return prog
    p = f'{self.entity.path}.implementation.wzRules'
    out = {}
    try:
        if type(rules) is not dict or not rules:
            self._fail('INVALID_RULES', 'wzRules must say at least one rule.', path=p)
        for k, v in rules.items():
            if self.entity.kind not in _RULES27.get(k, ()):
                self._fail('INVALID_RULES', f'{k!r} isn\'t a rule for a {self.entity.kind}.', path=p)
            if k == 'lends':
                kws = v.get('keywords') if type(v) is dict else None
                if type(kws) is not list or not kws or any(x not in _Kw27.__members__ or x in ('NONE', 'SILENCED') for x in kws):
                    self._fail('INVALID_RULES', 'Pick the keywords it gives.', path=f'{p}.lends.keywords')
                flags = _Kw27.NONE
                for x in kws:
                    flags |= _Kw27[x]
                if v.get('affects') is None:
                    self._fail('MISSING_INPUT', 'Say which ally monsters get them.', path=f'{p}.lends.affects')
                out['wz_lends'] = (self._predicate(v['affects'], path=f'{p}.lends.affects', depth=1, allow_target=False), flags)
            elif k == 'paysProgram':
                if type(v) is not int or not 1 <= v <= 99:
                    self._fail('INVALID_RULES', 'The highest cost it pays must be 1-99.', path=f'{p}.paysProgram')
                out['wz_pays_program'] = v
            elif k == 'locksCards':
                out['wz_locks_cards'] = self._condition(v, path=f'{p}.locksCards', depth=1, allow_target=False)
            elif v is True:
                out[{'fromHand': 'wz_from_hand', 'overheal': 'wz_overheal', 'noTurnDraw': 'wz_no_turn_draw'}[k]] = True   # (the last two: item 28)
    except _Abort24:
        return None
    base = {f.name: getattr(prog, f.name) for f in _dc_fields(type(prog))}
    return WzProgram27(**base, rules27=out)


@_dc24(frozen=True, slots=True)
class WzProgram27(WzProgram24):
    rules27: object = None


IRCompiler.compile = _i27_compile
_i27_orig_make = _RT.make_scripted_type


def _i27_make_scripted_type(base, definition, *, attributes=None):
    cls = _i27_orig_make(base, definition, attributes=attributes)
    for k, v in (getattr(definition.program, 'rules27', None) or {}).items():
        setattr(cls, k, v)
    return cls


_RT.make_scripted_type = _i27_make_scripted_type
_BLD.make_scripted_type = _i27_make_scripted_type

WZ_EXT_VERSION = 21

# 28. For the Card Gallery's 2026-12-30 cards (Wizascript 1.10.1). The first part is the same as in gallery-boss/cards.py:
#    whichever loads first installs it, so change both together.
#   a. Event wz_hand_erased: a card is Erased from its owner's hand by one of their own cards or effects (Chainsaw's Need reads
#      it as history: "cards you Erased from your hand this turn").
#   b. action.to_dustpile {target, controller}: new monsters straight to that player's dustpile (not summoned, not killed).
#   c. action.remove_positive {target}: loses its good keywords, Dodge, Loop and "takes N less DMG" (stat buffs stay).
def _install28():
    from dataclasses import dataclass
    from typing import ClassVar
    from deltacards.actions.standard import Erase as _Erase28
    from deltacards.model.snapshots import CardSnapshot as _Snap28

    # "you Erased a card from your hand": by one of your own cards or effects
    @dataclass(slots=True, kw_only=True)
    class HandErasedResult(_res27.ActionResult):
        history_subject_attr: ClassVar[str | None] = 'card'
        history_player_id_attr: ClassVar[str | None] = 'player_id'
        history_card_id_attr: ClassVar[str | None] = 'card_id'
        player_id: object
        card_id: int
        card: _Snap28

    orig_erase = _Erase28.execute

    def erase(self, target, *, ctx, **kwargs):
        mine = isinstance(target, _Card27) and target.zone is _Zone27.HAND \
            and getattr(ctx.source, 'controller_id', None) == target.controller_id
        snap = target.to_snapshot() if mine else None
        out = orig_erase(self, target, ctx=ctx, **kwargs)
        if mine and out.success:
            shown = list(out.results)
            out.results = [*shown, HandErasedResult(source_id=ctx.source.id, player_id=target.controller_id, card_id=target.id, card=snap)]
            out.presentation_results = shown
        return out

    _Erase28.execute = erase

    # new monsters straight to the dustpile (nothing is summoned or killed)
    class ToDustpile(_Action27):
        target: _Arg27['Monster'] = _Arg27(many=True)
        controller: _Arg27['Player'] = _Arg27()

        def execute(self, target, controller, *, ctx, **kwargs):
            if not isinstance(target, _Monster27) or target.zone is not _Zone27.INVALID or target.death_finalization_locks > 0:
                return _Outcome27(success=False)
            ctx.game.move_card(target, controller.id, _Zone27.DUSTPILE)
            return _Outcome27(success=True, affected=[target])

    # the good keywords and statuses (stat buffs stay)
    good = (_Kw27.TAUNT | _Kw27.CHARGE | _Kw27.HASTE | _Kw27.ARMOR | _Kw27.CANDY | _Kw27.TRANSPARENCY | _Kw27.INVULNERABLE
            | _Kw27.DARKSPAWN | _Kw27.FLOWERY_POWER)

    class RemovePositive(_Action27):
        target: _Arg27['Card'] = _Arg27(many=True)

        def execute(self, target, *, ctx, **kwargs):
            if not isinstance(target, _Card27) or target.zone not in (_Zone27.BOARD, _Zone27.HAND, _Zone27.DECK, _Zone27.INVALID):
                return _Outcome27(success=False)
            target.keywords &= ~good
            for status in (_St27.DODGE, _St27.LOOP, _res27._wz27.TOUGH):
                target.statuses.pop(status, None)
            target._invalidate_rules()
            return _Outcome27(success=True, affected=[target])

    # two more rules a card's class can carry (blocks: wzRules overheal, noTurnDraw):
    #   wz_overheal = True       healing past its full HP becomes +HP (Bubble Lad)
    #   wz_no_turn_draw = True   its player doesn't draw a card at the start of their turn (Giant Hand)
    from deltacards.model.entity import Entity
    from deltacards.actions.standard import DrawNext as _Next28
    Entity.wz_overheal = False
    Entity.wz_no_turn_draw = False
    # on the monster's own heal(), which every heal ends in: the Heal action and Candy's, which has no action
    orig_heal = _Monster27.heal

    def heal(self, amount):
        over = self.wz_overheal and self.zone is _Zone27.BOARD and not self.silenced
        missing = self.hp_missing if over else 0
        out = orig_heal(self, amount)
        if over and int(amount) > missing:
            self.buff(0, 0, int(amount) - missing, None, None, None)
        return out

    _Monster27.heal = heal
    # the turn-start draw is in the start window: left out there
    orig_start = _tw27.run_player_start_turn_window

    def start_window(ctx, player):
        gen, sent = orig_start(ctx, player), None
        while True:
            try:
                item = gen.send(sent)
            except StopIteration:
                return
            if isinstance(item, _Next28) and getattr(item, 'reason', None) == 'turn_start' and any(
                    e.wz_no_turn_draw and not getattr(e, 'silenced', False) and getattr(e, 'active', True)
                    for e in (*player.board.cards, *player.artifacts)):
                sent = None
                continue
            sent = yield item

    _tw27.run_player_start_turn_window = start_window
    import deltacards.actions.standard as std
    if hasattr(std, 'run_player_start_turn_window'):
        std.run_player_start_turn_window = start_window

    class Wz28:
        pass
    api = Wz28()
    api.HandErased, api.ToDustpile, api.RemovePositive = HandErasedResult, ToDustpile, RemovePositive
    _res27._wz28 = api


if not hasattr(_res27, '_wz28'):
    _install28()
WZ28 = _res27._wz28

#   d. action.turn_off_soul {}: while this artifact is active, your SOUL's own effect does nothing (The SOUL). The same hooks are at the
#      end of gallery-boss/cards.py.
#   e. selector.copy_as_was {selector, controller}: exact copies of recorded monsters (history), as they were at that moment, at full HP.
#   f. History entries of damage also have killed and excess_damage. An Aura on a monster may be "always" (on the board and in hand).
from deltacards.engine import timing_windows as _tw28
from deltacards.actions.results import MonsterKilledResult as _Killed28


def _soul_off28(player):
    return any(a.active and a.state.get('wz:soul_off') for a in player.artifacts)


if not getattr(_Game27, '_wz_soul_off', False):
    _Game27._wz_soul_off = True
    _sources28, _mods28, _valid28 = _Game27._iter_event_sources_of_player, _Rules27.iter_modifier_sources, _tw28._resolve_valid_source

    def _sources_soul28(self, player, board_only=False):
        for e in _sources28(self, player, board_only):
            if not (e is player.soul and _soul_off28(player)):
                yield e

    def _mods_soul28(self):
        off = {id(p.soul) for p in self.game.players.values() if _soul_off28(p)}
        for e in _mods28(self):
            if id(e) not in off:
                yield e

    def _valid_soul28(entry, ctx, player):
        if entry.bucket == 'soul' and _soul_off28(player):
            return None
        return _valid28(entry, ctx, player)

    _Game27._iter_event_sources_of_player = _sources_soul28
    _Rules27.iter_modifier_sources = _mods_soul28
    _tw28._resolve_valid_source = _valid_soul28


class TurnOffSoul(_Action27):
    def execute(self, *, ctx, **kwargs):
        if not hasattr(ctx.source, 'state') or not hasattr(ctx.source, 'active'):
            return _Outcome27(success=False)
        ctx.source.state['wz:soul_off'] = True
        return _Outcome27(success=True)


@dataclass(frozen=True, slots=True, eq=False)
class CopyAsWasSelector(_TS):
    selector: object
    controller: object

    def eval(self, ctx, **kwargs):
        who = self.controller.eval(ctx=ctx, **kwargs)
        out = []
        for e in (self.selector.eval(ctx=ctx, **kwargs) if who else ()):
            snap = e.monster if isinstance(e, _Killed28) else getattr(e, 'card', None) or getattr(e, 'monster', e)
            if not hasattr(snap, 'template') or not hasattr(snap, 'active_abilities'):
                continue
            c = ctx.game.create_card(snap.template.id, controller_id=who[0].id)
            c.base, c.buffs = _replace28(snap.base), _replace28(snap.buffs)
            c.keywords = snap.keywords & ~_Kw27.HASTE
            c.statuses, c.active_abilities = dict(snap.statuses), set(snap.active_abilities)
            out.append(c)
        return out

    def __repr__(self):
        return f'COPY_AS_WAS({self.selector!r}, {self.controller!r})'


from dataclasses import replace as _replace28
HISTORY_FIELDS += ('killed', 'excess_damage')
AURA_WHILE['monster'] += ('always',)
_i28_orig_selector = IRCompiler._selector


def _i28_selector(self, raw, *, path, depth, allow_target):
    if type(raw) is dict and raw.get('node') == 'selector.copy_as_was':
        self._node(raw, path=path, depth=depth)
        return CopyAsWasSelector(self._selector_input(raw, 'selector', path=path, depth=depth, allow_target=allow_target),
                                 self._selector_input(raw, 'controller', path=path, depth=depth, allow_target=allow_target))
    return _i28_orig_selector(self, raw, path=path, depth=depth, allow_target=allow_target)


IRCompiler._selector = _i28_selector
_RULES27.update(overheal=('monster',), noTurnDraw=('monster', 'artifact'))   # (g. healing past full HP becomes +HP; no card at your turn start)
IR._ACTIONS['action.turn_off_soul'] = ActionSpec(TurnOffSoul)
IR._EVENTS['wz_hand_erased'] = IR.EventSpec(WZ28.HandErased, live_roles={'subject': ('card_id',), 'card': ('card_id',), 'player': ('player_id',), 'source': ('source_id',)},
                                            snapshot_roles={'card': 'card'}, value_fields={'card_id': int})
IR._ACTIONS['action.to_dustpile'] = ActionSpec(WZ28.ToDustpile, selectors=('target', 'controller'))
IR._ACTIONS['action.remove_positive'] = ActionSpec(WZ28.RemovePositive, selectors=('target',))

WZ_EXT_VERSION = 22

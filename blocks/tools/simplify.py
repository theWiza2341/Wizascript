"""Shorter block code for the same card (DC Editor 0.26.0, "Layer B"). The translator writes conditions the long way
round (they come from Python handlers): a reaction's condition is "the event's subject, keep only those that …,
keep only those that …", and a yes/no check is "(… exists) = true". These rules rewrite them into the plain
conditions the block format has had since wz_ir_ext 8:

  B1  a reaction condition filter(filter(event_snapshot(subject), P1), P2) whose predicates don't look at the
      candidate  ->  P1 and P2 (a predicate.and, or the one predicate)
  B2  compare(exists(S), eq, true)  ->  exists(S);   compare(exists(S), eq, false)  ->  not exists(S)
      (only where a condition is expected: reaction conditions, if, and / or / not)
  B3  exists(intersection(event_snapshot(R), you | opponent | self))  ->  condition.event_is {role: R, is, who}
      (compiles to the same engine object: ExistsValue(EVENT.select(R) & WHO))

The engine code changes, so every changed card is checked against its original by seeded games (probe0_games.py),
like the first conversion. simplify(impl) returns a new implementation; nodeIds are left to stable_ids().
"""
import copy

WHO = {'selector.you': 'you', 'selector.opponent': 'opponent', 'selector.self': 'this'}
# a predicate looks at the candidate when it (or anything inside it, outside a nested selector) uses these
CANDIDATE_NODES = ('value.candidate_attribute', 'value.history_field')


def _looks_at_candidate(p):
    """True when a predicate tests the candidate itself (its attribute, name, tribe …), so it can't leave the filter."""
    if not isinstance(p, dict):
        return False
    node = p.get('node', '')
    if node in ('predicate.compare',):
        return any(_value_uses_candidate(p.get(k)) for k in ('left', 'right'))
    if node in ('predicate.and', 'predicate.or'):
        return any(_looks_at_candidate(x) for x in p.get('predicates') or [])
    if node == 'predicate.not':
        return _looks_at_candidate(p.get('predicate'))
    if node.startswith('condition.'):
        return False
    return True  # is_monster, rarity, has_tribe, attribute_compare, card_name … all test the candidate


def _value_uses_candidate(v):
    if isinstance(v, list):
        return any(_value_uses_candidate(x) for x in v)
    if not isinstance(v, dict):
        return False
    if v.get('node') in CANDIDATE_NODES:
        return True
    return any(_value_uses_candidate(x) for k, x in v.items() if k != 'nodeId')


def _is_true(v, want):
    return isinstance(v, dict) and v.get('node') == 'value.literal' and v.get('value') is want


def _cond(c, stats):
    """Rewrite a condition (something the engine reads as yes / no)."""
    if not isinstance(c, dict):
        return c
    node = c.get('node')
    if node == 'predicate.compare' and c.get('operator') == 'eq' and isinstance(c.get('left'), dict) \
            and c['left'].get('node') == 'value.exists' and (_is_true(c.get('right'), True) or _is_true(c.get('right'), False)):
        inner = _exists(c['left'], stats)
        stats['B2'] += 1
        return inner if _is_true(c['right'], True) else {'nodeId': '', 'node': 'predicate.not', 'predicate': inner}
    if node in ('predicate.and', 'predicate.or'):
        return dict(c, predicates=[_cond(x, stats) for x in c.get('predicates') or []])
    if node == 'predicate.not':
        return dict(c, predicate=_cond(c.get('predicate'), stats))
    if node == 'value.exists':
        return _exists(c, stats)
    return c


def _exists(e, stats):
    s = e.get('selector')
    if isinstance(s, dict) and s.get('node') == 'selector.intersection':
        l, r = s.get('left') or {}, s.get('right') or {}
        if l.get('node') == 'selector.event_snapshot' and r.get('node') in WHO and set(l) <= {'node', 'role', 'nodeId'} and set(r) <= {'node', 'nodeId'}:
            stats['B3'] += 1
            return {'nodeId': '', 'node': 'condition.event_is', 'role': l['role'], 'operator': 'is', 'who': WHO[r['node']]}
    return e


def _reaction_condition(c, stats):
    """B1: peel candidate-free filters off the event subject."""
    preds = []
    cur = c
    while isinstance(cur, dict) and cur.get('node') == 'selector.filter' and not _looks_at_candidate(cur.get('predicate')):
        preds.append(cur.get('predicate'))
        cur = cur.get('selector')
    if preds and isinstance(cur, dict) and cur.get('node') == 'selector.event_snapshot' and cur.get('role') == 'subject' \
            and set(cur) <= {'node', 'role', 'nodeId'}:
        stats['B1'] += 1
        preds = [_cond(p, stats) for p in reversed(preds)]  # innermost first, as the engine checks them
        return preds[0] if len(preds) == 1 else {'nodeId': '', 'node': 'predicate.and', 'predicates': preds}
    return _cond(c, stats)


def _walk(x, stats):
    """Conditions inside effects (if, repeat while …)."""
    if isinstance(x, list):
        return [_walk(v, stats) for v in x]
    if not isinstance(x, dict):
        return x
    out = {k: _walk(v, stats) for k, v in x.items()}
    if out.get('node') == 'effect.if' and 'condition' in out:
        out['condition'] = _cond(out['condition'], stats)
    return out


def simplify(impl, stats=None):
    stats = stats if stats is not None else {'B1': 0, 'B2': 0, 'B3': 0}
    out = _walk(copy.deepcopy(impl), stats)
    for r in out.get('reactions') or []:
        if r.get('condition') is not None:
            r['condition'] = _reaction_condition(r['condition'], stats)
    for r in out.get('insteadOf') or []:
        if r.get('condition') is not None:
            r['condition'] = _cond(r['condition'], stats)
    return out


def with_ids(x):
    """Every node gets a nodeId key (stable_ids() fills them in), new ones included."""
    if isinstance(x, list):
        return [with_ids(v) for v in x]
    if isinstance(x, dict):
        o = {k: with_ids(v) for k, v in x.items()}
        if 'node' in o and 'nodeId' not in o:
            o = {'nodeId': '', **o}
        return o
    return x

"""Wizascript boss AI: turn simulation ("lookahead"), like Undercards' own CPUs.

How it decides (at the boss's player-action prompts):
1. Copy the game many times (SIMS). In each copy, play out the rest of the boss's turn with a quick,
   weighted-random policy (plays > attacks > ending the turn early), answering target/option prompts
   at random. The copy stops when the turn passes to the player (end-of-turn effects included).
2. Score the board at that point (score()): HP, monsters (stats + keywords), hand size, lethal threats,
   plus any boss-specific terms (BOSS_TERMS).
3. Keep the best-scoring line and follow it step by step, targets and options included. If the real
   game stops matching the plan (a step isn't legal, or the prompt type differs), plan again.

Hidden info: inside every copy, the player's hand and deck are shuffled together and re-dealt (same
hand size), and the boss's own deck is shuffled too, so lines can't use the player's hand or either
deck order. RNG is NOT hidden: like UC's CPUs, a copy rolls the same dice the real game will
(the policy uses its own random generator, so the game's RNG stream stays in step).

Choices can't be copied mid-prompt (their callbacks point at the live game), so the planner works at
action prompts and replays the choices it planned. A choice with no plan is answered at random.

Installed as a patch of SimpleAI (before any boss file patches it), so boss rules such as Omega
Flowey's Save/Load run first and fall through to the planner. Only players listed in
game.wz_ai (pid -> settings dict) use it; everyone else keeps the engine's random AI.
"""
import copy
import random
import time

from deltacards.ai.simple import SimpleAI
from deltacards.model.enums import CardKeyword, CardStatusId, PlayerId
from deltacards.model.requests import (
    Attack, ChoiceResponse, EndTurn, PendingChoiceRequest, PendingPlayerActionRequest,
    PlayMonster, PlaySpell, PlayerActionResponse,
)

SIMS = 150                 # turn simulations per plan
TIME_BUDGET = 2.5          # seconds per plan, browser default (None = no limit; SIMS still caps it)
HIDE_PLAYER_INFO = True    # shuffle the player's hand + deck and the boss's deck in every copy
W_PLAY, W_ATTACK, W_END = 4.0, 2.0, 0.25    # rollout policy weights

STATS = {'plans': 0, 'sims': 0, 'plan_s': [], 'followed': 0, 'replans': 0, 'fail': 0}

# ---------------------------------------------------------------- scoring

KW_BONUS = {
    CardKeyword.TAUNT: 2.0, CardKeyword.ARMOR: 2.0, CardKeyword.INVULNERABLE: 4.0,
    CardKeyword.TRANSPARENCY: 1.0, CardKeyword.CANDY: 1.0, CardKeyword.KR: 1.0, CardKeyword.CHARGE: 0.5,
}


def monster_value(m):
    a, h = max(m.attack, 0), max(m.hp, 0)
    v = a + h + 0.3 * max(m.cost, 0)          # cost: a rough stand-in for abilities we don't model
    for kw, b in KW_BONUS.items():
        if m.has_keyword(kw):
            v += b
    if m.has_keyword(CardKeyword.DISARMED):
        v -= 0.7 * a
    if m.has_status(CardStatusId.PARALYZED):
        v -= 0.5 * a
    if m.has_status(CardStatusId.DODGE):
        v += 1.0
    return v


def _board(pl):
    return [c for c in pl.board.cards if c is not None]


def score(game, me):
    """Board value for player `me`, after his turn (higher = better for him)."""
    P = game.player(me)
    O = game.player(me.opponent())
    if game.game_over or P.hp <= 0 or O.hp <= 0:
        w = game.winner_id()
        return 1e6 if w == me else (-1e6 if w is not None else -5e5)
    mine, theirs = _board(P), _board(O)
    s = 0.0
    s += 1.2 * P.hp - 1.5 * O.hp
    s += sum(monster_value(m) for m in mine) - sum(monster_value(m) for m in theirs)
    s += 1.0 * min(len(P.hand.cards), 7) - 0.5 * min(len(O.hand.cards), 7)
    # Threats: what can hit a face next turn, if no Taunt is in the way.
    my_atk = sum(max(m.attack, 0) for m in mine if not m.has_keyword(CardKeyword.DISARMED))
    their_atk = sum(max(m.attack, 0) for m in theirs if not m.has_keyword(CardKeyword.DISARMED))
    if not any(m.has_keyword(CardKeyword.TAUNT) for m in theirs) and my_atk >= O.hp:
        s += 10
    if not any(m.has_keyword(CardKeyword.TAUNT) for m in mine) and their_atk >= P.hp:
        s -= 30
    for term in BOSS_TERMS.get(getattr(game, 'wz_ai', {}).get(me, {}).get('boss'), ()):
        s += term(game, me)
    return s


# Boss-specific incentives: boss id -> functions (game, me) -> bonus. Kept small; the general score
# above does most of the work.
def _muffet_arachnids(game, me):
    from deltacards.model.enums import Tribe
    return 1.5 * sum(1 for m in _board(game.player(me)) if m.has_tribe(Tribe.ARACHNID))


BOSS_TERMS = {
    'muffet': (_muffet_arachnids,),
}

# ---------------------------------------------------------------- copies


_TEMPLATES = {}


def _template_memo(content):
    key = id(content)
    if key not in _TEMPLATES:
        memo = {id(content): content}
        for coll in (getattr(content, 'cards', None), getattr(content, 'artifacts', None),
                     getattr(content, 'enchantments', None), getattr(content, 'souls', None)):
            ts = getattr(coll, 'templates', coll)
            for t in (ts.values() if isinstance(ts, dict) else ts or ()):
                if not isinstance(t, (int, str)):
                    memo[id(t)] = t
        _TEMPLATES[key] = memo
    return _TEMPLATES[key]


def _shared(game):
    """Objects every copy can share: the catalog and card templates (never change), and the action log's
    records (only ever appended, never edited; each copy still gets its own list)."""
    memo = dict(_template_memo(game.content))
    for rec in game.action_log:
        memo[id(rec)] = rec
    return memo


def _clone(runner):
    return copy.deepcopy(runner, _shared(runner.game))


def _hide(game, me, rng):
    """Re-deal what the boss can't know: the player's hand + deck, and both deck orders."""
    from deltacards.model.enums import CardZone
    O = game.player(me.opponent())
    n = len(O.hand.cards)
    pool = list(O.hand.cards) + list(O.deck.cards)
    rng.shuffle(pool)
    O.hand._cards = pool[:n]
    O.deck._cards = pool[n:]
    for c in O.hand._cards:
        c._zone = CardZone.HAND
    for c in O.deck._cards:
        c._zone = CardZone.DECK
    rng.shuffle(game.player(me).deck._cards)
    game.rules.invalidate()


# ---------------------------------------------------------------- rollouts


def _policy_action(game, legal, rng):
    acts = [a for a in legal if not isinstance(a, EndTurn)]
    if not acts:
        return EndTurn()
    weights = [W_PLAY if isinstance(a, (PlayMonster, PlaySpell)) else W_ATTACK for a in acts]
    acts.append(EndTurn())
    weights.append(W_END)
    return rng.choices(acts, weights)[0]


def _rollout(runner, me, rng, first=None):
    """Play out the rest of `me`'s turn in this copy. Returns (score, steps)."""
    game = runner.game
    game.wz_ai_roll = {'rng': rng, 'steps': [], 'first': first}
    ai = SimpleAI()
    for _ in range(200):
        up = runner.resolve_until_blocked(step_limit=runner.MAX_STEPS, terminate_on_step_limit=True)
        if up.game_over or game.game_over or game.turn_player.id != me or not up.pending:
            break
        for req in up.pending:
            resp = ai.choose_response(runner, req)
            ok, _ = runner.provide_input(resp)
            if not ok:
                raise RuntimeError('rollout input rejected')
    steps = game.wz_ai_roll['steps']
    return score(game, me), steps


def plan(runner, request):
    me = request.player_id
    game = runner.game
    cfg = game.wz_ai.get(me, {})
    sims = int(cfg.get('sims', SIMS))
    budget = cfg.get('time', TIME_BUDGET)
    seed_rng = random.Random(hash((game.turn, request.request_id, len(game.player(me).hand.cards))))
    legal = runner.legal_player_actions(me)
    t0 = time.perf_counter()
    best = None
    for i in range(sims):
        if budget is not None and i >= len(legal) and time.perf_counter() - t0 > budget:
            break
        try:
            r2 = _clone(runner)
            g2 = r2.game
            g2.wz_ai_mode = 'rollout'
            rng = random.Random(seed_rng.getrandbits(32))
            if cfg.get('hide', HIDE_PLAYER_INFO):
                _hide(g2, me, rng)
            first = legal[i] if i < len(legal) else None     # every first action gets tried once
            ai = SimpleAI()
            g2.wz_ai_roll = {'rng': rng, 'steps': [], 'first': first}
            ok, _ = r2.provide_input(ai.choose_response(r2, request))
            if not ok:
                continue
            s, steps = _rollout(r2, me, rng)
        except Exception as e:  # a broken copy never stops the real game
            STATS['fail'] += 1
            continue
        STATS['sims'] += 1
        if best is None or s > best[0] or (s == best[0] and len(steps) < len(best[1])):
            best = (s, steps)
    STATS['plans'] += 1
    STATS['plan_s'].append(time.perf_counter() - t0)
    game.wz_ai_plan = {'turn': game.turn, 'steps': list(best[1]) if best else [], 'score': best[0] if best else None}
    return game.wz_ai_plan


# ---------------------------------------------------------------- the SimpleAI patch


def _cfg(game, pid):
    table = getattr(game, 'wz_ai', None)
    return table.get(pid) if table else None


def install():
    if getattr(SimpleAI, '_wz_ai_patched', False):
        return
    orig_act = SimpleAI.choose_player_action_response
    orig_choice = SimpleAI.choose_choice_response

    def choose_action(self, runner, request):
        game = runner.game
        pid = request.player_id
        if _cfg(game, pid) is None:
            return orig_act(self, runner, request)
        legal = runner.legal_player_actions(pid)
        roll = getattr(game, 'wz_ai_roll', None)
        if getattr(game, 'wz_ai_mode', None) == 'rollout' and roll is not None:
            # Inside a copy: the policy picks (or the forced first action), and the step is recorded.
            first = roll.get('first')
            if first is not None and first in legal:
                act = first
            else:
                act = _policy_action(game, legal, roll['rng'])
            roll['first'] = None
            roll['steps'].append(('act', act))
            return PlayerActionResponse(request_id=request.request_id, player_id=pid, action=act)
        p = getattr(game, 'wz_ai_plan', None)
        if p and p['turn'] == game.turn and p['steps'] and p['steps'][0][0] == 'act' and p['steps'][0][1] in legal:
            STATS['followed'] += 1
            act = p['steps'].pop(0)[1]
        else:
            if p and p['turn'] == game.turn:
                STATS['replans'] += 1
            try:
                p = plan(runner, request)
            except Exception as e:      # never let the planner stop a real match
                STATS['fail'] += 1
                game.wz_ai_error = repr(e)[:300]
                return orig_act(self, runner, request)
            if p['steps'] and p['steps'][0][0] == 'act' and p['steps'][0][1] in legal:
                act = p['steps'].pop(0)[1]
            else:
                return orig_act(self, runner, request)
        return PlayerActionResponse(request_id=request.request_id, player_id=pid, action=act)

    def choose_choice(self, runner, request):
        game = runner.game
        pid = request.player_id
        if _cfg(game, pid) is None:
            return orig_choice(self, runner, request)
        ids = [o.id for o in request.prompt.options]
        roll = getattr(game, 'wz_ai_roll', None)
        if getattr(game, 'wz_ai_mode', None) == 'rollout' and roll is not None:
            pick = (roll['rng'].choice(ids),)
            roll['steps'].append(('choice', pick))
            return ChoiceResponse(request_id=request.request_id, player_id=pid, selected_option_ids=pick)
        p = getattr(game, 'wz_ai_plan', None)
        if p and p['turn'] == game.turn and p['steps'] and p['steps'][0][0] == 'choice' \
                and all(i in ids for i in p['steps'][0][1]):
            STATS['followed'] += 1
            return ChoiceResponse(request_id=request.request_id, player_id=pid,
                                  selected_option_ids=p['steps'].pop(0)[1])
        if p and p['turn'] == game.turn:
            p['steps'] = []          # off the plan: plan again at the next action prompt
        return ChoiceResponse(request_id=request.request_id, player_id=pid,
                              selected_option_ids=(random.choice(ids),))

    SimpleAI.choose_player_action_response = choose_action
    SimpleAI.choose_choice_response = choose_choice
    SimpleAI._wz_ai_patched = True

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

SIMS_PER_TURN = 100        # turn simulations per boss turn, shared by its plan and any replans
MIN_SIMS = 12              # a replan always gets at least this many
TIME_BUDGET = 2.5          # seconds per plan, browser default (None = no limit)
HIDE_PLAYER_INFO = True    # shuffle the player's hand + deck and the boss's deck in every copy
W_PLAY, W_ATTACK, W_END = 4.0, 2.0, 0.25    # rollout policy weights
W_MUST = 50.0              # rollout weight of plays/attacks the boss must not skip (MUST_PLAY, PRIORITY_TARGETS)

STATS = {'plans': 0, 'sims': 0, 'plan_s': [], 'followed': 0, 'replans': 0, 'fail': 0, 'skipped': 0}

# ---------------------------------------------------------------- scoring
# A line is scored once, after the boss's whole turn (end-of-turn effects included), so a line can take
# a "bad" step (e.g. a weak trade, a cheap spell first) when it leads somewhere better: only where the
# turn ends up counts. Events of the turn (kills, overdraws) are read from the game's log.

KW_BONUS = {
    CardKeyword.TAUNT: 2.0, CardKeyword.ARMOR: 2.0, CardKeyword.INVULNERABLE: 4.0,
    CardKeyword.TRANSPARENCY: 1.0, CardKeyword.CANDY: 1.0, CardKeyword.KR: 1.0, CardKeyword.CHARGE: 0.5,
}
W_MY_HP, W_THEIR_HP = 1.2, 1.5
KILL_W = 1.0               # per enemy monster killed this turn (on top of its board value)
OVERDRAW_W = 3.0           # per card the boss burned (drawn into a full hand) this turn
# Hand: what each extra card is worth (1st, 2nd, ...): drawing on a low hand is worth a lot, on a full one little.
HAND_MARGINAL = (2.5, 2.0, 1.5, 1.0, 0.6, 0.3, 0.1)
EXTRA_DRAW_SOULS = {'TORIEL': 1, 'ASGORE': 1}   # souls that draw extra each turn (cards in hand count as worth less)
QUEST_W = 4.0              # a quest of the boss's, all the way done (scaled by progress)
# Board margin (boss board value - player's, at the start of his turn) decides where resources go.
MARGIN_SCALE = 15.0        # a margin this big counts as fully winning / losing
SAFE_LEAD = 10.0           # winning: board lead past this counts half, so spare resources go face
# Player cards that must be answered (user, 2026-12-06).
TIMER_W = 8.0              # per Timer on the player's board (it skips the boss's turns)
DARKNESS_W = 4.0           # per counter on the player's Constricting Darkness (Titan; 7 = The Roaring)
ROARING_W = 40.0           # the player has The Roaring (Titan every turn): close to a lost game
MUST_PLAY = {'Irresistible Deal'}      # in hand at turn end = BIG SHOT!!! on himself (FREE KROMER)
PRIORITY_TARGETS = {'Timer', 'Titan Spawn'}
FIZZLE_W = 3.0             # per card played whose Magic can't work (no target for it, or its Need not met)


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


def board_margin(game, me):
    return sum(monster_value(m) for m in _board(game.player(me))) - \
        sum(monster_value(m) for m in _board(game.player(me.opponent())))


def hand_value(n, extra=0):
    return sum(HAND_MARGINAL[k] for k in range(extra, min(n + extra, len(HAND_MARGINAL))))


def _artifact(pl, name):
    for a in pl.artifacts or ():
        if getattr(a, 'active', True) and getattr(a, 'name', None) == name:
            return a
    return None


def score(game, me, ctx=None):
    """How good the game is for `me` after his turn (higher = better). ctx: margin at his turn start and
    where this turn's part of the log starts."""
    ctx = ctx or {}
    P = game.player(me)
    O = game.player(me.opponent())
    if game.game_over or P.hp <= 0 or O.hp <= 0:
        w = game.winner_id()
        return 1e6 if w == me else (-1e6 if w is not None else -5e5)
    m0 = ctx.get('margin', 0.0)
    losing = min(max(-m0 / MARGIN_SCALE, 0.0), 1.0)
    winning = min(max(m0 / MARGIN_SCALE, 0.0), 1.0)
    mine, theirs = _board(P), _board(O)
    s = 0.0
    # Board: losing -> board counts more; winning -> past a safe lead it counts half (go face instead).
    board = sum(monster_value(m) for m in mine) - sum(monster_value(m) for m in theirs)
    if winning > 0 and board > SAFE_LEAD:
        board = SAFE_LEAD + 0.5 * (board - SAFE_LEAD)
    s += (1.0 + 0.5 * losing) * board
    s += W_MY_HP * P.hp - (W_THEIR_HP * (1 - 0.4 * losing) + 1.0 * winning) * O.hp
    # Hand and quests.
    s += hand_value(len(P.hand.cards), EXTRA_DRAW_SOULS.get(getattr(P, 'starting_soul_id', None), 0))
    s -= 0.5 * min(len(O.hand.cards), 7)
    for a in P.artifacts or ():
        goal = getattr(a, 'quest_goal', None)
        if goal and getattr(a, 'active', True):
            s += QUEST_W * min(max(a.counter, 0) / goal, 1.0)
    # This turn's events.
    s -= FIZZLE_W * ctx.get('fizzles', 0)
    for r in game.log[ctx.get('log_start', len(game.log)):]:
        t = type(r).__name__
        if t == 'CardOverdrawnResult' and r.player_id == me:
            s -= OVERDRAW_W
        elif t == 'MonsterKilledResult' and getattr(r.monster, 'controller_id', None) == O.id:
            s += KILL_W
        elif t == 'CardPlayedResult' and r.player_id == me and r.has_need_condition and not r.need_fulfilled:
            s -= FIZZLE_W
    # Threats: what can hit a face next turn, if no Taunt is in the way.
    my_atk = sum(max(m.attack, 0) for m in mine if not m.has_keyword(CardKeyword.DISARMED))
    their_atk = sum(max(m.attack, 0) for m in theirs if not m.has_keyword(CardKeyword.DISARMED))
    if not any(m.has_keyword(CardKeyword.TAUNT) for m in theirs) and my_atk >= O.hp:
        s += 10
    if not any(m.has_keyword(CardKeyword.TAUNT) for m in mine) and their_atk >= P.hp:
        s -= 30
    # Player cards that must be answered.
    s -= TIMER_W * sum(1 for m in theirs if m.template_name == 'Timer')
    dark = _artifact(O, 'Constricting Darkness')
    if dark is not None:
        s -= DARKNESS_W * max(dark.counter, 0)
    if _artifact(O, 'The Roaring') is not None:
        s -= ROARING_W
    for term in BOSS_TERMS.get(getattr(game, 'wz_ai', {}).get(me, {}).get('boss'), ()):
        s += term(game, me, ctx)
    return s


# Boss-specific incentives (user, 2026-12-06): boss id -> functions (game, me, ctx) -> bonus, added to the
# general score. ctx: 'gold_end' (his gold when he ended the turn), 'fizzles', 'turn', 'log_start'.
GOLD_W = 0.7               # Toriel, Muffet: per G left at turn end (they want to play as much as possible)


def _gold_left(game, me, ctx):
    g = ctx.get('gold_end')
    return -GOLD_W * g if g is not None else 0.0


def _died_this_turn(game, me, ctx):
    """His own monsters that died during his turn (snapshots)."""
    return [r.monster for r in game.log[ctx.get('log_start', len(game.log)):]
            if type(r).__name__ == 'MonsterKilledResult' and getattr(r.monster, 'controller_id', None) == me]


SANS_BLASTER_HOLD = 3.0    # per Gaster Blaster kept in hand: spend one only for a play worth more
SANS_TRADE_W = 0.5         # extra cost of losing his own monster (x its ATK + max HP): trade only well ahead
SANS_OVERKILL_W = 0.5      # per point of spell DMG past what the target had (an 8-DMG Blaster on a 3 HP monster)


def _sans(game, me, ctx):
    s = SANS_BLASTER_HOLD * sum(1 for c in game.player(me).hand.cards if c.template_name == 'Gaster Blaster')
    s -= SANS_TRADE_W * sum(max(m.attack, 0) + max(m.max_hp, 0) for m in _died_this_turn(game, me, ctx))
    for r in game.log[ctx.get('log_start', len(game.log)):]:
        if type(r).__name__ == 'EntityDamagedResult' and getattr(r.kind, 'name', '') == 'SPELL' \
                and getattr(r.target, 'controller_id', None) == me.opponent():
            s -= SANS_OVERKILL_W * max(getattr(r, 'excess_damage', 0) or 0, 0)
    return s


ASGORE_TAG_W = 1.0         # per damaged enemy monster (his turn start kills a random damaged one)


def _asgore(game, me, ctx):
    hurt = [m for m in _board(game.player(me.opponent())) if m.hp < m.max_hp]
    if not hurt:
        return 0.0
    # The kill is random: worth about the average damaged monster, plus a bit per tagged monster.
    return ASGORE_TAG_W * len(hurt) + sum(monster_value(m) for m in hurt) / len(hurt)


JEVIL_SLOT_W = 1.0         # Spade Chaos cast this turn: per empty ally slot; any other weapon: per filled slot
SPADE_CHAOS = 449


def _jevil(game, me, ctx):
    P = game.player(me)
    cast = []
    for a in P.artifacts or ():
        if getattr(a, 'wz_cast_turn', None) == ctx.get('turn'):
            cast.append(getattr(a, 'wz_cast_id', None))
            bt = next((b for b in P.artifacts if type(b).__name__ == 'JevilBadTime'), None)
            if bt is not None:
                cast.append(getattr(bt, 'wz_cast_id', None))
    filled = len(_board(P))
    empty = P.board.MAX_CARDS - filled
    return JEVIL_SLOT_W * (empty if SPADE_CHAOS in cast else filled)


MUFFET_ARACHNID_W = 2.0    # per Arachnid on her board
MUFFET_FULL_W = 3.0        # her board full of Arachnids


def _muffet(game, me, ctx):
    from deltacards.model.enums import Tribe
    P = game.player(me)
    board = _board(P)
    n = sum(1 for m in board if m.has_tribe(Tribe.ARACHNID))
    return MUFFET_ARACHNID_W * n + (MUFFET_FULL_W if n == P.board.MAX_CARDS else 0.0)


WIZA_HOLD_W = 0.5          # per Balance counter (max 3) on each card he keeps in hand: it gets cheaper
WIZA_FIZZLE_W = 3.0        # on top of FIZZLE_W: his cards differ wildly, so wait until one can work


def _wiza(game, me, ctx):
    bal = getattr(game, 'wz_balance', None) or {}
    s = WIZA_HOLD_W * sum(min(bal.get(c.id, 0), 3) for c in game.player(me).hand.cards)
    return s - WIZA_FIZZLE_W * ctx.get('fizzles', 0)


BOSS_TERMS = {
    'sans': (_sans,),
    'toriel': (_gold_left,),
    'asgore': (_asgore,),
    'jevil': (_jevil,),
    'muffet': (_muffet, _gold_left),
    'gallery': (_wiza,),
    # 'omega': his own Save/Load scoring (omega.py)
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
    """Objects every copy can share: the catalog and card templates (never change), the action log's
    records and the results log (only ever appended, never edited; each copy still gets its own lists)."""
    memo = dict(_template_memo(game.content))
    for rec in game.action_log:
        memo[id(rec)] = rec
    for r in game.log:          # results: stamped once when recorded, never edited after
        memo[id(r)] = r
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


def _must(game, a):
    """Plays/attacks a line should almost never skip: casting a MUST_PLAY card, attacking a PRIORITY_TARGET."""
    try:
        if isinstance(a, PlaySpell) or isinstance(a, PlayMonster):
            return game.card(a.card_id).template_name in MUST_PLAY
        if isinstance(a, Attack) and not isinstance(a.defender_id, PlayerId):
            return game.card(a.defender_id).template_name in PRIORITY_TARGETS
    except Exception:
        pass
    return False


def _fizzles(game, pid, a):
    """A play whose card needs a target and has none: it gets played but its Magic is skipped."""
    try:
        if not isinstance(a, (PlaySpell, PlayMonster)):
            return False
        card = game.card(a.card_id)
        if card.targets is None:
            return False
        pos = getattr(a, 'board_slot', None)
        return len(game.play_target_options(card=card, player=game.player(pid), pos=pos)) == 0
    except Exception:
        return False


def _policy_action(game, legal, rng):
    acts = [a for a in legal if not isinstance(a, EndTurn)]
    if not acts:
        return EndTurn()
    weights = [W_MUST if _must(game, a) else (W_PLAY if isinstance(a, (PlayMonster, PlaySpell)) else W_ATTACK)
               for a in acts]
    acts.append(EndTurn())
    weights.append(W_END)
    return rng.choices(acts, weights)[0]


def _rollout(runner, me, ctx):
    """Play out the rest of `me`'s turn in this copy (its first step is already in), one decision at a time. Returns
    (score, steps)."""
    game = runner.game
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
        yield
    roll = game.wz_ai_roll
    ctx = dict(ctx, gold_end=roll.get('gold_end'), fizzles=roll.get('fizzles', 0))
    return score(game, me, ctx), roll['steps']


def _turn_ctx(game, me):
    """Per boss turn: the board margin at its start, and simulations used so far."""
    tc = getattr(game, 'wz_ai_turn', None)
    if not tc or tc['turn'] != game.turn or tc['pid'] != me:
        tc = game.wz_ai_turn = {'turn': game.turn, 'pid': me, 'used': 0, 'margin': board_margin(game, me)}
    return tc


class NeedPlan(Exception):
    """The boss has to plan now, and the match page wants to do that in small pieces (match.py catches this
    between two engine steps; nothing has happened yet for this request)."""
    def __init__(self, request):
        super().__init__('plan')
        self.request = request


def plan(runner, request):
    for _ in plan_steps(runner, request):
        pass
    return runner.game.wz_ai_plan


def plan_steps(runner, request):
    """The planning itself, a small step at a time: the caller may let the page draw in between. Only the time spent
    in here counts for the time budget, so the boss plays the same either way."""
    me = request.player_id
    game = runner.game
    cfg = game.wz_ai.get(me, {})
    tc = _turn_ctx(game, me)
    per_turn = int(cfg.get('sims', SIMS_PER_TURN))
    sims = max(MIN_SIMS, per_turn - tc['used'])
    budget = cfg.get('time', TIME_BUDGET)
    ctx = {'margin': tc['margin'], 'log_start': len(game.log), 'turn': game.turn}
    seed_rng = random.Random(hash((game.turn, request.request_id, len(game.player(me).hand.cards))))
    legal = runner.legal_player_actions(me)
    t0 = time.perf_counter()
    spent = 0.0
    best = None
    done = 0
    for i in range(sims):
        spent += time.perf_counter() - t0
        yield
        t0 = time.perf_counter()
        if budget is not None and i >= len(legal) and spent > budget:
            break
        try:
            r2 = _clone(runner)
            g2 = r2.game
            g2.wz_ai_mode = 'rollout'
            rng = random.Random(seed_rng.getrandbits(32))
            if cfg.get('hide', HIDE_PLAYER_INFO):
                _hide(g2, me, rng)
            first = legal[i] if i < len(legal) else None     # every first action gets tried once
            g2.wz_ai_roll = {'rng': rng, 'steps': [], 'first': first}
            ok, _ = r2.provide_input(SimpleAI().choose_response(r2, request))
            if not ok:
                continue
            run = _rollout(r2, me, ctx)
            while True:
                try:
                    next(run)
                except StopIteration as end:
                    s, steps = end.value
                    break
                spent += time.perf_counter() - t0
                yield
                t0 = time.perf_counter()
        except Exception:  # a broken copy never stops the real game
            STATS['fail'] += 1
            continue
        done += 1
        if best is None or s > best[0] or (s == best[0] and len(steps) < len(best[1])):
            best = (s, steps)
    tc['used'] += done
    STATS['sims'] += done
    STATS['plans'] += 1
    STATS['plan_s'].append(spent + time.perf_counter() - t0)
    game.wz_ai_plan = {'turn': game.turn, 'pid': me, 'steps': list(best[1]) if best else [], 'score': best[0] if best else None}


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
            if isinstance(act, EndTurn):
                roll['gold_end'] = game.player(pid).gold
            elif _fizzles(game, pid, act):
                roll['fizzles'] = roll.get('fizzles', 0) + 1
            roll['steps'].append(('act', act))
            return PlayerActionResponse(request_id=request.request_id, player_id=pid, action=act)
        if all(isinstance(a, EndTurn) for a in legal):
            STATS['skipped'] += 1
            return PlayerActionResponse(request_id=request.request_id, player_id=pid, action=EndTurn())
        p = getattr(game, 'wz_ai_plan', None)
        if p and p['turn'] == game.turn and p.get('pid') == pid and p['steps'] and p['steps'][0][0] == 'act' and p['steps'][0][1] in legal:
            STATS['followed'] += 1
            act = p['steps'].pop(0)[1]
        else:
            if p and p['turn'] == game.turn and p.get('pid') == pid and getattr(game, 'wz_ai_planned', None) != request.request_id:
                STATS['replans'] += 1
            if getattr(game, 'wz_ai_planned', None) == request.request_id:
                pass                # planned just now, in pieces
            elif getattr(game, 'wz_ai_pieces', False):
                raise NeedPlan(request)
            else:
                p = None
            try:
                if p is None or getattr(game, 'wz_ai_planned', None) != request.request_id:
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
        if p and p['turn'] == game.turn and p.get('pid') == pid and p['steps'] and p['steps'][0][0] == 'choice' \
                and all(i in ids for i in p['steps'][0][1]):
            STATS['followed'] += 1
            return ChoiceResponse(request_id=request.request_id, player_id=pid,
                                  selected_option_ids=p['steps'].pop(0)[1])
        if p and p['turn'] == game.turn and p.get('pid') == pid:
            p['steps'] = []          # off the plan: plan again at the next action prompt
        return ChoiceResponse(request_id=request.request_id, player_id=pid,
                              selected_option_ids=(random.choice(ids),))

    SimpleAI.choose_player_action_response = choose_action
    SimpleAI.choose_choice_response = choose_choice
    SimpleAI._wz_ai_patched = True

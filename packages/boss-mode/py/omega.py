"""
Boss: Omega Flowey (from UC's old Boss Mode, Season 46 / May 2020), for the Wizascript Boss Mode dev build.

Boss setup (done by the dev script, not here): 30 HP, a placeholder deck of 25 Dummies, soul "OMEGA_FLOWEY",
artifact Your Best Nightmare (Normal) or + Bad Time (Bad Time). At game start the soul swaps the Dummies
for his real 100-card Plant deck (OMEGA_DECK) and deals him a new opening hand.

Save / Load (rules from a recorded UC match + the user, 2026-12-02; claude/boss-omega-flowey.md):
- Save stores BOTH boards: every monster's slot, controller/owner, base stats, buffs, damage taken,
  keywords, statuses (with counters), abilities, caught card, creator info (Generated stays as it
  was), age and whether it has attacked. One save per game; a new Save overwrites the old one.
- Load silently removes every monster on the board (no death, no Dust, no dustpile) and puts the
  saved ones back as new instances in their slots. Nothing replays (no Magic/summon effects).
  HP, gold, hands, decks and dustpiles are untouched. Without a save, Load does nothing.
- Design (user, 0.22.0): Save/Load "at will". No cards are handed out. On his turn the bot rolls for a
  Save or a Load whenever the board changes (chances from the margin, see below); when a roll hits, a
  0-cost Save/Load spell is put in his hand and cast at once, so you see it played.
  Soul: immune to Fatigue (+ flavor). Your Best Nightmare: "Can Save/Load at will" (it makes his
  Save/Load cost 0; the deciding is the bot's). Bad Time: +30 HP, lower thresholds ("relentless").
- The "FILE SAVED" / "FILE LOADED" animations and the load sound are added by the dev script when one of
  these spells is played (game.js already has them).

Bot rule (on top of the engine's random SimpleAI), on his turn, at each decision where the board changed
since his last roll (game events: plays, attacks, deaths…):
- Points per monster: 0.5 per ATK and per current HP, plus keyword points (KEYWORD_POINTS, _status_points);
  his monsters that can still attack this turn get +READY_POINTS. His points also get EMPTY_MINE (-0.5)
  per empty slot of his and FILLED_YOURS (-1.0) per filled slot of the player's. Margin = his − the player's.
- Load roll: if the saved board's margin beats the margin now (by more than LOAD_GAIN), chance by deficit:
  0 at LOAD_MIN or less, 1 at LOAD_MAX or more, linear between. On a hit he first makes every attack he
  still can (face first), then Loads.
- Save roll: if the margin now is at least the saved one (or no save), and he hasn't Loaded this turn:
  chance by margin between SAVE_MIN and SAVE_MAX.
- Decay (0.23.1): a chance, rolled once at his next turn start, to Save the board as it is (any margin):
  DECAY_STEP per Load of the same save after the first (Normal 100 %, Bad Time 33 %), plus FLIP_MID (5 %)
  per successful Save/Load roll at 50–75 % and FLIP_HIGH (10 %) above 75 %. A Save of a different board
  resets it (its own flip bonus then counts for the new save).
- At most MAX_SAVES_PER_TURN (1) Save and MAX_LOADS_PER_TURN (1) Load cast per turn (0.22.1).
- Thresholds per mode: NORMAL_TUNE (Save sure at +7.5, Load sure at -7.5), BADTIME_TUNE (±12.5). The dev script's start
  window can override any of them per match (tune()).
"""
from dataclasses import replace as _replace
from deltacards.dsl.api import *
from deltacards.model.enums import DamageKind as _DamageKind, CardKeyword, CardStatusId

OMEGA_ID = 6_500_000
Z = "​"
Z6 = Z * 6  # Omega Flowey's names use six zero-width spaces (Sans 1 … Muffet 5)

# ---- Bot tuning (margin = his points − the player's points) ----
# Save: never at a margin ≤ SAVE_MIN; always at ≥ SAVE_MAX; in between, a chance that rises linearly.
# Load: uses the deficit (−margin): never at a deficit ≤ LOAD_MIN; always at ≥ LOAD_MAX; linear in between.
# With MIN == MAX it's a hard line. Rolled once per board change during his turn.
# Defaults per mode below (user, 0.23.2: ±7.5 Normal, ±12.5 Bad Time — swapped from 0.22.2). On top of that, Save never overwrites a save with a better margin, and Load only happens when the saved
# board's margin beats the margin now by more than LOAD_GAIN.
NORMAL_TUNE = {'SAVE_MIN': 0.0, 'SAVE_MAX': 7.5, 'LOAD_MIN': 0.0, 'LOAD_MAX': 7.5,
               'DECAY_STEP': 1.0, 'FLIP_MID': 0.05, 'FLIP_HIGH': 0.10}
BADTIME_TUNE = {'SAVE_MIN': 0.0, 'SAVE_MAX': 12.5, 'LOAD_MIN': 0.0, 'LOAD_MAX': 12.5,
                'DECAY_STEP': 0.33, 'FLIP_MID': 0.05, 'FLIP_HIGH': 0.10}
OVERRIDES = {}       # set by tune() from the dev script's start window (per match)
LOAD_GAIN = 0.0
# Decay (anti-stagnation, see decay_chance): DECAY_STEP per repeat Load of the same save (per mode above);
# every successful Save/Load roll also adds FLIP_MID if its chance was 50–75 %, FLIP_HIGH if above 75 %.
MAX_SAVES_PER_TURN = 1   # user, 0.22.1 (balance; not listed on the cards)
MAX_LOADS_PER_TURN = 1
READY_POINTS = 1.0   # his monsters that can still attack this turn
EMPTY_MINE = -0.5    # each empty slot on his board (counted in his points)
FILLED_YOURS = -1.0  # each filled slot on the player's board (also counted in his points; user, 0.23.2)

SAVE_ID = OMEGA_ID + 1
LOAD_ID = OMEGA_ID + 2

# 100 cards (user, 2026-12-02): the 11 wiki cards + Plant support. claude/boss-omega-flowey.md.
OMEGA_DECK_COUNTS = {
    451: 7,    # Red Flower (token)
    375: 5,    # Green Clover (token)
    462: 6,    # Blue Rose (token)
    300: 6,    # Flower Jar
    317: 6,    # Flower Can
    26: 6,     # Parsnik
    228: 6,    # Tree
    308: 6,    # Donation Stump
    278: 6,    # Dark Candy Tree
    272: 5,    # Gardener Asgore
    54: 3,     # Flowey
    435: 3,    # Ficus Licker
    188: 3,    # Bridge Seed
    421: 2,    # Asgore's Truck
    477: 2,    # Spider Flower
    303: 4,    # Red Bush
    392: 4,    # Ghost Tree
    136: 3,    # Cactus
    6: 1,      # Vegetoid
    251: 2,    # Ragel
    105: 2,    # Echo Flower
    422: 3,    # Flower Fingers
    242: 3,    # Burger Bush
    307: 3,    # Bloody Tree
    36: 2,     # Snowdrake's Mom
    424: 1,    # Christmas Tree
}
OMEGA_DECK = [cid for cid, n in OMEGA_DECK_COUNTS.items() for _ in range(n)]
assert len(OMEGA_DECK) == 100, len(OMEGA_DECK)


# ---------------------------------------------------------------- save / load

def _players(game):
    return list(game.players.values()) if isinstance(game.players, dict) else list(game.players)


def save_board(game):
    """Snapshot both boards (values, not live cards) and store it as the game's one save."""
    snap = []
    for pl in _players(game):
        for pos in range(pl.board.MAX_CARDS):
            c = pl.board[pos]
            if c is None:
                continue
            snap.append(dict(
                tid=c.template.id, ctrl=c.controller_id, owner=c.owner_id, pos=pos,
                base=_replace(c.base), buffs=_replace(c.buffs), keywords=c.keywords,
                statuses=dict(c.statuses), abilities=set(c.active_abilities), caught=c.caught_card,
                hp_missing=c.hp_missing, age=c.age, attacked=c.has_attacked,
                creator_id=c.creator_id, creator_bi=c.creator_base_identity,
                attack=c.attack, hp=c.hp,            # for the bot's board score only
            ))
    # Decay (user, 0.23.0): a Save of a different board resets the count of Loads of the save.
    sig = tuple(sorted((d['ctrl'].value if hasattr(d['ctrl'], 'value') else d['ctrl'], d['pos'], d['tid'],
                        d['attack'], d['hp'], int(d['keywords']),
                        tuple(sorted((k.value, v) for k, v in d['statuses'].items())), d['attacked']) for d in snap))
    if sig != getattr(game, 'wz_saved_sig', None):
        game.wz_omega_save_loads = 0
        game.wz_omega_flip_bonus = 0.0
    game.wz_saved_sig = sig
    p = getattr(game, 'wz_omega_pending_flip', None)
    if p is not None:                       # this Save came from a roll: its flip bonus counts for the new save
        game.wz_omega_pending_flip = None
        add_flip_bonus(game, p)
    game.wz_saved_board = snap
    game.wz_saved_turn = game.turn
    return snap


def decay_chance(game):
    """Chance of a forced Save at his next turn start (user, 0.23.1):
    DECAY_STEP × (Loads of the same save − 1) + what his successful Save/Load rolls added (flip bonus).
    Normal: 2nd Load → 100 %. Bad Time: 33 % per repeat Load. Capped at 100 %."""
    n = getattr(game, 'wz_omega_save_loads', 0) or 0
    step = thresholds(game).get('DECAY_STEP', 1.0)
    return min(1.0, step * max(0, n - 1) + (getattr(game, 'wz_omega_flip_bonus', 0.0) or 0.0))


def add_flip_bonus(game, p):
    """A successful Save/Load roll that was likely adds a little decay: 50–75 % → FLIP_MID, > 75 % → FLIP_HIGH."""
    t = thresholds(game)
    add = t.get('FLIP_HIGH', 0.10) if p > 0.75 else t.get('FLIP_MID', 0.05) if p >= 0.5 else 0.0
    game.wz_omega_flip_bonus = (getattr(game, 'wz_omega_flip_bonus', 0.0) or 0.0) + add
    return add


def load_board(game):
    """Replace both boards with the saved one. Returns False if there is no save."""
    snap = getattr(game, 'wz_saved_board', None)
    if snap is None:
        return False
    for pl in _players(game):                      # silent removal: no death, no Dust, no dustpile
        for pos in range(pl.board.MAX_CARDS):
            c = pl.board[pos]
            if c is not None:
                game.move_card(c, c.controller_id, CardZone.ERASED)
    for s in snap:
        c = game.create_card(s['tid'], controller_id=s['ctrl'],
                             creator_id=s['creator_id'], creator_base_identity=s['creator_bi'])
        game.move_card(c, s['ctrl'], CardZone.BOARD, pos=s['pos'])
        c.owner_id = s['owner']
        c.base = _replace(s['base'])
        c.buffs = _replace(s['buffs'])
        c.keywords = s['keywords']
        c.statuses = dict(s['statuses'])
        c.active_abilities = set(s['abilities'])
        c.caught_card = s['caught']
        c.hp_missing = s['hp_missing']
        c.age = s['age']
        c.has_attacked = s['attacked']
    game.rules.invalidate()
    return True


# ---- board points (user, 2026-12-02): 0.5 per stat point (ATK + current HP) + keyword points ----
KEYWORD_POINTS = {
    CardKeyword.CHARGE: 2.0, CardKeyword.INVULNERABLE: 2.0,
    CardKeyword.TRANSPARENCY: 1.5, CardKeyword.ARMOR: 1.5,
    CardKeyword.TAUNT: 1.0, CardKeyword.HASTE: 1.0, CardKeyword.DARKSPAWN: 1.0, CardKeyword.CANDY: 1.0,
    CardKeyword.KR: -0.5, CardKeyword.SILENCED: -0.5,
    CardKeyword.WANTED: -1.0,
    CardKeyword.DISARMED: -1.5,
    # Flowery Power: 0 (ignored)
}


def _status_points(statuses, burn=0):
    pts = 0.0
    for sid, n in statuses.items():
        n = n if isinstance(n, int) and n > 0 else (1 if n is None else 0)
        if n <= 0:
            continue
        if sid is CardStatusId.DODGE:
            pts += 1.5 + (n - 1) * 1.0          # +1 for each Dodge beyond 1
        elif sid is CardStatusId.MOLD_SPORE:
            pts -= 0.5 * n                       # -0.5 each
        elif sid is CardStatusId.PARALYZED:
            pts -= 1.0
        # Loop: 0
    if burn > 0:
        pts -= 1.5 + (burn - 1) * 1.0            # Burn (Toriel's): -1 for each beyond 1
    return pts


def _keyword_points(keywords):
    return sum(v for k, v in KEYWORD_POINTS.items() if keywords & k)


def can_still_attack(game, c):
    """Can this monster still attack this turn? (only during its controller's turn)"""
    pl = game.player(c.controller_id)
    if game.turn_player.id != pl.id:
        return False
    for defender in [pl.opponent, *pl.opponent.board.cards]:
        ok, _ = game.can_attack(attacker_id=c.id, defender_id=defender.id, initiated_by_player=pl)
        if ok:
            return True
    return False


def monster_points(game, c, ready_bonus_for=None):
    burn = (getattr(game, 'wz_burn', None) or {}).get(c.id, 0)
    pts = 0.5 * (c.attack + c.hp) + _keyword_points(c.keywords) + _status_points(c.statuses, burn)
    if ready_bonus_for is not None and c.controller_id == ready_bonus_for and can_still_attack(game, c):
        pts += READY_POINTS
    return pts


def _empty_slots(pl):
    return pl.board.MAX_CARDS - sum(1 for c in pl.board.cards if c is not None)


def side_points(game, player_id, boss_id=None):
    """boss_id = the boss: his monsters that can still attack get +READY_POINTS, and his points include the
    slot terms (EMPTY_MINE per empty slot of his, FILLED_YOURS per filled slot of the player's)."""
    pl = game.player(player_id)
    total = sum(monster_points(game, c, boss_id) for c in pl.board.cards if c is not None)
    if boss_id is not None and player_id == boss_id:
        total += EMPTY_MINE * _empty_slots(pl) + FILLED_YOURS * (pl.opponent.board.MAX_CARDS - _empty_slots(pl.opponent))
    return total


def _saved_ready(s):
    # A saved monster that hadn't attacked, has ATK and isn't Paralyzed/Disarmed can attack again after a Load.
    para = (s['statuses'].get(CardStatusId.PARALYZED) or 0) > 0
    return not s['attacked'] and s['attack'] > 0 and not para and not (s['keywords'] & CardKeyword.DISARMED)


def saved_side_points(game, player_id, boss_id=None):
    snap = getattr(game, 'wz_saved_board', None)
    if snap is None:
        return None
    total = 0.0
    for s in snap:
        if s['ctrl'] != player_id:
            continue
        total += 0.5 * (s['attack'] + s['hp']) + _keyword_points(s['keywords']) + _status_points(s['statuses'])
        if boss_id is not None and s['ctrl'] == boss_id and _saved_ready(s):
            total += READY_POINTS
    if boss_id is not None and player_id == boss_id:
        size = game.player(boss_id).board.MAX_CARDS
        mine = sum(1 for s in snap if s['ctrl'] == boss_id)
        yours = sum(1 for s in snap if s['ctrl'] != boss_id)
        total += EMPTY_MINE * (size - mine) + FILLED_YOURS * yours
    return total


def _other(game, me_id):
    return next(pl.id for pl in _players(game) if pl.id != me_id)


def board_score_now(game, me_id):
    """His points minus the player's points (the margin)."""
    return side_points(game, me_id, me_id) - side_points(game, _other(game, me_id), me_id)


def board_score_saved(game, me_id):
    if getattr(game, 'wz_saved_board', None) is None:
        return None
    return saved_side_points(game, me_id, me_id) - saved_side_points(game, _other(game, me_id), me_id)


def _chance(x, lo, hi):
    """0 at x <= lo, 1 at x >= hi, linear in between (lo == hi: a hard line at lo, exclusive)."""
    if x <= lo:
        return 0.0
    if hi <= lo or x >= hi:
        return 1.0
    return (x - lo) / (hi - lo)


def points_summary(game, me_id):
    """For the dev script's debug overlay."""
    other = _other(game, me_id)
    out = {'boss': round(side_points(game, me_id, me_id), 1), 'you': round(side_points(game, other, me_id), 1), 'saved': None}
    if getattr(game, 'wz_saved_board', None) is not None:
        out['saved'] = {'boss': round(saved_side_points(game, me_id, me_id), 1), 'you': round(saved_side_points(game, other, me_id), 1)}
    out['last'] = getattr(game, 'wz_omega_last', None)
    t = thresholds(game)
    out['tune'] = [t['SAVE_MIN'], t['SAVE_MAX'], t['LOAD_MIN'], t['LOAD_MAX']]
    out['decay'] = [getattr(game, 'wz_omega_save_loads', 0) or 0, round(decay_chance(game) * 100),
                    round((getattr(game, 'wz_omega_flip_bonus', 0.0) or 0.0) * 100)]
    return out


def tune(values):
    """Dev script: override thresholds for the next match ({'SAVE_MAX': 6, ...}; None/missing = mode default)."""
    OVERRIDES.clear()
    for k in ('SAVE_MIN', 'SAVE_MAX', 'LOAD_MIN', 'LOAD_MAX', 'DECAY_STEP', 'FLIP_MID', 'FLIP_HIGH'):
        if values.get(k) is not None:
            v = float(values[k])
            OVERRIDES[k] = abs(v) if k.startswith('LOAD') else v   # Load may be typed as a margin (-12.5)
    return dict(OVERRIDES)


def thresholds(game):
    t = getattr(game, 'wz_omega_tune', None)
    if t is None:
        t = dict(NORMAL_TUNE)
        t.update(OVERRIDES)
    return t


# ---------------------------------------------------------------- the Save / Load cards

@card(
    SAVE_ID,
    name="Save" + Z6,
    description="Save the board.",
    rarity=CardRarity.TOKEN,
    cost=0,
    image=ExistingImage("Omega_Flowey"),
)
class OmegaSave(Spell):
    def magic(self, ctx, **kwargs):
        save_board(ctx.game)
        return
        yield


@card(
    LOAD_ID,
    name="Load" + Z6,
    description="Load the saved board.",
    rarity=CardRarity.TOKEN,
    cost=13,   # like UC's Load (#358); the ones Your Best Nightmare gives cost 0
    image=ExistingImage("Load"),
)
class OmegaLoad(Spell):
    def magic(self, ctx, **kwargs):
        load_board(ctx.game)
        return
        yield


# ---------------------------------------------------------------- soul

@soul(
    'OMEGA_FLOWEY',
    name="Omega Flowey",
    description=(
        # Soul text carries the artifacts' effects while the artifacts are hidden (user, 2026-12-03).
        "Immune to {{KW:FATIGUE}}. Can {{CARD:" + str(SAVE_ID) + "|1}} and {{CARD:" + str(LOAD_ID) + "|1}} at will. "
        "HAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHAHA<br>"
        "Bad Time Exclusive - Start with +30 {{HP}}. Your attacks are relentless."
    ),
    image=ExistingImage("Omega_Flowey"),
)
class OmegaSoul(Soul):
    def game_start(self, ctx):
        # Swap the 25 placeholder Dummies for his deck (only if they are exactly that).
        game = ctx.game
        me = game.player(self.controller_id)
        cards = list(me.hand.cards) + list(me.deck.cards)
        if len(cards) != 25 or any(c.template.id != 1 for c in cards):
            return
        hand_size = len(me.hand.cards)
        game.wz_points_fn = lambda: points_summary(game, me.id)   # debug overlay (dev script)
        game.wz_omega_pid = me.id
        bad = any(getattr(a, 'definition_id', None) == OMEGA_ID + 102 for a in me.artifacts)
        t = dict(BADTIME_TUNE if bad else NORMAL_TUNE)
        t.update(OVERRIDES)
        game.wz_omega_tune = t
        yield (HAND | DECK).erase()
        for tid in OMEGA_DECK:
            me.deck.add(game.create_card(tid, controller_id=me.id, zone=CardZone.DECK))
        game.rng.shuffle(me.deck.cards)
        for _ in range(min(hand_size, len(me.deck.cards))):
            game.move_card(me.deck.cards[0], me.id, CardZone.HAND)

    def iter_modifiers(self, game):
        me_id = self.controller_id
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Omega Flowey: immune to fatigue",
            applies=lambda q: getattr(q.target, 'id', None) == me_id and q.kind is _DamageKind.FATIGUE,
            apply=lambda damage, q: 0,
        )


# ---------------------------------------------------------------- artifacts

@artifact(
    OMEGA_ID + 101,
    name="Your Best Nightmare",
    description="Can {{CARD:" + str(SAVE_ID) + "|1}}/{{CARD:" + str(LOAD_ID) + "|1}} at will.",
    rarity=ArtifactRarity.LEGENDARY,   # the deck check needs 1 Legendary or 2 non-Legendary artifacts
    image=ExistingImage("Save"),       # UC's old Save artifact (#33); check it shows live
)
class YourBestNightmare(Artifact):
    # User's design (0.22.0): Save/Load "at will". The bot decides (see the bot rule); this only makes his
    # Save/Load cost 0 (Load's base cost is 13, like UC's).
    def iter_modifiers(self, game):
        me_id = self.controller_id
        yield IntModifier(
            kind=ModKind.COST,
            layer=CostLayer.SET,
            source=self,
            description="Your Best Nightmare: your Save/Load cost 0",
            applies=lambda q: getattr(q.card, 'controller_id', None) == me_id
                              and q.card.template.id in (SAVE_ID, LOAD_ID, 358),
            apply=lambda cost, q: 0,
        )


@artifact(
    OMEGA_ID + 102,
    name="Bad Time" + Z6,
    description="At the start of the game, gain +30 {{HP}}. Your attacks are relentless.",
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Doom"),
)
class OmegaBadTime(Artifact):
    # "Your attacks are relentless" (user, 0.22.0): lower Save/Load thresholds (BADTIME_TUNE). +30 HP (0.22.1).
    def game_start(self, ctx):
        yield YOU.buff(hp=+30)


# ---------------------------------------------------------------- a player as Omega Flowey (1.10.0, py/duel.py)
# The player makes every choice but these: when the board is Saved and Loaded. The same rolls as the bot's, taken whenever the
# board has changed in his turn. A Save is cast at once. A Load waits until he ends his turn: then the save is loaded and the
# turn goes on, so he can still attack twice, as the bot does. Both return the id of the card to play, or None.

def _human_cast(game, me, tid):
    if len(me.hand) >= MAX_HAND_SIZE:
        return None
    c = game.create_card(tid, controller_id=me.id, zone=CardZone.DECK)
    me.deck.add(c)
    game.move_card(c, me.id, CardZone.HAND)
    game.rules.invalidate()
    return c.id


def _human_used(game, pid):
    used = getattr(game, 'wz_omega_used', None)
    if used is None or used[0] != (game.turn, pid):
        used = game.wz_omega_used = [(game.turn, pid), {'save': 0, 'load': 0}]
    return used[1]


def human_save(game, pid):
    me, used, turn = game.player(pid), _human_used(game, pid), (game.turn, pid)
    roll = lambda p: p > 0 and game.rng.randint(0, 9999) < p * 10000
    t, now, saved = thresholds(game), board_score_now(game, pid), board_score_saved(game, pid)
    if getattr(game, 'wz_omega_decay_turn', None) != turn:      # (as the bot: once per turn, see decay_chance)
        game.wz_omega_decay_turn = turn
        if used['save'] < MAX_SAVES_PER_TURN and saved is not None and roll(decay_chance(game)):
            card = _human_cast(game, me, SAVE_ID)
            if card is not None:
                used['save'] += 1
                game.wz_omega_rollkey = None
                return card
    key = (game.turn, round(now, 2), None if saved is None else round(saved, 2))
    if getattr(game, 'wz_omega_rollkey', None) == key:
        return None                                              # the board is as it was at the last roll
    game.wz_omega_rollkey = key
    if used['load'] < MAX_LOADS_PER_TURN and saved is not None and saved > now + LOAD_GAIN:
        p = _chance(-now, t['LOAD_MIN'], t['LOAD_MAX'])
        if getattr(game, 'wz_omega_pending_load', None) != turn and roll(p):
            game.wz_omega_pending_load, game.wz_omega_pending_p = turn, p
        return None
    if used['save'] < MAX_SAVES_PER_TURN and getattr(game, 'wz_omega_loaded', None) != turn and (saved is None or now >= saved):
        p = _chance(now, t['SAVE_MIN'], t['SAVE_MAX'])
        if roll(p):
            card = _human_cast(game, me, SAVE_ID)
            if card is not None:
                used['save'] += 1
                game.wz_omega_pending_flip = p
                return card
    return None


def human_load(game, pid):
    me, used, turn = game.player(pid), _human_used(game, pid), (game.turn, pid)
    if getattr(game, 'wz_omega_pending_load', None) != turn or used['load'] >= MAX_LOADS_PER_TURN:
        return None
    game.wz_omega_pending_load = None
    saved = board_score_saved(game, pid)
    if saved is None or saved <= board_score_now(game, pid) + LOAD_GAIN:
        return None                                              # what he played since is better than the save
    card = _human_cast(game, me, LOAD_ID)
    if card is not None:
        game.wz_omega_save_loads = (getattr(game, 'wz_omega_save_loads', 0) or 0) + 1
        add_flip_bonus(game, getattr(game, 'wz_omega_pending_p', 0.0))
        game.wz_omega_loaded = turn
        used['load'] += 1
        game.wz_omega_rollkey = None
    return card


# ---------------------------------------------------------------- bot rule (runtime patch)

def _patch_simple_ai():
    from deltacards.ai.simple import SimpleAI
    from deltacards.model.requests import PlaySpell, EndTurn, PlayerActionResponse, Attack
    if getattr(SimpleAI, '_wz_omega_patched', False):
        return
    orig = SimpleAI.choose_player_action_response

    def choose(self, runner, request):
        game = runner.game
        pid = request.player_id
        if pid != getattr(game, 'wz_omega_pid', None):
            return orig(self, runner, request)
        legal = runner.legal_player_actions(pid)
        me = game.player(pid)

        def answer(action, what=None):
            if what:
                counts = getattr(game, 'wz_omega_counts', None) or {'save': 0, 'load': 0}
                counts[what] += 1
                game.wz_omega_counts = counts
            return PlayerActionResponse(request_id=request.request_id, player_id=pid, action=action)

        def cast(tid):
            # Put a 0-cost Save/Load in his hand and play it right away (you see it cast).
            if len(me.hand) >= MAX_HAND_SIZE:
                return None
            c = game.create_card(tid, controller_id=pid, zone=CardZone.DECK)
            me.deck.add(c)
            game.move_card(c, pid, CardZone.HAND)
            game.rules.invalidate()
            return PlaySpell(card_id=c.id)

        last_p = [0.0]

        def roll(p):
            last_p[0] = p
            return p > 0 and game.rng.randint(0, 9999) < p * 10000

        # At most 1 Save and 1 Load cast per turn (user, 0.22.1; not in the card text).
        used = getattr(game, 'wz_omega_used', None)
        if used is None or used[0] != (game.turn, pid):
            used = game.wz_omega_used = [(game.turn, pid), {'save': 0, 'load': 0}]
        can_save = used[1]['save'] < MAX_SAVES_PER_TURN
        can_load = used[1]['load'] < MAX_LOADS_PER_TURN

        t = thresholds(game)
        now = board_score_now(game, pid)
        saved = board_score_saved(game, pid)
        pending = getattr(game, 'wz_omega_pending_load', None) == (game.turn, pid)

        # Decay (user, 0.23.0): once per turn, at his first decision, the more often he has Loaded the same
        # save, the likelier he "accidentally" Saves the board as it is now (whatever its margin), which
        # replaces the save and resets the count. Keeps him from Loading one strong board forever.
        decay_key = (game.turn, pid)
        if getattr(game, 'wz_omega_decay_turn', None) != decay_key:
            game.wz_omega_decay_turn = decay_key
            p = decay_chance(game)
            if can_save and saved is not None and p > 0 and roll(p):
                play = cast(SAVE_ID)
                if play is not None:
                    used[1]['save'] += 1
                    game.wz_omega_last = ['save (decay)', game.turn, round(saved, 1), round(now, 1)]
                    game.wz_omega_rollkey = None
                    return answer(play, 'save')
        key = (game.turn, round(now, 2), None if saved is None else round(saved, 2))
        fresh = getattr(game, 'wz_omega_rollkey', None) != key      # the board changed since the last roll
        game.wz_omega_rollkey = key

        # Load: roll (or carry on with a Load already decided this turn).
        if can_load and (pending or (fresh and saved is not None and saved > now + LOAD_GAIN
                       and roll(_chance(-now, t['LOAD_MIN'], t['LOAD_MAX'])))):
            attacks = [a for a in legal if isinstance(a, Attack)]
            if attacks:                      # every attack first, at the player's face when possible
                if not pending:
                    game.wz_omega_pending_p = last_p[0]
                game.wz_omega_pending_load = (game.turn, pid)
                face_id = me.opponent.id
                face = [a for a in attacks if a.defender_id == face_id]
                return answer(game.rng.choice(face or attacks))
            load_p = getattr(game, 'wz_omega_pending_p', 0.0) if pending else last_p[0]
            game.wz_omega_pending_load = None
            play = cast(LOAD_ID)
            if play is not None:
                game.wz_omega_save_loads = (getattr(game, 'wz_omega_save_loads', 0) or 0) + 1
                add_flip_bonus(game, load_p)
                game.wz_omega_loaded = (game.turn, pid)
                used[1]['load'] += 1
                game.wz_omega_last = ['load', game.turn, None if saved is None else round(saved, 1), round(now, 1)]
                game.wz_omega_rollkey = None     # the board is about to change: roll again after
                return answer(play, 'load')
        # Save: roll, unless he Loaded this turn or the save has a better margin.
        elif (can_save and fresh and getattr(game, 'wz_omega_loaded', None) != (game.turn, pid)
              and (saved is None or now >= saved)
              and roll(_chance(now, t['SAVE_MIN'], t['SAVE_MAX']))):
            play = cast(SAVE_ID)
            if play is not None:
                used[1]['save'] += 1
                game.wz_omega_pending_flip = last_p[0]     # added after the Save resolves (it may reset)
                game.wz_omega_last = ['save', game.turn, None if saved is None else round(saved, 1), round(now, 1)]
                return answer(play, 'save')
        return orig(self, runner, request)

    SimpleAI.choose_player_action_response = choose
    SimpleAI._wz_omega_patched = True


_patch_simple_ai()

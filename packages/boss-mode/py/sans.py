"""
Boss: Sans (from UC's old Boss Mode), for the Wizascript Boss Mode dev build.

Boss setup (done by the dev script, not here): HP 1/1, a placeholder deck of 25 Dummies (the soul
erases hand and deck at game start), soul "SANS",
artifacts Quick Step + Retaliation (Normal) or + Bad Time (Bad Time).

Card names that copy a real card's name end with an invisible zero-width space (U+200B) — the
engine refuses two cards with the same name, and to it "Bomb" and "Bomb\u200b" differ. Other bosses
can use two or more zero-width spaces to stay distinct. The dev script strips zero-width characters
from everything sent to the screen (game.js builds file names, e.g. a card's theme, from the name).
"""
from deltacards.dsl.api import *
from deltacards.actions.standard import PlayerEndTurnAction, Cast
from deltacards.model.enums import DamageKind as _DamageKind
from deltacards.actions.base import Action as _Action, Arg as _Arg, ActionOutcome as _Outcome, ActionCall as _Call
from deltacards.actions.standard import TriggerAbility as _TriggerAbility


class WzTriggerMagic(_Action):
    """Trigger a summoned monster's Magic like a play would: a Magic that targets (Toriel, Bomb,
    Mace…) gets a random valid target, as when a spell is cast by an effect. If it needs a target
    and there's none, the Magic is skipped (the play would have no target either)."""
    target: _Arg['Entity'] = _Arg()

    def execute(self, target, *, ctx, **kwargs):
        game = ctx.game
        if target.get_ability(MAGIC) is None:
            return _Outcome(success=True)
        chosen = None
        if getattr(target, 'targets', None) is not None:
            options = game.play_target_options(card=target, player=game.player(target.controller_id))
            if not options:
                return _Outcome(success=True)
            chosen = game.rng.choice(options)
        ctx.env['_auto_choose'] = True  # any choice inside the Magic is made at random
        return _Outcome(success=True, action_calls=[
            _Call(_TriggerAbility(target=target, ability=MAGIC), source=target, env={'target': chosen, '_auto_choose': True}),
        ])

SANS_ID = 6_000_000
Z = "\u200b"  # invisible name marker (see the module docstring)

# Text formatting: descriptions use UC's own markup, rendered by UC's translation code on the page:
# {{KW:X}} (underlined keyword, click for its description), {{DMG}} {{ATK}} {{HP}} {{COST}} {{GOLD}}
# (colored), {{STATS:+1|+1}}, {{CARD:id|1}} (hover preview), {{ARTIFACT:id}} (underlined),
# {{TRIBE:DOG|1}}, {{RARITY:X}}, {{SOUL:X}}. Keywords UC doesn't have are added here; the dev script
# loads them into the page's translations (kw-<id> = name, kw-<id>-desc = its description).
WZ_KEYWORDS = {
    'FUTURE': ("Future", "This effect will trigger at the start of its owner's turn, (x) turns after this card is played."),
}
try:
    import wz_text  # provided by the dev script
    for _id, (_name, _desc) in WZ_KEYWORDS.items():
        _k = 'kw-' + _id.lower().replace('_', '-')
        wz_text.ENTRIES[_k] = _name
        wz_text.ENTRIES[_k + '-desc'] = _desc
except ImportError:
    pass

# What Retaliation summons, by the Quick Step counter value that was just reached.
# 10 > 9 → [9], 9 > 8 → [8], …, 1 > 0 → [0]. Names are summoned left to right into empty slots.
WAVES_NORMAL = {
    9: ["Ice", "Ice Cap", "Ice Cap", "Ice"],
    8: ["Fuku Fire", "Fuku Fire", "Fuku Fire", "Grillby"],
    7: ["Bomb" + Z] * 4,
    6: ["Heats Flamesman" + Z] * 4,
    5: ["Loren" + Z, "Loren" + Z, "Loren" + Z, "Papyrus Statue" + Z],
    4: ["Mirror" + Z] * 4,
    3: ["Fire Trap" + Z] * 4,
    2: ["Apoca Duck" + Z] * 4,
    1: ["Sad Dragon"] * 4,
    0: ["Rock", "Rock", "Rock", "Sans"],
}

# Bad Time's waves (given by the user, 2026-11-30). A wave is either a list of monsters to summon,
# or a dict: {'summon': [...], 'hand': [cards added to his hand], 'cast': [spells he casts]}.
# Order: summon (and trigger Magic), then cast, then add to hand.
WAVES_BAD_TIME = {
    9: ["Mace" + Z, "Starwalker" + Z, "Starwalker" + Z, "Mace" + Z],
    8: ["Tsunderplane" + Z] * 3 + ["Grillby"],
    7: ["Bomb" + Z] * 3 + ["Big Bomb" + Z],
    6: {'summon': ["Hand Receptionist"] * 4, 'hand': ["Penetration" + Z]},
    5: ["Dog Food" + Z] * 4,
    4: ["Mad Dummy" + Z] * 4,
    3: ["G Follower 3" + Z] * 4,
    2: ["Toriel"] * 4,
    1: {'summon': ["Big Bob" + Z] * 4, 'cast': ["Last Dream" + Z]},
    0: {'summon': ["Mirror" + Z, "The Heroine" + Z, "Sans" + Z, "Mirror" + Z],
        'hand': ["Gaster Blaster"] * 4},  # + 1 from the DT Sans's Magic = 5 (user, 2026-11-30)
}


# ---------------------------------------------------------------- soul

@soul(
    'SANS',
    name="Sans",
    description=(
        # Soul text carries the artifacts' effects while the artifacts are hidden (user, 2026-12-03).
        "Immune to {{KW:FATIGUE}}. {{KW:INVULNERABLE}} during your turn and while there are ally monsters "
        "in play.<br>"
        "Start with 10 {{ARTIFACT:" + str(SANS_ID + 101) + "}} counters. Before you would take {{DMG}} or lose "
        "{{HP}}, spend one to negate it and end the opponent's turn.<br>"
        "{{KW:TURN_START}}: If you spent a counter during the opponent's last turn, summon monsters/spells and "
        "trigger their {{KW:MAGIC}} effects. If you can't, add a {{CARD:351|1}} to your hand instead.<br>"
        "Bad Time Exclusive - {{KW:TURN_END}}: Deal 1 {{DMG}} to the opponent for each card in your hand."
    ),
    image=ExistingImage("Sans"),
)
class SansSoul(Soul):
    # "Start with 0 cards in hand and deck": the engine needs a 25-card deck (and offers its top 3
    # for the mulligan), so Sans gets 25 Dummies and erases his hand and deck when the game starts.
    #
    # Also at game start (a toggle, on by default; the dev script sets game.wz_double_deck): the
    # player's deck is doubled — one extra copy of every card in their starting 25 goes into their
    # deck, which is then shuffled, so they play with 50 cards (2x becomes 4x, DTs are duplicated).
    def game_start(self, ctx):
        game = ctx.game
        if getattr(game, 'wz_double_deck', True):
            opp = game.player(self.controller_id).opponent
            for tid in list(opp.starting_deck_card_ids):
                opp.deck.add(game.create_card(tid, controller_id=opp.id, zone=CardZone.DECK))
            game.rng.shuffle(opp.deck.cards)
        return (HAND | DECK).erase()

    def _invulnerable(self, game):
        me = game.player(self.controller_id)
        return game.turn_player.id == self.controller_id or len(me.board.cards) > 0

    def wz_prevent_hp_loss(self, player, hp, game):
        """Invulnerable also covers losing HP without damage (e.g. Ceroba's "give the opponent -2 HP",
        which fires after each of his monsters attacks, on his own turn): no HP lost, no counter spent.
        (User, 2026-11-30: Ceroba could burn all 10 Quick Step counters in one of his turns.)"""
        if player.id != self.controller_id or hp >= 0 or not self._invulnerable(game):
            return None
        return []

    def iter_modifiers(self, game):
        me_id = self.controller_id

        def applies(q):
            if getattr(q.target, 'id', None) != me_id:
                return False
            if q.kind is _DamageKind.FATIGUE:
                return True
            return self._invulnerable(game)

        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Sans: immune to fatigue; invulnerable on his turn or with allies in play",
            applies=applies,
            apply=lambda damage, q: 0,
        )


# ---------------------------------------------------------------- artifacts

@artifact(
    SANS_ID + 101,
    name="Quick Step",
    description=(
        "Start with 10 counters. Before you are about to take {{DMG}} or lose {{HP}}, spend a counter "
        "to negate it and end the opponent's turn."
    ),
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Silver_Watch"),
    initial_counter=10,
)
class QuickStep(Artifact):
    def __init__(self, id, controller_id):
        super().__init__(id, controller_id)
        self.pending_wave = None  # the counter value just reached; Retaliation reads it

    # Sans has 1 HP, so any DMG that gets through would kill him: negate it here.
    def on_would_die(self, entity, game, **kwargs):
        if getattr(entity, 'id', None) != self.controller_id or self.counter <= 0:
            return None

        # Anything that lowered his max HP is undone too (else he'd "survive" at 0/0).
        entity.max_hp = max(entity.max_hp, getattr(game, 'wz_boss_hps', {}).get(self.controller_id, getattr(game, 'wz_boss_max_hp', 1)))
        return [entity.actions.set_hp(entity.max_hp), *self._spend(game)]

    def _spend(self, game):
        self.pending_wave = self.counter - 1
        actions = [SELF.update_artifact_counter(-1)]
        tp = game.turn_player
        if tp.id != self.controller_id and getattr(game, 'wz_ending', None) != (tp.id, tp.turn):
            actions.append(PlayerEndTurnAction(player=game.turn_player))
        return actions

    def wz_prevent_hp_loss(self, player, hp, game):
        """"Lose HP" that isn't damage (e.g. Ceroba: give the opponent -2 HP, a max-HP debuff):
        if it would take him to 0, it never happens — a counter is spent instead."""
        if player.id != self.controller_id or self.counter <= 0 or hp >= 0:
            return None
        if min(player.hp, max(player.max_hp + hp, 0)) > 0:
            return None
        return self._spend(game)


# In a match between two players (py/duel.py), DMG at the end of a turn doesn't end that turn a second time: against another
# Sans on Bad Time, each new end dealt its DMG again until all 10 counters were gone.
import deltacards.actions.standard as _std
if not getattr(_std.PlayerEndTurnAction.execute, '_wz_hooked', False):
    _wz_orig_end = _std.PlayerEndTurnAction.execute

    def _wz_end(self, player, *, ctx, **kwargs):
        if hasattr(ctx.game, 'wz_boss_hps'):
            ctx.game.wz_ending = (player.id, player.turn)
        return _wz_orig_end(self, player, ctx=ctx, **kwargs)

    _wz_end._wz_hooked = True
    _std.PlayerEndTurnAction.execute = _wz_end


# Hook for the above: Buff on a player asks that player's artifacts first. Installed once per Python
# session (the catalog can be reloaded); it changes nothing unless an artifact has the method.
import deltacards.actions.standard as _std
if not getattr(_std.Buff.execute, '_wz_hooked', False):
    _wz_orig_buff = _std.Buff.execute

    def _wz_buff(self, target, cost, attack, hp, min_cost, min_attack, min_hp, *, ctx, **kwargs):
        if isinstance(target, _std.Player) and hp < 0:
            # The soul first (its Invulnerable costs nothing), then artifacts (Quick Step).
            for src in [getattr(target, 'soul', None), *list(getattr(target, 'artifacts', ()) or ())]:
                prevent = getattr(src, 'wz_prevent_hp_loss', None)
                calls = prevent(target, hp, ctx.game) if prevent else None
                if calls is not None:
                    return _Outcome(success=True, action_calls=[_Call(c, source=src) for c in calls])
        return _wz_orig_buff(self, target, cost, attack, hp, min_cost, min_attack, min_hp, ctx=ctx, **kwargs)

    _wz_buff._wz_hooked = True
    _std.Buff.execute = _wz_buff


@artifact(
    SANS_ID + 102,
    name="Retaliation",
    description=(
        "{{KW:TURN_START}}: If you spent a {{ARTIFACT:" + str(SANS_ID + 101) + "}} counter during the opponent's last turn, "
        "summon monsters/spells and trigger their {{KW:MAGIC}} effects. If you can't, "
        "add a {{CARD:351|1}} to your hand instead."
    ),
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Spike_Band"),
)
class Retaliation(Artifact):
    def turn_start(self, ctx, **kwargs):
        game = ctx.game
        me = game.player(self.controller_id)
        quick_step = next((a for a in me.artifacts if isinstance(a, QuickStep)), None)
        waves = WAVES_BAD_TIME if any(isinstance(a, BadTime) for a in me.artifacts) else WAVES_NORMAL
        wave = None
        if quick_step is not None and quick_step.pending_wave is not None:
            wave = waves.get(quick_step.pending_wave)
            quick_step.pending_wave = None

        if not wave:
            yield GENERATE_CARD("Gaster Blaster").to_hand()
            return

        if isinstance(wave, list):
            wave = {'summon': wave}
        for pos, name in enumerate(wave.get('summon', ())):
            if me.board._cards[pos] is not None:
                continue
            res = yield GENERATE_CARD(name).summon(pos=pos)
            for r in getattr(res, 'results', ()) or ():
                if isinstance(r, MonsterSummonedResult):
                    monster = game.entity(r.monster_id)
                    yield WzTriggerMagic(target=monster)
        for name in wave.get('cast', ()):
            yield Cast(card=GENERATE_CARD(name), controller=YOU)
        for name in wave.get('hand', ()):
            yield GENERATE_CARD(name).to_hand()


@artifact(
    SANS_ID + 103,
    name="Bad Time",
    description="{{KW:TURN_END}}: Deal 1 {{DMG}} to the opponent for each card in your hand.",
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Doom"),
)
class BadTime(Artifact):
    turn_end = Check(COUNT(HAND) > 0).to(OPPONENT.hit(COUNT(HAND)))


# ---------------------------------------------------------------- reworked cards (STORY)

@card(
    SANS_ID + 1,
    name="Bomb" + Z,
    description="{{KW:TURN_START}}: Sacrifice this to deal 3 {{DMG}} to all enemies.",
    rarity=CardRarity.STORY,
    cost=3, attack=1, hp=5,
    image=ExistingImage("Bomb"),
)
class SansBomb(Monster):
    def turn_start(self, ctx, **kwargs):
        yield SELF.kill()
        yield ENEMY_MONSTERS.hit(3)
        yield OPPONENT.hit(3)


@card(
    SANS_ID + 2,
    name="Heats Flamesman" + Z,
    description="After an enemy monster is summoned, deal 1 {{DMG}} to it.",
    rarity=CardRarity.STORY,
    cost=4, attack=2, hp=4,
    image=ExistingImage("Heats_Flamesman"),
)
class SansHeatsFlamesman(Monster):
    @on_event(MonsterSummonedResult)
    def on_enemy_summoned(self, res, game, **kwargs):
        monster = game.entity(res.monster_id)
        if monster is None or monster.controller_id == self.controller_id:
            return None
        return monster.actions.hit(1)


@card(
    SANS_ID + 3,
    name="Loren" + Z,
    description="After a monster dies, deal 1 {{DMG}} to the opponent.",
    rarity=CardRarity.STORY,
    cost=5, attack=3, hp=5,
    image=ExistingImage("Loren"),
)
class SansLoren(Monster):
    @on_event(MonsterKilledResult)
    def on_monster_died(self, res, game, **kwargs):
        return OPPONENT.hit(1)


@card(
    SANS_ID + 4,
    name="Papyrus Statue" + Z,
    description="{{KW:DISARMED}}. Enemy monsters take +1 {{DMG}}.",
    rarity=CardRarity.STORY,
    cost=6, attack=1, hp=5,
    keywords=CardKeyword.DISARMED,
    image=ExistingImage("Papyrus_Statue"),
)
class SansPapyrusStatue(Monster):
    def iter_modifiers(self, game):
        if self.zone is not CardZone.BOARD:
            return

        def applies(q):
            return isinstance(q.target, Monster) and q.target.controller_id != self.controller_id

        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.ADD,
            source=self,
            description="Enemy monsters take +1 DMG",
            applies=applies,
            apply=lambda damage, q: damage + 1,
        )


@card(
    SANS_ID + 5,
    name="Mirror" + Z,
    description=(
        "{{KW:TAUNT}}. {{KW:DISARMED}}. After this takes {{DMG}}, deal an equal amount of {{DMG}} "
        "to a random enemy monster."
    ),
    rarity=CardRarity.STORY,
    cost=5, attack=1, hp=5,
    keywords=CardKeyword.TAUNT | CardKeyword.DISARMED,
    image=ExistingImage("Mirror"),
)
class SansMirror(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or res.amount <= 0:
            return None
        return (ENEMY_MONSTERS >> RANDOM(1)).hit(res.amount)


@card(
    SANS_ID + 6,
    name="Fire Trap" + Z,
    description="{{KW:TURN_END}}: Deal {{DMG}} to the opponent equal to the number of turns this has survived.",
    rarity=CardRarity.STORY,
    cost=4, attack=0, hp=6,
    image=ExistingImage("Fire_Trap"),
)
class SansFireTrap(Monster):
    def turn_end(self, ctx, **kwargs):
        self.wz_turns_survived = getattr(self, 'wz_turns_survived', 0) + 1
        yield OPPONENT.hit(self.wz_turns_survived)


@card(
    SANS_ID + 7,
    name="Apoca Duck" + Z,
    description="",
    rarity=CardRarity.STORY,
    cost=4, attack=5, hp=5,
    image=ExistingImage("Apoca_Duck"),
)
class SansApocaDuck(Monster):
    pass


@card(
    SANS_ID + 8,
    name="Sans" + Z,
    description="{{KW:DODGE}} (10). {{KW:MAGIC}} and {{KW:TURN_START}}: Add a {{CARD:351|1}} to your hand.",
    rarity=CardRarity.DETERMINATION,
    cost=5, attack=10, hp=10,
    statuses={CardStatusId.DODGE: 10},
    image=ExistingImage("Sans"),
)
class SansBadTime(Monster):
    # Bad Time's final-wave Sans: UC's Sans (card 59) at 10/10 with Dodge (10), DETERMINATION rarity
    # (the engine never silences DETERMINATION cards, and its theme plays like any DT card).
    _effect = GENERATE_CARD("Gaster Blaster").to_hand()

    magic = _effect
    turn_start = _effect


# ---------------------------------------------------------------- Bad Time's reworked cards (STORY)

@card(
    SANS_ID + 9,
    name="Mace" + Z,
    description="{{KW:DISARMED}}. {{KW:TAUNT}}. {{KW:DUST}}: Deal 4 {{DMG}} to its killer.",
    rarity=CardRarity.STORY,
    cost=3, attack=1, hp=4,
    keywords=CardKeyword.DISARMED | CardKeyword.TAUNT,
    image=ExistingImage("Mace"),
)
class SansMace(Monster):
    dust = KILLER.hit(4)


@card(
    SANS_ID + 10,
    name="Starwalker" + Z,
    description=(
        "{{KW:CHARGE}}. {{KW:TURBO}}: If you have at least 2 spells in your hand, "
        "reduce this card's {{COST}} by 3."
    ),
    rarity=CardRarity.STORY,
    cost=4, attack=3, hp=2,
    keywords=CardKeyword.CHARGE,
    image=ExistingImage("Starwalker"),
)
class SansStarwalker(Monster):
    turbo = Check(COUNT(HAND & IS_SPELL) >= 2).to(SELF.buff(cost=-3))


@card(
    SANS_ID + 11,
    name="Tsunderplane" + Z,
    description="{{KW:HASTE}}. {{KW:DUST}}: Deal 1 {{DMG}} to all enemy monsters and 3 {{DMG}} to the opponent.",
    rarity=CardRarity.STORY,
    cost=9, attack=5, hp=3,
    keywords=CardKeyword.HASTE,
    image=ExistingImage("Tsunderplane"),
)
class SansTsunderplane(Monster):
    dust = ENEMY_MONSTERS.hit(1) >> OPPONENT.hit(3)


@card(
    SANS_ID + 12,
    name="Big Bomb" + Z,
    description="{{KW:TURN_START}}: Kill all monsters. {{KW:DUST}}: Kill its killer.",
    rarity=CardRarity.STORY,
    cost=7, attack=1, hp=10,
    image=ExistingImage("Big_Bomb"),
)
class SansBigBomb(Monster):
    turn_start = ALL_MONSTERS.kill()
    dust = Check(KILLER & IS_MONSTER).to(KILLER.kill())


@card(
    SANS_ID + 13,
    name="Penetration" + Z,
    description="{{KW:SILENCE}} all enemy monsters.",
    rarity=CardRarity.STORY,
    cost=2,
    image=ExistingImage("Penetration"),
)
class SansPenetration(Spell):
    magic = ENEMY_MONSTERS.silence()


@card(
    SANS_ID + 14,
    name="Dog Food" + Z,
    description="{{KW:DUST}}: Summon a random {{TRIBE:DOG|1}}.",
    rarity=CardRarity.STORY,
    cost=5, attack=2, hp=3,
    image=ExistingImage("Dog_Food"),
)
class SansDogFood(Monster):
    # "A random Dog": no TOKEN or STORY Dogs (user, 2026-11-30; the old "if it cost 2 or less, add a
    # Dog Food to your deck" part was dropped — the cheap Dogs it was made for got reworked).
    dust = (
        (CARD_LIBRARY & IS_MONSTER & HAS_TRIBE(Tribe.DOG) & NON_TOKEN & (RARITY != CardRarity.STORY))
        >> RANDOM(1) >> GENERATE_CARD()
    ).summon()


@card(
    SANS_ID + 15,
    name="Mad Dummy" + Z,
    description="Can only be damaged by 4 or more {{DMG}}.",
    rarity=CardRarity.STORY,
    cost=6, attack=6, hp=1,
    image=ExistingImage("Mad_Dummy"),
)
class SansMadDummy(Monster):
    def iter_modifiers(self, game):
        if self.zone is not CardZone.BOARD:
            return
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.THRESHOLD,
            source=self,
            description="Can only be damaged by 4 or more DMG.",
            applies=lambda q: q.target is self,
            apply=lambda damage, q: damage if damage >= 4 else 0,
        )


@card(
    SANS_ID + 16,
    name="G Follower 3" + Z,
    description="{{KW:FUTURE}} (4): Kill a random enemy monster.",
    rarity=CardRarity.STORY,
    cost=8, attack=5, hp=6,
    image=ExistingImage("G_Follower_3"),
)
class SansGFollower3(Monster):
    # Future (X), an old UC keyword: a Magic-like effect that happens at the start of your turn,
    # X turns after this was played. Counted on our own turn starts while on the board; once.
    FUTURE = 4

    def turn_start(self, ctx, **kwargs):
        self.wz_future = getattr(self, 'wz_future', 0) + 1
        if self.wz_future == self.FUTURE:
            yield (ENEMY_MONSTERS >> RANDOM(1)).kill()


@card(
    SANS_ID + 17,
    name="Big Bob" + Z,
    description="After this survives {{DMG}}, summon a {{CARD:" + str(SANS_ID + 17) + "|1}} (keeps {{ATK}} buffs).",
    rarity=CardRarity.STORY,
    cost=3, attack=2, hp=3,
    image=ExistingImage("Big_Bob"),
)
class SansBigBob(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or res.killed or self.zone is not CardZone.BOARD:
            return None
        bob = game.create_card(self.template.id, controller_id=self.controller_id)
        bob.set_base_stats(attack=max(self.attack, bob.base.attack))
        return bob.actions.summon()


@card(
    SANS_ID + 18,
    name="Last Dream" + Z,
    description="Give your monsters {{STATS:+1|+1}}. If you have 1 {{HP}}, give them {{STATS:+7|+7}} instead.",
    rarity=CardRarity.STORY,
    cost=4,
    image=ExistingImage("Last_Dream"),
)
class SansLastDream(Spell):
    magic = Check(YOU.hp == 1).to(
        ALLY_MONSTERS.buff(attack=+7, hp=+7),
        else_=ALLY_MONSTERS.buff(attack=+1, hp=+1),
    )


@card(
    SANS_ID + 19,
    name="The Heroine" + Z,
    description="Instead of dying, return with {{STATS:-2|-2}} base stats.",
    rarity=CardRarity.STORY,
    cost=16, attack=10, hp=10,
    image=ExistingImage("The_Heroine"),
)
class SansTheHeroine(Monster):
    def on_would_die(self, entity, game, **kwargs):
        if entity.id != self.id:
            return None
        if self.base.hp - 2 <= 0:
            return None  # it revives until its base HP would hit 0 or lower
        return [self.revive]

    def revive(self, ctx, **kwargs):
        base_attack = self.base.attack
        base_hp = self.base.hp
        self._reset()
        self.set_base_stats(attack=max(base_attack - 2, 0), hp=base_hp - 2)

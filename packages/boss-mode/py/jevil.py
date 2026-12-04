"""
Boss: Jevil (from UC's old Boss Mode, Season 45 / April 2020), for the Wizascript Boss Mode dev build.

Boss setup (done by the dev script, not here): 42 HP, a placeholder deck of 25 Dummies, soul "JEVIL",
artifact Chaos!!! (Normal) or + Bad Time (Bad Time). At game start the soul swaps the Dummies for
102 RANDOM picks (repeats allowed) from JEVIL_POOL, so every encounter gets a different deck
(the match seed is random), and deals him a new opening hand of the same size.

Text uses UC's markup (claude/boss-text-format.md).
"""
from deltacards.dsl.api import *
from deltacards.actions.standard import Cast
from deltacards.model.enums import DamageKind as _DamageKind

JEVIL_ID = 6_300_000
Z = "\u200b"
Z4 = Z * 4  # Jevil's names use four zero-width spaces (Sans 1, Asgore 2, Toriel 3)

# Every DELTARUNE card with id < 465, no TOKENs: 91 cards (84 monsters, 7 spells), listed by the
# user's console command on the live site, 2026-12-01 (claude/tools/boss-jevil-pool.json).
JEVIL_POOL = [302, 307, 377, 391, 396, 240, 274, 294, 295, 296, 297, 298, 299, 300, 301, 303, 306, 308, 309, 310, 311, 312, 314, 317, 373, 389, 390, 392, 393, 397, 407, 421, 434, 436, 450, 275, 276, 277, 278, 279, 281, 282, 285, 286, 288, 289, 290, 291, 292, 293, 381, 384, 385, 386, 394, 395, 410, 411, 412, 413, 414, 423, 441, 266, 267, 271, 272, 313, 318, 378, 416, 417, 418, 425, 426, 443, 265, 273, 287, 419, 444, 263, 264, 280, 453, 454, 455, 456, 457, 458, 460]
assert len(JEVIL_POOL) == 91
JEVIL_DECK_SIZE = 102

# The Chaos Weapon tribe (TOKEN spells). Checked against the catalog at runtime (tribe CHAOS_WEAPON,
# not an "all tribes" card), like the engine's own Jevil card does.
CHAOS_WEAPON_IDS = (445, 446, 447, 448, 449, 715)  # Devilsknife, Diamond/Club/Heart/Spade Chaos, Jevilstail


def chaos_weapon_names(game, exclude=()):
    out = []
    for cid in CHAOS_WEAPON_IDS:
        t = game.content.cards.get(cid)
        if t is None or not t.has_tribe(Tribe.CHAOS_WEAPON) or t.has_tribe(Tribe.ALL):
            continue
        if cid not in exclude:
            out.append((cid, t.name))
    return out


def cast_random_chaos_weapon(game, exclude=()):
    """Pick a random Chaos Weapon (optionally not one of `exclude`) → (id, Cast action) or (None, None)."""
    options = chaos_weapon_names(game, exclude)
    if not options:
        return None, None
    cid, name = game.rng.choice(options)
    return cid, Cast(card=GENERATE_CARD(name), controller=YOU)


# ---------------------------------------------------------------- soul

@soul(
    'JEVIL',
    name="Jevil",
    description=(
        # Soul text carries the artifacts' effects while the artifacts are hidden (user, 2026-12-03).
        "Immune to {{KW:FATIGUE}}. The World's Revolving!<br>"
        "{{KW:TURN_END}}: Cast a random {{TRIBE:CHAOS_WEAPON|1}}.<br>"
        "Bad Time Exclusive - Start with +27 {{HP}}. {{KW:TURN_END}}: Also cast a second, different "
        "{{TRIBE:CHAOS_WEAPON|1}}."
    ),
    image=ExistingImage("Jevil"),
)
class JevilSoul(Soul):
    def game_start(self, ctx):
        # Swap the 25 placeholder Dummies for 102 random picks from the pool (only if hand + deck are
        # exactly the 25 placeholders, so a test or the simulator can hand him a deck directly).
        game = ctx.game
        me = game.player(self.controller_id)
        cards = list(me.hand.cards) + list(me.deck.cards)
        if len(cards) != 25 or any(c.template.id != 1 for c in cards):
            return
        hand_size = len(me.hand.cards)
        yield (HAND | DECK).erase()
        picks = [game.rng.choice(JEVIL_POOL) for _ in range(JEVIL_DECK_SIZE)]
        game.wz_jevil_deck = list(picks)
        for tid in picks:
            me.deck.add(game.create_card(tid, controller_id=me.id, zone=CardZone.DECK))
        for _ in range(min(hand_size, len(me.deck.cards))):
            game.move_card(me.deck.cards[0], me.id, CardZone.HAND)

    def iter_modifiers(self, game):
        me_id = self.controller_id
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Jevil: immune to fatigue",
            applies=lambda q: getattr(q.target, 'id', None) == me_id and q.kind is _DamageKind.FATIGUE,
            apply=lambda damage, q: 0,
        )


# ---------------------------------------------------------------- artifacts

@artifact(
    JEVIL_ID + 101,
    name="Chaos!!!",
    description="{{KW:TURN_END}}: Cast a random {{TRIBE:CHAOS_WEAPON|1}}.",
    rarity=ArtifactRarity.LEGENDARY,   # the deck check needs 1 Legendary or 2 non-Legendary artifacts
    image=ExistingImage("Gachapon"),
)
class ChaosArtifact(Artifact):
    def turn_end(self, ctx, **kwargs):
        game = ctx.game
        cid, action = cast_random_chaos_weapon(game)
        self.wz_cast_turn = game.turn
        self.wz_cast_id = cid
        if action is not None:
            yield action


@artifact(
    JEVIL_ID + 102,
    name="Bad Time" + Z4,
    description=(
        "At the start of the game, you gain +27 {{HP}}. {{KW:TURN_END}}: Cast a random "
        "{{TRIBE:CHAOS_WEAPON|1}} not cast by {{ARTIFACT:" + str(JEVIL_ID + 101) + "}} this turn."
    ),
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Doom"),
)
class JevilBadTime(Artifact):
    def game_start(self, ctx):
        yield YOU.buff(hp=+27)

    def turn_end(self, ctx, **kwargs):
        # Artifacts run in order, and Bad Time comes after Chaos!!!, so its pick for this turn is known.
        game = ctx.game
        me = game.player(self.controller_id)
        chaos = next((a for a in me.artifacts if isinstance(a, ChaosArtifact)), None)
        exclude = ()
        if chaos is not None and getattr(chaos, 'wz_cast_turn', None) == game.turn and getattr(chaos, 'wz_cast_id', None):
            exclude = (chaos.wz_cast_id,)
        cid, action = cast_random_chaos_weapon(game, exclude)
        self.wz_cast_id = cid
        if action is not None:
            yield action

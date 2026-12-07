"""
Boss: Muffet (from UC's old Boss Mode, Season 47 / June 2020), for the Wizascript Boss Mode dev build.

Boss setup (done by the dev script, not here): 40 HP, a placeholder deck of 25 Dummies, soul "MUFFET",
artifact Spider Dance (Normal) or + Bad Time (Bad Time). At game start the soul swaps the Dummies for
her real 92-card deck (MUFFET_DECK, option E of the deck study) and deals her a new opening hand.

Text uses UC's markup (claude/boss-text-format.md). Wording to be revisited (user, 2026-12-01).
"""
from deltacards.dsl.api import *
from deltacards.model.enums import DamageKind as _DamageKind

MUFFET_ID = 6_400_000
Z = "​"
Z5 = Z * 5  # Muffet's names use five zero-width spaces (Sans 1, Asgore 2, Toriel 3, Jevil 4)

# 92 cards: option E of the deck study (claude/boss-muffet.md).
MUFFET_DECK_COUNTS = {
    115: 10,   # Spider
    478: 14,   # Spider Bakery
    477: 10,   # Spider Flower
    473: 12,   # Spider Reporter
    103: 12,   # Muffet's Pet
    474: 8,    # Spider Sign
    55: 4,     # Muffet
    476: 11,   # Spider Croissant
    475: 11,   # Spider Donut
}
MUFFET_DECK = [cid for cid, n in MUFFET_DECK_COUNTS.items() for _ in range(n)]
assert len(MUFFET_DECK) == 92, len(MUFFET_DECK)

# Spider Shindig: each ally Arachnid ON THE BOARD gets +X/+X for every OTHER Arachnid on the board
# (X = the artifact's counters). "Other" counts BOTH boards and never the monster itself (user,
# 2026-12-01): a lone Spider gets nothing; a Spider facing one enemy Spider gets +1/+1 per counter.
# SHINDIG_COUNTS_ENEMY_BOARD = False would count only her own board (kept for balance tests).
SHINDIG_COUNTS_ENEMY_BOARD = True


def _is_arachnid(m):
    return m is not None and m.template.has_tribe(Tribe.ARACHNID)


def arachnids_on_board(game, controller_id=None):
    out = []
    for p in game.players.values():
        if controller_id is not None and p.id != controller_id:
            continue
        out.extend(m for m in p.board.cards if _is_arachnid(m))
    return out


# ---------------------------------------------------------------- soul

@soul(
    'MUFFET',
    name="Muffet",
    description=(
        # Soul text carries the artifacts' effects while the artifacts are hidden (user, 2026-12-03);
        # worded like UC's own soul-monster-desc (Muffet's original passive).
        "Immune to {{KW:FATIGUE}}. Ally {{TRIBE:ARACHNID|2}} have {{STATS:+1|+1}} for each other "
        "{{TRIBE:ARACHNID|1}} on the board. {{KW:TURN_START}}: Add a {{CARD:115|1}} to both decks.<br>"
        "Bad Time Exclusive - Start with +20 {{HP}}. Ally {{TRIBE:ARACHNID|2}} have {{STATS:+2|+2}} instead."
    ),
    image=ExistingImage("Muffet"),
)
class MuffetSoul(Soul):
    def game_start(self, ctx):
        # Swap the 25 placeholder Dummies for her deck (only if they are exactly that).
        game = ctx.game
        me = game.player(self.controller_id)
        cards = list(me.hand.cards) + list(me.deck.cards)
        if len(cards) != 25 or any(c.template.id != 1 for c in cards):
            return
        hand_size = len(me.hand.cards)
        yield (HAND | DECK).erase()
        for tid in MUFFET_DECK:
            me.deck.add(game.create_card(tid, controller_id=me.id, zone=CardZone.DECK))
        game.rng.shuffle(me.deck.cards)
        for _ in range(min(hand_size, len(me.deck.cards))):
            game.move_card(me.deck.cards[0], me.id, CardZone.HAND)

    turn_start = (
        GENERATE_CARD("Spider").to_deck()
        >> GENERATE_CARD("Spider", controller=OPPONENT).to_deck()
    )

    def iter_modifiers(self, game):
        me_id = self.controller_id
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Muffet: immune to fatigue",
            applies=lambda q: getattr(q.target, 'id', None) == me_id and q.kind is _DamageKind.FATIGUE,
            apply=lambda damage, q: 0,
        )


# ---------------------------------------------------------------- artifacts

@artifact(
    MUFFET_ID + 101,
    name="Spider Dance",   # renamed from Spider Shindig (user, 2026-12-03)
    description=(
        "Start with 1 counter. For each other {{TRIBE:ARACHNID|1}}, ally {{TRIBE:ARACHNID|2}} gain "
        "{{ATK}} and {{HP}} equal to the number of counters this has."
    ),
    rarity=ArtifactRarity.LEGENDARY,   # the deck check needs 1 Legendary or 2 non-Legendary artifacts
    image=ExistingImage("Seedlings"),
    initial_counter=1,
)
class SpiderShindig(Artifact):
    def iter_modifiers(self, game):
        x = self.counter
        if x <= 0:
            return
        scope = None if SHINDIG_COUNTS_ENEMY_BOARD else self.controller_id
        total = len(arachnids_on_board(game, scope))
        if total < 2:
            return   # no ally Arachnid has another Arachnid to count
        me_id = self.controller_id

        def applies(q):
            m = q.monster
            return (getattr(m, 'controller_id', None) == me_id and _is_arachnid(m)
                    and getattr(m, 'zone', None) is CardZone.BOARD)

        def bonus(q):
            return x * (total - 1)   # every other Arachnid (the monster itself is one of `total`)

        yield IntModifier(kind=ModKind.ATTACK, layer=StatLayer.ADD, source=self,
                          description="Spider Dance: ATK", applies=applies, apply=lambda v, q: v + bonus(q))
        yield IntModifier(kind=ModKind.MAX_HP, layer=StatLayer.ADD, source=self,
                          description="Spider Dance: HP", applies=applies, apply=lambda v, q: v + bonus(q))


@artifact(
    MUFFET_ID + 102,
    name="Bad Time" + Z5,
    description=(
        "At the start of the game, gain +20 {{HP}} and give {{ARTIFACT:" + str(MUFFET_ID + 101) + "}} "
        "+1 counter."
    ),
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Doom"),
)
class MuffetBadTime(Artifact):
    def game_start(self, ctx):
        me = ctx.game.player(self.controller_id)
        sh = next((a for a in me.artifacts if isinstance(a, SpiderShindig)), None)
        if sh is not None:
            sh.counter += 1
        yield YOU.buff(hp=+20)

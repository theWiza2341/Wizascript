"""
Boss: Asgore (from UC's old Boss Mode), for the Wizascript Boss Mode dev build.

Boss setup (done by the dev script, not here): 60 HP, a placeholder deck of 25 Dummies, soul "ASGORE",
artifact King of Monsters (Normal) or + Bad Time (Bad Time). At game start the soul swaps the Dummies
for his real 120-card deck (ASGORE_DECK) and deals him a new opening hand of the same size.

Names that copy a real card's name end with TWO zero-width spaces (Sans's cards use one).
Text uses UC's markup (see claude/boss-text-format.md in the project).
"""
from deltacards.dsl.api import *
from deltacards.model.enums import DamageKind as _DamageKind

ASGORE_ID = 6_100_000
Z = "​"
ZZ = Z * 2
ROYAL_GUARD = HAS_TRIBE(Tribe.ROYAL_GUARD)

WZ_KEYWORDS = {
    'RANGED': ("Ranged", "This monster takes no {{DMG}} from counterattacks when it attacks."),
}
try:
    import wz_text  # provided by the dev script
    for _id, (_name, _desc) in WZ_KEYWORDS.items():
        _k = _id.lower().replace('_', '-')
        wz_text.ENTRIES['kw-' + _k] = _name
        wz_text.ENTRIES['kw-' + _k + '-desc'] = _desc
        wz_text.ENTRIES['status-' + _k] = _desc   # hover text of the card icon (images/powers/Ranged.png)
except ImportError:
    pass

# His 120-card deck: "option B" of the deck study (claude/boss-asgore.md, chosen by the user 2026-11-30).
# Reworked commons are this file's STORY cards (ids ASGORE_ID + n); the rest are UC's cards.
DOG_FOOD, RG1, RG2, RG4 = ASGORE_ID + 1, ASGORE_ID + 2, ASGORE_ID + 3, ASGORE_ID + 4
ASGORE_DECK_COUNTS = {
    DOG_FOOD: 9, 253: 9, RG1: 8, RG2: 8, 315: 8, RG4: 8,       # Dog Food*, Bone Painting, Royal Guard 1*-4*
    45: 9, 46: 8, 47: 8, 43: 8, 48: 8, 40: 8,                  # Doggo, Dogamy, Dogaressa, Lesser/Greater/Annoying Dog
    442: 6,                                                    # Sand Dog
    59: 3, 60: 3, 62: 3, 8: 3, 61: 3,                          # Sans, Papyrus, Undyne, Toriel, Asgore
}
ASGORE_DECK = [cid for cid, n in ASGORE_DECK_COUNTS.items() for _ in range(n)]
assert len(ASGORE_DECK) == 120


# ---------------------------------------------------------------- Ranged
# A monster with Ranged takes no DMG from the counterattack when IT attacks (user, 2026-11-30): it still
# deals its DMG; a monster attacking INTO it trades normally; spells/effects still hurt it. Granted
# Ranged is kept as monster ids on the game (game.wz_ranged), so card snapshots can show the icon too;
# Silence removes it. The dev script adds {name: 'Ranged'} to those monsters' statuses (UC draws
# images/powers/Ranged.png).

def has_ranged(game, monster):
    return monster is not None and monster.id in getattr(game, 'wz_ranged', ()) and not getattr(monster, 'silenced', False)


def give_ranged(game, monster):
    if not hasattr(game, 'wz_ranged'):
        game.wz_ranged = set()
    game.wz_ranged.add(monster.id)


def ranged_modifier(game, source):
    return IntModifier(
        kind=ModKind.DAMAGE,
        layer=DamageLayer.PREVENT,
        source=source,
        description="Ranged: no DMG from counterattacks when it attacks",
        applies=lambda q: (q.kind is _DamageKind.COMBAT and q.combat_attacker is not None
                           and q.combat_attacker is q.target and has_ranged(game, q.target)),
        apply=lambda damage, q: 0,
    )


# ---------------------------------------------------------------- soul

@soul(
    'ASGORE',
    name="Asgore",
    description=(
        # Soul text carries the artifacts' effects while the artifacts are hidden (user, 2026-12-03).
        "Immune to {{KW:FATIGUE}}. {{KW:TURN_START}}: Draw an extra card if your hand isn't full and kill a "
        "random damaged enemy monster.<br>"
        "While you have less than half of your max {{HP}}, ally monsters have {{STATS:+1|+1}}.<br>"
        "Bad Time Exclusive - Start with +40 {{HP}}. Ally monsters have {{STATS:+2|+2}} instead."
    ),
    image=ExistingImage("Asgore"),
)
class AsgoreSoul(Soul):
    def game_start(self, ctx):
        # Swap the 25 placeholder Dummies for his 120-card deck; deal the same number of cards to hand.
        game = ctx.game
        me = game.player(self.controller_id)
        hand_size = len(me.hand.cards)
        yield (HAND | DECK).erase()
        for tid in ASGORE_DECK:
            me.deck.add(game.create_card(tid, controller_id=me.id, zone=CardZone.DECK))
        game.rng.shuffle(me.deck.cards)
        for _ in range(min(hand_size, len(me.deck.cards))):
            game.move_card(me.deck.cards[0], me.id, CardZone.HAND)

    turn_start = (
        Check(COUNT(HAND) < MAX_HAND_SIZE).to(YOU.draw_next())
        >> ((ENEMY_MONSTERS & DAMAGED) >> RANDOM(1)).kill()
    )

    def iter_modifiers(self, game):
        me_id = self.controller_id
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Asgore: immune to fatigue",
            applies=lambda q: getattr(q.target, 'id', None) == me_id and q.kind is _DamageKind.FATIGUE,
            apply=lambda damage, q: 0,
        )
        yield ranged_modifier(game, self)


# ---------------------------------------------------------------- artifacts

@artifact(
    ASGORE_ID + 101,
    name="King of Monsters",
    description=(
        "Start with 1 counter. If you have less than half of your max {{HP}}, ally monsters have "
        "{{STATS:+1|+1}} for each counter this has."
    ),
    rarity=ArtifactRarity.LEGENDARY,   # the deck check needs 1 Legendary or 2 non-Legendary artifacts
    image=ExistingImage("Underground_Army"),
    initial_counter=1,
)
class KingOfMonsters(Artifact):
    def iter_modifiers(self, game):
        me = game.player(self.controller_id)
        if self.counter <= 0 or me.hp * 2 >= me.max_hp:
            return
        n = self.counter
        mine = lambda q: getattr(q.monster, 'controller_id', None) == self.controller_id
        yield IntModifier(kind=ModKind.ATTACK, layer=StatLayer.ADD, source=self,
                          description=f"King of Monsters: +{n} ATK", applies=mine, apply=lambda v, q: v + n)
        yield IntModifier(kind=ModKind.MAX_HP, layer=StatLayer.ADD, source=self,
                          description=f"King of Monsters: +{n} HP", applies=mine, apply=lambda v, q: v + n)


@artifact(
    ASGORE_ID + 102,
    name="Bad Time" + ZZ,
    description=(
        "At the start of the game, gain +40 {{HP}} and {{ARTIFACT:" + str(ASGORE_ID + 101) + "}} "
        "gains +1 counter."
    ),
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Doom"),
)
class AsgoreBadTime(Artifact):
    def game_start(self, ctx):
        me = ctx.game.player(self.controller_id)
        kom = next((a for a in me.artifacts if isinstance(a, KingOfMonsters)), None)
        if kom is not None:
            kom.counter += 1
        yield YOU.buff(hp=+40)


# ---------------------------------------------------------------- reworked commons (old designs, STORY)

@card(
    DOG_FOOD,
    name="Dog Food" + ZZ,
    description="{{KW:DUST}}: Summon a random {{TRIBE:DOG|1}}.",
    rarity=CardRarity.STORY,
    cost=5, attack=2, hp=3,
    image=ExistingImage("Dog_Food"),
)
class AsgoreDogFood(Monster):
    # Same as Sans's Bad Time Dog Food: no TOKEN or STORY Dogs.
    dust = (
        (CARD_LIBRARY & IS_MONSTER & HAS_TRIBE(Tribe.DOG) & NON_TOKEN & (RARITY != CardRarity.STORY))
        >> RANDOM(1) >> GENERATE_CARD()
    ).summon()


@card(
    RG1,
    name="Royal Guard 1" + ZZ,
    description="{{KW:DUST}}: Give all ally {{TRIBE:ROYAL_GUARD|2}} {{KW:TAUNT}}.",
    rarity=CardRarity.STORY,
    cost=9, attack=7, hp=10,
    tribes=(Tribe.ROYAL_GUARD,),
    image=ExistingImage("Royal_Guard_1"),
)
class AsgoreRoyalGuard1(Monster):
    dust = (ALLY_MONSTERS & ROYAL_GUARD).add_keyword(TAUNT)


@card(
    RG2,
    name="Royal Guard 2" + ZZ,
    description="{{KW:DUST}}: Give all {{TRIBE:ROYAL_GUARD|2}} in your hand -2 {{COST}}.",
    rarity=CardRarity.STORY,
    cost=9, attack=10, hp=7,
    tribes=(Tribe.ROYAL_GUARD,),
    image=ExistingImage("Royal_Guard_2"),
)
class AsgoreRoyalGuard2(Monster):
    dust = (HAND & ROYAL_GUARD).buff(cost=-2)


@card(
    RG4,
    name="Royal Guard 4" + ZZ,
    description="{{KW:DUST}}: Give all ally {{TRIBE:ROYAL_GUARD|2}} {{KW:RANGED}}.",
    rarity=CardRarity.STORY,
    cost=9, attack=9, hp=8,
    tribes=(Tribe.ROYAL_GUARD,),
    image=ExistingImage("Royal_Guard_4"),
)
class AsgoreRoyalGuard4(Monster):
    def dust(self, ctx, **kwargs):
        game = ctx.game
        for m in list(game.player(self.controller_id).board.cards):
            if m is not self and m.template.has_tribe(Tribe.ROYAL_GUARD):
                give_ranged(game, m)
        return
        yield

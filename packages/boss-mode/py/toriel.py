"""
Boss: Toriel (from UC's old Boss Mode, Season 43 / February 2020), for the Wizascript Boss Mode dev build.

Boss setup (done by the dev script, not here): 30 HP, a placeholder deck of 25 Dummies, soul "TORIEL",
artifact Heartache (Normal) or + Bad Time (Bad Time). At game start the soul swaps the Dummies for her
real 100-card deck (TORIEL_DECK) and deals her a new opening hand of the same size.

All her deck cards are real UC cards (no reworks). Text uses UC's markup (claude/boss-text-format.md).
"""
from deltacards.dsl.api import *
from deltacards.model.enums import DamageKind as _DamageKind

TORIEL_ID = 6_200_000
Z = "​"
ZZZ = Z * 3  # Toriel's names use three zero-width spaces (Sans 1, Asgore 2)

# Burn: Toriel's old boss-only status. UC's current kw-burn is a different, newer keyword, so ours has
# its own id (BOSS_BURN) but shows as "Burn". UC's leftover status-burn (the card icon's hover text,
# with $1 = the amount) is unused today; it's set to the Turn start version (user, 2026-12-01).
WZ_KEYWORDS = {
    'BOSS_BURN': ("Burn", "{{KW:TURN_START}}: Deal (x) {{DMG}} to this monster's owner."),
}
WZ_TEXT_EXTRA = {
    'status-burn': "{{KW:TURN_START}}: Deal $1 {{DMG}} to its owner.",
}
try:
    import wz_text  # provided by the dev script
    for _id, (_name, _desc) in WZ_KEYWORDS.items():
        _k = _id.lower().replace('_', '-')
        wz_text.ENTRIES['kw-' + _k] = _name
        wz_text.ENTRIES['kw-' + _k + '-desc'] = _desc
    wz_text.ENTRIES.update(WZ_TEXT_EXTRA)
except ImportError:
    pass

# Her 100-card deck (chosen by the deck study, claude/boss-toriel.md). All UC cards.
TORIEL_DECK_COUNTS = {
    2: 6, 4: 6, 6: 6, 3: 6, 5: 6, 1: 6, 147: 6,       # BASE: Froggit, Moldsmal, Vegetoid, Whimsun, Migosp, Dummy, Fuku Fire
    7: 6, 108: 6, 18: 6, 125: 6,                      # COMMON: Loox, Rock, Pyrope, Heats Flamesman
    216: 6,                                           # RARE: Fire Trap
    53: 4, 271: 4, 104: 4, 751: 4,                    # EPIC: Napstablook, Chaos Duck, Grillby, Ruins Tree
    59: 3, 8: 3, 61: 3,                               # LEGENDARY: Sans, Toriel, Asgore
    65: 3,                                            # DETERMINATION: Frisk
}
TORIEL_DECK = [cid for cid, n in TORIEL_DECK_COUNTS.items() for _ in range(n)]
assert len(TORIEL_DECK) == 100, len(TORIEL_DECK)


# ---------------------------------------------------------------- Burn (stacking)
# Kept as {monster id: amount} on the game (game.wz_burn), so card snapshots can show it; only monsters
# on the board count, and a monster that leaves the board loses it. Silence removes it.

def burn_of(game, monster):
    if monster is None or getattr(monster, 'zone', None) is not CardZone.BOARD or getattr(monster, 'silenced', False):
        return 0
    return getattr(game, 'wz_burn', {}).get(monster.id, 0)


def add_burn(game, monster, amount):
    if not hasattr(game, 'wz_burn'):
        game.wz_burn = {}
    game.wz_burn[monster.id] = burn_of(game, monster) + amount


def _purge_burn(game):
    burns = getattr(game, 'wz_burn', None)
    if not burns:
        return
    for mid in list(burns):
        m = game.entity(mid)
        if m is None or getattr(m, 'zone', None) is not CardZone.BOARD or getattr(m, 'silenced', False):
            del burns[mid]


# The engine only runs Turn Start abilities of the player whose turn it is; Burn is on the *player's*
# monsters and fires at THEIR turn start. So the turn-start window is wrapped once per session: after
# the turn's draw, each burned monster on that player's board deals its Burn to its owner.
import deltacards.engine.timing_windows as _tw
from deltacards.actions.standard import Hit as _Hit, DrawNext as _DrawNext
if not getattr(_tw.run_player_start_turn_window, '_wz_burn', False):
    _wz_orig_start = _tw.run_player_start_turn_window

    def _wz_start_turn_window(ctx, player):
        gen = _wz_orig_start(ctx, player)
        sent = None
        while True:
            try:
                item = gen.send(sent)
            except StopIteration:
                return
            sent = yield item
            if isinstance(item, _DrawNext):
                game = ctx.game
                _purge_burn(game)
                for m in list(player.board.cards):
                    n = burn_of(game, m)
                    if n > 0:
                        yield _Hit(target=player, damage=n)

    _wz_start_turn_window._wz_burn = True
    _tw.run_player_start_turn_window = _wz_start_turn_window


# ---------------------------------------------------------------- soul

def _swap_in_deck(self, ctx, deck_ids):
    # Swap the 25 placeholder Dummies for the real deck (only if hand + deck are all placeholders).
    game = ctx.game
    me = game.player(self.controller_id)
    cards = list(me.hand.cards) + list(me.deck.cards)
    if not cards or any(c.template.id != 1 for c in cards) or len(cards) != 25:
        return
    hand_size = len(me.hand.cards)
    yield (HAND | DECK).erase()
    for tid in deck_ids:
        me.deck.add(game.create_card(tid, controller_id=me.id, zone=CardZone.DECK))
    game.rng.shuffle(me.deck.cards)
    for _ in range(min(hand_size, len(me.deck.cards))):
        game.move_card(me.deck.cards[0], me.id, CardZone.HAND)


@soul(
    'TORIEL',
    name="Toriel",
    description=(
        # Soul text carries the artifacts' effects while the artifacts are hidden (user, 2026-12-03).
        "Immune to {{KW:FATIGUE}}. {{KW:TURN_START}}: Draw an extra card if your hand isn't full.<br>"
        "{{KW:TURN_END}}: Give 1 {{KW:BOSS_BURN}} to all enemy monsters.<br>"
        "Bad Time Exclusive - Start with +30 {{HP}}. Give 2 {{KW:BOSS_BURN}} instead."
    ),
    image=ExistingImage("Toriel"),
)
class TorielSoul(Soul):
    def game_start(self, ctx):
        yield from _swap_in_deck(self, ctx, TORIEL_DECK)

    turn_start = Check(COUNT(HAND) < MAX_HAND_SIZE).to(YOU.draw_next())

    def iter_modifiers(self, game):
        me_id = self.controller_id
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Toriel: immune to fatigue",
            applies=lambda q: getattr(q.target, 'id', None) == me_id and q.kind is _DamageKind.FATIGUE,
            apply=lambda damage, q: 0,
        )


# ---------------------------------------------------------------- artifacts

@artifact(
    TORIEL_ID + 101,
    name="Heartache",   # renamed from Heartburn (user, 2026-12-03)
    description=(
        "Start with 1 counter. {{KW:TURN_END}}: Give 1 {{KW:BOSS_BURN}} to all enemy monsters "
        "for each counter this has."
    ),
    rarity=ArtifactRarity.LEGENDARY,
    image=ExistingImage("Burnt_Pan"),
    initial_counter=1,
)
class Heartburn(Artifact):
    def turn_end(self, ctx, **kwargs):
        game = ctx.game
        n = self.counter
        if n <= 0:
            return
        _purge_burn(game)
        enemy = game.player(self.controller_id).opponent
        for m in list(enemy.board.cards):
            if not getattr(m, 'silenced', False):
                add_burn(game, m, n)
        return
        yield


@artifact(
    TORIEL_ID + 102,
    name="Bad Time" + ZZZ,
    description=(
        "At the start of the game, gain +30 {{HP}} and give your {{ARTIFACT:" + str(TORIEL_ID + 101) + "}} "
        "+1 counter."
    ),
    rarity=ArtifactRarity.COMMON,
    image=ExistingImage("Doom"),
)
class TorielBadTime(Artifact):
    def game_start(self, ctx):
        me = ctx.game.player(self.controller_id)
        hb = next((a for a in me.artifacts if isinstance(a, Heartburn)), None)
        if hb is not None:
            hb.counter += 1
        yield YOU.buff(hp=+30)

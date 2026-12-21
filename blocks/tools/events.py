# Event and story content that has no code anywhere yet (live data 2026-12-17), written in plain Deltacards
# DSL so the block converter turns every piece into blocks. Loaded as one more content module
# (deltacards.content.cards.cards_events), like Boss Mode's cards_live.py.
#
#  Story mode:  934 Fireball, 938 Suspicious Poff, 939 Throw the Stick, 944 Absolute Pack
#  Mad Dummy:   994 Woshing Soap, 995 Cotton Madness, 996 Magic Dummy, 997 Dummy Bot, #83 You're All Fired
#  Spears:      998 Flee!, #81 Chasing Spears, #82 Ambushing Spears, #84 Undying Soul, #85 Respite,
#               enchantments Ambushing Spears, Spear of Courage
#  The Knight:  1014-1023 spells (Sever Strings included), 1024 Knight's Blade, #86 The Mantle, #87 Strife, #88 Tempest,
#               #89 Black Shards, enchantment Splitting Slash
#
# Readings of unclear text are marked "Reading:". Needs wz_ir_ext 13 (slot blockers, damage blocked event,
# artifacts' "instead of dying" = instead of you dying).
from deltacards.dsl.api import *  # noqa: F401,F403
from deltacards.dsl.history import HistorySelector, THIS_TURN, THIS_GAME, TEMPLATE_NAME
from deltacards.dsl.values import AttrValue
from deltacards.actions.results import (EntityDamagedResult, SpellCastResult, MonsterSummonedResult,
                                        CardPlayedResult)
from deltacards.engine.modifiers import IntModifier, ModKind, DamageLayer
from deltacards.model.enums import CardZone
POS = AttrValue('pos')
COUNTER = AttrValue('counter')
try:
    import wz_ir_ext as W
except ImportError:
    W = None

NAME = TEMPLATE_NAME          # a card's name
ANAME = AttrValue('name')     # an artifact's name


def ARTS(player, name):
    return W.ArtifactsOfSelector(player) & (ANAME == name)


def on_art(player, name, action):
    """Do something to a player's artifact with this name, if they have it."""
    return Check(EXISTS(ARTS(player, name))).to(action(ARTS(player, name)))


# ================================================================== Story mode

@card(934)
class Fireball(Spell):
    targets = ALL_PLAYERS
    # "Deal DMG to a player equal to the ATK of all their monsters."
    magic = TARGET.hit(SUM(BOARD_OF(TARGET), ATTACK))


@card(938)
class SuspiciousPoff(Monster):
    # "Can only take 1 DMG at a time."
    def iter_modifiers(self, game):
        if self.zone is not CardZone.BOARD:
            return
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.CAP,
            source=self,
            description="Can only take 1 DMG at a time.",
            applies=lambda q: q.target is self,
            apply=lambda damage, q: min(damage, 1),
        )

    dust = GENERATE_CARD("Greater Dog", controller=TURN_PLAYER).summon(controller=TURN_PLAYER)


@card(939)
class ThrowTheStick(Spell):
    targets = ENEMY_MONSTERS & HAS_TRIBE(Tribe.DOG)
    # Reading: "send it to your hand" = the Dog goes to the caster's hand.
    magic = YOU.draw_next() >> YOU.draw_next() >> TARGET.to_hand(controller=YOU)


@card(944)
class AbsolutePack(Spell):
    # "Look at 10 almost random cards": always a random DETERMINATION card, a random EPIC spell, El Undercardio and
    # Elimination Duck; the other 6 are random non-token cards (the user, 2026-12-17). The pick is added to your hand.
    magic = YOU.choose((
        ((CARD_LIBRARY & NON_TOKEN & (RARITY == CardRarity.DETERMINATION)) >> RANDOM(1))
        | ((CARD_LIBRARY & NON_TOKEN & IS_SPELL & (RARITY == CardRarity.EPIC)) >> RANDOM(1))
        | (CARD_LIBRARY & (NAME == "El Undercardio"))
        | (CARD_LIBRARY & (NAME == "Elimination Duck"))
        | ((CARD_LIBRARY & NON_TOKEN) >> RANDOM(6))
    ) >> GENERATE_CARD()).to(
        CHOICE_SELECTED.buff(cost=-1 - (YOU.max_hp - YOU.hp) // 10)
        >> CHOICE_SELECTED.to_hand()
    )


# ================================================================== Mad Dummy

@card(994)
class WoshingSoap(Spell):
    targets = ALLY_MONSTERS
    magic = (
        TARGET.remove_negative_effects()
        >> TARGET.buff(attack=+1, hp=+1)
        # this one isn't in the history yet: 6 earlier ones make 7
        >> Check(COUNT(HistorySelector(SpellCastResult, scope=THIS_GAME, player=YOU) & (NAME == "Woshing Soap")) >= 6)
        .to(OPPONENT.kill())
    )


@card(995)
class CottonMadness(Spell):
    targets = ALLIES | ENEMIES
    # Reading: "Mad Dummy" = any Mad Dummy monster on the board.
    hit_result: Var[StepResult] = Var(StepResult)
    magic = (
        TARGET.hit(5).store_result(hit_result)
        >> Check(hit_result.excess_damage > 0).to(
            (ALL_MONSTERS & (NAME == "Mad Dummy")).hit(hit_result.excess_damage))
    )


@card(996)
class MagicDummy(Monster):
    # Dust: on the enemy monster across from where it died; the opponent when there is none.
    dust = Check(EXISTS(ENEMY_MONSTERS & (POS == DEATH_SLOT.pos))).to(
        Cast(card=GENERATE_CARD("Cotton Madness"), controller=YOU, effect_target=ENEMY_MONSTERS & (POS == DEATH_SLOT.pos)),
        else_=Cast(card=GENERATE_CARD("Cotton Madness"), controller=YOU, effect_target=OPPONENT),
    )


@card(997)
class DummyBot(Monster):
    # Reading: "character" = any monster or player, either side; ties: the first one.
    dust = Cast(card=GENERATE_CARD("Cotton Madness"), controller=YOU,
                effect_target=((ALL_MONSTERS | ALL_PLAYERS) >> MAX(HP)).first())


@artifact(83)
class YoureAllFired(Artifact):
    name = "You're All Fired"
    rarity = ArtifactRarity.TOKEN
    bot: Var[Card] = Var(Card)
    sad: Var[Card] = Var(Card)
    atk: Var[int] = Var(int, default=0)
    hp: Var[int] = Var(int, default=0)
    on_monster_summoned = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(
            EXISTS(RESOLVE_ENTITY(EVENT.monster_id) & ALLY_MONSTERS & (NAME == "Magic Dummy")),
        ),
        effect=SetVar(var=atk, value=SUM(RESOLVE_ENTITY(EVENT.monster_id), ATTACK))
        >> SetVar(var=hp, value=SUM(RESOLVE_ENTITY(EVENT.monster_id), HP))
        >> SetVar(var=bot, value=GENERATE_CARD("Dummy Bot"))
        >> RESOLVE_ENTITY(EVENT.monster_id).turn_into(bot)
        >> bot.set_stats(attack=atk, hp=hp),
    )
    turn_start = (
        SetVar(var=sad, value=GENERATE_CARD("Sad Dummy", controller=OPPONENT))
        >> sad.to_hand(controller=OPPONENT)
        >> sad.add_keyword(HASTE)
    )


# ================================================================== Spears

@card(998)
class Flee(Spell):
    magic = (
        SkipNextTurn(player=OPPONENT)
        # Reading: whoever has the Spears (the boss); "your" Respite goes back to 0 and starts again.
        >> on_art(OPPONENT, "Chasing Spears", lambda a: a.update_artifact_counter(-999))
        >> on_art(YOU, "Chasing Spears", lambda a: a.update_artifact_counter(-999))
        >> on_art(OPPONENT, "Ambushing Spears", lambda a: a.update_artifact_counter(-999))
        >> on_art(YOU, "Ambushing Spears", lambda a: a.update_artifact_counter(-999))
        >> on_art(YOU, "Respite", lambda a: a.update_artifact_counter(-999) >> a.toggle_artifact(True))
    )


@artifact(81)
class ChasingSpears(Artifact):
    name = "Chasing Spears"
    rarity = ArtifactRarity.TOKEN
    initial_counter = 6
    spear: Var[Card] = Var(Card)
    turn_start = Check(SELF.counter > 0).to(
        SELF.update_artifact_counter(-1)
        >> SetVar(var=spear, value=GENERATE_CARD("Spear"))
        >> spear.summon().to(spear.force_attack((ENEMIES >> MIN(HP)).first()))
    )


@artifact(82)
class AmbushingSpears(Artifact):
    name = "Ambushing Spears"
    rarity = ArtifactRarity.TOKEN
    initial_counter = 5
    turn_start = Check(SELF.counter > 0).to(
        SELF.update_artifact_counter(-1)
        >> ((ENEMY_SLOTS & UNENCHANTED_SLOT) >> RANDOM(2)).enchant(ENCHANTMENT_BY_NAME("Ambushing Spears"))
    )


@enchantment('ambushing-spears')
class AmbushingSpearsEnchantment(Enchantment):
    name = "Ambushing Spears"
    spear: Var[Card] = Var(Card)
    # Reading: "the opponent" = the opponent of the monster on this slot.
    turn_end = (
        Check(EXISTS(THIS_SLOT_MONSTER)).to(
            SetVar(var=spear, value=GENERATE_CARD("Spear", controller=OPPONENT_OF(THIS_SLOT_MONSTER)))
            >> spear.summon(controller=OPPONENT_OF(THIS_SLOT_MONSTER), attack=7, hp=7)
            .to(spear.force_attack(THIS_SLOT_MONSTER))
        )
        >> SELF.expire_enchantment()
    )


@artifact(84)
class UndyingSoul(Artifact):
    name = "Undying Soul"
    rarity = ArtifactRarity.TOKEN
    # The counter is the "once": 0 = not used yet.
    on_entity_damaged = on_event(
        EntityDamagedResult,
        condition=EVENT.matches(EXISTS(EVENT.select('target') & YOU), SELF.counter == 0, YOU.hp <= 10),
        effect=Check(SELF.counter == 0).to(YOU.set_hp(10) >> SELF.update_artifact_counter(+1)),
    )
    # A hit that would kill you counts as "reaching 10 HP or below" too.
    wz_instead_of = (W.InsteadOf('dying', SELF.counter == 0,
                                 Check(SELF.counter == 0).to(YOU.set_hp(10) >> SELF.update_artifact_counter(+1))),) if W else ()

    def iter_modifiers(self, game):
        if not self.active:
            return
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.PREVENT,
            source=self,
            description="Invulnerable on the enemy turn.",
            applies=lambda q: q.target.id == self.controller_id and self.counter > 0 and game.turn_player.id != self.controller_id,
            apply=lambda damage, q: 0,
        )

    turn_start = TakeFatigueDamage(player=YOU)


if W:  # the Python version gets the same "instead of dying" hook the block version has
    W._instead_hooks(UndyingSoul, [(i.event, i.condition, i.effect) for i in UndyingSoul.wz_instead_of])


@artifact(85)
class Respite(QuestArtifact):
    name = "Respite"
    rarity = ArtifactRarity.TOKEN
    quest_goal = 30
    on_damage_blocked = on_event(
        W.DamageBlockedResult if W else EntityDamagedResult,
        condition=EVENT.matches(
            EXISTS(RESOLVE_ENTITY(EVENT.blocker_id) & (ANAME == "Spear of Courage")),
            EXISTS(TURN_PLAYER & OPPONENT),
        ),
        effect=SELF.update_artifact_counter(+1) >> Check(SELF.counter >= SELF.quest_goal).to(
            GENERATE_CARD("Flee!").to_hand() >> SELF.toggle_artifact(False)),
    )


def _monster_slot_id(m):  # Monster has no slot_id; the board slot it stands on
    try:
        return m.game.player(m.controller_id).board_slots[m.pos].id if m.zone is CardZone.BOARD else None
    except Exception:  # noqa: BLE001
        return None


if not hasattr(Monster, 'slot_id'):
    Monster.slot_id = property(_monster_slot_id)


@enchantment('spear-of-courage')
class SpearOfCourage(Enchantment):
    name = "Spear of Courage"

    def iter_modifiers(self, game):
        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.ADD,
            source=self,
            description="The monster here takes 1 less DMG.",
            applies=lambda q: getattr(q.target, 'slot_id', None) == self.slot_id,
            apply=lambda damage, q: damage - 1,
        )

    # "Move this one slot to the right (loops back at the end)": a new one on the next slot, this one goes.
    turn_start = (
        (BOARD_SLOTS_OF(CONTROLLER) & (POS == (SLOT_OF(SELF).pos + 1) % 4)).enchant(ENCHANTMENT_BY_NAME("Spear of Courage"))
        >> SELF.remove_enchantment()
    )


# ================================================================== The Knight (Sever Strings too: it stops a CPU cheese in that fight)

def _knives(n):
    return GENERATE_CARD("Black Knife", controller=OPPONENT, count=n).to_deck(
        controller=OPPONENT, pos=RANGE(1, COUNT(DECK_OF(OPPONENT)) + 1) >> RANDOM(1))


@card(1014)
class TrackingSwords(Spell):
    targets = ENEMY_MONSTERS
    magic = TARGET.kill() >> _knives(1) >> _knives(1)


@card(1015)
class TheStars(Spell):
    star: Var[Card] = Var(Card)
    magic = While(
        (YOU.gold >= 2) & (EMPTY_SLOTS(BOARD) > 0),
        YOU.spend_gold(2)
        >> SetVar(var=star, value=GENERATE_CARD("Star"))
        >> star.summon(attack=3, hp=3).to(
            Check(EXISTS(ENEMY_MONSTERS)).to(star.force_attack((ENEMY_MONSTERS >> MIN(HP)).first()))),
    )


@card(1016)
class RotatingSlash(Spell):
    targets = ALLIES | ENEMIES
    copy_card: Var[Card] = Var(Card)
    damage: Var[int] = Var(int, default=2)
    # 2 DMG, doubled once for each other Rotating Slash cast this turn (the history doesn't have this one yet).
    magic = (
        SetVar(var=damage, value=2)
        >> For(COUNT(HistorySelector(SpellCastResult, scope=THIS_TURN) & (NAME == "Rotating Slash")),
               SetVar(var=damage, value=damage * 2))
        >> TARGET.hit(damage)
    )
    bullseye = (SetVar(var=copy_card, value=GENERATE_CARD("Rotating Slash")) >> copy_card.to_hand()
                >> SELF.schedule_delay_effect())   # spells start their Delay themselves
    delay = Check(EXISTS(copy_card & HAND)).to(copy_card.erase())


@card(1017)
class BoxSplitter(Spell):
    # The 2 center slots of 4 are positions 1 and 2 (counted from 0).
    magic = (
        (ENEMY_SLOTS & ((POS == 1) | (POS == 2))).enchant(ENCHANTMENT_BY_NAME("Splitting Slash"))
        >> (ENEMY_MONSTERS & ((POS == 1) | (POS == 2))).kill()
    )


@card(1018)
class SwordTunnel(Spell):
    magic = ENEMY_MONSTERS.silence() >> _knives(1) >> _knives(1) >> _knives(1)


@card(1019)
class RoaringFire(Spell):
    magic = (ALLY_MONSTERS.buff(attack=+2, hp=+2) >> ALLY_MONSTERS.add_keyword(HASTE)
             >> ALLY_MONSTERS.add_keyword(DARKSPAWN))


@card(1020)
class StrikeTheEarth(Spell):
    # "Open a Dark World with 999 counters": equip it if you don't have one. The fight itself uses 99 counters
    # (the user, 2026-12-17: 999 is flavour), so its counter becomes 99.
    magic = (
        Check(~EXISTS(YOU & HAS_ARTIFACT("Dark World"))).to(YOU.add_artifact(ARTIFACT_BY_NAME("Dark World")))
        >> on_art(YOU, "Dark World", lambda a: a.update_artifact_counter(99 - SUM(a, COUNTER)))
    )


@card(1021)
class SeverStrings(Spell):
    magic = (
        (ENEMY_MONSTERS & (NAME == "Spamton NEO")).kill()
        >> on_art(YOU, "FREE KROMER", lambda a: a.toggle_artifact(False))
        >> (HAND & (NAME == "Irresistible Deal")).erase()
    )


@card(1022)
class Roaring(Spell):
    magic = on_art(YOU, "Black Shards", lambda a: a.update_artifact_counter(40))


@card(1023)
class Swoon(Spell):
    # Any enemy: a monster is erased; a player loses the game instead (the user, 2026-12-17).
    targets = ENEMIES
    magic = Check(EXISTS(TARGET & IS_MONSTER)).to(TARGET.erase(), else_=TARGET.kill())


@card(1024)
class KnightsBlade(Monster):
    # "On turn 4": once, at the start of its controller's 4th turn (not every 4 turns).
    blade: Var[Card] = Var(Card)
    turn_start = Check(YOU.turn == 4).to(
        SetVar(var=blade, value=GENERATE_CARD("Titan Spawn"))
        >> SELF.turn_into(blade)
        >> blade.add_keyword(CHARGE)
    )


@artifact(86)
class TheMantle(Artifact):
    name = "The Mantle"
    rarity = ArtifactRarity.TOKEN
    on_card_played = on_event(
        CardPlayedResult,
        condition=EVENT.matches(
            EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
            EXISTS(RESOLVE_ENTITY(EVENT.card_id) & IS_MONSTER),
            COUNT(HistorySelector(CardPlayedResult, scope=THIS_TURN, player=YOU) & IS_MONSTER) == 1,
        ),
        effect=RESOLVE_ENTITY(EVENT.card_id).buff(attack=+1, hp=+1)
        >> RESOLVE_ENTITY(EVENT.card_id).add_keyword(DARKSPAWN)
        >> RESOLVE_ENTITY(EVENT.card_id).add_keyword(HASTE),
    )


@artifact(87)
class Strife(Artifact):
    name = "Strife"
    rarity = ArtifactRarity.TOKEN
    turn_start = SELF.update_artifact_counter(+1) >> Check(SELF.counter >= 3).to(
        SELF.update_artifact_counter(-3) >> (ENEMY_MONSTERS >> MIN(HP)).first().erase())


@artifact(88)
class Tempest(Artifact):
    name = "Tempest"
    rarity = ArtifactRarity.TOKEN
    turn_end = Check(EXISTS(DECK_OF(OPPONENT) & (NAME == "Black Knife"))).to(
        ((DECK_OF(OPPONENT) & (NAME == "Black Knife")) >> RANDOM(1)).erase()
        >> For(4, Check(EXISTS(ENEMY_MONSTERS)).to((ENEMY_MONSTERS >> RANDOM(1)).hit(1)))
    )


@artifact(89)
class BlackShards(Artifact):
    name = "Black Shards"
    rarity = ArtifactRarity.TOKEN
    on_entity_damaged = on_event(
        EntityDamagedResult,
        condition=EVENT.matches(EXISTS(EVENT.select('target') & YOU)),
        effect=SELF.update_artifact_counter(EVENT.amount),
    )
    # Swoon on the lowest HP enemy it can target, players included: a player it picks loses (the user, 2026-12-17).
    turn_start = While(
        (SELF.counter >= 10) & EXISTS(ENEMIES),
        SELF.update_artifact_counter(-10)
        >> Cast(card=GENERATE_CARD("Swoon"), controller=YOU, effect_target=(ENEMIES >> MIN(HP)).first()),
    )


@enchantment('splitting-slash')
class SplittingSlash(Enchantment):
    name = "Splitting Slash"
    initial_counter = 2
    wz_blocks_slot = True  # "Monsters cannot be played or summoned here."
    turn_end = SELF.update_enchantment_counter(-1) >> Check(SELF.counter <= 0).to(SELF.expire_enchantment())

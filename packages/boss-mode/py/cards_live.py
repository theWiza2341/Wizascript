"""
Deltacards fixes for Undercards' live game (2026-12-06), in Deltacards' own style. These are the same
classes as the pull request to rashidsh/deltacards ("Bring card effects up to date with the live
game"); each names the upstream file it belongs in (`# upstream: …`).

Sections:
 1. Crash fixes and Undercards' action limit (an endless combo stops after 50 repeats).
 2. Beta 123: 20 new cards, 2 enchantments, 25 reworks the Season 123 update missed.
 3. Quests, artifacts and enchantments: The Dragon, the four Prophecy Murals, The Final Tragedy,
    Gerson's Hammer, Purple Tile, with Susie and Ralsei.
 4. Cards upstream left unfinished: Omega Flowey + Load (engine actions SaveBoard / LoadBoard),
    Hyper Goner, Fire Trap, Glyde, Seam, Ponman Statue, The Manual.

Wizascript loads this as one more content module (setup.py `_wz_patch_cards`): anything it redoes
loses its upstream class first, so this version takes the id. Engine changes (TriggerAbility's Dust
context, the action limit) are applied at runtime; nothing in the engine's files is edited.

Once upstream has these: delete this file and its two lines in runtime.js (import + writeFile).
setup.py skips the patch when the file isn't there. Keep match.py's 10,000-step cap.
"""
from deltacards.dsl.api import *
from deltacards.dsl.history import HistorySelector
from deltacards.actions.base import ActionOutcome
from deltacards.actions.results import BoardSlotEnchantedResult, EnchantmentRemovedResult
from deltacards.model.templates import MonsterTemplate


# ##################################################################################################
# 1. Crash fixes and the action limit (runtime patches first, so they are in place before anything runs)
# ##################################################################################################
# Runtime version of the TriggerAbility change (upstream: deltacards/actions/standard.py).
def _wz_patch_trigger_ability():
    from deltacards.actions import standard
    if getattr(standard.TriggerAbility, '_wz_dust_env', False):
        return
    original = standard.TriggerAbility.execute

    def execute(self, target, ability, *, ctx, **kwargs):
        outcome = original(self, target, ability, ctx=ctx, **kwargs)
        if ability is Ability.DUST:
            for call in outcome.action_calls or ():
                call.env.setdefault('killer', ctx.env.get('killer'))
                call.env.setdefault('death_slot', ctx.env.get('death_slot'))
        return outcome

    standard.TriggerAbility.execute = execute
    standard.TriggerAbility._wz_dust_env = True


_wz_patch_trigger_ability()


# Runtime version of the action limit (upstream: deltacards/engine/runner.py).
def _wz_patch_action_limit():
    from collections import Counter
    from deltacards.engine import runner
    from deltacards.actions.standard import TriggerAbility, TriggerEventReaction
    from deltacards.model.enums import PlayerId

    GR = runner.GameRunner
    if getattr(GR, 'ACTION_REPEAT_LIMIT', None) is not None:
        return  # already in the engine (or already patched)
    GR.ACTION_REPEAT_LIMIT = 50

    def part(x):
        entity_id = getattr(x, 'id', None)
        return entity_id if isinstance(entity_id, (int, PlayerId)) else repr(x)

    def over_action_limit(self, action):
        if isinstance(action, TriggerAbility):
            key = ('ability', part(action.target), repr(action.ability))
        elif isinstance(action, TriggerEventReaction):
            key = ('reaction', part(action.entity))
        else:
            return False
        counts = self.__dict__.setdefault('_trigger_counts', Counter())
        counts[key] += 1
        return counts[key] > self.ACTION_REPEAT_LIMIT

    original_resolve_one = GR._resolve_one
    original_step = GR.step

    def _resolve_one(self):
        stack = self.game.resolution_stack
        if stack and over_action_limit(self, stack[-1].action):
            stack.pop()
            return []
        return original_resolve_one(self)

    def step(self):
        game = self.game
        if game.setup_complete and not game.game_over and not game.pending_requests and not game.resolution_stack:
            self.__dict__.setdefault('_trigger_counts', Counter()).clear()  # the last action finished
        return original_step(self)

    GR._resolve_one = _resolve_one
    GR.step = step


_wz_patch_action_limit()


# upstream: deltacards/content/cards/souls/perseverance.py
@card(89)
class PollutantGas(Spell):
    magic = For(2, GENERATE_CARD("Toxic Spores").summon())



# upstream: deltacards/content/cards/expansions/deltarune/common.py
@card(957)
class PixelLizard(Monster):
    # Only gold spent on cards: Program payments have no card (their rarity can't be read).
    turn_end = Check(
        (
            GOLD_SPENT(player=YOU, scope=THIS_TURN, reason='play_monster')
            | GOLD_SPENT(player=YOU, scope=THIS_TURN, reason='play_spell')
        )
        & TOKEN
        & (TEMPLATE_NAME != "Lightning Bolt")
    ).to(
        GENERATE_CARD("Lightning Bolt").to_hand()
    )


# ##################################################################################################
# 2. Beta 123: new cards, enchantments, and reworks the Season 123 update missed
# ##################################################################################################
# ================================================================== new cards (Beta 123)

# upstream: deltacards/content/cards/expansions/base/rare.py
@card(1005)
class SteamVent(Monster):
    dust = DEATH_SLOT.enchant(ENCHANTMENT_BY_NAME("Gathering Steam"))


# upstream: deltacards/content/cards/expansions/deltarune/common.py
@card(1006)
class Bibliox(Monster):
    magic = YOU.choose(
        DISCOVER(IS_SPELL, NON_TOKEN, COST == LEAST(YOU.gold, 12), n=4)
    ).to(
        CHOICE_SELECTED.to_hand()
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1010)
class Cakes(Monster):
    generated_card: Var[Card] = Var(Card)
    cake_id: StateVar[int] = StateVar(default=0)

    magic = (
        SetVar(var=generated_card, value=GENERATE_CARD("Cake"))
        >> generated_card.set_stats(attack=2, hp=2)
        >> generated_card.to_hand()
        >> SetEntityState(state_var=cake_id, value=generated_card.id)
    )

    # The Cake this Cakes made, wherever it is now (none if its Magic never ran, e.g. when summoned).
    support = Check(cake_id != 0).to(
        RESOLVE_ENTITY(cake_id).buff(cost=-1, attack=+1, hp=+1)
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1013)
class Capn(Monster):
    support = Check(EXISTS(ATTACKER & (TEMPLATE_NAME != "Cap'n"))).to(
        SELF.add_keyword(HASTE)
        >> SELF.refresh_attacks()
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1009)
class Sweet(Monster):
    support = SELF.buff(attack=+1, hp=+1)


# upstream: deltacards/content/cards/expansions/deltarune/rare.py
@card(1004)
class Addison(Monster):
    magic = (
        For(
            3,
            Check(COUNT(HAND) < MAX_HAND_SIZE).to(
                GENERATE_CARD("Hyperlink Blocked").to_hand(),
                else_=GENERATE_CARD("Hyperlink Blocked").to_deck(pos='top'),
            ),
        )
        >> SELF.schedule_delay_effect()
    )

    delay = Check(COUNT(CARDS_PLAYED(player=YOU, scope=THIS_TURN) & GENERATED_BY(SELF)) == 0).to(
        Program(2).to(
            ((HAND | DECK) & GENERATED_BY(SELF)).buff(cost=-1)
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1007)
class Shuttah(Monster):
    magic = ALLY_SLOTS.enchant(ENCHANTMENT_BY_NAME("Photo Shoot"))


# upstream: deltacards/content/cards/expansions/uty/all.py
@card(1012)
class Dina(Monster):
    need = SUM(
        HistorySelector(EntityDamagedResult, target=YOU)
        | HistorySelector(EntityDamagedResult, target=OPPONENT),
        AMOUNT,
    ) >= 18

    magic = ((HAND & IS_MONSTER) >> RANDOM(3)).buff(attack=+2, hp=+2)


# upstream: deltacards/content/cards/expansions/uty/all.py
@card(1003)
class Sousborg(Monster):
    def dust(self, ctx, **kwargs):
        excess_damage = 0
        for result in reversed(ctx.game.log):
            if isinstance(result, EntityDamagedResult) and result.target_id == self.id and result.killed:
                excess_damage = result.excess_damage
                break

        if excess_damage > 0:
            yield ((HAND & IS_MONSTER) >> RANDOM(excess_damage)).buff(attack=+1, hp=+1)


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1002)
class TheTropical(Monster):
    magic = (
        Check(COUNT_DISTINCT(DUSTPILE, RARITY) >= 4).to(
            SELF.add_keyword(HASTE)
            >> SELF.add_keyword(TAUNT)
        )
        >> Check(COUNT_DISTINCT(DUSTPILE, RARITY) >= 6).to(
            SELF.buff(attack=+1, hp=+1)
            >> SELF.set_status(DODGE, value=SELF.status(DODGE) + 1)
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/rare.py
@card(1008)
class TitanMaw(Monster):
    dust = GENERATE_CARD("Petrified Monster").summon()


# upstream: deltacards/content/cards/expansions/deltarune/rare.py
@card(1001)
class Balthizard(Monster):
    magic = Check(EXISTS(HAND)).to(
        YOU.choose(HAND).to(
            CHOICE_SELECTED.erase()
            >> (GENERATE_CARD("Toxic Spores").summon() * 3)
        )
    )


# upstream: deltacards/content/cards/expansions/uty/all.py
@card(1011)
class Hermit(Monster):
    def magic(self, ctx, **kwargs):
        spells = (DECK & IS_SPELL & NON_TOKEN).eval(ctx=ctx)
        if not spells:
            return

        top_cost = max(spell.cost for spell in spells)
        spell = ctx.game.rng.choice([s for s in spells if s.cost == top_cost])

        yield Cast(card=RESOLVE_ENTITY(spell.id) >> COPY(), controller=YOU, effect_target='random')
        yield SELF.buff(attack=-top_cost)


# ================================================================== Beta 123 changes to existing cards
# Each replaces the class of the same id upstream (Wizascript removes the old one first).

# upstream: deltacards/content/cards/expansions/base/common.py
@card(21)
class Tsunderplane(Monster):
    magic = ENEMY_MONSTERS.hit(1) >> OPPONENT.hit(2)


# upstream: deltacards/content/cards/tribes/arachnids.py
@card(55)
class Muffet(Monster):
    magic = (
        GENERATE_CARD("Spider Donut").to_hand()
        >> GENERATE_CARD("Spider Croissant").to_deck()
    )

    turn_end = GENERATE_CARD("Spider Donut").to_hand()


# upstream: deltacards/content/cards/expansions/base/rare.py
@card(135)
class BigMouth(Monster):
    _effect = ((ENEMY_MONSTERS & (COST <= 2)) >> RANDOM(1)).kill().to(
        YOU.heal(3)
    )

    magic = _effect
    turn_start = _effect


# upstream: deltacards/content/cards/expansions/base/rare.py
@card(186)
class TrashTornado(Monster):
    magic = SELF.schedule_delay_effect()

    delay = (
        (LOOP_COPY & HAND).buff(attack=+1, hp=+1)
        >> (LOOP_COPY & HAND).to_deck()
    )


# upstream: deltacards/content/cards/expansions/base/common.py
@card(247)
class DressLion(Monster):
    turbo = SELF.buff(attack=+1)


# upstream: deltacards/content/cards/expansions/deltarune/determination.py
@card(263)
class Kris(Monster):
    last_refresh_turn: StateVar[int | None] = StateVar(default=None)
    drawn_monster: Var[Card] = Var(Card)

    @on_event(AttackDeclaredResult)
    def on_attack_declared(self, res: AttackDeclaredResult, game, **kwargs):
        if res.attacker_id != self.id:
            return None

        defender = game.entity(res.defender_id)
        if not isinstance(defender, Monster):
            return None

        return (
            SELF.buff(attack=+1, hp=+1)
            >> defender.actions.silence()
            >> SetVar(var=Kris.drawn_monster, value=(DECK & IS_MONSTER).first())
            >> YOU.draw(Kris.drawn_monster).to(
                Kris.drawn_monster.buff(
                    attack=SELF.buffs.attack,
                    hp=SELF.buffs.max_hp
                )
            )
        )

    # This can attack twice per turn.
    @on_event(AttackResolvedResult)
    def on_attack_resolved(self, res: AttackResolvedResult, game, **kwargs):
        if res.attacker_id != self.id or res.attacker_dead:
            return None

        # On the turn it's played it only had Haste (lost when attacking), so it keeps that limit.
        refresh = SELF.refresh_attacks()
        if self.age == 0:
            refresh = refresh >> SELF.add_keyword(HASTE)

        return OncePerTurn(Kris.last_refresh_turn, refresh)


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(266)
class CloverHydra(Monster):
    targets = ALLIES | ENEMIES

    drawn_card: Var[StepResult] = Var(StepResult)

    magic = (
        TARGET.hit(3)
        >> YOU.heal(3)
        >> For(
            3,
            YOU.draw_next().store_result(drawn_card).to(
                Buff(target=drawn_card.card_id, cost=-1)
            )
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/determination.py
@card(518)
class TheVessel(Monster):
    copied_card: Var[Card] = Var(Card)

    _last_card_played = (
        (
            CARDS_PLAYED(player=YOU)
            & NON_TOKEN
            & (TEMPLATE_ID != SELF.template_id)
        ).last()
        >> AS_CARDS()
    )

    magic = (
        SELF.turn_into(GENERATE_CARD("True Vessel"))
        >> (LOOP_COPY & HAND).to_deck()
        >> SetVar(var=copied_card, value=_last_card_played >> COPY())
        >> copied_card.to_hand()
    )


# upstream: deltacards/content/cards/expansions/base/common.py
@card(563)
class IcedButterfly(Monster):
    generated_card: Var[Card] = Var(Card)

    magic = (
        SetVar(var=generated_card, value=GENERATE_CARD("Iced Butterfly"))
        >> generated_card.buff(hp=+1)
        >> generated_card.summon()
    )


# upstream: deltacards/content/cards/expansions/base/token.py
@card(615)
class ToxicCloud(Monster):
    dust = Check(KILLER & IS_MONSTER).to(
        KILLER.set_status(MOLD_SPORE, value=KILLER.status(MOLD_SPORE) + 1)
        >> KILLER.add_keyword(KR)
        >> KILLER.buff(attack=-1, hp=-1)
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(635)
class SusieStatue(Monster):
    magic = (
        (ALLY_MONSTERS & ~SELF)
        | FRONT(SELF)
    ).set_stats(attack=3, hp=3)


# upstream: deltacards/content/cards/expansions/deltarune/rare.py
@card(639)
class Alterman(Monster):
    targets = ALLY_MONSTERS & ~SELF

    magic = TARGET.silence() >> TARGET.kill().to(
        Switch(
            left=SELF.buff(hp=+3) >> SELF.add_keyword(TAUNT),
            right=SELF.buff(attack=+2) >> SELF.add_keyword(HASTE),
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/token.py
@card(725)
class ShadowCrystal(Spell):
    magic = YOU.choose(
        (
            CARD_LIBRARY
            & IS_MONSTER
            & (RARITY == LEGENDARY)
            & (TEMPLATE_NAME != "Seam")
        ) >> GENERATE_CARD()
    ).to(
        CHOICE_SELECTED.to_hand()
    )


# upstream: deltacards/content/cards/expansions/base/common.py
@card(805)
class Yandereplane(Monster):
    magic = SELF.schedule_delay_effect()

    delay = Check(~SELF.has_attacked).to(
        SELF.kill()
        >> ENEMY_MONSTERS.hit(3)
    )


# upstream: deltacards/content/cards/tribes/rounds.py
@card(818)
class TheFirstRound(Spell):
    targets = ALLIES | ENEMIES

    magic = TARGET.hit(1)

    bullseye = GENERATE_CARD("The Second Round").to_hand()


# upstream: deltacards/content/cards/tribes/rounds.py
@card(819)
class TheSecondRound(Spell):
    targets = ALLIES | ENEMIES

    magic = TARGET.hit(2)

    bullseye = GENERATE_CARD("The Third Round").to_hand()


# upstream: deltacards/content/cards/tribes/rounds.py
@card(820)
class TheThirdRound(Spell):
    targets = ALLIES | ENEMIES

    magic = TARGET.hit(3)

    bullseye = GENERATE_CARD("The Fourth Round").to_hand()


# upstream: deltacards/content/cards/tribes/rounds.py
@card(821)
class TheFourthRound(Spell):
    targets = ALLIES | ENEMIES

    magic = TARGET.hit(4)

    bullseye = GENERATE_CARD("The Fifth Round").to_hand()


# upstream: deltacards/content/cards/tribes/rounds.py
@card(822)
class TheFifthRound(Spell):
    targets = ALLIES | ENEMIES

    magic = TARGET.hit(5)

    bullseye = GENERATE_CARD("The Final Round").to_hand()


# upstream: deltacards/content/cards/expansions/deltarune/token.py
@card(936)
class BlackKnife(Spell):
    damage_not_dealt: Var[int] = Var(int, default=0)

    turbo = (
        SELF.erase()
        >> YOU.draw_next()
        >> For(
            4,
            effect=Check(COUNT(ALLY_MONSTERS) > 0).to(
                (ALLY_MONSTERS >> RANDOM(1)).hit(1),
                else_=SetVar(
                    var=damage_not_dealt,
                    value=damage_not_dealt + 1
                )
            )
        )
        >> Check(damage_not_dealt > 0).to(
            YOU.hit(damage_not_dealt)
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(946)
class TallBloxer(Monster):
    dustpile_cards: Var[TargetSelector] = Var(TargetSelector)
    copied_cards: Var[TargetSelector] = Var(TargetSelector)

    magic = (
        SetVar(
            var=dustpile_cards,
            value=(
                (
                        DUSTPILE
                        & IS_MONSTER
                        & NON_TOKEN
                        & (COST <= 3)
                )
                >> RANDOM(999)
                >> DISTINCT(TEMPLATE_ID)
                >> RANDOM(3)
           )
        )
        >> SetVar(var=copied_cards, value=dustpile_cards >> COPY())
        >> dustpile_cards.erase()
        >> copied_cards.add_keyword(HASTE)
        >> copied_cards.summon()
    )


# upstream: deltacards/content/cards/expansions/deltarune/legendary.py
@card(965)
class Blue(Monster):
    blue_rose: Var[Card] = Var(Card)

    need = (
        SPENT_GOLD_AMOUNT(
            player=YOU,
            scope=THIS_TURN,
            reason='play_monster'
        )
        + SPENT_GOLD_AMOUNT(
            player=YOU,
            scope=THIS_TURN,
            reason='play_spell'
        )
    ) >= 8

    magic = For(
        3,
        SetVar(var=blue_rose, value=GENERATE_CARD("Blue Rose"))
        >> Check(EMPTY_SLOTS(BOARD) > 0).to(
            blue_rose.summon(),
            else_=(
                blue_rose.buff(attack=+1, hp=+1)
                >> blue_rose.add_keyword(HASTE)
                >> blue_rose.to_hand()
            )
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/token.py
@card(983)
class OurOMEGA(Spell):
    chosen_card: Var[Card] = Var(Card)

    magic = YOU.choose(
        (
            CARD_BY_NAME("Aqua")
            | CARD_BY_NAME("Seth")
            | CARD_BY_NAME("Green")
            | CARD_BY_NAME("Yellow")
            | CARD_BY_NAME("Blue")
            | CARD_BY_NAME("Orange")
        ) >> GENERATE_CARD()
    ).to(
        SetVar(var=chosen_card, value=CHOICE_SELECTED)
        >> chosen_card.buff(cost=-1, attack=+1, hp=+1)
        >> chosen_card.to_hand()
        >> SELF.schedule_delay_effect()
    )

    delay = (chosen_card & HAND).to_deck()


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(992)
class IceEBanner(Monster):
    targets = ALL_MONSTERS

    magic = (
        TARGET.silence()
        >> TARGET.paralyze()
        >> TARGET.add_keyword(KR)
        >> TARGET.set_status(MOLD_SPORE, value=TARGET.status(MOLD_SPORE) + 1)
        >> TARGET.add_keyword(WANTED)
    )


# ================================================================== new enchantments (Beta 123)

# --- New in Beta 123 (not in the engine's card snapshot) ---

# upstream: deltacards/content/cards/expansions/deltarune/rare.py
@card(1025)
class RedWisp(Monster):
    turn_end = ((ALLY_MONSTERS & ~SELF) >> RANDOM(1)).buff(attack=+1)


# upstream: deltacards/content/cards/expansions/deltarune/common.py
@card(1027)
class PixelMonster(Monster):
    targets = ALL_MONSTERS

    magic = TARGET.buff(attack=+1, hp=+1)


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1028)
class BattleBall(Monster):
    buffed_monsters: Var[TargetSelector] = Var(TargetSelector)

    magic = (
        SetVar(var=buffed_monsters, value=ADJACENT(SELF) & ALLY_MONSTERS)
        >> buffed_monsters.buff(attack=+2, hp=+2)
        >> buffed_monsters.add_keyword(HASTE)
        >> SELF.schedule_delay_effect()
    )

    delay = (buffed_monsters & ALLY_MONSTERS).silence()


# upstream: deltacards/content/cards/expansions/uty/all.py
@card(1029)
class TheShufflers(Monster):
    copied_card: Var[Card] = Var(Card)

    targets = HAND & IS_MONSTER & NON_DT

    magic = (
        SetVar(var=copied_card, value=TARGET >> COPY())
        >> copied_card.set_stats(attack=3, hp=3)
        >> copied_card.summon()
    )


# upstream: deltacards/content/cards/expansions/deltarune/epic.py
@card(1026)
class TitanHand(Monster):
    erased_count: Var[int] = Var(int)

    # Oldest first; one hit of (erased // 3) DMG, not separate 1-DMG hits.
    magic = (
        SetVar(var=erased_count, value=COUNT((DUSTPILE & IS_MONSTER)[:18]))
        >> (DUSTPILE & IS_MONSTER)[:18].erase()
        >> Check(erased_count >= 3).to(ENEMIES.hit(erased_count // 3))
    )


# upstream: deltacards/content/cards/expansions/deltarune/token.py
@card(1030)
class RudeBuster(Spell):
    magic = (
        Check(EXISTS(DECK)).to(
            YOU.choose(DECK).to(CHOICE_SELECTED.erase())
        )
        >> ((ENEMY_MONSTERS & (HP == MAXVAL(ENEMY_MONSTERS, HP))) >> RANDOM(1)).hit(4)
        >> Check(~EXISTS(DECK)).to(
            LOOP_COPY.turn_into(GENERATE_CARD("Red Buster"))
        )
    )


# upstream: deltacards/content/cards/expansions/deltarune/token.py
@card(1031)
class RedBuster(Spell):
    targets = ALLIES | ENEMIES

    magic = TARGET.hit(10)


# upstream: deltacards/content/enchantments/standard.py
@enchantment('gathering-steam')
class GatheringSteam(Enchantment):
    name = "Gathering Steam"

    turn_end = SELF.update_enchantment_counter(+1)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res: MonsterSummonedResult, game, **kwargs):
        if not res.is_played:
            return None

        if res.monster.slot_id != self.slot_id:
            return None

        return (
            RESOLVE_ENTITY(res.monster_id).add_keyword(HASTE)
            >> RESOLVE_ENTITY(res.monster_id).buff(attack=SELF.counter // 2)
            >> SELF.expire_enchantment()
        )


# upstream: deltacards/content/enchantments/standard.py
@enchantment('photo-shoot')
class PhotoShoot(Enchantment):
    name = "Photo Shoot"

    copied_card: Var[Card] = Var(Card)

    def turn_end(self, ctx, **kwargs):
        game = ctx.game
        player = game.player(self.controller_id)
        photo_shoots = [
            enchantment
            for pos in range(player.board.MAX_CARDS)
            if (enchantment := game.enchantment_on_slot(game.board_slot(player, pos))) is not None
            and enchantment.name == self.name
        ]

        def monster_on(enchantment):
            monster_id = game.entity(enchantment.slot_id).monster_id
            return game.entity(monster_id) if monster_id is not None else None

        monsters = [monster_on(e) for e in photo_shoots]
        if not all(m is not None and m.template.rarity is not CardRarity.DETERMINATION for m in monsters):
            return

        here = monster_on(self)
        if here.template_name != "Shuttah":
            yield (
                SetVar(var=PhotoShoot.copied_card, value=THIS_SLOT_MONSTER >> COPY())
                >> PhotoShoot.copied_card.buff(cost=-1)
                >> PhotoShoot.copied_card.to_hand()
            )

        yield SELF.expire_enchantment()


# ##################################################################################################
# 3. Quests, artifacts and enchantments (The Dragon, the Prophecy Murals, Gerson's Hammer, Purple Tile) and the cards that use them
# ##################################################################################################
# ================================================================== cards

# upstream: deltacards/content/cards/expansions/deltarune/legendary.py
@card(264)
class Ralsei(Monster):
    game_start = (
        YOU.add_artifact(ARTIFACT_BY_NAME("Blade Prophecy"))
        >> YOU.add_artifact(ARTIFACT_BY_NAME("Roots Prophecy"))
        >> YOU.add_artifact(ARTIFACT_BY_NAME("Lancer Prophecy"))
        >> YOU.add_artifact(ARTIFACT_BY_NAME("Heroes Prophecy"))
    )

    @on_event(EntityDamagedResult)
    def on_entity_damaged(self, res: EntityDamagedResult, game, **kwargs):
        if res.source_id != self.id:
            return None

        return YOU.heal(res.amount)

    def magic(self, ctx, **kwargs):
        if not (YOU & HAS_ARTIFACT("The Final Tragedy")).eval(ctx=ctx):
            yield YOU.add_artifact(ARTIFACT_BY_NAME("The Final Tragedy"))

        completed_quests = [
            artifact
            for artifact in ctx.game.player(self.controller_id).artifacts
            if artifact.is_quest and artifact.counter >= type(artifact).quest_goal
        ]
        yield For(1 + len(completed_quests), ENEMY_MONSTERS.hit(2))


# upstream: deltacards/content/cards/expansions/deltarune/legendary.py
@card(280)
class Susie(Monster):
    targets = HAND

    erased_cards: Var[TargetSelector] = Var(TargetSelector)

    game_start = YOU.add_artifact(ARTIFACT_BY_NAME("The Dragon"))

    magic = (
        SetVar(var=erased_cards, value=ADJACENT_IN_HAND(TARGET))
        >> SELF.buff(
            attack=COUNT(erased_cards) * 2,
            hp=COUNT(erased_cards) * 2,
        )
        >> erased_cards.erase()
    )


# ================================================================== quests

# upstream: deltacards/content/artifacts/quests.py
@artifact(91)
class BladeProphecy(QuestArtifact):
    name = "Blade Prophecy"
    rarity = ArtifactRarity.TOKEN

    quest_goal = 30

    reward_cards: Var[TargetSelector] = Var(TargetSelector)

    @on_event(AttackDeclaredResult)
    def on_attack_declared(self, res: AttackDeclaredResult, game, **kwargs):
        attacker = game.entity(res.attacker_id)
        if not isinstance(attacker, Monster) or attacker.controller_id != self.controller_id:
            return None

        return (
            SELF.update_artifact_counter(+1)
            >> Check(SELF.counter >= SELF.quest_goal).to(
                SetVar(
                    var=BladeProphecy.reward_cards,
                    value=(CARD_LIBRARY & IS_SPELL & NON_TOKEN) >> RANDOM(3) >> GENERATE_CARD(),
                )
                >> BladeProphecy.reward_cards.buff(cost=-2)
                >> BladeProphecy.reward_cards.to_hand()
                >> SELF.toggle_artifact(False)
            )
        )


# upstream: deltacards/content/artifacts/quests.py
@artifact(92)
class RootsProphecy(QuestArtifact):
    name = "Roots Prophecy"
    rarity = ArtifactRarity.TOKEN

    quest_goal = 99

    @on_event(EntityDamagedResult)
    def on_entity_damaged(self, res: EntityDamagedResult, game, **kwargs):
        source = game.entity(res.source_id)
        if not isinstance(source, Monster) or source.controller_id != self.controller_id:
            return None

        dealt = res.amount - res.excess_damage
        if dealt <= 0:
            return None

        return (
            SELF.update_artifact_counter(LEAST(dealt, SELF.quest_goal - SELF.counter))
            >> Check(SELF.counter >= SELF.quest_goal).to(
                (HAND & IS_MONSTER).add_keyword(HASTE)
                >> SELF.toggle_artifact(False)
            )
        )


# upstream: deltacards/content/artifacts/quests.py
@artifact(93)
class LancerProphecy(QuestArtifact):
    name = "Lancer Prophecy"
    rarity = ArtifactRarity.TOKEN

    quest_goal = 6

    @on_event(SpellCastResult)
    def on_spell_cast(self, res: SpellCastResult, game, **kwargs):
        if res.player_id != self.controller_id:
            return None

        if res.card.template.cost < 1:
            return None

        # Unique: the first time you cast this spell this game.
        earlier = [
            r for r in game.log
            if isinstance(r, SpellCastResult)
            and r is not res
            and r.player_id == self.controller_id
            and r.card.template.id == res.card.template.id
        ]
        if earlier:
            return None

        return (
            SELF.update_artifact_counter(+1)
            >> Check(SELF.counter >= SELF.quest_goal).to(
                ((HAND & (COST == MAXVAL(HAND, COST))) >> RANDOM(1)).buff(cost=-6)
                >> SELF.toggle_artifact(False)
            )
        )


# upstream: deltacards/content/artifacts/quests.py
@artifact(94)
class HeroesProphecy(QuestArtifact):
    name = "Heroes Prophecy"
    rarity = ArtifactRarity.TOKEN

    quest_goal = 5

    @on_event(CardPlayedResult)
    def on_card_played(self, res: CardPlayedResult, game, **kwargs):
        if res.player_id != self.controller_id:
            return None

        played_card = game.entity(res.card_id)
        if not isinstance(played_card, Monster) or played_card.template.cost < 9:
            return None

        return (
            SELF.update_artifact_counter(+1)
            >> Check(SELF.counter >= SELF.quest_goal).to(
                ((ENEMY_MONSTERS & (HP == MAXVAL(ENEMY_MONSTERS, HP))) >> RANDOM(1)).hit(10)
                >> SELF.toggle_artifact(False)
            )
        )


# upstream: deltacards/content/artifacts/quests.py
@artifact(95)
class TheDragon(QuestArtifact):
    name = "The Dragon"
    rarity = ArtifactRarity.TOKEN

    quest_goal = 7

    def turn_end(self, ctx, **kwargs):
        player = ctx.game.player(self.controller_id)
        to_draw = min(3 - len(player.hand), len(player.deck))
        if to_draw <= 0:
            return

        yield For(to_draw, YOU.draw_next())
        yield (
            SELF.update_artifact_counter(LEAST(to_draw, SELF.quest_goal - SELF.counter))
            >> Check(SELF.counter >= SELF.quest_goal).to(
                GENERATE_CARD("Rude Buster").to_hand()
                >> SELF.toggle_artifact(False)
            )
        )


# ================================================================== artifacts

# upstream: deltacards/content/artifacts/token.py
@artifact(90)
class TheFinalTragedy(Artifact):
    name = "The Final Tragedy"
    rarity = ArtifactRarity.TOKEN

    _murals = ("Blade Prophecy", "Roots Prophecy", "Lancer Prophecy", "Heroes Prophecy")

    def turn_start(self, ctx, **kwargs):
        completed_quests = {
            artifact.name
            for artifact in ctx.game.player(self.controller_id).artifacts
            if artifact.is_quest and artifact.counter >= type(artifact).quest_goal
        }
        if all(name in completed_quests for name in self._murals):
            yield OPPONENT.kill()


# ================================================================== enchantments

# upstream: deltacards/content/enchantments/standard.py
@enchantment('purple-tile')
class PurpleTile(Enchantment):
    name = "Purple Tile"

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res: MonsterSummonedResult, game, **kwargs):
        if not res.is_played:
            return None

        if res.monster.slot_id != self.slot_id:
            return None

        return (
            RESOLVE_ENTITY(res.monster_id).summon(controller=OPPONENT)
            >> SELF.expire_enchantment()
        )


# upstream: deltacards/content/enchantments/standard.py before 'soil'
@enchantment('gersons-hammer')
class GersonsHammer(Enchantment):
    name = "Gerson's Hammer"

    last_refresh_turn: StateVar[int | None] = StateVar(default=None)

    def iter_modifiers(self, game):
        slot = game.entity(self.slot_id)

        def applies(q: DamageQuery) -> bool:
            return (
                isinstance(q.source, Monster)
                and q.source.id == slot.monster_id
                and isinstance(q.target, Monster)
            )

        yield IntModifier(
            kind=ModKind.DAMAGE,
            layer=DamageLayer.ADD,
            source=self,
            description="The monster here deals 1 more DMG to monsters",
            applies=applies,
            apply=lambda damage, q: damage + 1,
        )

    @on_event(AttackResolvedResult)
    def on_attack_resolved(self, res: AttackResolvedResult, game, **kwargs):
        if res.attacker.slot_id != self.slot_id or res.attacker_dead:
            return None

        attacker = RESOLVE_ENTITY(res.attacker_id)
        return OncePerTurn(
            GersonsHammer.last_refresh_turn,
            attacker.add_keyword(HASTE) >> attacker.refresh_attacks(),
        )

    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res: MonsterKilledResult, game, **kwargs):
        if res.monster.slot_id != self.slot_id:
            return None

        slot = game.entity(self.slot_id)
        return (
            (RESOLVE_ENTITY(res.monster_id) >> EXACT_COPY()).summon(
                controller=YOU,
                pos=slot.pos,
                hp=res.monster.max_hp,
            )
            >> SELF.expire_enchantment()
        )


# ##################################################################################################
# 4. Unfinished upstream cards (Omega Flowey + Load and their engine actions, Hyper Goner, Fire Trap, Glyde, Seam, Ponman Statue, The Manual)
# ##################################################################################################
PIECE = HAS_TRIBE(Tribe.PIECE)  # as in upstream tribes/pieces.py


# ================================================================== engine actions

# upstream: deltacards/actions/standard.py
class SaveBoard(Action):
    """Remember both boards as they are now (Omega Flowey). One save per game, shared by both players."""

    def execute(self, *, ctx, **kwargs):
        from dataclasses import replace

        game = ctx.game
        saved = []
        for player in game.players.values():
            for pos in range(player.board.MAX_CARDS):
                card = player.board[pos]
                if card is None:
                    continue
                saved.append(dict(
                    template_id=card.template.id,
                    controller_id=card.controller_id,
                    owner_id=card.owner_id,
                    pos=pos,
                    base=replace(card.base),
                    buffs=replace(card.buffs),
                    keywords=card.keywords,
                    statuses=dict(card.statuses),
                    active_abilities=set(card.active_abilities),
                    caught_card=card.caught_card,
                    hp_missing=card.hp_missing,
                    age=card.age,
                    has_attacked=card.has_attacked,
                    creator_id=card.creator_id,
                    creator_base_identity=card.creator_base_identity,
                    state=dict(card.state),
                ))

        saved_enchantments = []
        for player in game.players.values():
            for pos in range(player.board.MAX_CARDS):
                enchantment = game.enchantment_on_slot(game.board_slot(player, pos))
                if enchantment is None:
                    continue
                saved_enchantments.append(dict(
                    type=type(enchantment),
                    controller_id=player.id,
                    pos=pos,
                    counter=enchantment.counter,
                    active=enchantment.active,
                    creator_id=enchantment.creator_id,
                    creator_base_identity=enchantment.creator_base_identity,
                    state=dict(enchantment.state),
                ))

        game.saved_board = (saved, saved_enchantments)
        return ActionOutcome(success=True)


# upstream: deltacards/actions/standard.py
class LoadBoard(Action):
    """Replace both boards with the last SaveBoard (Load). Removed monsters don't die; nothing replays."""

    def execute(self, *, ctx, **kwargs):
        from dataclasses import replace

        game = ctx.game
        if getattr(game, 'saved_board', None) is None:
            return ActionOutcome(success=False)
        saved, saved_enchantments = game.saved_board

        for player in game.players.values():
            for pos in range(player.board.MAX_CARDS):
                card = player.board[pos]
                if card is not None:
                    game.move_card(card, card.controller_id, CardZone.ERASED)

        for s in saved:
            card = game.create_card(
                s['template_id'],
                controller_id=s['controller_id'],
                creator_id=s['creator_id'],
                creator_base_identity=s['creator_base_identity'],
            )
            game.move_card(card, s['controller_id'], CardZone.BOARD, pos=s['pos'])
            card.owner_id = s['owner_id']
            card.base = replace(s['base'])
            card.buffs = replace(s['buffs'])
            card.keywords = s['keywords']
            card.statuses = dict(s['statuses'])
            card.active_abilities = set(s['active_abilities'])
            card.caught_card = s['caught_card']
            card.hp_missing = s['hp_missing']
            card.age = s['age']
            card.has_attacked = s['has_attacked']
            card.state = dict(s['state'])

        results = []
        for player in game.players.values():
            for pos in range(player.board.MAX_CARDS):
                slot = game.board_slot(player, pos)
                enchantment = game.enchantment_on_slot(slot)
                if enchantment is None:
                    continue
                snapshot = enchantment.to_snapshot()
                game.remove_enchantment(enchantment)
                results.append(EnchantmentRemovedResult(
                    source_id=ctx.source.id, player_id=player.id, slot_id=slot.id,
                    slot=slot.to_snapshot(), enchantment_id=enchantment.id, enchantment=snapshot,
                    reason='replaced',
                ))

        for s in saved_enchantments:
            slot = game.board_slot(s['controller_id'], s['pos'])
            enchantment = game.create_enchantment(
                s['type'],
                slot,
                creator_id=s['creator_id'],
                creator_base_identity=s['creator_base_identity'],
            )
            enchantment.counter = s['counter']
            enchantment.active = s['active']
            enchantment.state = dict(s['state'])
            results.append(BoardSlotEnchantedResult(
                source_id=ctx.source.id, player_id=slot.controller_id, slot_id=slot.id,
                slot=slot.to_snapshot(), enchantment_id=enchantment.id,
                enchantment=enchantment.to_snapshot(), replaced_enchantment=None,
            ))

        game.rules.invalidate()
        return ActionOutcome(success=True, results=results)


# ================================================================== cards

# upstream: deltacards/content/cards/tribes/plants.py
@card(117)
class OmegaFlowey(Monster):
    magic = SaveBoard() >> GENERATE_CARD("Load").to_hand()


# upstream: deltacards/content/cards/expansions/base/token.py
@card(358)
class Load(Spell):
    magic = LoadBoard()


# upstream: deltacards/content/cards/tribes/pieces.py
@card(313)
class PonmanStatue(Monster):
    need = COUNT(DUSTPILE & PIECE & NON_TOKEN) >= 18

    magic = GENERATE_CARD("Ponqueen").to_hand()


# upstream: deltacards/content/cards/souls/determination.py
@card(70)
class HyperGoner(Spell):
    targets = ENEMY_MONSTERS

    # Kill order (Undercards): the enemy side left to right, then your side left to right.
    magic = ((ENEMY_MONSTERS & ~TARGET) | ALLY_MONSTERS).kill()


# upstream: deltacards/content/cards/expansions/base/rare.py
@card(216)
class FireTrap(Monster):
    # Any enemy slot, occupied or not; an enchantment already there is replaced.
    turn_end = (ENEMY_SLOTS >> RANDOM(1)).enchant(
        ENCHANTMENT_BY_NAME("The Flame")
    )


# upstream: deltacards/content/cards/expansions/base/rare.py
@card(49)
class Glyde(Monster):
    each: Var[Card] = Var(Card)

    def _steal_from(hand, each=each):
        # 1 ATK and 1 HP from each monster, only what it can give (min. 1 HP); Glyde gains what it took.
        return ForEach(
            hand & IS_MONSTER,
            var=each,
            effect=(
                Check(each.attack >= 1).to(
                    each.buff(attack=-1) >> SELF.buff(attack=+1)
                )
                >> Check(each.hp >= 2).to(
                    each.buff(hp=-1) >> SELF.buff(hp=+1)
                )
            ),
        )

    # Program (4) is paid whenever it can do something: 4+ G left and a monster in the enemy hand.
    magic = Check(EXISTS(OPPONENT_HAND & IS_MONSTER)).to(
        Program(4).to(
            _steal_from(OPPONENT_HAND),
            else_=_steal_from(HAND),
        ),
        else_=_steal_from(HAND),
    )


# upstream: deltacards/content/cards/expansions/deltarune/legendary.py
@card(472)
class Seam(Monster):
    def need(self, ctx, **kwargs):
        # Your starting deck has no LEGENDARY monster other than Seam.
        cards = ctx.game.content.cards
        return not any(
            template_id != self.template_id
            and isinstance(cards.get(template_id), MonsterTemplate)
            and cards.get(template_id).rarity is CardRarity.LEGENDARY
            for template_id in ctx.game.player(self.controller_id).starting_deck_card_ids
        )

    # Only the first Seam you play in a game (any copy, Generated ones too, or a Seam played again).
    # (This play isn't in the history yet while its Magic resolves.)
    magic = Check(
        COUNT(CARDS_PLAYED(player=YOU) & (TEMPLATE_ID == SELF.template_id)) == 0
    ).to(
        GENERATE_CARD("Shadow Crystal").to_hand() * 2
    )


# upstream: deltacards/content/cards/expansions/deltarune/rare.py
@card(730)
class TheManual(Monster):
    # Beta 123 dropped "different": the 3 choices can repeat (a spell cast more often is more likely).
    magic = YOU.choose(
        (
            SPELLS_CAST(player=YOU)
            & (CARD_SOUL != None)
            & (CARD_SOUL != PLAYER_SOUL(player=YOU))
        )
        >> AS_TEMPLATES()
        >> RANDOM(3)
        >> GENERATE_CARD()
    ).to(
        CHOICE_SELECTED.buff(cost=-2)
        >> CHOICE_SELECTED.to_hand()
    )

# Block ports: cards whose engine version is Python (a method, or a handler the converter can't follow),
# rewritten in plain DSL with the same behaviour, so the converter turns them into blocks. Each port is checked
# against the original card in seeded games (probe0_games.py), not just read.
#   PORTS: original class name -> port class (same kind; only the parts that change are rewritten).
from deltacards.dsl.api import *  # noqa: F401,F403
from deltacards.dsl.history import HistorySelector, HistoryAttrValue, THIS_GAME
from deltacards.dsl.vars import Var, StateVar
from deltacards.dsl.values import AttrValue
from deltacards.dsl.selectors import BOARD_OF, HAND_OF, DECK_OF, DUSTPILE_OF, ERASED_OF
from deltacards.dsl.core import TargetSelector
from deltacards.engine.effects import StepResult
from deltacards.model.cards import Monster, Spell
from deltacards.model.artifacts import Artifact, QuestArtifact
from deltacards.model.enchantments import Enchantment
from deltacards.model.enums import CardStatusId, Tribe, CardRarity
from deltacards.actions.results import (EntityDamagedResult, AttackResolvedResult, SpellCastResult,
                                        MonsterSummonedResult, MonsterKilledResult, CardPlayedResult)
from deltacards.dsl.selectors import THIS_SLOT_MONSTER, SLOT_OF
try:
    import wz_ir_ext as W
except ImportError:  # (in the browser the module is wz_ir_ext too)
    raise

PORTS = {}


def port(original_name):
    def deco(cls):
        PORTS[original_name] = cls
        return cls
    return deco


def _orig(catalog, name):
    for cls in list(catalog.card_implementations.values()) + list(catalog.artifacts.values()) + list(catalog.enchantments.values()):
        if cls.__name__ == name:
            return cls
    return None


TOTAL = W.ResultTotalValue
NOT_THIS_EVENT = None  # set below


# ---------------------------------------------------------------- Mad Dummy: heal the total excess damage
@port('MadDummy')
class MadDummy(Monster):
    hit_result: Var[StepResult] = Var(StepResult)
    magic = (
        (ALL_MONSTERS & ~SELF).hit(3).store_result(hit_result)  # Mid Season 125: all *other* monsters
        >> OPPONENT.hit(3)
        >> Check(TOTAL(hit_result, 'excess_damage') > 0).to(YOU.heal(TOTAL(hit_result, 'excess_damage')))
    )
    # iter_modifiers: the original's (only 4+ damage hurts it), copied in by install()


# ---------------------------------------------------------------- Sousborg: Dust, the hit that killed it
@port('Sousborg')
class Sousborg(Monster):
    dust = Check(W.KillingBlowValue('excess_damage') > 0).to(
        ((HAND & IS_MONSTER) >> RANDOM(W.KillingBlowValue('excess_damage'))).buff(attack=+1, hp=+1)
    )


# ---------------------------------------------------------------- Cool Bone: one of four at random, per Dog
@port('CoolBone')
class CoolBone(Monster):
    dog: Var[Card] = Var(Card)
    magic = ForEach(
        ALLY_MONSTERS & HAS_TRIBE(Tribe.DOG),
        var=dog,
        effect=W.RandomOne((
            dog.add_keyword(TAUNT),
            dog.add_keyword(CANDY),
            dog.add_keyword(ARMOR),
            dog.set_status(DODGE, value=dog.status(DODGE) + 1),
        )),
    )


# ---------------------------------------------------------------- Seam: Need = no other Legendary monster in the starting deck
@port('Seam')
class Seam(Monster):
    need = ~EXISTS(
        W.StartingDeckSelector(YOU) & IS_MONSTER & (RARITY == CardRarity.LEGENDARY) & (TEMPLATE_ID != SELF.template_id)
    )
    # magic: the original's (plain DSL), copied in by install()


# ---------------------------------------------------------------- Spike Band
@port('SpikeBand')
class SpikeBand(Artifact):
    hit_result: Var[StepResult] = Var(StepResult)
    on_entity_damaged = on_event(
        EntityDamagedResult,
        condition=EVENT.matches(EXISTS(EVENT.select('target') & YOU), YOU.hp <= 15),
        effect=(
            SELF.toggle_artifact(False)
            >> ENEMY_MONSTERS.hit(3).store_result(hit_result)
            >> Check(TOTAL(hit_result, 'excess_damage') > 0).to(YOU.heal(TOTAL(hit_result, 'excess_damage')))
        ),
    )


# ---------------------------------------------------------------- Piranhas: keep biting while it kills
@port('Piranhas')
class Piranhas(Monster):
    # first bite, then keep biting while the last bite killed (no extra SetVar steps in the log)
    bite: Var[StepResult] = Var(StepResult)
    on_attack_resolved = on_event(
        AttackResolvedResult,
        condition=EVENT.matches(EVENT.attacker_id == SELF.id, EVENT.defender_dead, EXISTS(EVENT.select('defender') & IS_MONSTER)),
        effect=(
            Check(EXISTS(ENEMY_MONSTERS)).to(
                (ENEMY_MONSTERS >> MIN(HP)).hit(1).store_result(bite)
                >> W.CappedWhile(
                    EXISTS(ENEMY_MONSTERS) & (TOTAL(bite, 'killed') > 0),
                    (ENEMY_MONSTERS >> MIN(HP)).hit(1).store_result(bite),
                )
            )
        ),
    )




# ---------------------------------------------------------------- the ones that read the game log
from deltacards.scripted import ir as _IR
_CAND = lambda k: _IR._CANDIDATE_VALUES[k][0]
_V = __import__('deltacards.dsl.values', fromlist=['SelectorAttrValue'])
ATTR = _V.SelectorAttrValue
DETAIL = W.CardDetailValue
_yours = lambda role: EXISTS(EVENT.select(role) & (_CAND('controller') == SELF.controller_id))


@port('BlowingRabbick')
class BlowingRabbick(Monster):
    # remember its buffs first: going back to the hand clears them
    atk: Var[int] = Var(int, default=0)
    hp: Var[int] = Var(int, default=0)
    on_spell_cast = on_event(
        SpellCastResult,
        condition=EVENT.matches(EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
                                EXISTS(EVENT.select('card') & (COST >= 1))),  # its cost now, like the original
        effect=(
            SetVar(var=atk, value=W.CardDetailValue(SELF, 'bonusAttack'))
            >> SetVar(var=hp, value=W.CardDetailValue(SELF, 'bonusHp'))
            >> SELF.to_hand().to(SELF.buff(attack=atk + 2, hp=hp + 1))
        ),
    )


@port('Freedom')
class Freedom(Artifact):
    on_spell_cast = on_event(
        SpellCastResult,
        condition=EVENT.matches(
            _yours('card'),
            EVENT.is_played,
            EXISTS(EVENT.select('card') & (RARITY != CardRarity.TOKEN)),
            DETAIL(EVENT.select('card'), 'soul') != None,  # noqa: E711  (a ValueExpr compare)
            DETAIL(EVENT.select('card'), 'soul') != PLAYER_SOUL(player=YOU),
            # the first non-token spell of this soul you cast this game (this one included)
            COUNT(HistorySelector(SpellCastResult, player=YOU) & (HistoryAttrValue('is_played') == True)  # noqa: E712
                  & (RARITY != CardRarity.TOKEN) & (CARD_SOUL == DETAIL(EVENT.select('card'), 'soul'))) == 1,
        ),
        effect=SELF.update_artifact_counter(+1),
    )


@port('LancerProphecy')
class LancerProphecy(QuestArtifact):
    red_flower: Var[Card] = Var(Card)
    on_spell_cast = on_event(
        SpellCastResult,
        condition=EVENT.matches(
            EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
            # the first time you cast this spell this game (this one included)
            COUNT(HistorySelector(SpellCastResult, player=YOU) & (TEMPLATE_ID == ATTR(EVENT.select('card'), 'template_id'))) == 1,
        ),
        effect=(
            SELF.update_artifact_counter(+1)
            >> Check(SELF.counter >= SELF.quest_goal).to(
                For(2, SetVar(var=red_flower, value=GENERATE_CARD("Red Flower")) >> red_flower.buff(attack=+1, hp=+1) >> red_flower.summon())
                >> SELF.toggle_artifact(False)
            )
        ),
    )


@port('UltimateFusion')
class UltimateFusion(Artifact):
    on_monster_summoned = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(
            EXISTS(EVENT.select('monster') & (_CAND('controller') == SELF.controller_id)
                   & HAS_TRIBE(Tribe.THRASHING_PART) & ~HAS_TRIBE(Tribe.ALL)),
            COUNT(HistorySelector(MonsterSummonedResult, controller=YOU)
                  & (TEMPLATE_ID == ATTR(EVENT.select('monster'), 'template_id'))) == 1,
        ),
        effect=SELF.update_artifact_counter(-1),
    )


@port('Collection')
class Collection(Artifact):
    generated_card: Var[Card] = Var(Card)
    on_monster_summoned = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(
            EXISTS(EVENT.select('monster') & (_CAND('controller') == SELF.controller_id)
                   & (TEMPLATE_NAME != 'Thrashing Machine')
                   & W.NewTribePredicate(HistorySelector(MonsterSummonedResult, controller=YOU)
                                         & ~HAS_TRIBE(Tribe.ALL) & ~W.IsThisEventPredicate())),
        ),
        effect=(
            SetVar(var=generated_card, value=GENERATE_CARD("Thrashing Machine"))
            >> generated_card.buff(cost=-1, attack=-1, hp=-1)
            >> generated_card.to_hand()
        ),
    )


def _gerson_mods(self, game):
    yield IntModifier(
        kind=ModKind.DAMAGE, layer=DamageLayer.ADD, source=self,
        description="The monster here deals 1 more DMG to monsters",
        applies=lambda q: isinstance(q.source, Monster) and q.source.id == THIS_SLOT_MONSTER.id and isinstance(q.target, Monster),
        apply=lambda damage, q: damage + 1,
    )


@port('GersonsHammer')
class GersonsHammer(Enchantment):
    last_refresh_turn: StateVar[int | None] = StateVar(default=None)
    iter_modifiers = _gerson_mods
    on_attack_resolved = on_event(
        AttackResolvedResult,
        condition=EVENT.matches(EVENT.attacker_dead == False, EXISTS(EVENT.select('attacker') & W.InSelectorPredicate(THIS_SLOT_MONSTER))),
        effect=OncePerTurn(
            last_refresh_turn,
            RESOLVE_ENTITY(EVENT.attacker_id).add_keyword(HASTE) >> RESOLVE_ENTITY(EVENT.attacker_id).refresh_attacks(),
        ),
    )
    on_monster_killed = on_event(
        MonsterKilledResult,
        condition=EXISTS(EVENT.select('monster') & (_CAND('position') == ATTR(SLOT_OF(SELF), 'pos'))
                         & (_CAND('controller') == ATTR(SLOT_OF(SELF), 'controller_id'))),
        effect=(
            (RESOLVE_ENTITY(EVENT.monster_id) >> EXACT_COPY()).summon(
                controller=YOU, pos=ATTR(SLOT_OF(SELF), 'pos'), hp=ATTR(EVENT.select('monster'), 'max_hp'))
            >> SELF.expire_enchantment()
        ),
    )


# ================================================================ block-gaps groups 4-9 (DC Editor 0.17.0)
from deltacards.actions.results import GoldSpentResult
from deltacards.model.enums import Expansion
from deltacards.dsl.values import SelectorBaseStatValue as _BaseStat
BASE = lambda sel, stat: _BaseStat(sel, stat)


@port('TheHeroine')
class TheHeroine(Monster):
    # magic: the original's (Taunt), copied in by install()
    atk: Var[int] = Var(int, default=0)
    hp: Var[int] = Var(int, default=0)
    wz_instead_of = (W.InsteadOf(
        'dying',
        (BASE(SELF, 'hp') > 2) & (COUNT(DUSTPILE) >= 5),
        (DUSTPILE & IS_MONSTER)[:5].erase()
        >> SetVar(var=atk, value=BASE(SELF, 'attack')) >> SetVar(var=hp, value=BASE(SELF, 'hp'))
        >> W.ResetCard(target=SELF)
        >> SELF.set_base_stats(attack=atk - 1, hp=hp - 2),
    ),)


@port('Ralsei')
class Ralsei(Monster):
    # game_start: the original's (the four Prophecies), copied in by install()
    # Mid Season 125: heal half the damage, rounded down
    on_entity_damaged = on_event(EntityDamagedResult, condition=EVENT.matches(EVENT.source_id == SELF.id, (EVENT.amount // 2) > 0),
                                 effect=YOU.heal(EVENT.amount // 2))
    magic = (
        Check(~EXISTS(YOU & HAS_ARTIFACT("The Final Tragedy"))).to(YOU.add_artifact(ARTIFACT_BY_NAME("The Final Tragedy")))
        >> For(1 + COUNT(W.ArtifactsOfSelector(YOU) & W.QuestCompletePredicate()), ENEMY_MONSTERS.hit(2))
    )


@port('KillerCook')
class KillerCook(Monster):
    # dust: the original's
    magic = GENERATE_CARD("Flour").to_deck() >> GENERATE_CARD("Eggs").to_deck() >> GENERATE_CARD("Milk").to_deck()


@port('OverlordMigosp')
class OverlordMigosp(Monster):
    dust = Check(~EXISTS(TURN_PLAYER & YOU)).to(GENERATE_CARD("Migosp").summon(attack=2, hp=2))


@port('WaterfallSign')
class WaterfallSign(Monster):
    # dust: the original's
    on_spell_cast = on_event(SpellCastResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
        EXISTS(EVENT.select('card') & (TEMPLATE_ID == 598) & ~W.MadeByThisPredicate())),
        effect=GENERATE_CARD("Gemstone").to_hand())


@port('RaincoatSpider')
class RaincoatSpider(Monster):
    on_card_played = on_event(CardPlayedResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
        EXISTS(RESOLVE_ENTITY(EVENT.card_id) & IS_MONSTER),
        EXISTS(EVENT.select('card') & HAS_TRIBE(Tribe.ARACHNID) & ~W.MadeByThisPredicate())),
        effect=GENERATE_CARD("Spider").to_hand())


@port('Axis')
class Axis(Monster):
    on_entity_damaged = on_event(EntityDamagedResult, condition=EVENT.matches(EXISTS(EVENT.select('target') & SELF), EVENT.killed == False),  # noqa: E712
        effect=SELF.set_base_stats(attack=BASE(SELF, 'attack') + 1)
        >> Check(BASE(SELF, 'attack') >= 6).to(Cast(card=GENERATE_CARD("Overheat"), controller=YOU, effect_target=SELF)))


@port('Hermit')
class Hermit(Monster):
    top: Var[int] = Var(int, default=0)
    pick: Var[Card] = Var(Card)
    # (the pick is saved first: a random pick inside Cast would be made again each time Cast reads its card)
    # Mid Season 125: a spell in the deck or hand, Tokens too, cast itself (not a copy)
    magic = Check(EXISTS((DECK | HAND) & IS_SPELL)).to(
        SetVar(var=top, value=MAXVAL((DECK | HAND) & IS_SPELL, COST))
        >> SetVar(var=pick, value=((DECK | HAND) & IS_SPELL & (COST == top)) >> RANDOM(1))
        >> Cast(card=pick, controller=YOU, effect_target='random')
        >> SELF.buff(attack=0 - top)
    )


@port('SilverWatch')
class SilverWatch(Artifact):
    on_gold_spent = on_event(GoldSpentResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU), EVENT.is_generated == True),  # noqa: E712
        effect=SELF.update_artifact_counter(-1)
        >> Check(SELF.counter <= 0).to(GENERATE_CARD("Time Warp").to_hand() >> SELF.update_artifact_counter(+5)))


@port('EvilPlan')
class EvilPlan(Artifact):
    # game_start: the original's
    X: Var[Card] = Var(Card)
    generated_card: Var[Card] = Var(Card)
    on_card_played = on_event(CardPlayedResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU), COUNT(HAND) == 0),
        effect=ForEach(
            CARD_LIBRARY & HAS_TRIBE(Tribe.THRASHING_PART) & ~HAS_TRIBE(Tribe.ALL), var=X,
            effect=SetVar(var=generated_card, value=X >> GENERATE_CARD()) >> generated_card.buff(attack=+1) >> generated_card.to_hand(),
        ) >> SELF.toggle_artifact(False))


@port('Science')
class Science(Artifact):
    # game_start, turn_start: the original's
    on_card_played = on_event(CardPlayedResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
        EXISTS(EVENT.select('card') & (RARITY == CardRarity.TOKEN) & ~W.MadeByThisPredicate())),
        effect=SELF.update_artifact_counter(ATTR(EVENT.select('card'), 'cost')))


def _df_one(var):
    return (SetVar(var=var, value=(CARD_LIBRARY & IS_MONSTER & EXPANSION(Expansion.DELTARUNE) & (RARITY <= CardRarity.EPIC))
                   >> RANDOM(1) >> GENERATE_CARD())
            >> var.buff(cost=-2, attack=+2, hp=+2) >> var.to_deck())


@port('DarkFountain')
class DarkFountain(Artifact):
    generated_card: Var[Card] = Var(Card)
    on_card_played = on_event(CardPlayedResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
        EXISTS(EVENT.select('card') & (RARITY != CardRarity.TOKEN)),
        # the first time you played this card this game (this one included)
        COUNT(HistorySelector(CardPlayedResult, player=YOU) & (TEMPLATE_ID == ATTR(EVENT.select('card'), 'template_id'))) == 1),
        effect=SELF.update_artifact_counter(+1)
        >> Check(SELF.counter >= 20).to(_df_one(generated_card) >> _df_one(generated_card) >> _df_one(generated_card)
                                         >> SELF.transform_artifact(ARTIFACT_BY_NAME("Dark World"))))


@port('GoldWidow')
class GoldWidow(Artifact):
    generated_card: Var[Card] = Var(Card)
    spent: Var[StepResult] = Var(StepResult)
    on_card_played = on_event(CardPlayedResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU), EXISTS(EVENT.select('card') & (COST >= 6))),
        # try to spend 1 gold; the rest only if that worked
        effect=YOU.spend_gold(1).store_result(spent) >> Check(spent.success == True).to(  # noqa: E712
            SELF.update_artifact_counter(+1) >> GENERATE_CARD("Spider").summon()
            >> Check(SELF.counter >= 5).to(
                SELF.update_artifact_counter(-5)
                >> SetVar(var=generated_card, value=GENERATE_CARD("Spider Donut"))
                >> generated_card.set_stats(cost=2) >> generated_card.to_hand())))


@port('RootsProphecy')
class RootsProphecy(QuestArtifact):
    on_entity_damaged = on_event(EntityDamagedResult, condition=EVENT.matches(
        EXISTS(RESOLVE_ENTITY(EVENT.source_id) & IS_MONSTER & (_CAND('controller') == SELF.controller_id)),
        (EVENT.amount - EVENT.excess_damage) > 0),
        # Mid Season 125: damage to a player counts double
        effect=SELF.update_artifact_counter(LEAST((EVENT.amount - EVENT.excess_damage) * (1 + COUNT(EVENT.select('target') & ALL_PLAYERS)),
                                                  SELF.quest_goal - SELF.counter))
        >> Check(SELF.counter >= SELF.quest_goal).to(GENERATE_CARD("Final Pack").to_hand() * 2 >> SELF.toggle_artifact(False)))


@port('TheDragon')
class TheDragon(QuestArtifact):
    n: Var[int] = Var(int, default=0)
    # Mid Season 125: draw until you hold 2 cards
    turn_end = SetVar(var=n, value=LEAST(2 - COUNT(HAND), COUNT(DECK))) >> Check(n > 0).to(
        For(n, YOU.draw_next())
        >> SELF.update_artifact_counter(LEAST(n, SELF.quest_goal - SELF.counter))
        >> Check(SELF.counter >= SELF.quest_goal).to(GENERATE_CARD("Rude Buster").to_hand() >> SELF.toggle_artifact(False)))


def _done(name):
    return EXISTS(ARTIFACT_OF_PLAYER(YOU, name) & W.QuestCompletePredicate())


@port('TheFinalTragedy')
class TheFinalTragedy(Artifact):
    turn_start = Check(_done("Blade Prophecy") & _done("Roots Prophecy") & _done("Lancer Prophecy") & _done("Heroes Prophecy")).to(OPPONENT.kill())


@port('PhotoShoot')
class PhotoShoot(Enchantment):
    copied_card: Var[Card] = Var(Card)
    turn_end = Check(
        COUNT(MONSTER_IN_SLOT(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Photo Shoot")) & (RARITY != CardRarity.DETERMINATION))
        == COUNT(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Photo Shoot"))
    ).to(
        Check(EXISTS(THIS_SLOT_MONSTER & (TEMPLATE_NAME != "Shuttah"))).to(
            SetVar(var=copied_card, value=THIS_SLOT_MONSTER >> COPY()) >> copied_card.buff(cost=-1) >> copied_card.to_hand())
        >> SELF.expire_enchantment())


@port('Preservation')
class Preservation(Artifact):
    wz_instead_of = (W.InsteadOf('overdrawing', SELF.counter > 0, SELF.update_artifact_counter(-1)),)


# ---- Wizascript's own Sans boss cards (Boss Mode)
@port('SansBomb')
class SansBomb(Monster):
    turn_start = SELF.kill() >> ENEMY_MONSTERS.hit(3) >> OPPONENT.hit(3)


@port('SansFireTrap')
class SansFireTrap(Monster):
    turns: StateVar[int] = StateVar(default=0)
    turn_end = SetEntityState(state_var=turns, value=turns + 1) >> OPPONENT.hit(turns)


@port('SansGFollower3')
class SansGFollower3(Monster):
    future: StateVar[int] = StateVar(default=0)
    turn_start = SetEntityState(state_var=future, value=future + 1) >> Check(future == 4).to((ENEMY_MONSTERS >> RANDOM(1)).kill())


@port('SansBigBob')
class SansBigBob(Monster):
    # (a new Big Bob with no creator, like the original's game.create_card: it doesn't count as generated)
    bob: Var[Card] = Var(Card)
    on_damaged = on_event(EntityDamagedResult, condition=EVENT.matches(
        EXISTS(EVENT.select('target') & SELF), EVENT.killed == False, EXISTS(SELF & BOARD)),  # noqa: E712
        effect=SetVar(var=bob, value=GENERATE_CARD("Big Bob\u200b", creator=None))  # (its name ends in a zero-width space)
        >> bob.set_base_stats(attack=GREATEST(ATTR(SELF, 'attack'), BASE(bob, 'attack')))
        >> bob.summon())


@port('SansTheHeroine')
class SansTheHeroine(Monster):
    atk: Var[int] = Var(int, default=0)
    hp: Var[int] = Var(int, default=0)
    wz_instead_of = (W.InsteadOf(
        'dying',
        BASE(SELF, 'hp') - 2 > 0,
        SetVar(var=atk, value=BASE(SELF, 'attack')) >> SetVar(var=hp, value=BASE(SELF, 'hp'))
        >> W.ResetCard(target=SELF)
        >> SELF.set_base_stats(attack=GREATEST(atk - 2, 0), hp=hp - 2),
    ),)



# ---------------------------------------------------------------- Mid Season 125 (Deltacards PR #12) and others
from deltacards.actions.results import CardPlayedResult as _CardPlayed20

if W is not None and hasattr(W, 'PrintedKeywordPredicate'):
    _PKW, _PTRIBE, _PSTATUS = W.PrintedKeywordPredicate, W.PrintedTribePredicate, W.PrintedStatusValue

    @port('EchoFish')
    class EchoFish(Monster):
        targets = ENEMY_MONSTERS
        # current *or printed* positive keywords, in the original's order, then Dodge (the higher of the two)
        dodge: Var[int] = Var(int, default=0)
        magic = Check(EXISTS(TARGET & IS_MONSTER)).to(
            SELF.set_stats(attack=SUM(TARGET, ATTACK), hp=SUM(TARGET, HP))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(TAUNT) | _PKW(TAUNT)))).to(SELF.add_keyword(TAUNT))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(CANDY) | _PKW(CANDY)))).to(SELF.add_keyword(CANDY))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(CHARGE) | _PKW(CHARGE)))).to(SELF.add_keyword(CHARGE))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(HASTE) | _PKW(HASTE)))).to(SELF.add_keyword(HASTE))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(DARKSPAWN) | _PKW(DARKSPAWN)))).to(SELF.add_keyword(DARKSPAWN))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(TRANSPARENCY) | _PKW(TRANSPARENCY)))).to(SELF.add_keyword(TRANSPARENCY))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(ARMOR) | _PKW(ARMOR)))).to(SELF.add_keyword(ARMOR))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(INVULNERABLE) | _PKW(INVULNERABLE)))).to(SELF.add_keyword(INVULNERABLE))
            >> Check(EXISTS(TARGET & (HAS_KEYWORD(FLOWERY_POWER) | _PKW(FLOWERY_POWER)))).to(SELF.add_keyword(FLOWERY_POWER))
            >> SetVar(var=dodge, value=GREATEST(TARGET.status(DODGE), _PSTATUS(TARGET, DODGE)))
            >> Check(dodge > 0).to(SELF.set_status(DODGE, value=dodge))
        )

    @port('TemmieStatue')
    class TemmieStatue(Monster):
        last_gold_turn: StateVar[int | None] = StateVar(default=None)
        on_card_played = on_event(_CardPlayed20, condition=EVENT.matches(
            EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU), EXISTS(EVENT.select('card') & _PTRIBE(Tribe.TEMMIE))),
            effect=OncePerTurn(last_gold_turn, YOU.earn_gold(SUM(EVENT.select('card'), COST))))

    @port('BladeProphecy')
    class BladeProphecy(QuestArtifact):
        reward_cards: Var[TargetSelector] = Var(TargetSelector)
        last_attack_turn: StateVar[int | None] = StateVar(default=None)
        on_attack_resolved = on_event(AttackResolvedResult, condition=EVENT.matches(
            EXISTS(RESOLVE_ENTITY(EVENT.attacker_id) & IS_MONSTER & (_CAND('controller') == SELF.controller_id) & ~_PKW(CHARGE)),
            EXISTS(RESOLVE_ENTITY(EVENT.defender_id) & OPPONENT)),
            effect=Check(last_attack_turn != YOU.turn).to(SetEntityState(state_var=last_attack_turn, value=YOU.turn)
                >> SELF.update_artifact_counter(+1) >> Check(SELF.counter >= SELF.quest_goal).to(
                SetVar(var=reward_cards, value=(CARD_LIBRARY & IS_SPELL & NON_TOKEN & (COST >= 3)) >> RANDOM(3) >> GENERATE_CARD())
                >> reward_cards.buff(cost=-2) >> reward_cards.to_hand() >> SELF.toggle_artifact(False))))


@port('CrossBomb')
class CrossBomb(Monster):
    # the monster across from the slot it died in (it's no longer on the board). Only its own death sets that slot:
    # while that Dust runs the card is in none of its player's zones (it's between the board and the dustpile).
    # A Dust started any other way (Zenith Martlet, from the dustpile) does nothing, as in the original.
    # (2026-12-21: without this check the blocks crashed there; "has died" isn't enough, Zenith's are dead too.)
    dust = Check(~EXISTS((BOARD_OF(YOU) | HAND_OF(YOU) | DECK_OF(YOU) | DUSTPILE_OF(YOU) | ERASED_OF(YOU)) & (ID == SELF.id))
                 ).to((ENEMY_MONSTERS & (AttrValue('pos') == DEATH_SLOT.pos)).hit(3))


@port('RudeBuster')
class RudeBuster(Spell):
    # MAXVAL's default=0 only matters with no enemy monsters, where the filter has nothing to look at
    magic = (
        Check(EXISTS(DECK)).to(YOU.choose(DECK).to(CHOICE_SELECTED.erase()))
        >> ((ENEMY_MONSTERS & (HP == MAXVAL(ENEMY_MONSTERS, HP))) >> RANDOM(1)).hit(4)
        >> Check(~EXISTS(DECK)).to(LOOP_COPY.turn_into(GENERATE_CARD("Red Buster")))
    )

# ---------------------------------------------------------------- Card Gallery, batch 4 (gallery-boss/cards.py, 2026-12-25)
from deltacards.engine.modifiers import CostLayer, IntModifier, ModKind, StatLayer
from deltacards.model.enums import CardZone
_UNIQUE_THIS_TURN = COUNT_DISTINCT(CARDS_PLAYED(scope=THIS_TURN), TEMPLATE_ID)
_TEMMIES_PLAYED = COUNT_DISTINCT(CARDS_PLAYED() & HAS_TRIBE(Tribe.TEMMIE), TEMPLATE_ID)


@port('GalleryHymn')
class GalleryHymn(Spell):
    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        yield IntModifier(kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="cost",
                          applies=lambda q: q.card is self, apply=lambda cost, q: cost - _UNIQUE_THIS_TURN)


@port('GalleryLongLegTem')
class GalleryLongLegTem(Monster):
    def iter_modifiers(self, game):
        if self.zone is not CardZone.HAND:
            return
        yield IntModifier(kind=ModKind.COST, layer=CostLayer.ADD, source=self, description="cost",
                          applies=lambda q: q.card is self, apply=lambda cost, q: cost - _TEMMIES_PLAYED)


_theirs = lambda role: EXISTS(EVENT.select(role) & IS_MONSTER & (_CAND('controller') != SELF.controller_id))
_granola = lambda role: (CARD_BY_NAME("Gravity Granola") >> GENERATE_CARD()).summon(pos=ATTR(EVENT.select(role), 'pos'))


@port('GalleryArmoredUndyne')
class GalleryArmoredUndyne(Monster):   # (cards.py brings its own Chasing Spears; in blocks it's the story pieces')
    _spears = YOU.artifact("Chasing Spears")
    magic = (
        YOU.add_artifact(ARTIFACT_BY_NAME("Chasing Spears"))
        >> _spears.update_artifact_counter(
            COUNT(DUSTPILE & (TEMPLATE_NAME == "Spear") & ~GENERATED_BY(_spears)) - _spears.counter
        )
    )


@port('GalleryVendy')
class GalleryVendy(Monster):
    on_attack = on_event(AttackResolvedResult, condition=EVENT.matches(EXISTS(SELF & BOARD), EVENT.attacker_dead, EVENT.defender_dead, _yours('attacker'), _theirs('defender')),
                         effect=_granola('attacker'))
    on_attacked = on_event(AttackResolvedResult, condition=EVENT.matches(EXISTS(SELF & BOARD), EVENT.attacker_dead, EVENT.defender_dead, _theirs('attacker'),
                                                                         EXISTS(EVENT.select('defender') & IS_MONSTER), _yours('defender')),
                           effect=_granola('defender'))


# ---------------------------------------------------------------- Card Gallery, batch 5 (2026-12-30): the cards that were Python only
from deltacards.actions.results import AbilityTriggeredResult
from deltacards.model.enums import Ability, DamageKind
from deltacards.actions.standard import TakeFatigueDamage
from deltacards.dsl.selectors import ALL_MONSTERS
_Z = "\u200b"
_active = lambda art: ATTR(art, 'active') == True   # noqa: E712


def _counted(n, reward, after, art=SELF):
    """+n counters on a quest (up to its goal); at the goal it resets or ends, then pays out."""
    return Check(art.counter < art.quest_goal).to(art.update_artifact_counter(LEAST(n, art.quest_goal - art.counter))) >> Check(
        art.counter >= art.quest_goal).to(after >> reward)


# "a monster is played on this slot, and it isn't the one whose Magic put this here"
_AT_THIS_SLOT = EVENT.select('monster') & (_CAND('position') == ATTR(SLOT_OF(SELF), 'pos')) & (_CAND('controller') == ATTR(SLOT_OF(SELF), 'controller_id'))
_HERE = EXISTS(_AT_THIS_SLOT)
_PLAYED_HERE = EVENT.matches(EVENT.is_played, _HERE, COUNT(RESOLVE_ENTITY(EVENT.monster_id) & W.CreatorSelector(SELF)) == 0)
_MINE_DID_IT = EXISTS(RESOLVE_ENTITY(EVENT.source_id) & IS_MONSTER & (_CAND('controller') == SELF.controller_id))
_MY_KILL = EVENT.matches(EVENT.kind == DamageKind.COMBAT, EVENT.killed, EVENT.excess_damage > 0, EXISTS(TURN_PLAYER & YOU), _theirs('target'), _MINE_DID_IT)


@port('FluffyTail')
class FluffyTail(Enchantment):
    old: Var[Card] = Var(Card)
    new: Var[Card] = Var(Card)
    atk: Var[int] = Var(int, default=0)
    hp: Var[int] = Var(int, default=0)
    on_monster_summoned = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(EVENT.is_played, COUNT(_AT_THIS_SLOT) == 0, EXISTS(THIS_SLOT_MONSTER), COUNT(RESOLVE_ENTITY(EVENT.monster_id) & THIS_SLOT_MONSTER) == 0,
                                EXISTS(RESOLVE_ENTITY(EVENT.monster_id) & ~HAS_KEYWORD(CHARGE) & NON_DT)),
        effect=(
            SetVar(var=old, value=THIS_SLOT_MONSTER) >> SetVar(var=atk, value=old.attack) >> SetVar(var=hp, value=old.hp)
            >> SetVar(var=new, value=RESOLVE_ENTITY(EVENT.monster_id) >> AS_TEMPLATES() >> GENERATE_CARD())
            >> old.turn_into(new) >> new.set_stats(attack=atk, hp=hp)
        ),
    )


@port('Enchantery')
class Enchantery(Enchantment):
    on_monster_summoned = on_event(MonsterSummonedResult, condition=_PLAYED_HERE, effect=Program(2).to(
        ((ENEMY_SLOTS & EMPTY_SLOT & UNENCHANTED_SLOT) >> RANDOM(1)).enchant(ENCHANTMENT_BY_NAME("Enchantery")) >> SELF.expire_enchantment()))


@port('Sun')
class Sun(Enchantment):
    on_monster_summoned = on_event(MonsterSummonedResult, condition=_PLAYED_HERE,
                                   effect=(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Rain")).first().enchant(ENCHANTMENT_BY_NAME("Sun")))


@port('Rain')
class Rain(Enchantment):
    on_monster_summoned = on_event(MonsterSummonedResult, condition=_PLAYED_HERE,
                                   effect=(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Sun")).last().enchant(ENCHANTMENT_BY_NAME("Rain")))


@port('SwordRoute')
class SwordRoute(QuestArtifact):
    on_damaged = on_event(
        EntityDamagedResult,
        condition=EVENT.matches(EVENT.excess_damage > 0, EXISTS(RESOLVE_ENTITY(EVENT.source_id) & ~W.InSelectorPredicate(ALL_PLAYERS)),
                                EXISTS((RESOLVE_ENTITY(EVENT.source_id) & ~W.InSelectorPredicate(ALL_PLAYERS)) & (_CAND('controller') == SELF.controller_id))),
        effect=_counted(LEAST(EVENT.excess_damage, 5), after=SELF.toggle_artifact(False), reward=(
            For(MAX_HAND_SIZE - COUNT(HAND), GENERATE_CARD("Pixel Friend" + _Z).to_hand())
            >> Check(OPPONENT.hp <= 15).to(ALLY_MONSTERS.buff(attack=+1, hp=+2) >> (HAND & IS_MONSTER).buff(attack=+1, hp=+1))
        )),
    )


@port('ShadowMantle')
class ShadowMantle(Monster):
    near: Var[TargetSelector] = Var(TargetSelector)
    each: Var[Card] = Var(Card)
    hit_result: Var[StepResult] = Var(StepResult)
    magic = (
        SetVar(var=near, value=ADJACENT(TARGET))
        >> TARGET.hit(6).store_result(hit_result)
        >> Check(TOTAL(hit_result, 'excess_damage') > 0).to(
            ForEach(near, var=each, effect=(each & ALL_MONSTERS).hit(TOTAL(hit_result, 'excess_damage'))))
    )


@port('Splat')
class Splat(Spell):
    each: Var[Card] = Var(Card)
    extra: Var[int] = Var(int, default=0)
    hit_result: Var[StepResult] = Var(StepResult)
    magic = (
        ForEach(ADJACENT(TARGET), var=each, effect=each.hit(3).store_result(hit_result)
                >> SetVar(var=extra, value=extra + TOTAL(hit_result, 'excess_damage')))
        >> Check(extra > 0).to((TARGET & ALL_MONSTERS).hit(extra))
    )


@port('TheAngelsHeaven')
class TheAngelsHeaven(QuestArtifact):
    each: Var[Card] = Var(Card)
    on_ability = on_event(
        AbilityTriggeredResult,
        condition=EVENT.matches(EVENT.ability == Ability.SUPPORT, EXISTS(EVENT.select('entity') & IS_MONSTER & (_CAND('controller') == SELF.controller_id))),
        effect=_counted(1, after=SELF.update_artifact_counter(-SELF.quest_goal), reward=(
            ((BOARD | HAND | DECK) & IS_MONSTER).buff(attack=+1, hp=+1)
            >> ALLY_MONSTERS.remove_negative_effects()
            >> ForEach(ALLY_MONSTERS & DAMAGED, var=each, effect=each.heal(each.hp_missing))
            >> Check(EXISTS(DUSTPILE & IS_MONSTER)).to(((DUSTPILE & IS_MONSTER) >> RANDOM(1) >> AS_TEMPLATES() >> GENERATE_CARD()).to_deck())
        )),
    )


_UPGRADES = {'DETERMINATION': "Worn Dagger", 'BRAVERY': "Tough Glove", 'JUSTICE': "Empty Gun", 'KINDNESS': "Burnt Pan",
             'PATIENCE': "Toy Knife", 'INTEGRITY': "Ballet Shoes", 'PERSEVERANCE': "Torn Notebook"}


def _upgraded():
    out = NO_EFFECT
    for soul, name in _UPGRADES.items():
        give = W.TurnOffSoul()
        if soul == 'DETERMINATION':   # its effect is the Save artifact
            give = give >> Check(EXISTS(YOU.artifact("Save"))).to(YOU.artifact("Save").toggle_artifact(False))
        step = Check(PLAYER_SOUL(player=YOU) == soul).to(give >> YOU.add_artifact(ARTIFACT_BY_NAME(name)))
        out = step if out is NO_EFFECT else out >> step
    return out


@port('TheSOUL')
class TheSOUL(Artifact):
    act: Var[Card] = Var(Card)
    _deck = W.StartingDeckSelector(YOU)
    _odd = COUNT(_deck & (COST % 2 == 1))
    game_start = (
        SetVar(var=act, value=GENERATE_CARD("ACT Button")) >> act.remove_status(LOOP) >> act.to_hand()
        >> Check((COUNT(_deck) > 0) & ((_odd == 0) | (_odd == COUNT(_deck)))).to(_upgraded())
    )


@port('Virus2')
class Virus2(Monster):
    before: Var[int] = Var(int, default=0)
    # (the block counts all fatigue so far: what this one added is the hit)
    turbo = (
        SetVar(var=before, value=W.FatigueValue(YOU)) >> TakeFatigueDamage(player=YOU)
        >> SELF.buff(attack=W.FatigueValue(YOU) - before, hp=W.FatigueValue(YOU) - before)
    )


@port('SteamworksClock')
class SteamworksClock(Monster):
    def iter_modifiers(self, game):
        yield IntModifier(kind=ModKind.ATTACK, layer=StatLayer.ADD, source=self, description="turn count",
                          applies=lambda q: q.monster is self, apply=lambda attack, q: attack + TURN_PLAYER.turn)


@port('RefuseToDie')
class RefuseToDie(QuestArtifact):
    on_monster_killed = on_event(
        MonsterKilledResult,
        condition=_yours('monster'),
        effect=(
            Check(SELF.counter < SELF.quest_goal).to(SELF.update_artifact_counter(+1))
            >> Check((SELF.counter >= SELF.quest_goal) & EXISTS(EVENT.select('monster') & NON_DT)).to(
                Check(YOU.hp <= 10).to(SELF.update_artifact_counter(5 - SELF.quest_goal), else_=SELF.update_artifact_counter(-SELF.quest_goal))
                >> (EVENT.select('monster') >> AS_TEMPLATES() >> GENERATE_CARD(creator=None)).summon()
            )
        ),
    )


@port('SavePoint')
class SavePoint(Monster):
    delay = W.CopyAsWasSelector(HistorySelector(MonsterKilledResult, scope=THIS_TURN, controller=YOU).last(), YOU).summon()


@port('BecomeAHero')
class BecomeAHero(QuestArtifact):
    _equip = dict(after=SELF.toggle_artifact(False), reward=YOU.add_artifact(ARTIFACT_BY_NAME("The Shadow Mantle")))
    on_attack = on_event(EntityDamagedResult, condition=_MY_KILL, effect=_counted(EVENT.excess_damage, **_equip))
    on_summoned = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU),
                                EXISTS(EVENT.select('monster') & ((TEMPLATE_NAME == "Pixel Kris") | (TEMPLATE_NAME == "White Cloak")))),
        effect=_counted(5, **_equip),
    )


@port('TheShadowMantle')
class TheShadowMantle(Artifact):
    n: Var[int] = Var(int, default=0)
    top: Var[Card] = Var(Card)
    on_attack = on_event(EntityDamagedResult, condition=_MY_KILL, effect=SELF.update_artifact_counter(EVENT.excess_damage))
    turn_end = (
        SetVar(var=n, value=SELF.counter) >> SetVar(var=top, value=DECK.first()) >> YOU.draw_next()
        >> Check(EXISTS(top & HAND)).to(
            Check(n >= 3).to(top.buff(attack=n // 3, hp=n // 3)) >> Check(n >= 9).to(top.add_keyword(DARKSPAWN)))
        >> Check(n > 0).to(SELF.update_artifact_counter(-n))
    )


_SPLAT = (CARD_BY_NAME("Splat") >> GENERATE_CARD()).to_deck()


@port('TheBadGuy')
class TheBadGuy(QuestArtifact):
    shock = _counted(1, after=SELF.update_artifact_counter(-SELF.quest_goal), reward=_SPLAT)


@port('GalleryLancer')
class GalleryLancer(Monster):
    _quest = YOU.artifact("The Bad Guy")
    shock = Check(EXISTS(TRIGGER_CARD & (RARITY == CardRarity.TOKEN))).to(
        Check(EXISTS(_quest)).to(Check(_active(_quest)).to(
            _counted(1, after=_quest.update_artifact_counter(-_quest.quest_goal), reward=_SPLAT, art=_quest))),
        else_=((DECK & IS_SPELL & (RARITY == CardRarity.TOKEN)) >> RANDOM(1)).buff(cost=-1),
    )


@port('YellowsPattern')
class YellowsPattern(Monster):
    before: Var[int] = Var(int, default=0)
    _killer = RESOLVE_ENTITY(EVENT.killer_id)
    _exact = COUNT(HistorySelector(EntityDamagedResult, target=_killer) & (HistoryAttrValue('killed') == True)   # noqa: E712
                   & (HistoryAttrValue('excess_damage') == 0))
    on_monster_killed = on_event(
        MonsterKilledResult,
        condition=EVENT.matches(EXISTS(SELF & BOARD), COUNT(EVENT.select('monster') & (_CAND('id') == SELF.id)) == 0, _yours('monster'), EXISTS(_killer & ALL_MONSTERS)),
        effect=(
            SetVar(var=before, value=_exact)
            >> Cast(card=GENERATE_CARD("Quick Draw"), controller=YOU, effect_target=_killer)
            >> Check(_exact == before).to((SELF & BOARD).silence())
        ),
    )


# the Specimens, the first keyword on each, and the shared number that says you've had it this game
_SPECIMENS = {"Clay Specimen": HASTE, "Paper Specimen": DODGE, "Patchwork Specimen": CANDY, "Mechanic Specimen": ARMOR,
              "Organic Specimen": TAUNT, "Polygonal Specimen": DARKSPAWN}
_had = lambda name: W.SharedValue(YOU, "had " + name.split()[0].lower())


def _each_specimen(step):
    out = NO_EFFECT
    for name, k in _SPECIMENS.items():
        out = step(name, k) if out is NO_EFFECT else out >> step(name, k)
    return out


_gifts = lambda m: _each_specimen(lambda name, k: Check(EXISTS(DUSTPILE & (TEMPLATE_NAME == name))).to(
    m.set_status(DODGE, value=GREATEST(1, m.status(DODGE))) if k is DODGE else m.add_keyword(k)))
_note = lambda cards: _each_specimen(lambda name, k: Check(EXISTS(cards & (TEMPLATE_NAME == name))).to(
    W.SetShared(player=YOU, name="had " + name.split()[0].lower(), value=1)))


def _left():
    out = None
    for name in _SPECIMENS:
        one = CARD_BY_NAME(name) & (_had(name) == 0)
        out = one if out is None else out | one
    return out


@port('Afterlife')
class Afterlife(Artifact):
    _it = RESOLVE_ENTITY(EVENT.monster_id)
    _any = None
    for _n in _SPECIMENS:
        _any = (TEMPLATE_NAME == _n) if _any is None else (_any | (TEMPLATE_NAME == _n))
    on_specimen = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU), EXISTS(EVENT.select('monster') & _any)),
        effect=_note(EVENT.select('monster')) >> Check(EXISTS(W.CreatorSelector(_it) & IS_MONSTER & (TEMPLATE_NAME == "AFTERLIFE Flowey"))).to(
            _gifts(_it) >> Check(EVENT.is_played == False).to((_it & BOARD).trigger_ability(MAGIC))),   # noqa: E712
    )
    on_flowey = on_event(
        MonsterSummonedResult,
        condition=EVENT.matches(EXISTS(RESOLVE_ENTITY(EVENT.player_id) & YOU), EVENT.is_played == False,   # noqa: E712
                               
                                EXISTS(EVENT.select('monster') & (TEMPLATE_NAME == "AFTERLIFE Flowey"))),
        effect=(_it & BOARD).trigger_ability(MAGIC),
    )


@port('AfterlifeFlowey')
class AfterlifeFlowey(Monster):
    now: Var[Card] = Var(Card)
    turned: Var[int] = Var(int, default=0)
    magic = YOU.add_artifact(ARTIFACT_BY_NAME("AFTERLIFE")) >> Check(EXISTS(SELF & BOARD)).to(
        SetVar(var=now, value=SELF)
        >> Check(EXISTS(_left())).to(YOU.choose(_left() >> GENERATE_CARD()).to(
            SetVar(var=now, value=CHOICE_SELECTED) >> SELF.turn_into(now) >> _note(now) >> SetVar(var=turned, value=1)))
        >> Check(_active(YOU.artifact("AFTERLIFE"))).to(
            _gifts(now) >> Check(turned == 1).to((now & BOARD).trigger_ability(MAGIC)))
    )


@port('Skateboard')
class Skateboard(Monster):   # ("move to slot N", counted from 1, has a block; moving to the board by position doesn't)
    free: Var[Card] = Var(Card)
    turn_end = Check(EXISTS(SELF & BOARD)).to(
        SetVar(var=free, value=(ALLY_SLOTS & EMPTY_SLOT & ((AttrValue('pos') == SELF.pos - 1) | (AttrValue('pos') == SELF.pos + 1))) >> RANDOM(1))
        >> Check(EXISTS(free)).to(W.MoveSlot(target=SELF, slot=(free.pos + 1) - 1))
    )


_BATCH5 = ('Skateboard', 'FluffyTail', 'Enchantery', 'Sun', 'Rain', 'SwordRoute', 'ShadowMantle', 'Splat', 'TheAngelsHeaven', 'TheSOUL', 'Virus2',
           'SteamworksClock', 'RefuseToDie', 'SavePoint', 'BecomeAHero', 'TheShadowMantle', 'TheBadGuy', 'GalleryLancer',
           'YellowsPattern', 'Afterlife', 'AfterlifeFlowey')


KEEP = {
    'Skateboard': ('turn_start',), 'FluffyTail': ('turn_end',), 'Enchantery': ('turn_end',), 'Sun': ('turn_end',), 'Rain': ('turn_end',),
    'ShadowMantle': ('targets', 'game_start'), 'Splat': ('targets',), 'Virus2': ('dust',), 'SteamworksClock': ('bullseye',),
    'SavePoint': ('game_start', 'magic'), 'TheShadowMantle': ('shock',), 'TheBadGuy': ('spade', 'turn_end'), 'GalleryLancer': ('game_start',),
    'GalleryHymn': ('magic',),'MadDummy': ('iter_modifiers',), 'EchoFish': ('targets',), 'Seam': ('magic',), 'Freedom': ('turn_start',),
        'TheHeroine': ('magic',), 'Ralsei': ('game_start',), 'KillerCook': ('dust',), 'WaterfallSign': ('dust',),
        'EvilPlan': (), 'Hermit': ('need',), 'Science': ('game_start', 'turn_start', 'generated_card'),
        'UltimateFusion': ('turn_start', 'turn_end', '_thrashing_parts')}


_INFO = ('name', 'rarity', 'initial_counter', 'quest_goal', 'definition_id', 'content_id')


# Where each ported card was checked: a port only stands in for that same card. rashidsh's engine without the
# live-game patch (cards_live.py, the user's Deltacards pull request) has older versions of some of these, which
# keep their own conversion. A name ending in _ is a prefix (Boss Mode's custom content modules).
ORIGIN = {
    **{k: '_deltacards_custom_content_' for k in ('GalleryArmoredUndyne', 'GalleryHymn', 'GalleryLongLegTem', 'GalleryVendy', *_BATCH5)},
    'MadDummy': 'deltacards.content.cards.expansions.base.legendary',
    'Sousborg': 'deltacards.content.cards.cards_live',
    'CoolBone': 'deltacards.content.cards.expansions.base.rare',
    'Seam': 'deltacards.content.cards.cards_live',
    'SpikeBand': 'deltacards.content.artifacts.common',
    'Piranhas': 'deltacards.content.cards.expansions.base.epic',
    'BlowingRabbick': 'deltacards.content.cards.expansions.deltarune.common',
    'Freedom': 'deltacards.content.artifacts.token',
    'LancerProphecy': 'deltacards.content.cards.cards_live',
    'UltimateFusion': 'deltacards.content.artifacts.legendary',
    'Collection': 'deltacards.content.artifacts.legendary',
    'GersonsHammer': 'deltacards.content.cards.cards_live',
    'TheHeroine': 'deltacards.content.cards.tribes.royal_guards',
    'Ralsei': 'deltacards.content.cards.cards_live',
    'KillerCook': 'deltacards.content.cards.expansions.base.legendary',
    'OverlordMigosp': 'deltacards.content.cards.expansions.base.common',
    'WaterfallSign': 'deltacards.content.cards.expansions.base.common',
    'RaincoatSpider': 'deltacards.content.cards.expansions.uty.all',
    'Axis': 'deltacards.content.cards.expansions.uty.all',
    'Hermit': 'deltacards.content.cards.cards_live',
    'SilverWatch': 'deltacards.content.artifacts.common',
    'EvilPlan': 'deltacards.content.artifacts.common',
    'Science': 'deltacards.content.artifacts.legendary',
    'DarkFountain': 'deltacards.content.artifacts.legendary',
    'GoldWidow': 'deltacards.content.artifacts.legendary',
    'RootsProphecy': 'deltacards.content.cards.cards_live',
    'TheDragon': 'deltacards.content.cards.cards_live',
    'TheFinalTragedy': 'deltacards.content.cards.cards_live',
    'PhotoShoot': 'deltacards.content.cards.cards_live',  # (upstream rewrote it in plain DSL: no port needed there)
    'Preservation': 'deltacards.content.artifacts.common',
    'EchoFish': 'deltacards.content.cards.expansions.base.rare',
    'TemmieStatue': 'deltacards.content.cards.expansions.base.rare',
    'BladeProphecy': 'deltacards.content.artifacts.quests',
    'CrossBomb': 'deltacards.content.cards.expansions.base.common',
    'RudeBuster': 'deltacards.content.cards.expansions.deltarune.token',
    'SansBomb': '_deltacards_custom_content_',
    'SansFireTrap': '_deltacards_custom_content_',
    'SansGFollower3': '_deltacards_custom_content_',
    'SansBigBob': '_deltacards_custom_content_',
    'SansTheHeroine': '_deltacards_custom_content_',
}



# The source each port was checked against (a hash of the original class, comments and spacing ignored).
# A port stands in for a card only while the card's code is exactly that; when Deltacards changes the card,
# the port stops applying and the export lists the card as "not converted" until it's ported again.
SOURCE = {
    'EchoFish': {'e81c0f53ef7d'},  # Mid Season 125 / PR #12
    'TemmieStatue': {'48e17d0950ea'},  # Mid Season 125 / PR #12
    'BladeProphecy': {'7c97b5e9cbf8'},  # Mid Season 125 / PR #12
    'CrossBomb': {'68a0af29f9c1'},  # Mid Season 125 / PR #12
    'RudeBuster': {'fa8aab7f3dc9'},  # Mid Season 125 / PR #12
    'MadDummy': {'4e28e84eecf1'},  # Mid Season 125 version (Deltacards PR #12)
    'Sousborg': {'c8bd5b364340'},
    'CoolBone': {'e9a59dce9527'},
    'Seam': {'4a4d14944d17'},
    'SpikeBand': {'bd5b9b9d7dc0'},
    'Piranhas': {'66a4f65568c0'},
    'BlowingRabbick': {'398df2a3c77d'},
    'Freedom': {'5ba8160c4a59'},
    'LancerProphecy': {'cefe33aeee24'},
    'UltimateFusion': {'c4000ed31f3f', '2a6b878336ee'},  # + the TOKEN rarity fix (same code)
    'Collection': {'4d10efd08f02'},
    'GersonsHammer': {'d3131fcd6a9a'},
    'TheHeroine': {'408174208fb2'},
    'Ralsei': {'ba2d6bbd66df'},  # Mid Season 125 version (Deltacards PR #12)
    'KillerCook': {'eb3a865b46eb'},
    'OverlordMigosp': {'6cf775d54d8f'},  # Mid Season 125 version (Deltacards PR #12)
    'WaterfallSign': {'25197c7f7569'},
    'RaincoatSpider': {'fd38af7b7fbb'},
    'Axis': {'594b026cee49'},
    'Hermit': {'8ab7d4afdc19'},  # Mid Season 125 version (Deltacards PR #12)
    'SilverWatch': {'7d7580c16112'},
    'EvilPlan': {'723b01606a53'},
    'Science': {'3ec9314a5522'},
    'DarkFountain': {'ffcd6ffda29c'},
    'GoldWidow': {'c70c3a041989'},  # Mid Season 125 version (Deltacards PR #12)
    'RootsProphecy': {'1e244567371a'},  # Mid Season 125 version (Deltacards PR #12)
    'TheDragon': {'1b62b84297b9'},  # Mid Season 125 version (Deltacards PR #12)
    'TheFinalTragedy': {'8d214eebe4fc'},
    'PhotoShoot': {'797be1c567e6'},
    'Preservation': {'403248b4c4fd'},
}


def source_hash(cls):
    import inspect, hashlib, re
    try:
        s = inspect.getsource(cls)
    except (OSError, TypeError):
        return None
    s = re.sub(r'#[^\n]*', '', s)
    return hashlib.sha1(re.sub(r'\s+', ' ', s).strip().encode()).hexdigest()[:12]


def applies(cls):
    """Is there a port for this engine class (the same card the port was checked against)?"""
    o = ORIGIN.get(cls.__name__)
    if cls.__name__ not in PORTS or o is None:
        return False
    m = cls.__module__
    if o.startswith('_'):  # Boss Mode's own custom content: matched by module
        return o.endswith('_') and m.startswith(o)
    return source_hash(cls) in SOURCE.get(cls.__name__, ())


def install(catalog):
    """Copy what each port keeps from the original (its own DSL parts, name, counter...), once."""
    for name, cls in PORTS.items():
        o = _orig(catalog, name)
        if o is None or not applies(o) or getattr(cls, '_wz_installed', False):
            continue
        for a in KEEP.get(name, ()) + _INFO:
            if a in o.__dict__ and a not in cls.__dict__:
                setattr(cls, a, o.__dict__[a])
        cls._wz_port = True
        cls._wz_installed = True

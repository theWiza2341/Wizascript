"""
Gallery boss: cards from the Wizascript Card Gallery, made into working Deltacards content.

Each card here is a player's gallery card (their name, stats, art and text), implemented by Claude
from the text. GALLERY maps "<post>:<part>" (the gallery's ids) to the content id below; NOTES says
where an effect had to be read one way or simplified. build.py turns this into pool.json (the
registry of what's built) with each card's fingerprint. Docs: claude/boss-gallery.md.

Art: CustomImage("art/<post>-<n>.png") is fetched from the gallery branch when the fight starts.
"""
import json as _json
import re as _re
from deltacards.dsl.api import *
from deltacards.engine.modifiers import IntModifier, ModKind, StatLayer
from deltacards.model.snapshots import MonsterSnapshot

G = 7_100_000          # content ids: G + n (cards), enchantments by name
Z = "​"           # zero-width marker for a second card with the same name (stripped on the page)

# ---------------------------------------------------------------- ids (stable: never reuse a number)
# Retired (their gallery posts were deleted, 2026-12-14): 26 Rainy Kid, 27 Pusher Flower, 28 Wireframe Queen, 30 Super Nubert, 31 Justice Axe, 32 Bouncing Shell, 33 Hacker, 35 Pixel Friend, 38 Horse Ralsei, 39 MTT Chainsaw, 44 Micro Castle. Never reuse these numbers.
IDS = {
    # key        id        name
    "10f:0": (G + 1, "Garden Fox"),
    "10e:0": (G + 2, "Netskie"),
    "10j:0": (G + 3, "Fortune Catti"),
    "10k:1": (G + 4, "Honey Cooler"),
    "10k:2": (G + 5, "Honeybear"),
    "11o:0": (G + 6, "Aqua's Danmaku"),
    "11o:1": (G + 7, "Aqua Kris"),
    "11z:0": (G + 8, "Shop Rouxls"),
    "11z:1": (G + 9, "Dainty Scarf"),
    "11z:2": (G + 10, "Brave Axe"),
    "120:0": (G + 11, "Coder Dog"),
    "126:0": (G + 12, "Virus"),
    "127:0": (G + 13, "Handsome Lancer"),
    "136:0": (G + 14, "Old Man"),
    "135:0": (G + 15, "Kangarufus"),
    "134:0": (G + 16, "Bubble Lad"),
    "131:0": (G + 17, "Mr. Cursor"),
    "130:0": (G + 18, "Kanako"),
    "12z:0": (G + 19, "Color Switch"),
    "12x:0": (G + 20, "Furnace"),
    "12w:0": (G + 21, "Sound of Justice"),
    "132:0": (G + 22, "Steamworks Clock"),
    "13b:0": (G + 23, "Undyne's House"),
    "13b:1": (G + 24, "Burning House"),
    "15a:0": (G + 25, "Dog Statue"),
    "169:0": (G + 29, "Farmer Shi"),
    "16g:0": (G + 34, "Broken Axis"),
    "16n:0": (G + 36, "Tree Graffiti"),
    "16p:0": (G + 37, "Giant Hand"),
    "17g:0": (G + 40, "Singer Pink"),
    "17g:1": (G + 41, "Cheering Dummy"),
    "16x:0": (G + 42, "Red"),
    "16x:1": (G + 43, "Sawblade"),
    "16z:0": (G + 45, "Shambling Miner"),
    "170:0": (G + 46, "Twirl Flower"),
    "171:0": (G + 47, "Chef Ralsei"),
    "17r:0": (G + 48, "Prophecy Panel"),
    "10m:0": (G + 49, "Jail Handcuff"),
    "10n:0": (G + 50, "Castle Poster"),
    "10o:0": (G + 51, "Zenith Wing"),
    "12l:0": (G + 52, "Virus" + Z),
    "14n:0": (G + 53, "The Light"),
    "15h:0": (G + 54, "Tri"),
    "15h:1": (G + 55, "Hec"),
    "15h:2": (G + 56, "Ta"),
    "15h:3": (G + 57, "Trihecta"),
    "16w:0": (G + 58, "Cactony"),
    # batch 2
    "148:1": (G + 59, "Save Point"),
    "17n:1": (G + 60, "Lancer" + Z),
    "17n:2": (G + 61, "Splat"),
    "10p:0": (G + 62, "Signery"),
    "11y:0": (G + 63, "Weather Duo"),
    "12d:1": (G + 64, "Shadow Mantle"),
    "12d:2": (G + 65, "Pixel Friend" + Z),
    "12f:1": (G + 66, "The soul"),
    "16l:2": (G + 67, "Mantle Holder"),
    "16l:3": (G + 68, "Friendling"),
    # batch 3 (2026-12-14)
    "17v:0": (G + 77, "Ferroll"),
    "17w:0": (G + 78, "Yelloriel"),
    "17z:0": (G + 79, "Agile Water"),
    "185:0": (G + 80, "Aqua's Pattern"),
    "185:1": (G + 81, "Seth's Pattern"),
    "185:2": (G + 82, "Yellow's Pattern"),
    "18k:0": (G + 83, "Skateboard"),
    "18x:0": (G + 84, "Pain Scale"),
}
# Artifacts (quests too): same number range as the cards, never reused.
ARTIFACTS = {
    "177:0": (G + 69, "Rainbow Petal"),
    "148:0": (G + 70, "Refuse to Die"),
    "17n:0": (G + 71, "The Bad Guy"),
    "12d:0": (G + 72, "Sword Route"),
    "12f:0": (G + 73, "THE ANGEL'S HEAVEN"),
    "12k:0": (G + 74, "The SOUL"),
    "16l:0": (G + 75, "Become a HERO"),
    "16l:1": (G + 76, "The Shadow Mantle"),
}
# Card -> the quest it starts (the boss's deck swap adds these itself; game_start does it otherwise).
QUESTS = {"148:1": "148:0", "17n:1": "17n:0", "12d:1": "12d:0", "12f:1": "12f:0", "16l:2": "16l:0"}
# Enchantments that came with a tagged card's post (built so the card works).
ENCHANTMENTS = {"10e:1": "gallery-fluffy-tail", "10k:0": "gallery-honey", "10p:1": "gallery-enchantery",
                "11y:1": "gallery-sun", "11y:2": "gallery-rain"}
NOTES = {
    "10f:0": "\"a non-DT monster\" = a random non-DT, non-token monster from the whole card list.",
    "10e:1": "The monster on its slot turns into a copy of each non-Charge, non-DT monster played (by either player), keeping its own current ATK/HP.",
    "120:0": "Dream and Arcane Codes are cast by the card, like any card that casts a spell (choices random).",
    "136:0": "+1/+3/+2 read as cost/ATK/HP (UC's 3-number order). \"Its adjacent monsters\" = the cards next to it in hand.",
    "134:0": "Healing beyond full HP becomes +HP (max HP) on this.",
    "130:0": "Each non-DT monster in hand becomes a Golden Mirror holding it (released by Golden Mirror's own effect).",
    "12z:0": "Left side: the new Color Switch is summoned to the leftmost empty slot and its Magic runs again (by its own position).",
    "13b:0": "Erases 5 random cards from your dustpile; needs at least 5.",
    "13b:1": "Erases 5 random cards from your dustpile; needs at least 5.",
    "169:0": "Unique = different cards (by name).",
    "16n:0": "Checked after it attacks or takes DMG (that's when Transparency goes).",
    "16x:1": "\"Deal 2 DMG\" (left side) hits a random enemy monster, or the enemy if there's none.",
    "171:0": "\"The target\" = the target of the spell you cast.",
    "17r:0": "Uses the G you have at your turn end. Left: Haste, right: Taunt (Switch is by position).",
    "15h:0": "\"Have\" = on your board or in your hand; one of each is Erased.",
    "15h:1": "\"Have\" = on your board or in your hand; one of each is Erased.",
    "15h:2": "\"Have\" = on your board or in your hand; one of each is Erased.",
    "14n:0": "\"The copy\" = the Loop copy the chosen monster makes; at your next turn end it's replaced with an exact copy at -2 cost (min 1).",
    "12l:0": "Fatigue DMG = your next fatigue amount (it counts up like drawing from an empty deck).",
    "16p:0": "\"2 cards in your hand\" = 2 random monsters in your hand.",
    "148:1": "Its Delay is set when it's played and runs at that turn's end.",
    "148:0": "A DT monster dying at the goal gives no reward; the quest waits at the goal for a non-DT one.",
    "17n:2": "Excess = DMG past the adjacent monsters' HP, added up.",
    "10p:1": "Turns active = its owner's turn ends. Moving it makes a new one (count starts again).",
    "11y:0": "Left side = your 2 left slots, right side = your 2 right slots (existing enchantments replaced).",
    "12d:0": "One-time reward (the text doesn't say it resets).",
    "12f:0": "\"Every monster wherever they are\" = your monsters on the board, in hand and in the deck.",
    "12k:0": "The upgraded SOUL is the artifact Frisk gives for that soul (Worn Dagger, Tough Glove, Empty Gun, Burnt Pan, Toy Knife, Ballet Shoes, Torn Notebook). While The SOUL is active, your SOUL itself does nothing. A cost of 0 is even.",
    "16l:1": "Counters are lost after the draw; with an empty deck nothing is buffed.",
    "16l:3": "Draws the top non-Friendling card of your deck.",
    "17v:0": "Works while it's in your hand, for every monster you summon (played or by an effect).",
    "17w:0": "\"Gains HP\" is a +HP buff, equal to the excess DMG that killed the ally.",
    "17z:0": "Hands all its Dodge to a random other ally (it loses it); with no other ally it keeps it.",
    "185:0": "The cheapest such spell (random if tied); the copy picks a random target if it needs one.",
    "185:1": "Program (1): if you have 1 G, spend it to do the effect once more.",
    "185:2": "Only when the killer is a monster. Not Silenced when Quick Draw kills it exactly (its Bullseye).",
    "18k:0": "Switch by position, like the other Switch cards (left: +1 HP, right: +1 ATK).",
    "18x:0": "Each hit on its own. The 3-DMG bonus applies even if the hit kills it.",
}

# ---------------------------------------------------------------- text: gallery wording -> UC markup
try:
    _UC_IDS = {c['name'].lower(): c['id'] for c in _json.load(open('/dc/AllCards.json'))}
except Exception:  # noqa: BLE001 (tests without the card list)
    _UC_IDS = {}
_OUR_IDS = {}
for _cid, _n in IDS.values():
    _OUR_IDS.setdefault(_n.replace(Z, '').lower(), _cid)        # first card with a name wins
_OUR_ARTIFACTS = {name.lower(): aid for aid, name in ARTIFACTS.values()}
_KW = ["Turn start", "Turn end", "Magic", "Dust", "Taunt", "Haste", "Charge", "Armor", "Dodge", "Turbo",
       "Support", "Shock", "Bullseye", "Delay", "Loop", "Darkspawn", "Candy", "Transparency", "Paralyze",
       "Silenced", "Silence", "Erase", "Generated", "Need", "Wanted", "Program", "Switch", "Catch", "Release",
       "Fatigue"]
_KW_RE = _re.compile(r"\b(" + "|".join(_re.escape(k) for k in sorted(_KW, key=len, reverse=True)) + r")\b")


def _card_ref(m, post=None):
    name = m.group(1).strip().rstrip('.')
    plural = False
    # a card from the same gallery post first (its own token), then ours, then UC's
    local = {n.replace(Z, '').lower(): cid for k, (cid, n) in IDS.items() if post and k.split(':')[0] == post}
    look = lambda n: local.get(n) or _OUR_IDS.get(n) or _UC_IDS.get(n)
    cid = look(name.lower())
    if cid is None and name.lower().endswith('s'):
        cid = look(name[:-1].lower())
        plural = cid is not None
    if cid is None and name.lower() == "dainty scard":
        cid = _OUR_IDS.get("dainty scarf")
    if cid is None and name.lower().startswith("thrashing machine"):
        cid, plural = _UC_IDS.get("thrashing m"), name.lower().endswith('s')
    return "{{CARD:%d|%d}}" % (cid, 2 if plural else 1) if cid else name


def _emphasis(m):
    aid = _OUR_ARTIFACTS.get(m.group(1).strip().lower())
    return "\0{{ARTIFACT:%d}}\0" % aid if aid else m.group(1)


def uc(text, post=None):
    """The author's text in UC markup: keywords, card references, stats, DMG/ATK/HP/G."""
    t = text.replace("\n", " ").replace("[[", "").replace("]]", "")
    t = _re.sub(r"\{([^{}]+)\}", lambda m: "\0" + _card_ref(m, post) + "\0", t)    # {Card}
    t = _re.sub(r"_([^_\0]+)_", _emphasis, t)                               # author emphasis / artifacts
    parts = t.split("\0")
    for i in range(0, len(parts), 2):                                      # not inside {{CARD:…}}
        s = parts[i]
        s = _re.sub(r"([+-]\d+)/([+-]\d+)/([+-]\d+)", r"{{STATS:\1|\2|\3}}", s)
        s = _re.sub(r"(?<![\w/])(\d+)/(\d+)(?![\w/])", r"{{STATS:\1|\2}}", s)
        s = _re.sub(r"([+-]\d+)/([+-]\d+)", r"{{STATS:\1|\2}}", s)
        s = _KW_RE.sub(lambda m: "{{KW:%s}}" % m.group(1).upper().replace(" ", "_"), s)
        s = _re.sub(r"\bKR\b", "{{KR}}", s)
        s = _re.sub(r"\bDMG\b", "{{DMG}}", s)
        s = _re.sub(r"\bATK\b", "{{ATK}}", s)
        s = _re.sub(r"\bHP\b", "{{HP}}", s)
        s = _re.sub(r"(\d+)\+? ?G\b", lambda m: m.group(0).replace("G", "{{GOLD}}"), s)
        s = _re.sub(r"\bcost\b", "{{COST}}", s)
        s = s.replace("{{KW:SILENCED}}", "{{KW:SILENCE}}d")
        parts[i] = s
    return "".join(parts).strip()


def _rar(r):
    exp_name, _, rar_name = str(r or "BASE_COMMON").partition("_")
    exp = {"BASE": Expansion.BASE, "DELTARUNE": Expansion.DELTARUNE, "UTY": Expansion.UTY}.get(exp_name, Expansion.BASE)
    rar = {"BASE": CardRarity.BASE, "COMMON": CardRarity.COMMON, "RARE": CardRarity.RARE, "EPIC": CardRarity.EPIC,
           "LEGENDARY": CardRarity.LEGENDARY, "DETERMINATION": CardRarity.DETERMINATION,
           "TOKEN": CardRarity.TOKEN}.get(rar_name, CardRarity.COMMON)
    return rar, exp


def gcard(key, *, cost, text, rarity, attack=None, hp=None, keywords=None, statuses=None, tribes=None, soul_id=None):
    """@card for a gallery card: id/name from IDS, art from the gallery, text in UC markup."""
    cid, name = IDS[key]
    post, n = key.split(":")
    rar, exp = _rar(rarity)
    kw = dict(name=name, description=uc(text, post), rarity=rar, expansion=exp, cost=cost,
              image=CustomImage(f"art/{post}-{n}.png"))
    if attack is not None:
        kw.update(attack=attack, hp=hp)
    if keywords is not None:
        kw['keywords'] = keywords
    if statuses:
        kw['statuses'] = statuses
    if tribes:
        kw['tribes'] = tribes
    if soul_id:
        kw['soul_id'] = soul_id
    return card(cid, **kw)


def _id(key):
    return IDS[key][0]


def _name(key):
    return IDS[key][1]


# ================================================================== the cards

@gcard("10f:0", cost=3, attack=2, hp=3, rarity="DELTARUNE_COMMON",
       text="Magic: Turn into a copy of a non-DT monster with this monster's stats.")
class GardenFox(Monster):
    keep_atk: Var[int] = Var(int)
    keep_hp: Var[int] = Var(int)
    new: Var[Card] = Var(Card)
    magic = (
        SetVar(var=keep_atk, value=SELF.attack)
        >> SetVar(var=keep_hp, value=SELF.hp)
        >> SetVar(var=new, value=(CARD_LIBRARY & IS_MONSTER & NON_DT & NON_TOKEN & (TEMPLATE_ID != SELF.template_id)) >> RANDOM(1) >> GENERATE_CARD())
        >> SELF.turn_into(new)
        >> new.set_stats(attack=keep_atk, hp=keep_hp)
    )


@enchantment('gallery-fluffy-tail', name="Fluffy $$$$ing Tail",
             description=uc("After a non-Charge non-DT monster is played, turn the monster on this slot into a copy of it with this monster's current stats. Turn end: If this slot is empty, this effect expires."),
             image=CustomImage("art/10e-1.png"))
class FluffyTail(Enchantment):
    new: Var[Card] = Var(Card)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if not res.is_played or res.monster.slot_id == self.slot_id:
            return None
        played = game.entity(res.monster_id)
        slot = game.entity(self.slot_id)
        mine = game.entity(slot.monster_id) if getattr(slot, 'monster_id', None) is not None else None
        if mine is None or played is None or mine is played:
            return None
        if CardKeyword.CHARGE in getattr(played, 'keywords', ()) or played.template.rarity is CardRarity.DETERMINATION:
            return None
        atk, hp = mine.attack, mine.hp
        return (
            SetVar(var=FluffyTail.new, value=RESOLVE_ENTITY(played.id) >> AS_TEMPLATES() >> GENERATE_CARD())
            >> RESOLVE_ENTITY(mine.id).turn_into(FluffyTail.new)
            >> FluffyTail.new.set_stats(attack=atk, hp=hp)
        )

    turn_end = Check(COUNT(THIS_SLOT_MONSTER) == 0).to(SELF.expire_enchantment())


@gcard("10e:0", cost=8, attack=6, hp=8, rarity="DELTARUNE_EPIC",
       text="Magic: Enchant this slot with _Fluffy $$$$ing Tail_.")
class Netskie(Monster):
    magic = SLOT_OF(SELF).enchant(ENCHANTMENT_BY_NAME("Fluffy $$$$ing Tail"))


@gcard("10j:0", cost=3, attack=3, hp=2, rarity="DELTARUNE_RARE",
       text="Magic: Look at the top 3 cards of your deck and choose one. Erase it to draw 2 cards.")
class FortuneCatti(Monster):
    magic = YOU.choose(DECK.top(3)).to(
        CHOICE_SELECTED.erase() >> (YOU.draw_next() * 2)
    )


@enchantment('gallery-honey', name="Honey",
             description=uc("After the monster on this slot attacks, if it is damaged, heal 2 HP to it and this effect expires."))
class Honey(Enchantment):
    @on_event(AttackResolvedResult)
    def on_attack_resolved(self, res, game, **kwargs):
        if res.attacker.slot_id != self.slot_id:
            return None
        attacker = game.entity(res.attacker_id)
        if not isinstance(attacker, Monster) or attacker.zone is not CardZone.BOARD or attacker.hp_missing <= 0:
            return None
        return attacker.actions.heal(2) >> SELF.expire_enchantment()


@gcard("10k:1", cost=3, attack=3, hp=3, rarity="UTY_COMMON",
       text="Magic: Enchant all ally slots with _Honey_.")
class HoneyCooler(Monster):
    magic = ALLY_SLOTS.enchant(ENCHANTMENT_BY_NAME("Honey"))


@gcard("10k:2", cost=4, attack=3, hp=5, rarity="UTY_RARE",
       text="Support: Enchant the attacker's slot with _Honey_.")
class Honeybear(Monster):
    support = SLOT_OF(ATTACKER).enchant(ENCHANTMENT_BY_NAME("Honey"))


@gcard("11o:0", cost=4, attack=4, hp=4, rarity="DELTARUNE_RARE", statuses={LOOP: 1},
       text="Loop (1). Magic: Deal 1 DMG to all enemies.")
class AquasDanmaku(Monster):
    magic = ENEMIES.hit(1)


@gcard("11o:1", cost=4, attack=5, hp=4, rarity="DELTARUNE_EPIC",
       text="Turn start: Add a {Knife} to your hand.")
class AquaKris(Monster):
    turn_start = GENERATE_CARD("Knife").to_hand()


@gcard("11z:1", cost=1, rarity="DELTARUNE_TOKEN", text="Give a monster in your hand +3 HP.")
class DaintyScarf(Spell):
    magic = YOU.choose(HAND & IS_MONSTER).to(CHOICE_SELECTED.buff(hp=+3))


@gcard("11z:2", cost=1, rarity="DELTARUNE_TOKEN", text="Give a monster in your hand +2 ATK.")
class BraveAxe(Spell):
    magic = YOU.choose(HAND & IS_MONSTER).to(CHOICE_SELECTED.buff(attack=+2))


@gcard("11z:0", cost=8, attack=6, hp=9, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Add a {Jar of Worms} to your hand. Turn end: Switch: Add a [[{Dainty Scarf}]] or [[{Brave Axe}]] to your hand.")
class ShopRouxls(Monster):
    magic = GENERATE_CARD("Jar of Worms").to_hand()
    turn_end = Switch(
        left=GENERATE_CARD(_name("11z:1")).to_hand(),
        right=GENERATE_CARD(_name("11z:2")).to_hand(),
    )


@gcard("120:0", cost=3, attack=3, hp=3, rarity="UTY_EPIC", tribes=[Tribe.DOG],
       text="Magic: Choose a card in your hand. Cast {Dream} on it, then cast {Arcane Codes}.")
class CoderDog(Monster):
    magic = YOU.choose(HAND).to(
        Cast(card=GENERATE_CARD("Dream"), controller=YOU, effect_target=CHOICE_SELECTED)
        >> Cast(card=GENERATE_CARD("Arcane Codes"), controller=YOU)
    )


@gcard("126:0", cost=3, attack=2, hp=2, rarity="DELTARUNE_EPIC", keywords=KR,
       text="KR. After a monster dies, summon a _Silenced_ {Virus}.")
class Virus(Monster):
    spawn: Var[Card] = Var(Card)

    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.monster_id == self.id:
            return None
        return (
            SetVar(var=Virus.spawn, value=CARD_BY_NAME(_name("126:0")) >> GENERATE_CARD())
            >> Virus.spawn.summon()
            >> Virus.spawn.silence()
        )


@gcard("127:0", cost=8, attack=5, hp=6, rarity="DELTARUNE_EPIC",
       text="Magic: Switch: [[Summon two {Thrashing Machines} with 2/2]] or [[one with 4/4 and Taunt]].")
class HandsomeLancer(Monster):
    _one: Var[Card] = Var(Card)
    magic = Switch(
        left=(GENERATE_CARD("Thrashing Machine").summon(attack=2, hp=2) * 2),
        right=(
            SetVar(var=_one, value=GENERATE_CARD("Thrashing Machine"))
            >> _one.summon(attack=4, hp=4)
            >> _one.add_keyword(TAUNT)
        ),
    )


@gcard("136:0", cost=4, attack=2, hp=4, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Give a monster in your hand +2 cost. Delay: Give its adjacent monsters +1/+3/+2.")
class OldMan(Monster):
    chosen: StateVar[int] = StateVar(default=0)
    magic = YOU.choose(HAND & IS_MONSTER).to(
        CHOICE_SELECTED.buff(cost=+2)
        >> SetEntityState(state_var=chosen, value=CHOICE_SELECTED.id)
        >> SELF.schedule_delay_effect()
    )
    delay = Check(chosen != 0).to(Check(RESOLVE_ENTITY(chosen) & HAND).to(
        (ADJACENT_IN_HAND(RESOLVE_ENTITY(chosen)) & IS_MONSTER).buff(cost=+1, attack=+3, hp=+2)
    ))


@gcard("135:0", cost=4, attack=5, hp=5, rarity="UTY_COMMON",
       text="Magic: Steal 2 G from the opponent. Delay: Your opponent earns 4 G.")
class Kangarufus(Monster):
    stolen: Var[int] = Var(int)
    magic = (
        SetVar(var=stolen, value=LEAST(2, OPPONENT.gold))
        >> OPPONENT.spend_gold(stolen, allow_partial=True)
        >> YOU.earn_gold(stolen)
        >> SELF.schedule_delay_effect()
    )
    delay = OPPONENT.earn_gold(4)


@gcard("134:0", cost=4, attack=4, hp=1, rarity="UTY_RARE", keywords=CANDY,
       text="Candy. Excess healing to this is converted to HP buffs.")
class BubbleLad(Monster):
    # Heals are capped at missing HP by the engine; the heal hook below (end of file) sees the
    # amount asked for and turns the part beyond full HP into +HP.
    pass


@gcard("131:0", cost=6, attack=3, hp=4, rarity="UTY_COMMON", statuses={DODGE: 4},
       text="Dodge (4). Whenever you draw a card, lose 1 Dodge.")
class MrCursor(Monster):
    @on_event(CardDrawnResult)
    def on_card_drawn(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id:
            return None
        return SELF.set_status(DODGE, value=GREATEST(0, SELF.status(DODGE) - 1))


@gcard("130:0", cost=12, attack=4, hp=4, rarity="UTY_EPIC",
       text="Magic: Turn all non-DT monsters in your hand into {Golden Mirrors} that Catch them.")
class Kanako(Monster):
    mirror: Var[Card] = Var(Card)
    each: Var[Card] = Var(Card)
    magic = ForEach(
        HAND & IS_MONSTER & NON_DT,
        var=each,
        effect=(
            SetVar(var=mirror, value=GENERATE_CARD("Golden Mirror"))
            >> mirror.to_hand()
            >> mirror.catch(each)
        ),
    )


@gcard("12z:0", cost=5, attack=4, hp=3, rarity="BASE_RARE",
       text="Magic: Switch: [[Summon a {Color Switch} and trigger its Magic]] or [[give -2/-1 to all ally monsters]].")
class ColorSwitch(Monster):
    _new: Var[Card] = Var(Card)
    magic = Switch(
        left=(
            SetVar(var=_new, value=CARD_BY_NAME(_name("12z:0")) >> GENERATE_CARD())
            >> _new.summon()
            >> _new.trigger_ability(Ability.MAGIC)
        ),
        right=ALLY_MONSTERS.buff(attack=-2, hp=-1),
    )


@gcard("12x:0", cost=6, attack=4, hp=7, rarity="UTY_EPIC",
       text="Whenever you summon a monster adjacent to this, kill it and gain +1 base ATK. Dust: Draw a card for each base ATK buff this had.")
class Furnace(Monster):
    eaten: StateVar[int] = StateVar(default=0)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id or res.monster_id == self.id:
            return None
        m = game.entity(res.monster_id)
        if m is None or m.zone is not CardZone.BOARD or abs(m.pos - self.pos) != 1:
            return None
        return (
            m.actions.kill()
            >> SELF.set_base_stats(attack=SELF.base.attack + 1)
            >> SetEntityState(state_var=Furnace.eaten, value=Furnace.eaten + 1)
        )

    dust = For(eaten, YOU.draw_next())


@gcard("12w:0", cost=6, attack=3, hp=7, rarity="DELTARUNE_EPIC", keywords=DARKSPAWN,
       text="Darkspawn. Whenever an enemy monster is summoned, attack it.")
class SoundOfJustice(Monster):
    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id == self.controller_id:
            return None
        return SELF.force_attack(RESOLVE_ENTITY(res.monster_id))


@gcard("132:0", cost=8, attack=0, hp=8, rarity="UTY_RARE", keywords=HASTE,
       text="Haste. This has ATK equal to the current turn count. Bullseye: Gain Taunt and +2 HP.")
class SteamworksClock(Monster):
    def iter_modifiers(self, game):
        yield IntModifier(
            kind=ModKind.ATTACK, layer=StatLayer.ADD, source=self,
            description="ATK equal to the current turn count",
            applies=lambda q: q.monster is self,
            apply=lambda attack, q: attack + game.turn,
        )

    bullseye = SELF.add_keyword(TAUNT) >> SELF.buff(hp=+2)


def _erase_five_then(effect):
    return Check(COUNT(DUSTPILE) >= 5).to((DUSTPILE >> RANDOM(5)).erase() >> effect)


@gcard("13b:1", cost=6, attack=5, hp=4, rarity="BASE_TOKEN", keywords=HASTE,
       text="Haste. Dust: Erase 5 cards from your dustpile to enchant this slot with _The Flame_.")
class BurningHouse(Monster):
    dust = _erase_five_then(DEATH_SLOT.enchant(ENCHANTMENT_BY_NAME("The Flame")))


@gcard("13b:0", cost=7, attack=6, hp=6, rarity="BASE_EPIC", keywords=TAUNT,
       text="Taunt. Dust: Erase 5 cards from your dustpile to summon {Burning House}.")
class UndynesHouse(Monster):
    dust = _erase_five_then((CARD_BY_NAME(_name("13b:1")) >> GENERATE_CARD()).summon(pos=DEATH_SLOT.pos))


@gcard("15a:0", cost=7, attack=4, hp=6, rarity="BASE_EPIC",
       text="After you summon a monster costing 1 or less G, turn it into {Too Many Dogs}.")
class DogStatue(Monster):
    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id or res.monster_id == self.id:
            return None
        m = game.entity(res.monster_id)
        if m is None or m.cost > 1:
            return None
        return m.actions.turn_into(CARD_BY_NAME("Too Many Dogs") >> GENERATE_CARD())


@gcard("169:0", cost=2, attack=2, hp=3, rarity="DELTARUNE_EPIC",
       text="Need: 2+ unique ally 0-cost monsters. Magic: Add a copy of each ally 0-cost monster to your hand with +1/+1.")
class FarmerShi(Monster):
    need = COUNT_DISTINCT(ALLY_MONSTERS & (COST == 0), TEMPLATE_ID) >= 2
    _copy: Var[Card] = Var(Card)
    each: Var[Card] = Var(Card)
    magic = ForEach(
        ALLY_MONSTERS & (COST == 0) & ~SELF,
        var=each,
        effect=(
            SetVar(var=_copy, value=each >> COPY())
            >> _copy.to_hand()
            >> _copy.buff(attack=+1, hp=+1)
        ),
    )


@gcard("16g:0", cost=5, attack=1, hp=7, rarity="UTY_EPIC", keywords=ARMOR | HASTE,
       text="Armor. Haste. After this takes DMG, gain ATK equal to missing HP.")
class BrokenAxis(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or res.killed or self.zone is not CardZone.BOARD or res.amount <= 0:
            return None
        return SELF.buff(attack=SELF.max_hp - SELF.hp)


@gcard("16n:0", cost=4, attack=2, hp=4, rarity="DELTARUNE_RARE", keywords=TRANSPARENCY,
       text="Transparency. After this loses Transparency, draw a card. Give it -2 cost if this doesn't have full HP.")
class TreeGraffiti(Monster):
    was_hidden: StateVar[bool] = StateVar(default=True)
    drawn: Var[Card] = Var(Card)

    @on_event(AttackResolvedResult)
    def on_attack(self, res, game, **kwargs):
        return self._lost(game) if res.attacker_id == self.id else None

    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        return self._lost(game) if res.target_id == self.id and not res.killed else None

    def _lost(self, game):
        if self.zone is not CardZone.BOARD or CardKeyword.TRANSPARENCY in self.keywords:
            return None
        return Check(TreeGraffiti.was_hidden & EXISTS(DECK)).to(
            SetEntityState(state_var=TreeGraffiti.was_hidden, value=False)
            >> SetVar(var=TreeGraffiti.drawn, value=DECK.first())
            >> YOU.draw(TreeGraffiti.drawn)
            >> Check(SELF.hp < SELF.max_hp).to(TreeGraffiti.drawn.buff(cost=-2))
        )


@gcard("16p:0", cost=5, attack=3, hp=6, rarity="DELTARUNE_EPIC", keywords=TAUNT,
       text="Taunt. You don't draw a card at the start of your turn. Turn start: Give this and 2 cards in your hand +2 HP.")
class GiantHand(Monster):
    turn_start = SELF.buff(hp=+2) >> ((HAND & IS_MONSTER) >> RANDOM(2)).buff(hp=+2)


@gcard("17g:1", cost=2, attack=2, hp=1, rarity="DELTARUNE_TOKEN",
       text="Whenever {Singer Pink} releases a monster, double it's ATK and HP.")
class CheeringDummy(Monster):
    pass  # Singer Pink's Dust does the doubling, once per Cheering Dummy on the board


@gcard("17g:0", cost=8, attack=4, hp=5, rarity="DELTARUNE_LEGENDARY",
       text="Magic: Catch a non-DT monster in your hand. Fill your board with {Cheering Dummies}. Dust: Release it to your hand with it's ATK and HP halved.")
class SingerPink(Monster):
    released: Var[Card] = Var(Card)
    magic = (
        Check(EXISTS(HAND & IS_MONSTER & NON_DT)).to(
            YOU.choose(HAND & IS_MONSTER & NON_DT).to(SELF.catch(CHOICE_SELECTED))
        )
        >> FillBoard(YOU, CARD_BY_NAME(_name("17g:1")))
    )
    dust = SELF.release_caught_card(var=released).to(
        released.to_hand()
        >> released.halve_stats(round_up=False, halve_cost=False)
        >> For(COUNT(BOARD & (TEMPLATE_NAME == _name("17g:1"))),
               released.set_stats(attack=released.attack * 2, hp=released.hp * 2))
    )


@gcard("16x:1", cost=2, attack=2, hp=2, rarity="UTY_TOKEN",
       text="Magic: Switch: [[Deal 2 DMG]] or [[Gain +2 HP and draw a card]].")
class Sawblade(Monster):
    magic = Switch(
        left=Check(EXISTS(ENEMY_MONSTERS)).to((ENEMY_MONSTERS >> RANDOM(1)).hit(2), else_=OPPONENT.hit(2)),
        right=SELF.buff(hp=+2) >> YOU.draw_next(),
    )


@gcard("16x:0", cost=5, attack=6, hp=4, rarity="UTY_EPIC", tribes=[Tribe.ROYAL_GUARD],
       text="Magic: Turn a card and any to its left in your hand into {Sawblades}.")
class Red(Monster):
    each: Var[Card] = Var(Card)
    magic = YOU.choose(HAND).to(
        ForEach(
            CHOICE_SELECTED | LEFT_OF_HAND(CHOICE_SELECTED),
            var=each,
            effect=each.turn_into(CARD_BY_NAME(_name("16x:1")) >> GENERATE_CARD()),
        )
    )


@gcard("16z:0", cost=4, attack=4, hp=5, rarity="UTY_COMMON",
       text="Magic: Summon a 1/1 {Cracked Geode} for the opponent.")
class ShamblingMiner(Monster):
    magic = GENERATE_CARD("Cracked Geode", controller=OPPONENT).summon(controller=OPPONENT, attack=1, hp=1)


@gcard("170:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_COMMON", tribes=[Tribe.PLANT],
       text="Magic: Draw 2 cards and give them -1 cost. Dust: Erase the rightmost card in your hand.")
class TwirlFlower(Monster):
    _drawn: Var[Card] = Var(Card)
    magic = For(2, SetVar(var=_drawn, value=DECK.first()) >> YOU.draw(_drawn) >> _drawn.buff(cost=-1))
    dust = HAND.last().erase()   # the rightmost card in hand (RIGHTMOST only works on the board)


@gcard("171:0", cost=4, attack=4, hp=3, rarity="DELTARUNE_RARE",
       text="Shock: Give the target +2 HP. If there's no target alive, gain +2 HP instead. Magic: Add a {Pie} to your hand.")
class ChefRalsei(Monster):
    magic = GENERATE_CARD("Pie").to_hand()

    @on_event(SpellCastResult)
    def on_spell(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or res.player_id != self.controller_id or not res.is_played:
            return None
        t = game.entity(res.target.id) if getattr(res, 'target', None) is not None and hasattr(res.target, 'id') else None
        if isinstance(t, Monster) and t.zone is CardZone.BOARD and t.hp > 0:
            return t.actions.buff(hp=+2)
        return SELF.buff(hp=+2)


@gcard("17r:0", cost=7, attack=5, hp=8, rarity="DELTARUNE_LEGENDARY", keywords=HASTE,
       text="Haste. Delay: Switch: If this is alive, spend G equal to this cards current HP add a 0-cost copy of the most expensive non-DT monster from the enemy hand to your hand and give it [[Haste]] or [[Taunt]].")
class ProphecyPanel(Monster):
    _copy: Var[Card] = Var(Card)
    magic = SELF.schedule_delay_effect()
    delay = Check((SELF & BOARD) & EXISTS(OPPONENT_HAND & IS_MONSTER & NON_DT)).to(
        SpendGold(player=YOU, amount=SELF.hp, reason='effect').to(
            SetVar(var=_copy, value=(OPPONENT_HAND & IS_MONSTER & NON_DT) >> MAX(COST) >> COPY())
            >> _copy.to_hand(controller=YOU)
            >> _copy.set_stats(cost=0)
            >> Switch(left=_copy.add_keyword(HASTE), right=_copy.add_keyword(TAUNT))
        )
    )


@gcard("10m:0", cost=3, attack=2, hp=5, rarity="DELTARUNE_EPIC",
       text="Magic: Paralyze an enemy monster. Dust: Silence it.")
class JailHandcuff(Monster):
    targets = ENEMY_MONSTERS
    jailed: StateVar[int] = StateVar(default=0)
    magic = SetEntityState(state_var=jailed, value=TARGET.id) >> TARGET.paralyze()
    # Nothing jailed (no enemy monster when it was played): nothing to Silence.
    dust = Check(jailed != 0).to(Check(RESOLVE_ENTITY(jailed) & ALL_MONSTERS).to(RESOLVE_ENTITY(jailed).silence()))


@gcard("10n:0", cost=3, attack=4, hp=3, rarity="UTY_RARE",
       text="Need: 3+ damaged monsters in the board. Magic: Add 2 {Drafts} to your hand.")
class CastlePoster(Monster):
    need = COUNT(ALL_MONSTERS & DAMAGED) >= 3
    magic = GENERATE_CARD("Draft").to_hand() * 2


def _excess_on_death(cls_key):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or not res.killed or (res.excess_damage or 0) <= 0 or getattr(self, 'silenced', False):
            return None
        return ENEMY_MONSTERS.hit(res.excess_damage)
    return on_damaged


@gcard("10o:0", cost=7, attack=3, hp=4, rarity="UTY_EPIC", keywords=HASTE,
       text="Haste. Dust: Deal DMG to all enemy monsters equal to the excess DMG this received.")
class ZenithWing(Monster):
    on_damaged = _excess_on_death("10o:0")


@gcard("16w:0", cost=3, attack=2, hp=5, rarity="UTY_COMMON",
       text="Dust: Deal DMG to all enemy monsters equal to excess DMG this took.")
class Cactony(Monster):
    on_damaged = _excess_on_death("16w:0")


def _FatigueSoFar():
    """The controller's fatigue count (what their last fatigue hit dealt). Made inside a function so
    the content loader, which looks at every class in this file, doesn't take it for a card."""
    class FatigueSoFar(ValueExpr):
        def eval(self, ctx, entity=None, **kwargs):
            return ctx.game.player(ctx.source.controller_id).fatigue_counter
    return FatigueSoFar()


@gcard("12l:0", cost=2, attack=1, hp=3, rarity="DELTARUNE_RARE",
       text="Turbo: Take Fatigue damage. This gains ATK and HP equal to the damage dealt.\nDust: Add 2 {Virus} to your deck.")
class Virus2(Monster):
    turbo = (
        TakeFatigueDamage(player=YOU)
        >> SELF.buff(attack=_FatigueSoFar(), hp=_FatigueSoFar())
    )
    dust = (CARD_BY_NAME(_name("12l:0")) >> GENERATE_CARD()).to_deck() * 2


@gcard("14n:0", cost=7, attack=5, hp=6, rarity="DELTARUNE_LEGENDARY", keywords=TRANSPARENCY,
       text="Transparency. Magic: Choose a monster in your hand (Max. EPIC) and give it +1 Loop. Delay: Replace the copy with an exact one and give it -2 cost (Min. 1 cost).")
class TheLight(Monster):
    looped: StateVar[int] = StateVar(default=0)
    magic = Check(EXISTS(HAND & IS_MONSTER & (RARITY <= CardRarity.EPIC))).to(
        YOU.choose(HAND & IS_MONSTER & (RARITY <= CardRarity.EPIC)).to(
            CHOICE_SELECTED.set_status(LOOP, value=CHOICE_SELECTED.status(LOOP) + 1)
            >> SetEntityState(state_var=looped, value=CHOICE_SELECTED.template_id)
            >> SELF.schedule_delay_effect()
        )
    )
    # The Loop copy is made when the chosen monster is played; at this card's Delay, any Loop copy of it
    # in your hand is replaced with an exact copy at -2 cost (min 1).
    each: Var[Card] = Var(Card)
    new: Var[Card] = Var(Card)
    delay = ForEach(
        HAND & GENERATED & (TEMPLATE_ID == looped),
        var=each,
        effect=(
            SetVar(var=new, value=each >> EXACT_COPY())
            >> each.turn_into(new)
            >> new.buff(cost=-2, min_cost=1)
        ),
    )


def _trio(me, a, b):
    have = lambda n: EXISTS((BOARD | HAND) & (TEMPLATE_NAME == n) & ~SELF)
    pick = lambda n: ((BOARD | HAND) & (TEMPLATE_NAME == n) & ~SELF).first()
    return Check(have(a) & have(b)).to(
        pick(a).erase() >> pick(b).erase() >> SELF.turn_into(CARD_BY_NAME(_name("15h:3")) >> GENERATE_CARD())
    )


@gcard("15h:3", cost=7, attack=7, hp=5, rarity="UTY_TOKEN", keywords=HASTE | ARMOR | TAUNT,
       text="Haste. Armor. Taunt. Dust: Summon {Tri}, {Hec}, and {Ta}.")
class Trihecta(Monster):
    dust = (
        (CARD_BY_NAME(_name("15h:0")) >> GENERATE_CARD()).summon()
        >> (CARD_BY_NAME(_name("15h:1")) >> GENERATE_CARD()).summon()
        >> (CARD_BY_NAME(_name("15h:2")) >> GENERATE_CARD()).summon()
    )


@gcard("15h:0", cost=2, attack=2, hp=1, rarity="UTY_RARE", keywords=ARMOR,
       text="Armor. Magic: If you have {Hec} and {Ta}, turn into {Trihecta} and Erase them.")
class Tri(Monster):
    magic = _trio("Tri", "Hec", "Ta")


@gcard("15h:1", cost=2, attack=2, hp=2, rarity="UTY_RARE", keywords=HASTE,
       text="Haste. Magic: If you have {Tri} and {Ta}, turn into {Trihecta} and Erase them.")
class Hec(Monster):
    magic = _trio("Hec", "Tri", "Ta")


@gcard("15h:2", cost=2, attack=2, hp=2, rarity="UTY_RARE", keywords=TAUNT,
       text="Taunt. Magic: If you have {Tri} and {Hec}, turn into {Trihecta} and Erase them.")
class Ta(Monster):
    magic = _trio("Ta", "Tri", "Hec")


# ================================================================== batch 2: quests, artifacts, enchantments

def _art(key):
    post, n = key.split(":")
    return CustomImage(f"art/{post}-{n}.png")


def gartifact(key, *, text, rarity, goal=None, counter=0):
    """@artifact for a gallery artifact (a quest when goal is set): id/name from ARTIFACTS."""
    aid, name = ARTIFACTS[key]
    kw = dict(name=name, description=uc(text, key.split(':')[0]), rarity=getattr(ArtifactRarity, rarity), image=_art(key),
              initial_counter=counter)
    if goal is not None:
        kw.update(quest_goal=goal, overlay=_art(key))
    return artifact(aid, **kw)


def _script(fn):
    """An effect worked out in Python when it runs (not when the card is loaded): fn(ctx) returns an
    effect, None, or a generator that yields effects one at a time (each runs before the next is made).
    Made inside a function so the content loader doesn't take the class for content."""
    import types as _types
    from deltacards.engine.effects import EffectBase, EffectResult, effectify

    class Script(EffectBase):
        def __call__(self, *, ctx, **kwargs):
            out = fn(ctx)
            if isinstance(out, _types.GeneratorType):
                sent = None
                while True:
                    try:
                        eff = out.send(sent)
                    except StopIteration:
                        break
                    sent = (yield from effectify(eff)(ctx=ctx, **kwargs)) if eff is not None else None
            elif out is not None:
                return (yield from effectify(out)(ctx=ctx, **kwargs))
            return EffectResult(success=True)

    return Script()


def _me(ctx):
    return ctx.game.player(ctx.source.controller_id)


def _foe(ctx):
    return next(p for p in ctx.game.players.values() if p.id != ctx.source.controller_id)


def _quest_of(game, pid, key):
    aid = ARTIFACTS[key][0]
    for a in game.player(pid).artifacts:
        if getattr(a, 'definition_id', None) == aid and a.active:
            return a
    return None


def _gain_now(ctx, key, n, info=None):
    """+n counters on your quest `key` (capped at its goal); at the goal, its reward, then a reset
    (or the quest ends). Worked out now, so run it from inside a _script."""
    q = _quest_of(ctx.game, ctx.source.controller_id, key)
    if q is None or n <= 0:
        return None
    goal = q.quest_goal
    new = min(q.counter + n, goal)
    me = RESOLVE_ENTITY(q.id)
    eff = me.update_artifact_counter(new - q.counter) if new != q.counter else None
    if new >= goal:
        got = _REWARDS[key](ctx, q, info)
        if got is not None:
            reward, reset = got
            after = me.toggle_artifact(False) if reset is None else me.update_artifact_counter(reset - goal)
            eff = (eff >> reward >> after) if eff is not None else (reward >> after)
    return eff


def _gain(key, n, info=None):
    return _script(lambda ctx: _gain_now(ctx, key, n(ctx) if callable(n) else n, info))


def _new_card(ctx, template_id, snap=None):
    """A new card for you (an exact copy of a snapshot's state when given, at full HP)."""
    from dataclasses import replace as _replace
    c = ctx.game.create_card(template_id, controller_id=ctx.source.controller_id)
    if snap is not None:
        c.base = _replace(snap.base)
        c.keywords = snap.keywords & ~CardKeyword.HASTE
        c.statuses = dict(snap.statuses)
        c.active_abilities = set(snap.active_abilities)
        c.buffs = _replace(snap.buffs)
    return c


def _slots(ctx, player):
    return [ctx.game.board_slot(player, pos) for pos in range(player.board.MAX_CARDS)]


def _ench_name(ctx, slot):
    e = ctx.game.enchantment_on_slot(slot)
    return e.name if e is not None else None


def _excess_since(ctx, mark, *, source_id, target_ids=None):
    total = 0
    for r in ctx.game.log[mark:]:
        if isinstance(r, EntityDamagedResult) and r.source_id == source_id and (target_ids is None or r.target_id in target_ids):
            total += max(0, r.excess_damage or 0)
    return total


def _hit_then_excess(first, rest):
    """Hit `first` targets; the excess DMG they took goes as DMG to `rest` (both: fn(ctx) -> entities)."""
    def run(ctx):
        a = [e for e in first(ctx) if e is not None]
        b = [e for e in rest(ctx) if e is not None]
        mark = len(ctx.game.log)
        for e, dmg in a:
            yield RESOLVE_ENTITY(e.id).hit(dmg)
        excess = _excess_since(ctx, mark, source_id=ctx.source.id, target_ids={e.id for e, _ in a})
        if excess > 0:
            for e in b:
                if e.zone is CardZone.BOARD:
                    yield RESOLVE_ENTITY(e.id).hit(excess)
    return _script(run)


def _played_here(ench, res, game):
    """A monster was played on this enchantment's slot, other than the one whose Magic put it there
    (Magic resolves before the play's summon is recorded)."""
    if not res.is_played or res.monster.slot_id != ench.slot_id:
        return False
    return res.monster_id != getattr(ench, 'creator_id', None)


def _target(ctx):
    return TARGET.eval_optional_one(ctx=ctx)


def _adjacent(ctx):
    return ADJACENT(TARGET).eval(ctx=ctx)


# ---------------------------------------------------------------- 177 Rainbow Petal

@gartifact("177:0", rarity="COMMON", text="At the start of your fifth turn, add {Our Omega} to your hand.")
class RainbowPetal(Artifact):
    turn_start = Check(YOU.turn == 5).to(GENERATE_CARD("Our OMEGA").to_hand())


# ---------------------------------------------------------------- batch 3 (2026-12-14)

@gcard("17v:0", cost=5, attack=4, hp=3, rarity="DELTARUNE_EPIC", keywords=TAUNT,
       text="Taunt. In your hand, after you summon a monster, deal 1 DMG to it to give it +1 ATK. If it died, give this +1/+2 instead.")
class Ferroll(Monster):
    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if self.zone is not CardZone.HAND or res.player_id != self.controller_id:
            return None
        mid = res.monster_id

        def run(ctx):
            yield RESOLVE_ENTITY(mid).hit(1)
            m = ctx.game.entity(mid)
            if m is not None and m.zone is CardZone.BOARD:
                yield RESOLVE_ENTITY(mid).buff(attack=+1)
            else:
                yield SELF.buff(attack=+1, hp=+2)
        return _script(run)


@gcard("17w:0", cost=8, attack=5, hp=6, rarity="UTY_EPIC", keywords=TRANSPARENCY | TAUNT,
       text="Transparency. Taunt. After an ally monster dies, this gains HP equal to excess DMG it took.")
class Yelloriel(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or getattr(self, 'silenced', False) or not res.killed:
            return None
        if res.target_id == self.id or not isinstance(res.target, MonsterSnapshot) or res.target.controller_id != self.controller_id:
            return None
        n = max(0, res.excess_damage or 0)
        return SELF.buff(hp=n) if n > 0 else None


@gcard("17z:0", cost=5, attack=3, hp=3, rarity="BASE_EPIC", keywords=HASTE, statuses={DODGE: 2},
       text="Haste. Dodge (2). Turn start: Give this cards Dodge to a random ally monster.")
class AgileWater(Monster):
    _to: Var[Card] = Var(Card)
    turn_start = Check(SELF.status(DODGE) > 0).to(Check(EXISTS(ALLY_MONSTERS & ~SELF)).to(
        SetVar(var=_to, value=(ALLY_MONSTERS & ~SELF) >> RANDOM(1))
        >> _to.set_status(DODGE, value=_to.status(DODGE) + SELF.status(DODGE))
        >> SELF.set_status(DODGE, value=0)
    ))


def _aqua_pattern(ctx):
    spells = [c for c in _me(ctx).hand.cards
              if c.template.type.name == 'SPELL' and c.template.rarity is not CardRarity.TOKEN and c.cost <= 6]
    if not spells:
        return None
    low = min(c.cost for c in spells)
    pick = ctx.game.rng.choice([c for c in spells if c.cost == low])
    return Cast(card=RESOLVE_ENTITY(pick.id) >> COPY(), controller=YOU)


@gcard("185:0", cost=4, attack=4, hp=4, rarity="DELTARUNE_RARE", keywords=WANTED,
       text="Wanted. Magic: Cast a copy of the cheapest non-TOKEN spell in your hand (Max. 6-cost).")
class AquasPattern(Monster):
    magic = _script(_aqua_pattern)


def _seth_once(ctx):
    foes = [m for m in _foe(ctx).board.cards if m is not None]
    if not foes:
        return None
    m = ctx.game.rng.choice(foes)
    e = RESOLVE_ENTITY(m.id)
    return e.hit(2) if CardKeyword.KR in m.keywords else (e.add_keyword(KR) >> e.buff(attack=-1))


@gcard("185:1", cost=5, attack=3, hp=6, rarity="DELTARUNE_RARE", keywords=WANTED,
       text="Wanted. Shock: Give a random enemy monster KR and -1 ATK. If it already has KR, deal 2 DMG to it instead. Program (1): Repeat.")
class SethsPattern(Monster):
    shock = _script(_seth_once) >> Program(1).to(_script(_seth_once))


@gcard("185:2", cost=4, attack=3, hp=3, rarity="DELTARUNE_EPIC", keywords=WANTED | TRANSPARENCY,
       text="Wanted. Transparency. After an ally monster is killed, cast {Quick Draw} on its killer and Silence this. If the spell killed with no excess DMG, do not.")
class YellowsPattern(Monster):
    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res, game, **kwargs):
        if self.zone is not CardZone.BOARD or getattr(self, 'silenced', False) or res.monster_id == self.id:
            return None
        if res.monster.controller_id != self.controller_id:
            return None
        killer = game.entity(res.killer_id) if isinstance(res.killer_id, int) else None
        if killer is None or not isinstance(killer, Monster) or killer.zone is not CardZone.BOARD:
            return None
        kid = killer.id

        def run(ctx):
            mark = len(ctx.game.log)
            yield Cast(card=GENERATE_CARD("Quick Draw"), controller=YOU, effect_target=RESOLVE_ENTITY(kid))
            exact = any(isinstance(r, EntityDamagedResult) and r.target_id == kid and r.killed and (r.excess_damage or 0) == 0
                        for r in ctx.game.log[mark:])
            if not exact and ctx.source.zone is CardZone.BOARD:
                yield SELF.silence()
        return _script(run)


def _skate_move(ctx):
    me, card = _me(ctx), ctx.source
    if card.zone is not CardZone.BOARD:
        return None
    free = [p for p in (card.pos - 1, card.pos + 1) if 0 <= p < me.board.MAX_CARDS and me.board[p] is None]
    return RESOLVE_ENTITY(card.id).move_to(CardZone.BOARD, pos=ctx.game.rng.choice(free)) if free else None


@gcard("18k:0", cost=3, attack=2, hp=5, rarity="DELTARUNE_COMMON",
       text="Turn start: Switch: [[Gain +1HP]] or [[Gain +1ATK]].\nTurn end: Move this into a random adjacent slot if possible.")
class Skateboard(Monster):
    turn_start = Switch(left=SELF.buff(hp=+1), right=SELF.buff(attack=+1))
    turn_end = _script(_skate_move)


@gcard("18x:0", cost=6, attack=3, hp=6, rarity="DELTARUNE_EPIC",
       text="After this takes exactly: 1 DMG, gain +1 ATK and Haste. 2 DMG, gain +1 HP and Taunt. 3 DMG, give all other allies +2 HP.")
class PainScale(Monster):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if res.target_id != self.id or getattr(self, 'silenced', False):
            return None
        if res.amount == 1 and not res.killed:
            return SELF.buff(attack=+1) >> SELF.add_keyword(HASTE)
        if res.amount == 2 and not res.killed:
            return SELF.buff(hp=+1) >> SELF.add_keyword(TAUNT)
        if res.amount == 3:
            return (ALLY_MONSTERS & ~SELF).buff(hp=+2)
        return None


# ---------------------------------------------------------------- 148 Save Point / Refuse to Die

def _last_ally_died_this_turn(ctx):
    game, pid = ctx.game, ctx.source.controller_id
    for r in reversed(game.log):
        if r.turn != game.turn or r.turn_player_id != game.turn_player.id:
            break
        if isinstance(r, MonsterKilledResult) and r.monster.controller_id == pid:
            return r.monster
    return None


def _refuse_reward(ctx, quest, snap):
    if snap is None or snap.template.rarity is CardRarity.DETERMINATION:
        return None
    c = _new_card(ctx, snap.template.id)
    return RESOLVE_ENTITY(c.id).summon(), (5 if _me(ctx).hp <= 10 else 0)


@gartifact("148:0", rarity="TOKEN", goal=10,
           text="Goal: 10. After an ally monster dies, gain a counter. Reward: If it was non-DT, summon a copy of the monster that triggered this reward and reset this quest. If you have 10 or less HP, the quest resets with 5 counters.")
class RefuseToDie(QuestArtifact):
    @on_event(MonsterKilledResult)
    def on_monster_killed(self, res, game, **kwargs):
        if res.monster.controller_id != self.controller_id or not self.active:
            return None
        return _gain("148:0", 1, res.monster)


@gcard("148:1", cost=9, attack=8, hp=8, rarity="BASE_DETERMINATION",
       text="Quest: In the face of death, you _Refuse to Die_. Delay: Summon an exact copy of the last ally that died this turn with full HP.")
class SavePoint(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["148:0"][1]))
    magic = SELF.schedule_delay_effect()

    def _delay(ctx):
        snap = _last_ally_died_this_turn(ctx)
        if snap is None:
            return None
        return RESOLVE_ENTITY(_new_card(ctx, snap.template.id, snap).id).summon()
    delay = _script(_delay)


# ---------------------------------------------------------------- 17n Lancer / The Bad Guy / Splat

@gcard("17n:2", cost=3, rarity="DELTARUNE_TOKEN",
       text="Choose an enemy monster, deal 3 DMG to its adjacent monsters. Deal excess DMG as DMG to the chosen monster.")
class Splat(Spell):
    targets = ENEMY_MONSTERS
    magic = _hit_then_excess(lambda ctx: [(m, 3) for m in _adjacent(ctx)], lambda ctx: [_target(ctx)])


@gartifact("17n:0", rarity="TOKEN", goal=6,
           text="Goal: 6. Turn end: If you don't already have one, Program (2): Add a 2-cost {Spade} to your hand. Shock: Gain a counter. Reward: Add a {Splat} to your deck and reset this Quest.")
class TheBadGuy(QuestArtifact):
    spade: Var[Card] = Var(Card)
    turn_end = Check(COUNT(HAND & (TEMPLATE_NAME == "Spade")) == 0).to(
        Program(2).to(
            SetVar(var=spade, value=GENERATE_CARD("Spade"))
            >> spade.buff(cost=-1)
            >> spade.to_hand()
        )
    )
    shock = _gain("17n:0", 1)


@gcard("17n:1", cost=7, attack=4, hp=6, rarity="DELTARUNE_DETERMINATION",
       text="Quest: Become _The Bad Guy_!\nShock: If the spell was TOKEN, give a counter to _The Bad Guy_, otherwise, give a random TOKEN spell in your deck -1 cost.")
class Lancer(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["17n:0"][1]))

    def _shock(ctx):
        spell = TRIGGER_CARD.eval_optional_one(ctx=ctx)
        if spell is not None and spell.template.rarity is CardRarity.TOKEN:
            return _gain_now(ctx, "17n:0", 1)
        return ((DECK & IS_SPELL & (RARITY == CardRarity.TOKEN)) >> RANDOM(1)).buff(cost=-1)
    shock = _script(_shock)


# ---------------------------------------------------------------- 10p Signery / Enchantery

_OPEN_ENEMY_SLOT = (ENEMY_SLOTS & EMPTY_SLOT & UNENCHANTED_SLOT) >> RANDOM(1)


@enchantment('gallery-enchantery', name="Enchantery", image=_art("10p:1"),
             description=uc("After a monster is played here, Program (2): Enchant a random empty and unenchanted enemy slot with _Enchantery_ and this effect expires.\nTurn end: Deal DMG to you equal to the amount of turns this has been active."))
class Enchantery(Enchantment):
    turn_end = SELF.update_enchantment_counter(+1) >> YOU.hit(SELF.counter)

    @on_event(MonsterSummonedResult)
    def on_monster_summoned(self, res, game, **kwargs):
        if not _played_here(self, res, game):
            return None
        return Program(2).to(
            _OPEN_ENEMY_SLOT.enchant(ENCHANTMENT_BY_NAME("Enchantery")) >> SELF.expire_enchantment()
        )


@gcard("10p:0", cost=4, attack=3, hp=3, rarity="DELTARUNE_EPIC",
       text="Magic: Enchant a random empty and unenchanted enemy slot with _Enchantery_.")
class Signery(Monster):
    magic = _OPEN_ENEMY_SLOT.enchant(ENCHANTMENT_BY_NAME("Enchantery"))


# ---------------------------------------------------------------- 11y Weather Duo / Sun / Rain

def _weather_flip(want, become, pick):
    """When a monster is played on this slot: the leftmost/rightmost ally `want` slot becomes `become`."""
    def handler(self, res, game, **kwargs):
        if not _played_here(self, res, game):
            return None

        def run(ctx):
            slots = [s for s in _slots(ctx, _me(ctx)) if _ench_name(ctx, s) == want]
            if slots:
                s = pick(slots, key=lambda s: s.pos)
                return RESOLVE_ENTITY(s.id).enchant(ENCHANTMENT_BY_NAME(become))
            return None
        return _script(run)
    return on_event(MonsterSummonedResult)(handler)


@enchantment('gallery-sun', name="Sun", image=_art("11y:1"),
             description=uc("When you play a monster here, enchant the leftmost ally _Rain_ slot with _Sun_. Turn end: If there is a monster here, deal 2 DMG to the monster in front of this. If there are no _Rain_ tiles left, this effect expires."))
class Sun(Enchantment):
    on_monster_summoned = _weather_flip("Rain", "Sun", min)
    turn_end = (
        Check(EXISTS(THIS_SLOT_MONSTER)).to(FRONT(THIS_SLOT_MONSTER).hit(2))
        >> Check(COUNT(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Rain")) == 0).to(SELF.expire_enchantment())
    )


@enchantment('gallery-rain', name="Rain", image=_art("11y:2"),
             description=uc("When you play a monster here, enchant the rightmost ally _Sun_ slot with _Rain_. Turn end: Give +1/+1 to the monster here. If there are no _Sun_ tiles left, this effect expires."))
class Rain(Enchantment):
    on_monster_summoned = _weather_flip("Sun", "Rain", max)
    turn_end = (
        THIS_SLOT_MONSTER.buff(attack=+1, hp=+1)
        >> Check(COUNT(ALLY_SLOTS & SLOT_HAS_ENCHANTMENT("Sun")) == 0).to(SELF.expire_enchantment())
    )


@gcard("11y:0", cost=8, attack=6, hp=7, rarity="DELTARUNE_LEGENDARY", keywords=HASTE | TAUNT,
       text="Haste. Taunt. Magic: Enchant the left side of the board with _Sun_ and the right side with _Rain_.")
class WeatherDuo(Monster):
    def _magic(ctx):
        slots = _slots(ctx, _me(ctx))
        half = len(slots) // 2
        for s in slots:
            yield RESOLVE_ENTITY(s.id).enchant(ENCHANTMENT_BY_NAME("Sun" if s.pos < half else "Rain"))
    magic = _script(_magic)


# ---------------------------------------------------------------- 12d Shadow Mantle / Sword Route / Pixel Friend

@gcard("12d:2", cost=1, attack=2, hp=2, rarity="DELTARUNE_TOKEN", keywords=HASTE | DARKSPAWN,
       text="Haste. Darkspawn.")
class PixelFriendToken(Monster):
    pass


def _sword_reward(ctx, quest, info):
    room = MAX_HAND_SIZE - len(_me(ctx).hand.cards)
    eff = (GENERATE_CARD(_name("12d:2")).to_hand() * room) if room > 0 else NO_EFFECT
    if _foe(ctx).hp <= 15:
        eff = eff >> ALLY_MONSTERS.buff(attack=+1, hp=+2) >> (HAND & IS_MONSTER).buff(attack=+1, hp=+1)
    return eff, None


@gartifact("12d:0", rarity="TOKEN", goal=30,
           text="Goal: 30. After you deal excess DMG, gain that many counters (max. 5). Reward: Fill your hand with {Pixel Friends}. If your opponent has 15 or less HP, give all ally monsters +1/+2 and all monsters in your hand +1/+1.")
class SwordRoute(QuestArtifact):
    @on_event(EntityDamagedResult)
    def on_damaged(self, res, game, **kwargs):
        if not self.active or (res.excess_damage or 0) <= 0 or not isinstance(res.source_id, int):
            return None
        src = game.entity(res.source_id)
        if getattr(src, 'controller_id', None) != self.controller_id:
            return None
        return _gain("12d:0", min(res.excess_damage, 5))


@gcard("12d:1", cost=10, attack=4, hp=4, rarity="DELTARUNE_LEGENDARY",
       text="Quest: Begin the _Sword Route_. Magic: Deal 6 DMG to an enemy monster. Deal the excess DMG to its adjacent monsters.")
class ShadowMantle(Monster):
    targets = ENEMY_MONSTERS
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["12d:0"][1]))
    magic = _hit_then_excess(lambda ctx: [(_target(ctx), 6)], _adjacent)


# ---------------------------------------------------------------- 12f The soul / THE ANGEL'S HEAVEN

def _angel_reward(ctx, quest, info):
    def heal(ctx2):
        for m in _me(ctx2).board.cards:
            if m.hp_missing > 0:
                yield RESOLVE_ENTITY(m.id).heal(m.hp_missing)
    eff = (
        ((BOARD | HAND | DECK) & IS_MONSTER).buff(attack=+1, hp=+1)
        >> ALLY_MONSTERS.remove_negative_effects()
        >> _script(heal)
        >> Check(EXISTS(DUSTPILE & IS_MONSTER)).to(
            ((DUSTPILE & IS_MONSTER) >> RANDOM(1) >> AS_TEMPLATES() >> GENERATE_CARD()).to_deck()
        )
    )
    return eff, 0


@gartifact("12f:0", rarity="TOKEN", goal=15,
           text="Goal: 15. After an ally _Support_ effect is trigger, gain a counter.  Reward: give every monster wherever they are +1/+1, remove every negatives effect of every ally monster and fully heal them, add a copy of a random monster in your dustpile in your deck then reset this quest")
class TheAngelsHeaven(QuestArtifact):
    @on_event(AbilityTriggeredResult)
    def on_ability(self, res, game, **kwargs):
        if not self.active or res.ability is not Ability.SUPPORT:
            return None
        if getattr(res.entity, 'controller_id', None) != self.controller_id:
            return None
        return _gain("12f:0", 1)


@gcard("12f:1", cost=1, attack=1, hp=1, rarity="DELTARUNE_DETERMINATION", keywords=TRANSPARENCY,
       statuses={DODGE: 5},
       text="_Dodge_ (5)\n_Transparency_, _Support_ : remove all negatives effects from the attacker.\n\n_Quest_ : _THE ANGEL'S HEAVEN_")
class TheSoul(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["12f:0"][1]))
    support = ATTACKER.remove_negative_effects()


# ---------------------------------------------------------------- 12k The SOUL

@gartifact("12k:0", rarity="LEGENDARY",
           text="At the start of the game, add a 0 Loop {Act Button} to your hand. If your starting deck only has only odd or even cost cards, disable your SOUL and gain an _upgraded version_ of it.")
class TheSOUL(Artifact):
    act: Var[Card] = Var(Card)
    game_start = (
        SetVar(var=act, value=GENERATE_CARD("ACT Button"))
        >> act.remove_status(LOOP)
        >> act.to_hand()
        >> _script(lambda ctx: _upgrade_soul(ctx))
    )


# The upgraded SOULs are the artifacts Frisk gives (the user, 2026-12-24).
_UPGRADED_SOULS = {'DETERMINATION': "Worn Dagger", 'BRAVERY': "Tough Glove", 'JUSTICE': "Empty Gun", 'KINDNESS': "Burnt Pan",
                   'PATIENCE': "Toy Knife", 'INTEGRITY': "Ballet Shoes", 'PERSEVERANCE': "Torn Notebook"}


def _upgrade_soul(ctx):
    me = _me(ctx)
    counterpart = _UPGRADED_SOULS.get(str(me.soul.definition_id).upper())
    costs = [ctx.game.content.cards.get(i).cost for i in me.starting_deck_card_ids]
    if counterpart is None or not costs or len({c % 2 for c in costs}) != 1:   # (0 is even)
        return None
    ctx.source.state['wz:soul_off'] = True

    def run():
        # DETERMINATION's own effect is the Save artifact (its soul gave it a moment ago): that goes quiet too.
        for a in list(me.artifacts):
            if me.soul.definition_id == 'DETERMINATION' and a.name == "Save" and a.active:
                yield RESOLVE_ENTITY(a.id).toggle_artifact(False)
        yield YOU.add_artifact(ARTIFACT_BY_NAME(counterpart))
    return run()


def _soul_is_off(player):
    """While The SOUL is active and upgraded your SOUL, the SOUL's own effect does nothing (like an Aura)."""
    return any(a.active and a.state.get('wz:soul_off') for a in player.artifacts)


# ---------------------------------------------------------------- 16l Mantle Holder / Become a HERO / The Shadow Mantle / Friendling

_HERO_SUMMONS = ("Pixel Kris", "White Cloak")


def _kill_excess(res, game, me):
    """Excess DMG when one of `me`'s monsters attacks and kills an enemy monster (else 0). Read from the
    combat damage (the attack result's own excess field stays 0)."""
    if res.kind is not DamageKind.COMBAT or not res.killed or game.turn_player.id != me:
        return 0
    if not isinstance(res.target, MonsterSnapshot) or res.target.controller_id == me or not isinstance(res.source_id, int):
        return 0
    if getattr(game.entity(res.source_id), 'controller_id', None) != me:
        return 0
    return max(0, res.excess_damage or 0)


@gartifact("16l:1", rarity="TOKEN",
           text="After an ally monster attacks and kills an enemy monster, gain a counter for all excess DMG dealt. Turn end: Draw a card and give it +1/+1 for every 3 counters this has and lose all counters. If this had 9+ counters, also give it Darkspawn. Shock: Add a {Friendling} to the enemy deck.")
class TheShadowMantle(Artifact):
    @on_event(EntityDamagedResult)
    def on_attack(self, res, game, **kwargs):
        n = _kill_excess(res, game, self.controller_id)
        return SELF.update_artifact_counter(n) if n > 0 and self.active else None

    def _turn_end(ctx):
        me, art = _me(ctx), ctx.source
        n = art.counter
        top = me.deck.cards[0] if me.deck.cards else None
        yield YOU.draw_next()
        if top is not None and top.zone is CardZone.HAND:
            if n >= 3:
                yield RESOLVE_ENTITY(top.id).buff(attack=n // 3, hp=n // 3)
            if n >= 9:
                yield RESOLVE_ENTITY(top.id).add_keyword(DARKSPAWN)
        if n > 0:
            yield SELF.update_artifact_counter(-n)
    turn_end = _script(_turn_end)
    shock = GENERATE_CARD(_name("16l:3"), controller=OPPONENT).to_deck(controller=OPPONENT)


@gartifact("16l:0", rarity="TOKEN", goal=35,
           text="Goal: 35. After an ally monster attacks and kills an enemy monster, gain a counter for all excess DMG dealt. After you summon {Pixel Kris} or {White Cloak} gain 5 counters. Reward: Equip _The Shadow Mantle_.")
class BecomeAHero(QuestArtifact):
    @on_event(EntityDamagedResult)
    def on_attack(self, res, game, **kwargs):
        n = _kill_excess(res, game, self.controller_id)
        return _gain("16l:0", n) if n > 0 and self.active else None

    @on_event(MonsterSummonedResult)
    def on_summoned(self, res, game, **kwargs):
        if not self.active or res.player_id != self.controller_id or res.monster.template.name not in _HERO_SUMMONS:
            return None
        return _gain("16l:0", 5)


@gcard("16l:3", cost=1, attack=2, hp=2, rarity="DELTARUNE_TOKEN", keywords=DARKSPAWN,
       text="Darkspawn. Magic: Draw a card (Except {Friendling}). Dust: If this was killed by an enemy monster, give it Candy.")
class Friendling(Monster):
    magic = Check(EXISTS(DECK & ~(TEMPLATE_NAME == "Friendling"))).to(
        YOU.draw((DECK & ~(TEMPLATE_NAME == "Friendling")).first())
    )
    dust = Check(EXISTS(KILLER & ENEMY_MONSTERS)).to(KILLER.add_keyword(CANDY))


_FRIENDLING_ON_TOP = GENERATE_CARD("Friendling", controller=OPPONENT).to_deck(controller=OPPONENT, pos='top')


@gcard("16l:2", cost=11, attack=7, hp=10, rarity="DELTARUNE_DETERMINATION", keywords=HASTE | DARKSPAWN,
       text="Haste. Darkspawn. Quest: _Become a HERO_. Magic and Turn start: Add a {Friendling} to the top of the enemy deck.")
class MantleHolder(Monster):
    game_start = YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["16l:0"][1]))
    magic = _FRIENDLING_ON_TOP
    turn_start = _FRIENDLING_ON_TOP


_REWARDS = {
    "148:0": _refuse_reward,
    "17n:0": lambda ctx, q, info: ((CARD_BY_NAME(_name("17n:2")) >> GENERATE_CARD()).to_deck(), 0),
    "12d:0": _sword_reward,
    "12f:0": _angel_reward,
    "16l:0": lambda ctx, q, info: (YOU.add_artifact(ARTIFACT_BY_NAME(ARTIFACTS["16l:1"][1])), None),
}


# ================================================================== engine hooks (run once per session)
# Giant Hand: "You don't draw a card at the start of your turn" (the turn-start draw is in the start
# window, so it's left out while you have a Giant Hand on the board).
import deltacards.engine.timing_windows as _tw
from deltacards.actions.standard import DrawNext as _DrawNext
if not getattr(_tw.run_player_start_turn_window, '_wz_giant_hand', False):
    _wz_orig_start = _tw.run_player_start_turn_window

    def _wz_start_turn_window(ctx, player):
        gen = _wz_orig_start(ctx, player)
        sent = None
        while True:
            try:
                item = gen.send(sent)
            except StopIteration:
                return
            if isinstance(item, _DrawNext) and getattr(item, 'reason', None) == 'turn_start' and any(
                    m.template_id == _id("16p:0") and not getattr(m, 'silenced', False) for m in player.board.cards):
                sent = None
                continue
            sent = yield item

    _wz_start_turn_window._wz_giant_hand = True
    _tw.run_player_start_turn_window = _wz_start_turn_window

# "In your hand" effects (batch 3: Ferroll). The engine only sends events to cards on the board (and
# enchantments, souls, artifacts), so cards listed here also hear them from their owner's hand.
_HAND_LISTENERS = {_id("17v:0")}
from deltacards.engine.game import Game as _Game
if not getattr(_Game._iter_event_sources_of_player, '_wz_hand', False):
    _wz_orig_sources = _Game._iter_event_sources_of_player

    def _wz_sources(self, player, board_only=False):
        yield from _wz_orig_sources(self, player, board_only)
        if not board_only:
            for c in list(player.hand.cards):
                if c.template_id in _HAND_LISTENERS:
                    yield c

    _wz_sources._wz_hand = True
    _Game._iter_event_sources_of_player = _wz_sources

# The SOUL: a switched-off soul is left out wherever the engine asks who has an effect (abilities, reactions and
# "would die", modifiers, and the turn start / end windows).
from deltacards.engine.modifiers import RulesEngine as _Modifiers
if not getattr(_Game, '_wz_soul_off', False):
    _Game._wz_soul_off = True
    _wz_sources_with_soul = _Game._iter_event_sources_of_player
    _wz_modifier_sources = _Modifiers.iter_modifier_sources
    _wz_valid_source = _tw._resolve_valid_source

    def _wz_sources_soul(self, player, board_only=False):
        for e in _wz_sources_with_soul(self, player, board_only):
            if e is player.soul and _soul_is_off(player):
                continue
            yield e

    def _wz_modifiers_soul(self):
        off = {id(p.soul) for p in self.game.players.values() if _soul_is_off(p)}
        for e in _wz_modifier_sources(self):
            if id(e) not in off:
                yield e

    def _wz_valid_soul(entry, ctx, player):
        if entry.bucket == 'soul' and _soul_is_off(player):
            return None
        return _wz_valid_source(entry, ctx, player)

    _Game._iter_event_sources_of_player = _wz_sources_soul
    _Modifiers.iter_modifier_sources = _wz_modifiers_soul
    _tw._resolve_valid_source = _wz_valid_soul

# Bubble Lad: healing beyond full HP becomes +HP (a buff, like any HP buff). Hooked on the monster's own
# heal(), which every heal ends in: the Heal action (spells, Magic…) and Candy's turn-end heal, which
# the engine runs directly on the card without a Heal action.
from deltacards.model.cards import Monster as _Monster
if not getattr(_Monster.heal, '_wz_bubble', False):
    _wz_orig_heal = _Monster.heal

    def _wz_heal(self, amount):
        bubble = (self.zone is CardZone.BOARD and self.template_id == _id("134:0")
                  and not getattr(self, 'silenced', False))
        missing = self.hp_missing if bubble else 0
        out = _wz_orig_heal(self, amount)
        if bubble:
            extra = int(amount) - missing
            if extra > 0:
                self.buff(0, 0, extra, None, None, None)
        return out

    _wz_heal._wz_bubble = True
    _Monster.heal = _wz_heal

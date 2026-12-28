"""
Secret boss: the Gallery (the Card Gallery's own boss), for Wizascript Boss Mode.

Not on the Boss Mode tab: it's reached from one player's name (see secret.js). Its cards are the Card
Gallery's tagged cards, built as Deltacards content on the `boss` branch (gallery-boss/cards.py, with the
registry gallery-boss/pool.json); runtime.js fetches both at match start, plus each card's art from the
gallery branch, and writes them next to this file:
  /dc/custom_content/gallery_cards.py, /dc/custom_content/gallery_pool.json, /dc/custom_content/art/*.png

Boss setup (match.py WZ_BOSSES): a placeholder deck of 25 Dummies, soul GALLERY, the hidden Balance
artifact (the passive), plus gallery artifacts picked at match start (pick_artifacts). At game start the
soul swaps the Dummies for a deck built from the pool (build_deck): 1 random DT card (with its quest),
then random non-DT cards at their maximum legal copies until 25.

Ids: 7_100_900+ (the gallery cards themselves use 7_100_001… and must stay below 900).
Text uses UC's markup (claude/boss-text-format.md).
"""
import json as _json
from deltacards.dsl.api import *

GALLERY_ID = 7_100_900
POOL_PATH = '/dc/custom_content/gallery_pool.json'
DECK_SIZE = 25
DUMMY = 1

BASE_HP = 15
PASSIVE = (
    "At the start of the game, gain {{HP}} equal to the number of cards in your deck.<br>"
    "{{KW:TURN_END}}: Give all cards without {{KW:BALANCE}} in your hand +1 {{KW:BALANCE}}.<br>"
    "Bad Time Exclusive - The Power of Cardifacts Shines within you!"
)
END_LINE = ('gallery-end', "You Created This.")

# Keywords UC doesn't have (kw-<id> = name, kw-<id>-desc = its description; underlined + clickable).
WZ_KEYWORDS = {
    'BALANCE': ("Balance", "Balance. {{KW:TURN_END}}: If this has 3+ counters and is in your hand, give it -1 {{COST}}. Otherwise, gain a counter (max 3)."),
}
try:
    import wz_text
    for _id, (_name, _desc) in WZ_KEYWORDS.items():
        _k = 'kw-' + _id.lower().replace('_', '-')
        wz_text.ENTRIES[_k] = _name
        wz_text.ENTRIES[_k + '-desc'] = _desc
        wz_text.ENTRIES['status-' + _id.lower().replace('_', '-')] = _desc   # hover text of the card icon (images/powers/Balance.png)
    wz_text.ENTRIES[END_LINE[0]] = END_LINE[1]
except ImportError:
    pass


# ---------------------------------------------------------------- the pool and the deck

def load_pool(path=POOL_PATH):
    """The registry's entries (gallery-boss/pool.json), or [] when it isn't there."""
    try:
        with open(path, encoding='utf-8') as f:
            return list(_json.load(f).get('cards') or [])
    except Exception:  # noqa: BLE001
        return []


def _is_dt(entry):
    return str(entry.get('rarity') or '').endswith('DETERMINATION')


def build_deck(cards, rng, size=DECK_SIZE):
    """(card ids, quest artifact ids) for the boss's deck.

    1 random DT card from the pool (its quest too), then random non-DT cards at their maximum legal
    copies (pool.json "copies": Legendary 1, Epic 2, Rare/Common/Base 3) until `size`. A card whose
    copies would overshoot is skipped for one that fits; the last slots are filled with fewer copies
    when nothing fits. A pool too small for 25 repeats cards (and an empty one gives Dummies)."""
    usable = [c for c in cards if c.get('deck') and c.get('id') and (c.get('copies') or 0) > 0]
    dts = [c for c in usable if _is_dt(c)]
    rest = [c for c in usable if not _is_dt(c)]
    ids, quests = [], []

    def take(c, n):
        ids.extend([c['id']] * n)
        if c.get('quest') and c['quest'] not in quests:
            quests.append(c['quest'])

    if dts:
        take(rng.choice(dts), 1)
    order = list(rest)
    rng.shuffle(order)
    skipped = []
    for c in order:
        room = size - len(ids)
        if room <= 0:
            break
        if c['copies'] <= room:
            take(c, c['copies'])
        else:
            skipped.append(c)
    for c in skipped:
        room = size - len(ids)
        if room <= 0:
            break
        take(c, min(c['copies'], room))
    while len(ids) < size and rest:
        take(rng.choice(rest), 1)
    while len(ids) < size:
        ids.append(DUMMY)
    return ids, quests


def build_all(cards):
    """Bad Time: every deck card of the pool once (DTs included), and every quest they start."""
    ids, quests = [], []
    for c in cards:
        if c.get('deck') and c.get('id') and (c.get('copies') or 0) > 0:
            ids.append(c['id'])
            if c.get('quest') and c['quest'] not in quests:
                quests.append(c['quest'])
    return (ids or [DUMMY] * DECK_SIZE), quests


def all_artifacts(cards):
    """Bad Time: every tagged non-token gallery artifact."""
    return [c['artifact'] for c in cards if c.get('artifact') and c.get('boss')]


def pick_artifacts(cards, rng):
    """The boss's own artifacts from the tagged non-token gallery artifacts ("boss": true), by UC's
    rule: one Legendary, or two others (one when only one is tagged)."""
    arts = [c for c in cards if c.get('artifact') and c.get('boss')]
    legs = [c['artifact'] for c in arts if str(c.get('rarity') or '').endswith('LEGENDARY')]
    others = [c['artifact'] for c in arts if c['artifact'] not in legs]
    options = [[a] for a in legs]
    if len(others) >= 2:
        options += [[a, b] for i, a in enumerate(others) for b in others[i + 1:]]
    elif others:
        options.append(list(others))
    return list(rng.choice(options)) if options else []


# ---------------------------------------------------------------- dialogue (portraits come later)
# A line is a translation key (its text in wz_text.ENTRIES) and a portrait (/images/portraits/<avatar>.png).
# say() queues it; match.py sends it to the page as UC's own getDialog right after that engine step.

LINES = {}  # key -> (text, avatar); filled in when the portraits are there


def say(game, key, *, force=False):
    text, avatar = LINES.get(key, (None, None))
    if text is None:
        return
    try:
        import wz_text
        wz_text.ENTRIES[key] = text
    except ImportError:
        pass
    q = getattr(game, 'wz_dialogs', None)
    if q is None:
        q = game.wz_dialogs = []
    q.append({'translationId': key, 'avatar': avatar, 'sound': None, 'force': bool(force)})


# ---------------------------------------------------------------- soul

@soul(
    'GALLERY',
    name="Gallery",
    description=PASSIVE,
    image=ExistingImage("Gallery"),
)
class GallerySoul(Soul):
    def game_start(self, ctx):
        # Swap the 25 placeholder Dummies for the gallery deck (only when hand + deck are exactly those
        # placeholders, so a test can hand the boss a deck directly). Gallery artifacts' own game start
        # (e.g. The SOUL's ACT Button) may already be in hand: only the Dummies go.
        game = ctx.game
        me = game.player(self.controller_id)
        dummies = [c for c in list(me.hand.cards) + list(me.deck.cards) if c.template.id == DUMMY]
        if len(dummies) != DECK_SIZE:
            return
        in_hand = sum(1 for c in me.hand.cards if c.template.id == DUMMY)
        yield ((HAND | DECK) & (TEMPLATE_ID == DUMMY)).erase()
        hard = getattr(game, 'wz_boss_modes', {}).get(me.id, getattr(game, 'wz_boss_mode', 'normal')) == 'badtime'
        ids, quests = build_all(load_pool()) if hard else build_deck(load_pool(), game.rng)
        game.rng.shuffle(ids)
        game.wz_gallery_deck = list(ids)
        game.wz_balance = {}
        for tid in ids:
            me.deck.add(game.create_card(tid, controller_id=me.id, zone=CardZone.DECK))
        for _ in range(min(in_hand, len(me.deck.cards))):
            game.move_card(me.deck.cards[0], me.id, CardZone.HAND)
        # +1 HP for every card in the deck (the whole new deck, the opening hand included).
        me.max_hp += len(ids)
        me.hp += len(ids)
        game.wz_boss_max_hp = me.max_hp
        # Cards added this way don't get their own game start: the quests are added here.
        for qid in quests:
            t = game.content.artifacts.get(qid)
            if t is not None:
                yield YOU.add_artifact(ARTIFACT_BY_NAME(t.name))


# ---------------------------------------------------------------- the passive (hidden artifact)

@artifact(
    GALLERY_ID + 1,
    name="Balance",
    description=PASSIVE,
    rarity=ArtifactRarity.LEGENDARY,   # the deck check needs 1 Legendary (gallery artifacts are extras)
    image=ExistingImage("Doom"),
)
class Balance(Artifact):
    def turn_end(self, ctx, **kwargs):
        game = ctx.game
        me = game.player(self.controller_id)
        bal = getattr(game, 'wz_balance', None)
        if bal is None:
            bal = game.wz_balance = {}
        # Balance (X) on each card that already has it: in hand with 3+ counters, -1 cost (never below 0);
        # otherwise +1 counter, max 3 (wherever the card is). Then the passive: cards in hand without Balance get
        # Balance (1) (so a card's own Balance first acts at the next turn end).
        for cid in list(bal):
            c = game.entity(cid)
            if c is None or getattr(c, 'controller_id', None) != self.controller_id:
                continue
            if c.zone is CardZone.HAND and bal[cid] >= 3:
                if c.cost > 0:
                    yield RESOLVE_ENTITY(cid).buff(cost=-1, min_cost=0)
            else:
                bal[cid] = min(bal[cid] + 1, 3)     # "(max 3)" (user, 2026-12-06)
        for c in list(me.hand.cards):
            if c.id not in bal:
                bal[c.id] = 1


BLUEPRINT_GROUP = 0   # card test: which 20 gallery cards Pick a Blueprint shows (set by the page's dropdown)
SPAWN = None          # card test (1.9.2): what the next add-card command spawns instead of playing
                      # Pick a Blueprint: {'card': id, 'cost'/'attack'/'hp': n or None} or {'artifact': id}
                      # (set by match.py wz_spawn; run by match.py's add-card patch through spawn_effect)
GROUP_SIZE = 20

# ---------------------------------------------------------------- card test mode (Boss Mode tab: Test gallery cards)
# The "+ Custom card" button plays this (the engine's add-card command plays a card by this name): pick
# any gallery card for your hand; a card with a quest also starts that quest, as it would from the deck.

def _start_quest_for(ctx):
    picked = CHOICE_SELECTED.eval_optional_one(ctx=ctx)
    if picked is None:
        return None
    entry = next((c for c in load_pool() if c.get('id') == picked.template.id), None)
    qid = entry and entry.get('quest')
    me = ctx.game.player(ctx.source.controller_id)
    if not qid or any(getattr(a, 'definition_id', None) == qid for a in me.artifacts):
        return None
    t = ctx.game.content.artifacts.get(qid)
    return YOU.add_artifact(ARTIFACT_BY_NAME(t.name)) if t is not None else None


def _script(fn):
    from deltacards.engine.effects import EffectBase, EffectResult, effectify

    class Script(EffectBase):
        def __call__(self, *, ctx, **kwargs):
            out = fn(ctx)
            if out is not None:
                return (yield from effectify(out)(ctx=ctx, **kwargs))
            return EffectResult(success=True)
            yield  # noqa (a generator)
    return Script()


@card(
    GALLERY_ID + 50,
    name="Pick a Blueprint",
    description="Look at the 20 gallery cards picked next to the button. Choose one to add to your hand (its quest starts too). Earn {{GOLD}} equal to its {{COST}}.",
    rarity=CardRarity.TOKEN,
    cost=0,
    image=ExistingImage("Create_a_Machine"),
)
class PickABlueprint(Spell):
    magic = _script(lambda ctx: _blueprint_choice(ctx))


def _quest_of(card_id):
    entry = next((c for c in load_pool() if c.get('id') == card_id), None)
    return entry and entry.get('quest')


def spawn_effect(game, spec):
    """The page's spawner (1.9.2): an effect adding a card (with new base stats) to your hand, or an
    artifact to yours. match.py runs it in place of the add-card command when SPAWN is set, so no
    card is played for it and a full hand only stops cards. None when the id isn't in the engine."""
    if spec.get('artifact'):
        t = game.content.artifacts.get(int(spec['artifact']))
        # (AddArtifact itself skips one you already have)
        return YOU.add_artifact(ARTIFACT_BY_NAME(t.name)) if t is not None else None
    tid = int(spec.get('card') or 0)
    try:
        game.content.cards.get(tid)   # (raises for an id the engine doesn't have)
    except KeyError:
        return None
    stats = {k: max(0, min(99, int(spec[k]))) for k in ('cost', 'attack', 'hp') if spec.get(k) is not None}
    eff = ((CARD_LIBRARY & (TEMPLATE_ID == tid)) >> GENERATE_CARD(creator=None)).to_hand()
    if stats:
        eff = eff.to(HAND[-1].set_base_stats(**stats))
    qid = _quest_of(tid)
    q = game.content.artifacts.get(qid) if qid else None
    if q is not None:
        eff = eff >> YOU.add_artifact(ARTIFACT_BY_NAME(q.name))
    return eff


def _group_ids():
    """This group's 20 gallery card ids (in id order, the same order as the page's dropdown)."""
    ids = sorted(c['id'] for c in load_pool() if c.get('id'))
    if not ids:
        return []
    g = max(0, min(BLUEPRINT_GROUP, (len(ids) - 1) // GROUP_SIZE))
    return ids[g * GROUP_SIZE:(g + 1) * GROUP_SIZE]


def _blueprint_choice(ctx):
    ids = _group_ids()
    if not ids:
        return None
    return YOU.choose(
        (CARD_LIBRARY & IS_CUSTOM_CONTENT & (TEMPLATE_ID >= ids[0]) & (TEMPLATE_ID <= ids[-1])) >> GENERATE_CARD()
    ).to(
        CHOICE_SELECTED.to_hand()
        >> YOU.earn_gold(CHOICE_SELECTED.cost)
        >> _script(_start_quest_for)
    )

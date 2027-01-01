
import js
from deltacards.app.websocket.connection import SocketClosed
from deltacards.app.websocket.config import ServerConfig
from deltacards.app.websocket.games import HostedGame
from deltacards.app.websocket.session import WebSocketSession
from deltacards.model.enums import PlayerId
from deltacards.engine.runner import EngineUpdate
from deltacards.app.websocket.config import PresentationConfig, WAIT_TIMES
import deltacards.app.websocket.adapter as wz_adapter

# Present matches as UC's own PvE mode: no turn timer, no XP/gold panel on the end screens,
# surrender allowed on any turn.
wz_adapter.DEFAULT_GAME_TYPE = 'STORY'

# Don't show an effect "firing" (getDoingEffect / soul / artifact / enchant + its battle log)
# when nothing under it changed anything, e.g. Butler Ralsei's Support with Program (1) and no
# gold: the only step under it is a SpendGold with no result. Deltacards only checks that some
# step exists; we check that some step (at any depth) had a result or affected something.
from deltacards.model.enums import Ability as _WzAbility
_wz_orig_effect = wz_adapter.FrontendAdapter._effect_source_event
def _wz_effect_source_event(self, *, result, record, records, viewer_id, visible_card_ids=None):
    ids = {record.id}
    did_something = False
    for r in records:
        if r.id != record.id and r.group_id == record.group_id and r.parent_id in ids:
            ids.add(r.id)
            if r.display_results or r.affected_ids:
                did_something = True
                break
    if not did_something:
        return None, None
    event, log = _wz_orig_effect(self, result=result, record=record, records=records, viewer_id=viewer_id, visible_card_ids=visible_card_ids)
    if event is not None and event.get('action') == 'getDoingEffect':
        # Undercards' own lengths (measured in recorded matches): a spell glows for 1.5 s; a Dust shows the dead monster
        # in the middle for 1 s, then glows for 1 s (the card before the glow is added in _wz_uc_effects).
        waits = self.config.presentation
        if isinstance(result.entity, wz_adapter.MonsterSnapshot):
            if getattr(result, 'ability', None) is _WzAbility.DUST:
                event['waitTime'] = waits.wait_time('DUST_WAIT')
                event['wzDust'] = True
        else:
            event['waitTime'] = waits.wait_time('SPELL_EFFECT_WAIT')
    return event, log
wz_adapter.FrontendAdapter._effect_source_event = _wz_effect_source_event

# "Affected" (the pink look of what an effect hits): Deltacards counts a player as soon as a step has to do with them, also when
# they only get gold, draw or start a turn, so "Gain 2 G" looked like it hit somebody. Now only when it's about their HP.
# And nothing at all for steps that only take notes (nothing on the card changes).
_WZ_HP_ACTIONS = {'Damage', 'Heal', 'Kill', 'Buff', 'SetPlayerHP', 'Attack', 'CombatDamage', 'AttackAftermath'}
_WZ_NOTES = {'SetTag', 'ScheduleEffect', 'EmitPlayResults', 'RemoveCardFromStack'}
_wz_orig_affected = wz_adapter.FrontendAdapter._affected_entities
def _wz_affected_entities(self, *, root, records, **kw):
    cards, slots, players = _wz_orig_affected(self, root=root, records=[r for r in records if r.id == root.id or r.action_name not in _WZ_NOTES], **kw)
    if players:
        hit = set()
        for r in self._descendants(root, records):
            for x in r.results:
                if isinstance(x, (wz_adapter.EntityDamagedResult, wz_adapter.EntityHealedResult)):
                    hit.update([x.target_id] if isinstance(x.target_id, PlayerId) else [])
            if r.action_name in _WZ_HP_ACTIONS:
                hit.update(i for i in r.affected_ids if isinstance(i, PlayerId))
        players = [p for p in players if p in hit]
    return cards, slots, players
wz_adapter.FrontendAdapter._affected_entities = _wz_affected_entities

# How the match ended, for those who watch it (watch-view.js).
_wz_orig_result = wz_adapter.FrontendAdapter.game_result_event
def _wz_game_result_event(self, viewer_id):
    ev = _wz_orig_result(self, viewer_id)
    if str(self.game.termination_reason or '') == 'surrender' or getattr(self.game, 'wz_surrendered', False):
        ev['wzCause'] = 'surrender'
    return ev
_wz_orig_surrender = WebSocketSession._handle_surrender
async def _wz_handle_surrender(self, data):
    if self.hosted.game.setup_complete and not self.hosted.game.game_over:
        self.hosted.game.wz_surrendered = True
    await _wz_orig_surrender(self, data)
WebSocketSession._handle_surrender = _wz_handle_surrender
wz_adapter.FrontendAdapter.game_result_event = _wz_game_result_event

# Names ending in invisible zero-width characters ("Bomb​"): the catalog refuses two cards with
# the same name, so boss cards that reuse a real card's name end in one or more zero-width spaces.
# They are stripped from everything the page sees (game.js builds file names, e.g. a card's theme
# /musics/cards/<name>.ogg, from the name).
import re as _wz_re
_WZ_TAG = _wz_re.compile('[\u200b\u200c\u200d\u2060\ufeff]+')
def wz_display_name(n):
    return _WZ_TAG.sub('', n) if isinstance(n, str) else n
import deltacards.app.websocket.serializers as wz_ser
_wz_orig_card_view = wz_ser.ViewSerializer.card_view
def _wz_card_view(self, card):
    r = _wz_orig_card_view(self, card)
    # Ranged (Asgore's custom keyword, granted by Royal Guard 4): UC draws images/powers/Ranged.png.
    ranged = getattr(getattr(self, 'game', None), 'wz_ranged', None)
    if ranged and card.id in ranged and not getattr(card, 'silenced', False) and isinstance(r.get('statuses'), list):
        if not any(st.get('name') == 'Ranged' for st in r['statuses']):
            r['statuses'] = r['statuses'] + [{'name': 'Ranged', 'counter': 0, 'displayCounter': False}]
    # Burn (Toriel's stacking status): UC draws images/powers/Burn.png with the amount; hover = status-burn.
    burns = getattr(getattr(self, 'game', None), 'wz_burn', None)
    if burns and isinstance(r.get('statuses'), list) and not getattr(card, 'silenced', False):
        n = burns.get(card.id, 0)
        zone = getattr(card, 'zone', None)
        if n > 0 and (zone is None or getattr(zone, 'name', '') == 'BOARD'):
            r['statuses'] = [st for st in r['statuses'] if st.get('name') != 'Burn'] + [{'name': 'Burn', 'counter': n, 'displayCounter': True}]
    # Balance (the Gallery boss's keyword): UC draws images/powers/Balance.png with the counter;
    # hover = status-balance. Shown wherever the card is visible (the boss's hand stays hidden).
    balance = getattr(getattr(self, 'game', None), 'wz_balance', None)
    if balance and isinstance(r.get('statuses'), list):
        n = balance.get(card.id, 0)
        if n > 0:
            r['statuses'] = [st for st in r['statuses'] if st.get('name') != 'Balance'] + [{'name': 'Balance', 'counter': n, 'displayCounter': True}]
    if isinstance(r.get('name'), str) and _WZ_TAG.search(r['name']):
        r['name'] = wz_display_name(r['name'])
    return r
wz_ser.ViewSerializer.card_view = _wz_card_view

# A custom soul's counter shows by the player's name, where UC shows a soul's lives.
_wz_orig_soul_view = wz_ser.ViewSerializer.soul_view
def _wz_soul_view(soul):
    v = _wz_orig_soul_view(soul)
    n = getattr(soul, 'counter', None)
    if isinstance(n, int) and n > 0:
        v['lives'] = n
    return v
wz_ser.ViewSerializer.soul_view = staticmethod(_wz_soul_view)

# Every boss shows LV 999 (Wiza: LV ???), wherever the game shows the opponent's level (its
# player views, and the owner of a caught card). Deltacards gives everyone LV 1. Set by wz_start.
WZ_BOSS_LEVEL = None
def _wz_boss_level(view, player_id):
    if WZ_BOSS_LEVEL is not None and player_id is PlayerId.P2 and isinstance(view, dict):
        view['level'] = WZ_BOSS_LEVEL
    return view
_wz_orig_conn_view = wz_ser.ViewSerializer.connection_player_view
wz_ser.ViewSerializer.connection_player_view = lambda self, player: _wz_boss_level(_wz_orig_conn_view(self, player), player.id)
_wz_orig_battle_view = wz_ser.ViewSerializer.battle_player_view
wz_ser.ViewSerializer.battle_player_view = lambda self, player: _wz_boss_level(_wz_orig_battle_view(self, player), player.id)
_wz_orig_caught_view = wz_ser.ViewSerializer._caught_card_view
def _wz_caught_view(self, card):
    r = _wz_orig_caught_view(self, card)
    if r is not None and getattr(getattr(card, 'caught_card', None), 'controller_id', None) is PlayerId.P2 and WZ_BOSS_LEVEL is not None:
        r['owner']['level'] = WZ_BOSS_LEVEL
    return r
wz_ser.ViewSerializer._caught_card_view = _wz_caught_view

# Enemy monsters that can attack get UC's green outline on the CPU's turn too: UC's server sends a
# getPlayableCards during the enemy's turn listing their ready monsters; Deltacards only sends the
# viewer's own. After each update where the CPU is about to act, send its ready attackers (no
# targets: nothing on the enemy side becomes clickable).
from deltacards.model.requests import PendingPlayerActionRequest as _WzActReq
# The CPU's whole turn is resolved in one go, so this is done per engine step: when a step leaves
# the CPU waiting for its next decision, its ready attackers are recorded and a getPlayableCards is
# added right after that step's events (an empty list clears the outline, e.g. after it attacks).
_wz_orig_capture_call = wz_adapter.FrontendUpdateCapture.__call__
_WZ_POINT_RESULTS = ('CardPlayedResult', 'AttackResolvedResult')
def _wz_capture_call(self, update):
    _wz_orig_capture_call(self, update)
    # Omega Flowey debug overlay: board points after each step where a card was played, an attack
    # resolved or the turn changed; sent in order with that step's events (the page shows it in sync).
    try:
        game = self.adapter.game
        fn = getattr(game, 'wz_points_fn', None)
        if fn is not None:
            # After every engine step (any event: plays, attacks, trades, deaths, buffs…), when the
            # numbers changed.
            text = json.dumps(fn(), default=str)
            if text != getattr(self, '_wz_pts_last', None):
                self._wz_pts_last = text
                if not hasattr(self, '_wz_pts'):
                    self._wz_pts = {}
                self._wz_pts[id(update)] = text
    except Exception as e:
        js.console.warn('[wzBoss] points: ' + repr(e))
    # Story-mode dialogue lines a boss queued during this step (game.wz_dialogs, e.g. gallery.say()).
    try:
        game = self.adapter.game
        lines = getattr(game, 'wz_dialogs', None)
        if lines:
            if not hasattr(self, '_wz_dlg'):
                self._wz_dlg = {}
            self._wz_dlg[id(update)] = list(lines)
            lines.clear()
    except Exception as e:
        js.console.warn('[wzBoss] dialogue: ' + repr(e))
    # Card themes the match itself starts (game.wz_jingles, card names): a card turning into another one (AFTERLIFE Flowey).
    try:
        names = getattr(self.adapter.game, 'wz_jingles', None)
        if names:
            if not hasattr(self, '_wz_jgl'):
                self._wz_jgl = {}
            self._wz_jgl[id(update)] = list(names)
            names.clear()
    except Exception as e:
        js.console.warn('[wzBoss] theme: ' + repr(e))
    try:
        game = self.adapter.game
        req = next((r for r in game.pending_requests.values()
                    if isinstance(r, _WzActReq) and (r.player_id is not self.viewer_id or getattr(self, '_wz_watched', False))), None)
        if req is not None and getattr(self, '_wz_last_req', None) != req.request_id:
            self._wz_last_req = req.request_id
            ready = []
            for act in self.adapter.runner._iter_attack_candidates(game.player(req.player_id)):
                if act.attacker_id not in ready:
                    ready.append(act.attacker_id)
            if not hasattr(self, '_wz_ready'):
                self._wz_ready = {}
            self._wz_ready[id(update)] = ready
    except Exception as e:
        js.console.warn('[wzBoss] enemy playable: ' + repr(e))
wz_adapter.FrontendUpdateCapture.__call__ = _wz_capture_call

# Undercards' own effects that Deltacards never asks for (1.10.0): the rising arrows for buffs and debuffs, the ATK and cost
# numbers, and the poison. Without them those changes just snap. Worked out from what the cards looked like before and after
# the step, so every way of changing stats has them. As in the game, HP buffs have arrows but no number.
_WZ_STAT_ACTIONS = {'Buff', 'SetStats', 'SetBaseStats', 'SwapStats', 'HalveStats'}
def _wz_uc_effects(adapter, step, events):
    out = []
    for ev in events:
        if ev.pop('wzDust', None):
            card = json.loads(ev['card'])
            out.append({'action': 'getShowCard', 'idPlayer': card.get('ownerId'), 'card': ev['card'], 'waitTime': ev['waitTime']})
        out.append(ev)
    if step is None or not adapter.config.presentation.emit_animation_events:
        return out
    try:
        stats, poison = {}, {}   # card id -> the engine step that changed it (pace.js keeps one step's messages together)
        for r in step.update.log_records or ():
            kind = stats if r.action_name in _WZ_STAT_ACTIONS else poison if r.action_name == 'AddKeyword' else None
            if kind is not None:
                for i in r.affected_ids:
                    if type(i) is int:
                        kind.setdefault(i, r.id)
        if not stats and not poison:
            return out
        old = {c['id']: c for c in step.before.board + step.before.hand}
        new = {c['id']: c for c in step.after.board + step.after.hand}
        has_kr = lambda c: any(x.get('name') == 'KR' for x in c.get('statuses') or ())
        for i in stats:
            a, b = old.get(i), new.get(i)
            if a is None or b is None:
                continue
            atk, hp, cost = (b.get(k, 0) - a.get(k, 0) for k in ('attack', 'maxHp', 'cost'))
            def add(name, **kw):
                out.extend(adapter._animation(name, target='MONSTER', idTarget=i, wzBuff=stats[i], **kw))
            if atk: add('ATTACK_BUFF' if atk > 0 else 'ATTACK_DEBUFF')
            if hp: add('HP_BUFF' if hp > 0 else 'HP_DEBUFF')
            if atk: add('ATTACK_STAT', value=atk)
            if cost: add('COST_STAT', value=cost)
        for i in poison:
            a, b = old.get(i), new.get(i)
            if a is not None and b is not None and has_kr(b) and not has_kr(a):
                out.extend(adapter._animation('POISON', idTarget=i))
    except Exception as e:      # only looks: never stops a match
        js.console.warn('[wzBoss] effects: ' + repr(e))
    return out

_wz_orig_render = wz_adapter.FrontendUpdateCapture.render
def _wz_render(self, final_update, *, synchronize):
    marks = getattr(self, '_wz_ready', None) or {}
    pts = getattr(self, '_wz_pts', None) or {}
    dlg = getattr(self, '_wz_dlg', None) or {}
    jgl = getattr(self, '_wz_jgl', None) or {}
    steps = {id(s.update): s for s in self.steps}
    adapter = self.adapter
    orig_tu = adapter.translate_update
    def tu(update, **kw):
        ev, logs = orig_tu(update, **kw)
        ev = _wz_uc_effects(adapter, steps.get(id(update)), ev)
        lines = dlg.get(id(update))
        if lines:
            import wz_text
            for ln in lines:
                # The line's text first (the page loads it into $.i18n), then UC's own dialogue event.
                ev = list(ev) + [{'action': 'wzText', 'entries': {ln['translationId']: wz_text.ENTRIES.get(ln['translationId'], '')}},
                                 dict(ln, action='getDialog')]
        # Undercards' own message for a card theme, so it plays in its place among the step's events. "Told" is what the page
        # knows these themes by (content.js themeName).
        ev = list(ev) + [{'action': 'getPlayJingle', 'jingle': f'Told {n}'} for n in jgl.get(id(update), ())]
        p = pts.get(id(update))
        if p is not None:
            ev = list(ev) + [{'action': 'wzPoints', 'points': p}]
        ready = marks.get(id(update))
        if ready is not None:
            ev = list(ev) + [{
                'action': 'getPlayableCards',
                'playableCards': json.dumps(ready),
                'playableNoTargets': '[]',
                'playableTriggers': '[]',
                'availableAttackTargets': '{}',
            }]
        return ev, logs
    adapter.translate_update = tu
    try:
        return _wz_orig_render(self, final_update, synchronize=synchronize)
    finally:
        del adapter.translate_update
        marks.clear()
        pts.clear()
        dlg.clear()
        jgl.clear()
wz_adapter.FrontendUpdateCapture.render = _wz_render

# Bosses: soul, artifacts (+ the hard mode's extra), HP, name. The cards/soul/artifacts themselves
# are Deltacards content files (BOSS_FILES on the page side).
WZ_BOSSES = {
    'sans': {'name': 'Sans', 'soul': 'SANS', 'hp': 1, 'artifacts': [6000101, 6000102], 'hard': [6000103], 'doubleDeck': True},
    # Asgore: his soul swaps the 25 placeholder Dummies for his 120-card deck at game start.
    'asgore': {'name': 'Asgore', 'soul': 'ASGORE', 'hp': 60, 'artifacts': [6100101], 'hard': [6100102]},
    # Toriel: same deck swap (100 cards); Heartburn gives Burn (shown as a status icon, see card_view).
    'toriel': {'name': 'Toriel', 'soul': 'TORIEL', 'hp': 30, 'artifacts': [6200101], 'hard': [6200102]},
    # Jevil: his soul swaps in 102 random picks from his 91-card Deltarune pool every encounter.
    'jevil': {'name': 'Jevil', 'soul': 'JEVIL', 'hp': 42, 'artifacts': [6300101], 'hard': [6300102]},
    # Muffet: 92-card Arachnid deck (option E); Spider Shindig = the Arachnid aura.
    'muffet': {'name': 'Muffet', 'soul': 'MUFFET', 'hp': 40, 'artifacts': [6400101], 'hard': [6400102]},
    # Omega Flowey: 100-card Plant deck; Your Best Nightmare hands him a Save and a Load each turn.
    'omega': {'name': 'Omega Flowey', 'soul': 'OMEGA_FLOWEY', 'hp': 30, 'artifacts': [6500101], 'hard': [6500102]},
    # The Gallery (secret): Balance (the passive, hidden) + gallery artifacts picked per match (gallery.py
    # pick_artifacts, added as extras); its soul swaps in a deck built from gallery-boss/pool.json.
    # Wiza (secret, the Card Gallery's boss): 15 HP + 1 per card in its deck (gallery.py). Balance (the
    # passive, hidden) + gallery artifacts as extras: a legal random pick, or all of them on Bad Time.
    'gallery': {'name': 'Wiza', 'soul': 'GALLERY', 'hp': 15, 'artifacts': [7100901], 'hard': [], 'gallery': True},
}

# Extra artifacts on top of the deck's own (e.g. add Croak without replacing anything): the deck
# check (1 legendary or 2 non-legendary) runs on the deck's own artifacts, then the extras are
# appended so the game starts with all of them.
import deltacards.app.websocket.games as wz_games
WZ_EXTRA_ARTS = set()
# The boss's soul, when the extras are the boss's: your own deck may hold the same artifact (a gallery one against
# Wiza), and there it counts as a normal artifact.
WZ_EXTRA_SOUL = None
_wz_orig_validate = wz_games.validate_deck_for_catalog
# The artifact rule uses Deltacards' rarities, which can lag behind the game's (Seedlings is
# Legendary in the pinned engine but not in the game since a later season). The deck is a saved
# Undercards deck the game already accepts, so a rarity disagreement must not lock the player
# out: if only the artifact rule fails, check the rest of the deck with a stand-in Legendary
# artifact and keep the deck's own artifacts (each must still exist in the engine).
WZ_STANDIN_ART = 12  # Science (Legendary)
_WZ_ART_RULE = ('A deck requires one Legendary Artifact', 'Token Artifacts cannot be placed in a deck')
# Custom souls (wz_ir_ext 26): a deck may also have spells of the souls its soul lists. The engine only knows "the same
# soul", so those spells are checked as a plain monster and put back. WZ_TEST_SOUL: Test my Card plays a saved Undercards
# deck as the soul being tested, whatever spells that deck has.
WZ_TEST_SOUL = None
WZ_STANDIN_CARD = 1  # Dummy
def _wz_validate_cards(deck, content):
    soul = content.souls.get(deck.get('soul')) if isinstance(deck.get('soul'), str) else None
    if not hasattr(soul, 'wz_spell_souls'):
        return _wz_orig_validate(deck, content)
    from wz_ir_ext import soul_takes
    cards, test = list(deck.get('cardIds') or []), WZ_TEST_SOUL == deck['soul']
    def ok(cid):
        try:
            s = getattr(content.cards.get(cid), 'soul_id', None)
        except KeyError:
            return False
        return s is not None and (test or soul_takes(soul, s))
    out = _wz_orig_validate(dict(deck, cardIds=[WZ_STANDIN_CARD if ok(c) else c for c in cards]), content)
    out['cardIds'] = tuple(cards)
    return out
def _wz_validate_core(deck, content):
    try:
        return _wz_validate_cards(deck, content)
    except ValueError as e:
        if not any(m in str(e) for m in _WZ_ART_RULE):
            raise
        arts = list(deck.get('artifactIds') or [])
        if not 1 <= len(arts) <= 2:
            raise
        for a in arts:
            if a not in content.artifacts:
                raise ValueError(f'Deck uses unknown Artifact ID {a}')
        base = dict(deck)
        base['artifactIds'] = [WZ_STANDIN_ART]
        out = _wz_validate_cards(base, content)
        out['artifactIds'] = tuple(arts)
        print('[wz] artifact rarity differs from the engine; the deck\'s artifacts are kept:', arts)
        return out
def _wz_validate(deck, content):
    arts = list(deck.get('artifactIds') or [])
    extra = [a for a in arts if a in WZ_EXTRA_ARTS] if WZ_EXTRA_SOUL is None or deck.get('soul') in (WZ_EXTRA_SOUL if isinstance(WZ_EXTRA_SOUL, set) else (WZ_EXTRA_SOUL,)) else []
    if not extra:
        return _wz_validate_core(deck, content)
    base = dict(deck)
    base['artifactIds'] = [a for a in arts if a not in WZ_EXTRA_ARTS]
    out = _wz_validate_core(base, content)
    for a in extra:
        if a not in content.artifacts:
            raise ValueError(f'Deck uses unknown Artifact ID {a}')
    out['artifactIds'] = tuple(out['artifactIds']) + tuple(extra)
    return out
wz_games.validate_deck_for_catalog = _wz_validate

class WzSocket:
    def __init__(self):
        self.q = asyncio.Queue()
    async def receive(self):
        item = await self.q.get()
        if item is None:
            raise SocketClosed
        return item
    async def send_text(self, text):
        js.wzBossDeliver_(text)
    async def close(self, *, code, reason):
        js.wzBossClosed_(code)

# Boss AI (py/ai.py): on for every boss, both modes. 'sims' caps the turn simulations per decision,
# 'time' the seconds spent planning one (the page waits while the boss plans). Console:
# wzBoss.python("wz_ai_set(False)") turns it off for the next fight (random AI, as before).
WZ_AI = {'on': True, 'sims': 150, 'time': 2.5}

def wz_ai_set(on=True, sims=None, secs=None):
    WZ_AI['on'] = bool(on)
    if sims is not None:
        WZ_AI['sims'] = int(sims)
    if secs is not None:
        WZ_AI['time'] = float(secs)
    return json.dumps(WZ_AI)

def wz_ai_stats():
    import wz_ai
    st = dict(wz_ai.STATS)
    ps = st.pop('plan_s')
    st['plan_s_avg'] = round(sum(ps) / len(ps), 2) if ps else None
    st['plan_s_max'] = round(max(ps), 2) if ps else None
    g = WZ_HOSTED.game if WZ_HOSTED else None
    st['error'] = getattr(g, 'wz_ai_error', None)
    st['plan'] = getattr(g, 'wz_ai_plan', None) and {k: str(v) for k, v in g.wz_ai_plan.items()}
    return json.dumps(st)

WZ_SOCK = None
WZ_TASK = None
WZ_HOSTED = None

def wz_omega_tune(values_json):
    # Start window: Omega Flowey's Save/Load thresholds for this match (boss file's tune()).
    import sys
    values = json.loads(values_json)
    for m in list(sys.modules.values()):
        if hasattr(m, 'OMEGA_DECK') and hasattr(m, 'tune'):
            return json.dumps(m.tune(values))
    return 'null'

def wz_points():
    # Debug overlay (Omega Flowey): board points of both sides, from the boss file's points_summary.
    g = getattr(WZ_HOSTED, 'game', None)
    fn = getattr(g, 'wz_points_fn', None)
    if fn is None:
        return ''
    try:
        return json.dumps(fn(), default=str)
    except Exception as e:
        return json.dumps({'error': repr(e)})

# Card test (1.10.0): cards made in Wizascript's DC Editor (the page reads its IndexedDB and hands the
# pack over with wz_set_editor_pack) go into the catalog on top of the gallery's, so the Card Spawner
# lists them. Their blocks need the editor's block extensions (wz_ir_ext.py). A card the engine
# refuses is left out (named in WZ_EDITOR['skipped']); the rest still load.
WZ_EDITOR = {'pack': None, 'ids': {}, 'skipped': [], 'trace': False}

def wz_trace(on):
    # 1.10.0 (DC Editor 0.29.0): opened from the editor's Test my Card, the editor cards are compiled with block
    # tracing on, so the editor can light up each block as it runs (wz_ir_ext 25; it changes nothing in the match)
    WZ_EDITOR['trace'] = bool(on)
    return True

def wz_trace_take():
    # The steps since the last call: [{cid, node, turn}] (the page sends them to the editor's tab)
    try:
        import wz_ir_ext
        return json.dumps(wz_ir_ext.trace_take() if hasattr(wz_ir_ext, 'trace_take') else [])
    except Exception:
        return '[]'

def wz_set_editor_pack(text):
    WZ_EDITOR['pack'] = json.loads(text) if text else None
    WZ_EDITOR['ids'], WZ_EDITOR['skipped'] = {}, []
    return True

def _wz_add_editor_cards(base):
    import wz_ir_ext  # the editor's new blocks
    from deltacards.scripted.builder import ScriptedContentValidationError, build_scripted_catalog
    from deltacards.scripted.limits import ScriptedContentLimits
    # Both players' cards, their tokens and every gallery card random effects can make are one pack. The engine's limits for one
    # (128 cards) are meant for a server; a card's own limits stay as they are.
    limits = ScriptedContentLimits(max_pack_bytes=64 * 1024 * 1024, max_entities=20_000, max_ir_nodes_per_pack=5_000_000)
    pack = dict(WZ_EDITOR['pack'])
    ents = [e for e in pack.get('entities') or [] if isinstance(e, dict)]
    # A soul that's already there (the gallery's Switch) stays the one it is: a copy with its number would stop the match from loading.
    ents = [e for e in ents if not ((e.get('definition') or {}).get('wzSoul') is not None and wz_ir_ext.soul_key(str(e.get('contentId'))) in base.souls)]
    names = {e.get('contentId'): (e.get('definition') or {}).get('name', '?') for e in ents}
    skipped, marks, build = [], {}, None
    tr = getattr(wz_ir_ext, 'TRACE', None) if WZ_EDITOR['trace'] else None
    while ents:
        try:
            if tr is not None:
                wz_ir_ext.trace_reset()
                tr['on'] = True
            build = build_scripted_catalog(dict(pack, entities=ents), base=base, limits=limits)
            break
        except ScriptedContentValidationError as e:
            problems = e.diagnostics
        finally:
            if tr is not None:
                tr['on'] = False
        # A card may be named like one that's already there (the game's, a gallery card, another of yours): the engine wants
        # different names, so it gets an invisible mark (wz_display_name takes it off again on the page).
        twins = {d.entity_id for d in problems if d.entity_id and _wz_re.search(r'conflicts with existing (card|artifact) content|is used more than once', d.message)}
        twins = {c for c in twins if marks.get(c, 0) < 6}
        if twins:
            for c in twins:
                marks[c] = marks.get(c, 0) + 1
            ents = [dict(e, definition=dict(e['definition'], name=e['definition']['name'] + '\u200b')) if e.get('contentId') in twins else e for e in ents]
            continue
        bad = {d.entity_id for d in problems}
        if not bad or None in bad:
            skipped += [{'id': e.get('contentId'), 'name': names.get(e.get('contentId')), 'why': problems[0].message} for e in ents]
            ents = []
            break
        why = {}
        for d in problems:
            why.setdefault(d.entity_id, d.message)
        skipped += [{'id': c, 'name': names.get(c), 'why': why[c]} for c in bad]
        ents = [e for e in ents if e.get('contentId') not in bad]
    WZ_EDITOR['skipped'] = skipped
    if build is None:
        return base
    WZ_EDITOR['ids'] = dict(build.assigned_ids)
    for e in ents:   # a custom soul's id is its name in the game
        if (e.get('definition') or {}).get('wzSoul') is not None:
            WZ_EDITOR['ids'][e['contentId']] = wz_ir_ext.soul_key(e['contentId'])
    return build.catalog

def wz_editor_state():
    # What the page shows: how many editor cards loaded, which were left out and why, and
    # contentId -> engine id (Test my Card picks cards by content id).
    return json.dumps({'loaded': len(WZ_EDITOR['ids']), 'skipped': WZ_EDITOR['skipped'], 'ids': WZ_EDITOR['ids']})

# "A random card of the whole game" has one source in the engine. game.wz_library says which cards it gives (None: all that are
# loaded): ('only', ids) = the game's own and these; ('not', ids) = everything but these. The gallery cards in question are the
# ones the gallery's owner allows, without the players' Blacklists (deltacards/collection.js).
from deltacards.dsl import selectors as _wz_selectors
_wz_orig_library = _wz_selectors.CardLibrarySelector.eval
def _wz_card_library(self, ctx, **kw):
    rule = getattr(ctx.game, 'wz_library', None)
    if rule is None:
        return _wz_orig_library(self, ctx, **kw)
    kind, ids = rule
    if kind == 'only':
        return [t for t in ctx.game.content.cards.ordered_templates if t.id < 1_500_000 or t.id in ids]
    return [t for t in _wz_orig_library(self, ctx, **kw) if t.id not in ids]
_wz_selectors.CardLibrarySelector.eval = _wz_card_library
WZ_RANDOM = {'rule': None}

def wz_allow_random(text):
    # A boss match (not the Wiza fight): {pool: [ids that are allowed], hold: [content ids that aren't]}
    d = json.loads(text)
    allowed = set(d.get('pool') or [])
    hold = {t.id for t in CATALOG.cards.ordered_templates if 7_100_000 < t.id < 7_100_900 and t.id not in allowed}
    hold |= {i for i in (WZ_EDITOR['ids'].get(c) for c in d.get('hold') or []) if isinstance(i, int)}
    WZ_RANDOM['rule'] = ('not', frozenset(hold)) if hold else None
    return len(hold)

# The gallery's cards (the page puts them in /dc/wz_gallery) are built once, over the game's; a match's boss and your own cards go on
# top of that. In an engine that was saved started (saved-engine.js) they're in here already, whether this match uses them or not.
WZ_POOL = {'catalog': None, 'on': False, 'edits': {}}
WZ_SAVED = None      # that engine's own mark: what it was made from

def _wz_over(base, folder):
    from pathlib import Path
    from deltacards.content.catalog import ContentBuilder
    from deltacards.content.discovery import load_custom_content
    b = ContentBuilder(base=base)
    b.add_modules(load_custom_content([Path(folder)]))
    if base is not WZ_STANDARD:
        _wz_apply_edits(b)
    return b.finalize()      # (this reads the cards' picture files, so it's done for every match)

# The numbers and the rarity their posts have now, where they're not what the cards were built with ({ id: { cost, attack, hp,
# rarity, extension } }, deltacards/collection.js poolEdits).
def wz_pool_edits(text):
    WZ_POOL['edits'] = {int(k): v for k, v in json.loads(text).items()}
    return len(WZ_POOL['edits'])

def _wz_apply_edits(b):
    import dataclasses
    from deltacards.model.enums import CardRarity, Expansion
    from deltacards.model.templates import MonsterTemplate
    for cid, e in WZ_POOL['edits'].items():
        t = b._card_templates.get(cid)
        if t is None:
            continue
        new = {k: int(e[k]) for k in ('cost', 'attack', 'hp') if k in e and (k == 'cost' or isinstance(t, MonsterTemplate))}
        if e.get('rarity') in CardRarity.__members__:
            new['rarity'] = CardRarity[e['rarity']]
        if e.get('extension') in Expansion.__members__:
            new['expansion'] = Expansion[e['extension']]
        b._card_templates[cid] = dataclasses.replace(t, **new)

def wz_use_pool(on):
    WZ_POOL['on'] = bool(on)
    if on and WZ_POOL['catalog'] is None:
        WZ_POOL['catalog'] = _wz_over(WZ_STANDARD, '/dc/wz_gallery')
    return True

def wz_build(with_custom):
    # The match's catalog: the game's cards, the gallery's when it uses them, and /dc/custom_content (the boss, or the user's
    # cards + debug.py). Returns what the page needs to show them: Deltacards' frontend view + translations.
    global CATALOG
    CATALOG = _wz_over(WZ_POOL['catalog'] if WZ_POOL['on'] else WZ_STANDARD, '/dc/custom_content') if with_custom else WZ_STANDARD
    if with_custom and WZ_EDITOR['pack']:
        CATALOG = _wz_add_editor_cards(CATALOG)
    view = CATALOG.frontend.custom_content_view()
    tr = CATALOG.presentation.localization_entries('en')
    tr = {k: (wz_display_name(v) if k.startswith(('card-name-', 'artifact-name-')) else v) for k, v in tr.items()}
    # A card with no text (e.g. Sans's Apoca Duck) would show its key ("card-6000007") on the page:
    # $.i18n treats an empty message as missing. A zero-width space shows nothing.
    tr = {k: (v if v or not k.startswith('card-') else '\u200b') for k, v in tr.items()}
    import wz_text
    tr.update(wz_text.ENTRIES)
    for c in view.get('cards', []):
        c['name'] = wz_display_name(c.get('name'))
    for a in view.get('artifacts', []):
        a['name'] = wz_display_name(a.get('name'))
    # Custom (CustomImage) art: Deltacards publishes it at /content-assets/<hash>; hand the bytes
    # to the page, which serves them under the names the game asks for.
    import base64
    assets = {}
    def _collect(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, str) and x.startswith('/content-assets/'):
                    a = CATALOG.presentation.asset_at_url(x)
                    if a is not None and x not in assets:
                        assets[x] = {'type': a.content_type, 'b64': base64.b64encode(a.data).decode()}
                else:
                    _collect(x)
        elif isinstance(v, list):
            for x in v:
                _collect(x)
    _collect(view)
    # spells of several souls (wz_ir_ext 26, 27): their names are drawn in all their colours
    multi = {}
    for t in CATALOG.cards.templates:
        souls = getattr(getattr(t, 'soul_id', None), 'souls', None)
        if souls and len(souls) > 1:
            first = str.__str__(t.soul_id)
            multi[t.id] = [first] + sorted(str(s) for s in souls if str(s) != first)
    return json.dumps({'view': view, 'translations': tr, 'assets': assets, 'multi': multi}, default=str)

def _wz_custom_deck(deck, mix, art_mode):
    import random
    from deltacards.model.artifacts import ArtifactRarity
    from deltacards.model.enums import CardRarity
    from deltacards.model.templates import SpellTemplate
    view = CATALOG.frontend.custom_content_view()
    ids = view['contentIds']
    notes = []
    if mix:
        pool = []
        for cid in ids.get('card', []):
            if cid >= 1_500_000:
                continue  # rashidsh's debug cards
            t = CATALOG.cards.get(cid)
            if t.rarity is CardRarity.TOKEN:
                continue
            if isinstance(t, SpellTemplate) and t.soul_id != deck['soul']:
                continue
            pool.append(cid)
        cards = list(deck['cardIds'])
        slots = random.sample(range(25), min(24, 2 * len(pool)))
        for i, slot in enumerate(slots):
            cards[slot] = pool[i // 2]
        deck['cardIds'] = cards
        notes.append(f'mixed in {len(slots)} custom cards')
    WZ_EXTRA_ARTS.clear()
    if art_mode == 'add' and ids.get('artifact'):
        aid = ids['artifact'][0]
        deck['artifactIds'] = [a for a in deck['artifactIds'] if a != aid] + [aid]
        WZ_EXTRA_ARTS.add(aid)
        notes.append(f'added artifact {aid} to {deck["artifactIds"][:-1]}')
    elif art_mode == 'replace' and ids.get('artifact'):
        aid = ids['artifact'][0]
        legendary = lambda a: CATALOG.artifacts[a].rarity is ArtifactRarity.LEGENDARY
        if legendary(aid):
            arts = [aid]
        else:
            others = [a for a in deck['artifactIds'] if not legendary(a) and a != aid][:1]
            if not others:
                others = [next(a for a, t in CATALOG.artifacts.items() if t.rarity is ArtifactRarity.COMMON and a != aid and a not in ids['artifact'])]
            arts = [aid] + others
        deck['artifactIds'] = arts
        notes.append(f'artifacts {arts}')
    return deck, notes

def wz_push(text):
    if WZ_SOCK is not None:
        WZ_SOCK.q.put_nowait(text)

def _wz_gallery_module():
    import sys
    return next((m for m in list(sys.modules.values()) if hasattr(m, 'build_deck') and hasattr(m, 'pick_artifacts')), None)

def wz_gallery_group(n):
    # Card test: which group of 20 gallery cards the next Pick a Blueprint shows (the page's dropdown).
    gm = _wz_gallery_module()
    if gm is not None:
        gm.BLUEPRINT_GROUP = max(0, int(n))
    return True

# Card test (1.9.2): when the page has set a spawn (wz_spawn), the add-card command adds that card or
# artifact straight away (gallery.py spawn_effect) instead of playing Pick a Blueprint. Same rules as
# the command: only while it's your move.
_wz_orig_add_card = WebSocketSession._handle_add_card
async def _wz_add_card(self, data):
    gm = _wz_gallery_module()
    spec = getattr(gm, 'SPAWN', None) if gm is not None else None
    if not spec:
        return await _wz_orig_add_card(self, data)
    gm.SPAWN = None
    from deltacards.model.requests import PendingPlayerActionRequest
    request = self._current_request()
    if not isinstance(request, PendingPlayerActionRequest):
        await self._reject_generic_action()
        return
    game = self.hosted.game
    eff = gm.spawn_effect(game, spec)
    if eff is None:
        await self._reject_generic_action()
        return
    del game.pending_requests[request.request_id]
    game.enqueue_actions(eff, source=game.player(self.player_id))
    update, capture = self._advance_with_capture()
    await self._emit_update(update, synchronize=True, capture=capture)
WebSocketSession._handle_add_card = _wz_add_card

def wz_spawn_state():
    # Card test: { hand: cards in your hand (a spawned card needs a free slot), max, myMove: whether
    # the engine is waiting for your action (spawning only works then) }.
    g = getattr(WZ_HOSTED, 'game', None)
    try:
        from deltacards.model.enums import PlayerId
        from deltacards.model.requests import PendingPlayerActionRequest
        from deltacards.engine.constants import MAX_HAND_SIZE
        mine = any(isinstance(r, PendingPlayerActionRequest) and getattr(r, 'player_id', PlayerId.P1) is PlayerId.P1 for r in g.pending_requests.values())
        return json.dumps({'hand': len(g.player(PlayerId.P1).hand.cards), 'max': MAX_HAND_SIZE, 'myMove': mine})
    except Exception as e:
        return json.dumps({'hand': 0, 'max': 7, 'myMove': True, 'error': repr(e)})

def wz_spawn(spec_json):
    # Card test (1.9.2): what the next "Pick a Blueprint" (the page's deltacardsAddCard) adds to your
    # hand or your artifacts instead of the gallery choice. None/'' clears it.
    gm = _wz_gallery_module()
    if gm is None:
        return False
    gm.SPAWN = json.loads(spec_json) if spec_json else None
    return True

def wz_spawn_list():
    # Card test (1.9.2): everything the spawner can add. cards: [id, name, isMonster, cost, atk, hp,
    # rarity, custom]; artifacts: [id, name, rarity, gallery]. Rashidsh's debug cards and the spawner's
    # own card are left out, and so are hidden boss artifacts.
    from deltacards.model.templates import MonsterTemplate
    gm = _wz_gallery_module()
    own = getattr(gm, 'GALLERY_ID', 7_100_900) if gm else 7_100_900
    gallery_arts = {c['artifact'] for c in (gm.load_pool() if gm else []) if c.get('artifact')}
    _wz_editor_ids = set(WZ_EDITOR['ids'].values())
    cards = []
    for t in CATALOG.cards.templates:
        if 1_500_000 <= t.id < 1_600_000 or own <= t.id < own + 100:
            continue
        m = isinstance(t, MonsterTemplate)
        cards.append([t.id, _WZ_TAG.sub('', t.name), 1 if m else 0, t.cost, t.attack if m else None, t.hp if m else None,
                      t.rarity.name, 2 if t.id in _wz_editor_ids else 1 if CATALOG.is_custom('card', t.id) else 0])
    arts = []
    for aid, a in CATALOG.artifacts.items():
        if 1_500_000 <= aid < 1_600_000 or own <= aid < own + 100:
            continue
        arts.append([aid, _WZ_TAG.sub('', str(a.name)), getattr(getattr(a, 'rarity', None), 'name', ''), 2 if aid in _wz_editor_ids else 1 if aid in gallery_arts else 0])
    return json.dumps({'cards': cards, 'artifacts': arts})

def wz_wrong_spells(soul, ids_json):
    # Names of the spells a deck of this soul can't have (a spell's souls, or a custom soul's list, changed since it was saved).
    t = CATALOG.souls.get(str(soul))
    takes = lambda s: s == str(soul)
    if hasattr(t, 'wz_spell_souls'):
        from wz_ir_ext import soul_takes
        takes = lambda s: soul_takes(t, s)
    cards = [CATALOG.cards.get(i) for i in json.loads(ids_json)]
    return json.dumps(sorted({wz_display_name(c.name) for c in cards if hasattr(c, 'soul_id') and c.type.name == 'SPELL' and not takes(c.soul_id)}))

def wz_play_as(soul):
    # Test my Card with a soul ticked: the saved deck is played as that soul.
    global WZ_TEST_SOUL
    WZ_TEST_SOUL = str(soul) if soul else None
    return True

def wz_start(human_json, bot_spec, human_name, seed, waits_json='{}', mix_custom=False, art_mode='none', double_deck=True, boss_name=''):
    global WZ_SOCK, WZ_TASK, WZ_HOSTED, WZ_BOSS_LEVEL, WZ_EXTRA_SOUL
    WZ_BOSS_LEVEL = None
    WZ_EXTRA_SOUL = None
    WZ_WATCH['boss'] = False
    deck, notes = _wz_custom_deck(json.loads(human_json), bool(mix_custom), str(art_mode))
    boss = None
    if bot_spec == 'gallerytest':
        # Card test: a normal CPU (a random starter deck) and your own deck. The page's buttons play
        # Pick a Blueprint (gallery.py): a gallery card, or (1.9.2) a spawned card or artifact (wz_spawn).
        import random as _random
        bot_spec = _random.Random(int(seed)).choice(['determination', 'bravery', 'justice', 'kindness', 'patience', 'integrity', 'perseverance'])
        gm = _wz_gallery_module()
        if gm is not None:
            gm.SPAWN = None
        notes.append(f'card test vs {bot_spec}')
    human_json = json.dumps(deck)
    if bot_spec and bot_spec.startswith('boss:'):
        _, boss_id, mode = bot_spec.split(':')
        boss = dict(WZ_BOSSES[boss_id], mode=mode)
        WZ_BOSS_LEVEL = '???' if boss.get('gallery') else 999
        WZ_EXTRA_SOUL = boss['soul']
        arts = list(boss['artifacts'])
        if mode == 'badtime':
            arts += boss['hard']
            WZ_EXTRA_ARTS.update(boss['hard'])
        if boss.get('gallery'):
            import random as _random
            gm = _wz_gallery_module()
            if gm is None:
                extra = []
            elif mode == 'badtime':
                extra = gm.all_artifacts(gm.load_pool())
            else:
                extra = gm.pick_artifacts(gm.load_pool(), _random.Random(int(seed)))
            arts += extra
            WZ_EXTRA_ARTS.update(extra)
        if boss_name:
            boss['name'] = str(boss_name)[:24]
        # 25 placeholder Dummies: the engine needs a full deck; a boss soul can erase it at game start
        bot_spec = json.dumps({'soul': boss['soul'], 'cardIds': [1] * 25, 'artifactIds': arts})
        notes.append(f"boss {boss['name']} ({mode}), artifacts {arts}")
    waits = dict(WAIT_TIMES)
    waits.update({k: float(v) for k, v in json.loads(waits_json).items()})
    # 10,000 steps per command (Deltacards: 1,000): Undercards' action limit (setup.py) stops an
    # endless combo after 50 repeats, which can take ~1,000 steps; this cap is only the last resort.
    config = ServerConfig(game_seed_base=int(seed), presentation=PresentationConfig(wait_times=waits),
                          max_resolution_steps_per_command=10_000)
    hosted = HostedGame.create(
        game_id=1, human_player_id=PlayerId.P1, config=config, content=CATALOG,
        human_deck_spec=human_json, bot_deck_spec=(bot_spec or None),
    )
    WZ_HOSTED = hosted
    hosted.game.wz_library = WZ_RANDOM['rule']
    hosted.usernames[PlayerId.P1] = human_name
    hosted.usernames[PlayerId.P2] = boss['name'] if boss else 'CPU'
    if boss:
        p2 = hosted.game.player(PlayerId.P2)
        p2.max_hp = boss['hp']
        p2.hp = boss['hp']
        # Read by the boss soul's game_start (Sans: double the player's deck, 25 → 50).
        hosted.game.wz_double_deck = bool(double_deck)
        # Quick Step restores this max HP if something lowered it (e.g. Ceroba's -2 HP).
        hosted.game.wz_boss_max_hp = boss['hp']
        hosted.game.wz_boss_mode = boss['mode']
        if WZ_AI['on']:
            hosted.game.wz_ai = {PlayerId.P2: {'boss': boss_id, 'mode': mode, 'sims': WZ_AI['sims'], 'time': WZ_AI['time']}}
            notes.append(f"boss AI: turn simulation ({WZ_AI['sims']} sims, {WZ_AI['time']} s)")
        if boss.get('doubleDeck') and double_deck:
            notes.append('your deck is doubled (50 cards)')
    WZ_SOCK = WzSocket()
    WZ_TASK = asyncio.ensure_future(WebSocketSession(websocket=WZ_SOCK, hosted=hosted, player_id=PlayerId.P1).run())
    def _done(task):
        exc = task.exception()
        if exc is not None:
            import traceback
            js.console.error('[wzBoss] engine stopped: ' + ''.join(traceback.format_exception(exc)))
    WZ_TASK.add_done_callback(_done)
    return json.dumps({'notes': notes, 'deck': deck})

# ---------- Spectating (1.9.2) ----------
# Other Wizascript players can watch a boss match from either side (packages/boss-mode/watch-*.js). The
# player's side is relayed by the page as game.js gets it; the boss's side is rendered here, only while
# someone watches it (WZ_WATCH, set by the page): a second view of the same engine steps, for P2, sent to
# the page with js.wzSpectate_('boss', <JSON list of events>). Someone who joins mid-match gets a full
# view first (wz_snapshot). Nothing here changes what the player's own game.js gets.
#
# Looks (WZ_LOOKS, set by wz_set_looks before the match): the player's real LV, avatar and banner (P1),
# and the boss's avatar and profile skin (P2), wherever the engine shows a player's level or look.
WZ_LOOKS = {}
WZ_WATCH = {'boss': False}

def wz_set_looks(looks_json):
    WZ_LOOKS.clear()
    for k, v in (json.loads(looks_json or '{}') or {}).items():
        if isinstance(v, dict):
            WZ_LOOKS[int(k)] = v
    return True

def _wz_look(player_id):
    return WZ_LOOKS.get(getattr(player_id, 'value', player_id)) or {}

def _wz_level(player_id):
    if player_id is PlayerId.P2 and WZ_BOSS_LEVEL is not None:
        return WZ_BOSS_LEVEL
    lv = _wz_look(player_id).get('level')
    return lv if isinstance(lv, (int, str)) and lv != '' else None

_wz_prev_conn_view = wz_ser.ViewSerializer.connection_player_view
def _wz_conn_view_look(self, player):
    v = _wz_prev_conn_view(self, player)
    lv = _wz_level(player.id)
    if lv is not None and isinstance(v, dict):
        v['level'] = lv
    return v
wz_ser.ViewSerializer.connection_player_view = _wz_conn_view_look

_wz_prev_battle_view = wz_ser.ViewSerializer.battle_player_view
def _wz_battle_view_look(self, player):
    v = _wz_prev_battle_view(self, player)
    if isinstance(v, dict):
        lv = _wz_level(player.id)
        if lv is not None:
            v['level'] = lv
        av = _wz_look(player.id).get('avatar')
        if isinstance(av, dict) and av.get('image'):
            v['avatar'] = {'image': str(av['image']), 'rarity': str(av.get('rarity') or 'COMMON')}
    return v
wz_ser.ViewSerializer.battle_player_view = _wz_battle_view_look

_wz_prev_caught_view = wz_ser.ViewSerializer._caught_card_view
def _wz_caught_view_look(self, card):
    r = _wz_prev_caught_view(self, card)
    owner = getattr(getattr(card, 'caught_card', None), 'controller_id', None)
    if r is not None and owner is not None:
        lv = _wz_level(owner)
        if lv is not None:
            r['owner']['level'] = lv
    return r
wz_ser.ViewSerializer._caught_card_view = _wz_caught_view_look

_wz_prev_connect_event = wz_adapter.FrontendAdapter.connect_event
def _wz_connect_event(self, *, viewer_id, battle_logs, waiting_card_range=None):
    ev = _wz_prev_connect_event(self, viewer_id=viewer_id, battle_logs=battle_logs, waiting_card_range=waiting_card_range)
    other = PlayerId.P2 if viewer_id is PlayerId.P1 else PlayerId.P1
    for who, pid in (('your', viewer_id), ('enemy', other)):
        look = _wz_look(pid)
        lv = _wz_level(pid)
        if lv is not None:
            ev[who + 'Level'] = lv
        av = look.get('avatar')
        if isinstance(av, dict) and av.get('image'):
            ev[who + 'Avatar'] = json.dumps({'image': str(av['image']), 'rarity': str(av.get('rarity') or 'COMMON')})
        sk = look.get('profileSkin')
        if isinstance(sk, dict) and sk.get('image'):
            ev[who + 'ProfileSkin'] = json.dumps({'name': str(sk.get('name') or sk['image']), 'image': str(sk['image'])})
    return ev
wz_adapter.FrontendAdapter.connect_event = _wz_connect_event

def wz_watch_sides(boss_on):
    # The page: whether anyone watches the boss's side. Turned on mid-match, the boss side's battle log
    # starts as a copy of the player's (the same events), so a viewer who joins sees the match so far.
    on = bool(boss_on)
    if on and not WZ_WATCH['boss'] and WZ_HOSTED is not None:
        WZ_HOSTED.battle_logs[PlayerId.P2] = list(WZ_HOSTED.battle_logs[PlayerId.P1])
    WZ_WATCH['boss'] = on
    return on

def _wz_advance_with_capture(self):
    capture = self.hosted.adapter.begin_update_capture(self.player_id)
    if WZ_WATCH['boss'] and self.player_id is PlayerId.P1:
        capture._wz_p2 = self.hosted.adapter.begin_update_capture(PlayerId.P2)
        capture._wz_p2._wz_watched = True     # (the boss's own ready monsters too)
    import wz_ai
    self.hosted.game.wz_ai_pieces = WZ_THINK['pieces']
    seen = []
    def listen(upd):
        seen.append(upd)
        capture(upd)
    try:
        return self.hosted.advance(step_listener=listen), capture
    except wz_ai.NeedPlan as e:
        # The boss is about to think: what happened up to here is shown first (_wz_emit_update goes on from here).
        capture._wz_think = e.request
        return EngineUpdate(results=[r for u in seen for r in (u.results or ())], pending=(e.request,), game_over=False,
                            log_records=[r for u in seen for r in (u.log_records or ())], steps=len(seen)), capture
    finally:
        self.hosted.game.wz_ai_pieces = False

# The boss plans its turn by trying it out many times, for up to 2.5 s. Doing that in one go stood the whole page still at
# every boss turn. Now the match goes on up to that point, its events are sent, and the planning is done one try at a time,
# with the page free to draw in between (1.10.0). 'pieces': False = all at once, as before.
WZ_THINK = {'pieces': True}
async def _wz_think(self, request):
    import wz_ai, time
    game = self.hosted.game
    last = time.perf_counter()
    try:
        for _ in wz_ai.plan_steps(self.hosted.runner, request):
            if time.perf_counter() - last > 0.008:
                await asyncio.sleep(0.004)   # a real timer, so the page's own timers and drawing get their turn
                last = time.perf_counter()
        game.wz_ai_planned = request.request_id
    except Exception as e:      # the planner never stops a match: this request is planned the old way
        wz_ai.STATS['fail'] += 1
        game.wz_ai_error = repr(e)[:300]
        game.wz_ai_plan = {'turn': game.turn, 'pid': request.player_id, 'steps': [], 'score': None}
        game.wz_ai_planned = request.request_id
WebSocketSession._advance_with_capture = _wz_advance_with_capture

# The P2 capture sees each step too. Dialogue lines are taken by the first capture that reads them, so
# the boss side reads them first and puts them back for the player's.
_wz_prev_capture_call = wz_adapter.FrontendUpdateCapture.__call__
def _wz_capture_call_both(self, update):
    p2 = getattr(self, '_wz_p2', None)
    if p2 is not None:
        try:
            queues = [(q, list(q)) for q in (getattr(self.adapter.game, k, None) for k in ('wz_dialogs', 'wz_jingles')) if q]
            p2(update)
            for q, saved in queues:
                q.extend(saved)
        except Exception as e:
            self._wz_p2 = None
            js.console.warn('[wzBoss] boss view: ' + repr(e))
    _wz_prev_capture_call(self, update)
wz_adapter.FrontendUpdateCapture.__call__ = _wz_capture_call_both

def _wz_send_boss(events):
    try:
        js.wzSpectate_('boss', json.dumps(events, default=str))
    except Exception as e:
        js.console.warn('[wzBoss] relay: ' + repr(e))

_wz_prev_emit_update = WebSocketSession._emit_update
async def _wz_emit_update(self, update, *, synchronize, capture=None, present_request=True):
    await _wz_emit_part(self, update, synchronize=synchronize, capture=capture, present_request=present_request)
    think = getattr(capture, '_wz_think', None)
    while think is not None:
        # (a command's messages are collected and sent at its end: these go now, in the same order)
        buf = self._network_buffer
        if buf is not None:
            for ev in buf.events:
                await self.websocket.send_text(json.dumps(ev, ensure_ascii=False, default=str))
            buf.events.clear()
        await _wz_think(self, think)
        update, capture = self._advance_with_capture()
        await _wz_emit_part(self, update, synchronize=True, capture=capture)
        think = getattr(capture, '_wz_think', None)

async def _wz_emit_part(self, update, *, synchronize, capture=None, present_request=True):
    await _wz_prev_emit_update(self, update, synchronize=synchronize, capture=capture, present_request=present_request)
    if not WZ_WATCH['boss'] or self.player_id is not PlayerId.P1:
        return
    try:
        h = self.hosted
        p2 = getattr(capture, '_wz_p2', None) if capture is not None else None
        if p2 is not None:
            events, logs = p2.render(update, synchronize=synchronize)
        elif capture is None:
            events, logs = h.adapter.translate_update(update, viewer_id=PlayerId.P2)
        else:
            return  # the boss side was turned on during this command: it starts with the next one
        events = list(events)
        h.append_battle_logs(PlayerId.P2, logs)
        if synchronize and capture is None:
            events += h.adapter.synchronization_events(PlayerId.P2, include_playability=False)
        g = h.game
        if g.game_over and not str(g.termination_reason or '').startswith('resource_limit:'):
            events.append(h.adapter.game_result_event(PlayerId.P2))
        if events:
            _wz_send_boss(events)
    except Exception as e:
        js.console.warn('[wzBoss] boss view: ' + repr(e))
WebSocketSession._emit_update = _wz_emit_update

_WZ_NOT_PLAYABLE = {'playableCards': '[]', 'playableNoTargets': '[]', 'playableTriggers': '[]', 'availableAttackTargets': '{}'}
def _wz_glow(h, viewer_id):
    # What glows right now, for someone who starts watching: what this player can play and attack with, or the other one's
    # monsters that can attack. A list of one event, or nothing.
    try:
        req = next((r for r in h.game.pending_requests.values() if isinstance(r, _WzActReq)), None)
        if req is None or h.game.game_over:
            return []
        if req.player_id is viewer_id and viewer_id is PlayerId.P1 or (req.player_id is viewer_id and globals().get('WZ_DUEL', {}).get('on')):
            return [h.adapter.playable_payload(viewer_id)]
        ready = list(dict.fromkeys(a.attacker_id for a in h.adapter.runner._iter_attack_candidates(h.game.player(req.player_id))))
        return [dict(_WZ_NOT_PLAYABLE, action='getPlayableCards', playableCards=json.dumps(ready))]
    except Exception as e:      # only looks
        js.console.warn('[wzBoss] glow: ' + repr(e))
        return []

async def wz_snapshot(side):
    # A full view of one side right now (connect + hand/board/stats), for someone who starts watching.
    h = WZ_HOSTED
    if h is None:
        return '[]'
    async with h.lock:
        vid = PlayerId.P2 if side == 'boss' else PlayerId.P1
        logs = h.battle_logs[vid] if (vid is PlayerId.P1 or h.battle_logs[vid]) else h.battle_logs[PlayerId.P1]
        ev = dict(h.adapter.connect_event(viewer_id=vid, battle_logs=list(logs)))
        ev.update(_WZ_NOT_PLAYABLE)
        ev.pop('waitingCardRange', None)
        events = [ev] + list(h.adapter.synchronization_events(vid, include_playability=False))
        if h.game.game_over and not str(h.game.termination_reason or '').startswith('resource_limit:'):
            events.append(h.adapter.game_result_event(vid))
        return json.dumps(events + _wz_glow(h, vid), default=str)

def wz_snapshot_start(side):
    # For the page (a plain call): takes the snapshot once the engine is between commands, then hands it
    # back with js.wzSpectate_('snap:<side>', <JSON list>).
    async def _go():
        try:
            text = await wz_snapshot(side)
        except Exception as e:
            js.console.warn('[wzBoss] snapshot: ' + repr(e))
            text = '[]'
        js.wzSpectate_('snap:' + str(side), text)
    asyncio.ensure_future(_go())
    return True

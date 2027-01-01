# Two players (1.10.0): the same match in both browsers. Every move comes from the room, in the same order and with the
# same dice, so both engines stay identical; each browser draws only its own player's view. Loaded after match.py.
#
#   wz_duel_start(json)   { seat, decks: [deck, deck], names, seed, altgen, moves } -> { hash }   (moves: when coming back)
#   wz_duel_move(json)    { n, s, c, d } -> { n, hash, over, err, from, mine, setup }
#
# Time: a turn (and the mulligan) is known by the move it began with (`from`; 0 = the match's start). The command
# { action: 'timeout', from } ends it: the player's own page sends it when their time is up, or the other one's, which only
# counts when the room says so (`late`). What was still open is decided by that move's dice, the same in both browsers.
#
# Undercards' page is only ever used as "player 1, at the bottom" here (Boss Mode does that, so it's known to work). For
# the second player the engine's P1 and P2 therefore change NUMBERS in what the page sees; who is who in the engine, and
# everything it decides, stays the same in both browsers. The room's moves are always numbered as the first player sees
# them (duel/net.js turns the second player's round).
import hashlib as _hashlib
import js
from deltacards.engine.game import GameRNG
from deltacards.dsl import selectors as _selectors
from deltacards.model.slots import BoardSlot as _Slot
import deltacards.app.websocket.session as wz_session
from deltacards.app.websocket.session import PendingChoiceRequest as _Choice, PendingMulliganRequest as _Mulligan, ChoiceResponse as _ChoiceResponse
from deltacards.app.websocket.errors import FatalProtocolError

WZ_DUEL = {'on': False}
_WZ_DUEL_ACTIONS = {'playMonster', 'playSpell', 'attack', 'endTurn', 'effectTarget', 'cancelWaitingTarget', 'mulligan', 'emote', 'surrender'}

# Random effects never give a player's own cards, only the game's and (unless the host turned them off) the gallery cards either
# player added that may be made by them (match.py, game.wz_library).
def _wz_second_seat():
    P1, P2 = PlayerId.P1, PlayerId.P2
    P1._value_, P2._value_ = 2, 1
    PlayerId._value2member_map_.clear()
    PlayerId._value2member_map_.update({1: P2, 2: P1})
    # (never part of what a match decides: the same in both browsers)
    _Slot.base_identity = property(lambda self: ('board-slot', f'{self.controller_id.name}:{self.pos}'))

    def to_wire(controller_id, pos):
        if not 0 <= pos <= 3:
            raise ValueError(f'Invalid Board Slot position: {pos}')
        return (100004 if controller_id is P2 else 100000) + pos
    def from_wire(slot_id):
        if 100000 <= slot_id <= 100003:
            return P1, slot_id - 100000
        if 100004 <= slot_id <= 100007:
            return P2, slot_id - 100004
        return None
    for mod in (wz_ser, wz_adapter, wz_session):
        for name, fn in (('wire_slot_id', to_wire), ('decode_wire_slot_id', from_wire)):
            if hasattr(mod, name):
                setattr(mod, name, fn)

    V = wz_ser.ViewSerializer
    prev_card = V.card_view
    def card_view(self, card):
        r = prev_card(self, card)
        r['ownerId'] = card.controller_id.value
        return r
    V.card_view = card_view
    prev_conn = V.connection_player_view
    def connection_player_view(self, player):
        r = prev_conn(self, player)
        r['side'] = 0 if player.id is P2 else 1
        return r
    V.connection_player_view = connection_player_view
    V.board_view = lambda self: [self.card_view(m) for p in (P2, P1) for m in self.game.player(p).board.cards]
    V.slots_view = lambda self: [self.slot_view(s) for p in (P2, P1) for s in self.game.player(p).board_slots]

    A = wz_adapter.FrontendAdapter
    prev_playable = A.playable_payload
    def playable_payload(self, viewer_id):
        r = prev_playable(self, viewer_id)
        t = json.loads(r['availableAttackTargets'])
        r['availableAttackTargets'] = json.dumps({k: [{-1: -2, -2: -1}.get(x, x) for x in v] for k, v in t.items()}, separators=(',', ':'))
        return r
    A.playable_payload = playable_payload

# What a spectator sees (1.10.0): this player's side without the hand, as on Undercards. The engine makes that view itself,
# from its own rule for which cards a player can see, with the hand counted as seen by nobody. So no message, card update or
# battle log line ever names a card in it.
class _WzNoHand:
    on = False
    def __enter__(self):
        _WzNoHand.on = True
    def __exit__(self, *exc):
        _WzNoHand.on = False
        return False
_wz_prev_visible = wz_ser.ViewSerializer.card_is_visible
def _wz_visible(card, viewer_id):
    if _WzNoHand.on and card.zone.name == 'HAND':
        return False
    return _wz_prev_visible(card, viewer_id)
wz_ser.ViewSerializer.card_is_visible = staticmethod(_wz_visible)
_wz_prev_hand_view = wz_ser.ViewSerializer.hand_view
wz_ser.ViewSerializer.hand_view = lambda self, player: [] if _WzNoHand.on else _wz_prev_hand_view(self, player)

# A player as a boss (1.10.0): its soul, HP and artifacts come from WZ_BOSSES (match.py), and its soul swaps in its deck, as in
# Boss Mode. The artifacts that only carry its passive are shown to that player alone (their counters matter to them); everyone
# else gets the soul's text, as against the boss itself.
def _wz_boss_shown(owner, a):
    hidden = WZ_DUEL.get('hidden')
    return not hidden or getattr(a, 'definition_id', None) not in hidden or (owner is WZ_DUEL['me'] and not _WzNoHand.on)
_wz_prev_arts = wz_ser.ViewSerializer.artifacts_map_view
wz_ser.ViewSerializer.artifacts_map_view = lambda self: ({p.value: [self.artifact_view(a) for a in self.game.player(p).artifacts if _wz_boss_shown(p, a)] for p in (PlayerId.P1, PlayerId.P2)}
                                                         if WZ_DUEL.get('hidden') else _wz_prev_arts(self))
_wz_prev_duel_connect = wz_adapter.FrontendAdapter.connect_event
def _wz_duel_connect(self, *, viewer_id, **kw):
    ev = _wz_prev_duel_connect(self, viewer_id=viewer_id, **kw)
    if WZ_DUEL.get('hidden'):
        shown = self.views.artifacts_map_view()
        ev['yourArtifacts'], ev['enemyArtifacts'] = (json.dumps(shown[p.value]) for p in (viewer_id, viewer_id.opponent()))
    return ev
wz_adapter.FrontendAdapter.connect_event = _wz_duel_connect

def _wz_boss_deck(b, seed):
    boss = WZ_BOSSES[b['id']]
    arts = list(boss['artifacts']) + (boss['hard'] if b.get('bad') else [])
    WZ_EXTRA_ARTS.update(boss['hard'])
    if boss.get('gallery'):
        import random as _random
        gm = _wz_gallery_module()
        extra = gm.all_artifacts(gm.load_pool()) if b.get('bad') else gm.pick_artifacts(gm.load_pool(), _random.Random(seed))
        WZ_EXTRA_ARTS.update(extra)
        arts += extra
    return {'soul': boss['soul'], 'cardIds': [1] * 25, 'artifactIds': arts}

def _wz_play_for(s, card_id):
    _wz_run(s._handle_text_message(json.dumps({'action': 'playSpell', 'id': str(card_id)})))

def _wz_omega():
    # Omega Flowey's seat, when it's his turn and he's free to act: Save and Load aren't the player's to decide (py/omega.py)
    g = WZ_DUEL['hosted'].game
    pid = getattr(g, 'wz_omega_pid', None)
    if pid is None or g.game_over or WZ_DUEL['err'] or not g.setup_complete or g.turn_player.id is not pid:
        return None, None
    s = WZ_DUEL['sessions'][0 if pid is PlayerId.P1 else 1]
    if not isinstance(s._current_request(), wz_session.PendingPlayerActionRequest):
        return None, None
    import sys
    return s, next(m for m in list(sys.modules.values()) if hasattr(m, 'human_save') and hasattr(m, 'human_load'))

def _wz_public_glow(events):
    # What glows, for spectators who don't see the hand: only monsters on the board. What can be played from the hand would say
    # how many cards there are to play.
    g = WZ_DUEL['hosted'].game
    board = {c.id for p in g.players.values() for c in p.board.cards}
    return [dict(ev, playableCards=json.dumps([i for i in json.loads(ev['playableCards']) if i in board]), playableNoTargets='[]',
                 playableTriggers='[]', availableAttackTargets='{}') if ev.get('action') == 'getPlayableCards' else ev for ev in events]

def _wz_pub(events):
    try:
        js.wzSpectate_('pub', json.dumps(events, default=str))
    except Exception as e:
        js.console.warn('[wzDuel] spectators: ' + repr(e))

def wz_duel_snapshot(kind, elapsed=0):
    # The match as it stands, for someone who starts watching: 'h' with this player's hand (a friend), 'p' without.
    h, me = WZ_DUEL['hosted'], WZ_DUEL['me']
    def make(logs):
        ev = dict(h.adapter.connect_event(viewer_id=me, battle_logs=list(logs)))
        ev.update(_WZ_NOT_PLAYABLE)
        ev['turnTime'] = elapsed
        out = [ev] + list(h.adapter.synchronization_events(me, include_playability=False))
        if h.game.game_over and not str(h.game.termination_reason or '').startswith('resource_limit:'):
            out.append(h.adapter.game_result_event(me))
        return out + _wz_glow(h, me)
    if kind == 'h':
        return json.dumps(make(h.battle_logs[me]), default=str)
    with _WzNoHand():
        return json.dumps(_wz_public_glow(make(WZ_DUEL['publogs'])), default=str)

def _wz_run(coro):
    # The session's functions are coroutines, but nothing in them waits here (the page's socket takes everything at once).
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    coro.close()
    raise RuntimeError('the engine waited for something')

def _wz_duel_note_played(upd):
    # The other player's cards that were really played, for "Gallery cards you faced". Also while old moves are played again, so a
    # refresh loses none. Never what is in a hand or deck, or was only shown, made or summoned.
    try:
        for r in [x for rec in upd.log_records for x in rec.results] + list(upd.results):
            if getattr(r, 'is_played', False) and r.player_id is not WZ_DUEL['me']:
                c = r.monster if hasattr(r, 'monster') else getattr(r, 'card', None)
                if c is not None:
                    WZ_DUEL['played'][c.template.id] = 1
    except Exception as e:
        js.console.warn('[wzDuel] played: ' + repr(e))

def wz_duel_played():
    return json.dumps(list(WZ_DUEL['played']))

class _WzPage:
    # what this browser's page gets (nothing while old moves are played again)
    def __init__(self):
        self.quiet = False
    async def send_text(self, text):
        if not self.quiet:
            js.wzBossDeliver_(text)
    async def close(self, *, code, reason):
        js.wzBossClosed_(code)

class _WzDuelSession(WebSocketSession):
    # One player's moves. Whoever made the move, the page is shown it from its own player's side. Drawing is kept apart
    # from the match itself: if it ever fails, that page gets a plain full update, and the match goes on the same.
    def _is_mine(self):
        return self.player_id is WZ_DUEL['me']

    def _advance_with_capture(self):
        me = WZ_DUEL['me']
        box = {'cap': None, 'pub': None}
        try:
            if not WZ_DUEL['page'].quiet or WZ_DUEL['logs']:
                box['cap'] = self.hosted.adapter.begin_update_capture(me)
                if WZ_DUEL['watch']:
                    with _WzNoHand():
                        box['pub'] = self.hosted.adapter.begin_update_capture(me)
        except Exception as e:
            js.console.warn('[wzDuel] view: ' + repr(e))
        def listen(upd):
            _wz_duel_note_played(upd)
            if box['pub'] is not None:
                try:
                    with _WzNoHand():
                        box['pub'](upd)
                except Exception as e:
                    box['pub'] = None
                    js.console.warn('[wzDuel] spectators: ' + repr(e))
            if box['cap'] is not None:
                try:
                    box['cap'](upd)
                except Exception as e:
                    box['cap'] = None
                    js.console.warn('[wzDuel] view: ' + repr(e))
        return self.hosted.advance(step_listener=listen), box

    async def send_event(self, event):
        if self._is_mine():     # answers to the player who moved: refused, choose a target, …
            await self.websocket.send_text(json.dumps(event, ensure_ascii=False, default=str))

    async def _handle_surrender(self, data):
        # At any time, also in the other player's turn or in the middle of a choice: the engine would first wait for whoever it's
        # waiting for, so the match is ended here, with the same winner in both browsers.
        game = self.hosted.game
        if game.game_over:
            return
        game.dead_players.add(self.player_id)
        game.terminate('surrender')
        async def show(event):
            await WZ_DUEL['page'].send_text(json.dumps(event, ensure_ascii=False, default=str))
        await wz_duel_result(show)

    async def _emit_update(self, update, *, synchronize, capture=None, present_request=True):
        h, me, page = self.hosted, WZ_DUEL['me'], WZ_DUEL['page']
        async def show(event):
            await page.send_text(json.dumps(event, ensure_ascii=False, default=str))
        cap = capture['cap'] if capture is not None else None
        events, logs = [], []
        try:
            if cap is not None:
                events, logs = cap.render(update, synchronize=synchronize)
            elif not page.quiet:
                events, logs = h.adapter.translate_update(update, viewer_id=me)
                if synchronize:
                    events = list(events) + list(h.adapter.synchronization_events(me))
        except Exception as e:
            js.console.warn('[wzDuel] view: ' + repr(e))
            events, logs = list(h.adapter.synchronization_events(me)), []
        h.append_battle_logs(me, logs)
        if WZ_DUEL['watch']:
            try:
                pub, plogs = [], []
                with _WzNoHand():
                    if capture is not None and capture['pub'] is not None:
                        pub, plogs = capture['pub'].render(update, synchronize=synchronize)
                    elif capture is None and not page.quiet:
                        pub, plogs = h.adapter.translate_update(update, viewer_id=me)
                        if synchronize:
                            pub = list(pub) + list(h.adapter.synchronization_events(me))
                for line in plogs:
                    WZ_DUEL['publogs'].insert(0, line)
                del WZ_DUEL['publogs'][h.config.battle_log_limit:]
                if pub and not page.quiet:
                    _wz_pub(_wz_public_glow(_wz_afk_clock(pub)))
            except Exception as e:
                js.console.warn('[wzDuel] spectators: ' + repr(e))
        for ev in _wz_afk_clock(events):
            await show(ev)
        request = self._current_request()
        if self._is_mine() and request is not None and present_request and not page.quiet:
            try:
                await self._present_request(request)
            except Exception as e:
                js.console.warn('[wzDuel] choice: ' + repr(e))
        if h.game.game_over:
            await wz_duel_result(show)

async def wz_duel_result(show):
    g = WZ_DUEL['hosted'].game
    if not str(g.termination_reason or '').startswith('resource_limit:'):
        await show(WZ_DUEL['hosted'].adapter.game_result_event(WZ_DUEL['me']))

# Everything either player could ever see, and what they can't: both hands, deck order, statuses, the dice.
def _wz_duel_hash():
    g = WZ_DUEL['hosted'].game
    def card(c):
        out = [c.id, c.template.id, c.zone.name]
        for k in ('cost', 'attack', 'hp', 'max_hp'):
            try:
                out.append(getattr(c, k, None))
            except Exception:
                out.append(None)
        out.append(sorted((k.name, str(v)) for k, v in getattr(c, 'statuses', {}).items()))
        return out
    state = [g.turn, g.turn_player.id.name, g.game_over, g.next_entity_id, g.next_request_id, _hashlib.md5(repr(g.rng.getstate()).encode()).hexdigest()]
    for p in g.players.values():
        state.append([p.hp, p.max_hp, p.gold, [[card(c) for c in z.cards] for z in (p.hand, p.deck, p.dustpile)],
                      [[card(g.entities[s.monster_id]) if s.monster_id else None, s.enchantment_id] for s in p.board_slots],
                      [[a.id, str(getattr(a, 'definition_id', '')), str(getattr(a, 'counter', ''))] for a in p.artifacts]])
    return _hashlib.sha256(json.dumps(state, default=str).encode()).hexdigest()[:16]

def _wz_duel_fingerprint(files):
    # What both browsers must have in common: the engine and Wizascript's files, every card's data, and the match as it starts.
    h = _hashlib.sha256(files.encode())
    for t in sorted(CATALOG.cards.templates, key=lambda t: t.id):
        h.update(repr((t.id, t.name, t.type.name, t.rarity.name, t.cost, getattr(t, 'attack', None), getattr(t, 'hp', None), sorted(x.name for x in t.tribes), t.soul_id)).encode())
    return h.hexdigest()[:24]

def wz_duel_start(spec_json):
    global WZ_HOSTED, WZ_BOSS_LEVEL, WZ_EXTRA_SOUL
    spec = json.loads(spec_json)
    WZ_BOSS_LEVEL, WZ_EXTRA_SOUL = None, None
    wz_adapter.DEFAULT_GAME_TYPE = 'CUSTOM'     # as Undercards' own custom games: with the turn timer, no XP or gold at the end
    WZ_WATCH['boss'] = False
    WZ_EXTRA_ARTS.clear()
    if spec['seat'] == 1 and PlayerId.P1.value == 1:
        _wz_second_seat()
    seats = (PlayerId.P1, PlayerId.P2)
    me = seats[spec['seat']]
    bosses = [b if b and b.get('id') in WZ_BOSSES else None for b in (spec.get('bosses') or [None, None])]
    for i, b in enumerate(bosses):
        if b:
            spec['decks'][i] = _wz_boss_deck(b, int(spec['seed']) + i)
    WZ_EXTRA_SOUL = {WZ_BOSSES[b['id']]['soul'] for b in bosses if b} or None
    WZ_DUEL['hidden'] = {a for b in bosses if b for a in WZ_BOSSES[b['id']]['artifacts'] + WZ_BOSSES[b['id']]['hard']}
    waits = dict(WAIT_TIMES)
    waits.update({k: float(v) for k, v in (spec.get('waits') or {}).items()})
    hosted = HostedGame.create(
        game_id=1, human_player_id=me, content=CATALOG,
        config=ServerConfig(game_seed_base=int(spec['seed']) - 1, presentation=PresentationConfig(wait_times=waits), max_resolution_steps_per_command=10_000),
        human_deck_spec=json.dumps(spec['decks'][spec['seat']]), bot_deck_spec=json.dumps(spec['decks'][1 - spec['seat']]),
    )
    hosted.controller.agents.clear()     # nobody plays by themselves
    _rnd = spec.get('random') or {}
    hosted.game.wz_library = ('only', frozenset([*(_rnd.get('pool') or []), *(i for i in (WZ_EDITOR['ids'].get(c) for c in _rnd.get('ids') or []) if isinstance(i, int))]))
    for p, name in zip(seats, spec['names']):
        hosted.usernames[p] = str(name)
    if any(bosses):
        hosted.game.wz_boss_hps, hosted.game.wz_boss_modes = {}, {}
        hosted.game.wz_double_deck = not all(bosses)        # (Sans doubles the other deck, but a boss brings its own)
        for p, b in zip(seats, bosses):
            if b:
                pl = hosted.game.player(p)
                pl.max_hp = pl.hp = hosted.game.wz_boss_hps[p] = WZ_BOSSES[b['id']]['hp']
                hosted.game.wz_boss_modes[p] = 'badtime' if b.get('bad') else 'normal'
    page = _WzPage()
    WZ_HOSTED = hosted
    WZ_DUEL.update(on=True, me=me, page=page, hosted=hosted, logs=False, err=None, watch=bool(spec.get('watch')), publogs=[], played={},
                   sessions=[_WzDuelSession(websocket=page, hosted=hosted, player_id=p) for p in seats])
    hosted.sessions = {me: WZ_DUEL['sessions'][spec['seat']]}     # (who gets to see emotes)
    update = hosted.advance()
    WZ_DUEL.update({'from': 0, 'turn_key': _wz_turn_key(), 'afk': set(), 'acted': False, 'short': False})
    start = _wz_duel_hash()
    return json.dumps({'hash': start, 'fp': _wz_duel_fingerprint(str(spec.get('files') or '')) + start})

def wz_duel_catch_up(moves_json):
    # Coming back: every move so far, without drawing them; only the last ones are kept for the battle log.
    moves = json.loads(moves_json)
    WZ_DUEL['page'].quiet = True
    r = {}
    try:
        for i, m in enumerate(moves):
            WZ_DUEL['logs'] = i >= len(moves) - 25
            r = _wz_duel_move(m)
    finally:
        WZ_DUEL['page'].quiet = WZ_DUEL['logs'] = False
    return json.dumps(r)

def wz_duel_show(elapsed=0):
    # The page is ready: the whole match as it stands, as a player who connects gets it.
    s = next(iter(WZ_DUEL['hosted'].sessions.values()))
    h = s.hosted
    async def go():
        update = h.advance()
        request = s._current_request()
        waiting = s._waiting_card_range_view(request) if isinstance(request, wz_session.PendingChoiceRequest) else None
        event = h.adapter.connect_event(viewer_id=s.player_id, battle_logs=list(h.battle_logs[s.player_id]), waiting_card_range=waiting)
        event['turnTime'] = elapsed     # seconds of this turn that are gone already
        await s.send_event(event)
        await s._emit_update(update, synchronize=False, present_request=waiting is None)
    _wz_run(go())
    return True

def _wz_turn_key():
    g = WZ_DUEL['hosted'].game
    return (bool(g.setup_complete), g.turn, g.turn_player.id.name if g.turn_player else None, tuple(p.turn for p in g.players.values()))

# AFK, as on Undercards: a turn that runs out without its player touching the page. From then on their turns last 10 seconds,
# until they do anything again. Both browsers read it from the same moves, so they always agree.
def _wz_afk_clock(events):
    out = []
    for ev in events:
        if ev.get('action') == 'getTurnStart' and any(p.value == ev.get('idPlayer') for p in WZ_DUEL['afk']):
            ev = dict(ev, turnTime=80)
        out.append(ev)
    return out

def _wz_now():
    g = WZ_DUEL['hosted'].game
    return {'from': WZ_DUEL['from'], 'setup': not g.setup_complete, 'afk': WZ_DUEL['me'] in WZ_DUEL['afk'], 'short': WZ_DUEL['short'], 'mine': bool(g.turn_player and g.turn_player.id is WZ_DUEL['me']),
            'asked': any(r.player_id is WZ_DUEL['me'] for r in g.pending_requests.values())}

def _wz_time_up(m):
    game = WZ_DUEL['hosted'].game
    seat = (PlayerId.P1, PlayerId.P2)[m['s']]
    if m['c'].get('from') != WZ_DUEL['from']:
        return      # that turn is over already
    late = m['c'].get('late') is True or (m['c'].get('soon') is True and WZ_DUEL['short'])
    if not late and (not game.setup_complete or game.turn_player.id is not seat):
        return      # nobody ends the other player's turn early
    if game.setup_complete and not WZ_DUEL['acted'] and (late or m['c'].get('idle') is True):
        WZ_DUEL['afk'].add(game.turn_player.id)
    key = _wz_turn_key()
    for _ in range(60):
        if game.game_over or _wz_turn_key() != key:
            return
        s = next((x for x in WZ_DUEL['sessions'] if x._current_request() is not None), None)
        if s is None:
            return
        request = s._current_request()
        if isinstance(request, _Mulligan):
            _wz_run(s._handle_text_message('{"action":"mulligan","ids":[]}'))
        elif not isinstance(request, _Choice):
            _wz_run(s._handle_text_message('{"action":"endTurn"}'))
        elif request.allow_cancel:      # a card that was waiting for its target goes back
            _wz_run(s._handle_text_message('{"action":"cancelWaitingTarget"}'))
        else:
            pick = game.rng.choice(sorted(request.prompt.option_ids()))
            ok, why = s.hosted.runner.provide_input(_ChoiceResponse(request_id=request.request_id, player_id=s.player_id, selected_option_ids=(pick,)))
            if not ok:
                raise RuntimeError(f'time up, choice refused: {why}')
            s.hosted.pending_play = None
            async def go(s=s):
                await s.send_event({'action': 'getTempCancel'})
                update, capture = s._advance_with_capture()
                await s._emit_update(update, synchronize=True, capture=capture)
            _wz_run(go())

def _wz_duel_move(m):
    game = WZ_DUEL['hosted'].game
    if WZ_DUEL['err'] or game.game_over:
        return {'n': m['n'], 'over': True, 'err': WZ_DUEL['err'], 'hash': None}
    if m['c'].get('action') != 'timeout':
        who = (PlayerId.P1, PlayerId.P2)[m['s']]
        WZ_DUEL['afk'].discard(who)
        if game.turn_player and game.turn_player.id is who:
            WZ_DUEL['acted'] = True
    if m['c'].get('action') == 'timeout':
        game.rng = GameRNG.from_seed(int(m['d']))
        try:
            _wz_time_up(m)
        except Exception as e:
            WZ_DUEL['err'] = repr(e)[:300]
            js.console.error('[wzDuel] engine stopped: ' + repr(e))
    elif m['c'].get('action') in _WZ_DUEL_ACTIONS:
        game.rng = GameRNG.from_seed(int(m['d']))
        s = WZ_DUEL['sessions'][m['s']]
        try:
            omega, om = _wz_omega() if m['c'].get('action') == 'endTurn' else (None, None)
            load = om.human_load(game, s.player_id) if omega is s else None
            if load is not None:
                _wz_run(s.send_event({'action': 'getTempCancel'}))      # (his page had begun to end the turn)
                _wz_play_for(s, load)
            else:
                _wz_run(s._handle_text_message(json.dumps(m['c'])))
        except FatalProtocolError:
            # a move that makes no sense any more (late, or sent twice): both games refuse it the same way
            if s._is_mine():
                try:
                    _wz_run(s._reject_generic_action())
                except Exception as e:
                    js.console.warn('[wzDuel] refused: ' + repr(e))
        except Exception as e:
            import traceback
            WZ_DUEL['err'] = repr(e)[:300]
            js.console.error('[wzDuel] engine stopped: ' + ''.join(traceback.format_exception(e)))
    try:
        omega, om = _wz_omega()
        save = om.human_save(game, omega.player_id) if omega is not None else None
        if save is not None:
            _wz_play_for(omega, save)
    except Exception as e:
        WZ_DUEL['err'] = repr(e)[:300]
        js.console.error('[wzDuel] Save failed: ' + repr(e))
    if _wz_turn_key() != WZ_DUEL['turn_key']:
        WZ_DUEL.update({'from': m['n'], 'turn_key': _wz_turn_key(), 'acted': False, 'short': bool(game.setup_complete and game.turn_player and game.turn_player.id in WZ_DUEL['afk'])})
    limit = str(game.termination_reason or '').startswith('resource_limit:')
    return {'n': m['n'], 'over': bool(game.game_over), 'err': WZ_DUEL['err'] or ('the effects never ended' if limit else None), 'hash': _wz_duel_hash(), **_wz_now()}

def wz_duel_move(text):
    return json.dumps(_wz_duel_move(json.loads(text)))

def wz_duel_again():
    # The connection dropped: whatever the page was in the middle of is put back to how the match stands.
    s = next(iter(WZ_DUEL['hosted'].sessions.values()))
    if not WZ_DUEL['hosted'].game.game_over:
        _wz_run(s._reject_generic_action())
    return True

def wz_duel_over():
    return bool(WZ_DUEL['on'] and WZ_DUEL['hosted'].game.game_over)

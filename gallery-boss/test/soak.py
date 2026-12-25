# Random games with the gallery cards only (both sides, every soul).   python3.14 soak.py <games> [seed]   (run.py first: it copies cards.py)
import sys, os, random, collections, traceback, time
sys.path.insert(0, '/dc'); os.chdir('/dc')
from pathlib import Path
from deltacards.content.loader import load
from deltacards.engine.game import Game
from deltacards.engine.runner import GameRunner
from deltacards.model.player import Player
from deltacards.model.enums import PlayerId
from deltacards.model.requests import *
from deltacards.model.requests import MulliganResponse, PlayerActionResponse, ChoiceResponse, EndTurn, PendingMulliganRequest, PendingPlayerActionRequest, PendingChoiceRequest
CAT = load(content_paths=[Path('/dc/custom_content')])
M = next(m for m in list(sys.modules.values()) if hasattr(m, 'IDS') and hasattr(m, 'NOTES'))
new = [v[0] for v in M.IDS.values() if v[0] >= M.G + 85]; allc = [v[0] for v in M.IDS.values()]
N = int(sys.argv[1]); base = int(sys.argv[2]) if len(sys.argv) > 2 else 1
souls = [M.SWITCH_SOUL, 'KINDNESS', 'JUSTICE', 'BRAVERY', 'PATIENCE', 'INTEGRITY', 'PERSEVERANCE', 'DETERMINATION']
arts = [v[0] for v in M.ARTIFACTS.values()] + [10, 12, 15, 20]
played, res, errs = collections.Counter(), collections.Counter(), {}
t0 = time.time()
for g in range(base, base + N):
    r = random.Random(g); pls = []
    for pid in (PlayerId.P1, PlayerId.P2):
        s = r.choice(souls); ok = [i for i in (new if r.random() < .8 else allc) if CAT.cards.get(i).soul_id is None or CAT.cards.get(i).soul_id == s]
        pls.append(Player(pid, deck=tuple(r.choice(ok) for _ in range(25)), soul_id=s, artifact_ids=(r.choice(arts),)))
    game = Game(tuple(pls), content=CAT, seed=g); run = GameRunner(game); last = None
    try:
        upd = run.resolve_until_blocked(terminate_on_step_limit=False)
        for _ in range(2500):
            if game.game_over or not upd.pending: break
            q = upd.pending[0]
            if isinstance(q, PendingMulliganRequest): a = MulliganResponse(request_id=q.request_id, player_id=q.player_id, replace_card_ids=())
            elif isinstance(q, PendingPlayerActionRequest):
                acts = [x for x in run.legal_player_actions(q.player_id) if not isinstance(x, EndTurn)]
                act = r.choice(acts) if acts and r.random() < .9 else EndTurn(); last = act
                c = game.entities.get(getattr(act, 'card_id', None)); 
                if c is not None: played[c.template.id] += 1; last = c.template.name
                a = PlayerActionResponse(request_id=q.request_id, player_id=q.player_id, action=act)
            else: a = ChoiceResponse(request_id=q.request_id, player_id=q.player_id, selected_option_ids=(r.choice(q.prompt.options).id,))
            run.provide_input(a); upd = run.resolve_until_blocked(terminate_on_step_limit=False)
            for p in game.players.values():
                for x in [*p.hand.cards, *p.board.cards]: x.to_snapshot(); x.serialize()
        res['over' if game.game_over else 'long'] += 1
    except Exception as e:
        c = e
        while c.__cause__ or c.__context__: c = c.__cause__ or c.__context__
        k = type(c).__name__ + ': ' + str(c)[:150]; res['crash'] += 1
        errs.setdefault(k, [0, g, str(last), str(e)[-700:], ''.join(traceback.format_tb(c.__traceback__))[-700:]])[0] += 1
print(dict(res), f'{time.time() - t0:.0f}s')
for k, v in errs.items(): print('\n##', v[0], 'x', k, '| game', v[1], '| last', v[2], '\n', v[3], '\n', v[4])
print('never played:', [CAT.cards.get(i).name for i in new if not played[i]])

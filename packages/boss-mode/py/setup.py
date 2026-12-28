
import sys, types, asyncio, json
sys.path.insert(0, '/dc')
st = types.ModuleType('starlette'); stw = types.ModuleType('starlette.websockets')
class _WS: pass
class _WSD(Exception): pass
stw.WebSocket = _WS; stw.WebSocketDisconnect = _WSD; st.websockets = stw
sys.modules.setdefault('starlette', st); sys.modules.setdefault('starlette.websockets', stw)
# Extra text for the page from boss/custom files (e.g. keywords UC doesn't have: kw-<id>, kw-<id>-desc).
wz_text = types.ModuleType('wz_text'); wz_text.ENTRIES = {}; sys.modules['wz_text'] = wz_text
# Boss AI (py/ai.py, written to /dc/wz_ai.py): turn simulation for bosses. Installed first, so boss files
# that patch SimpleAI (Omega Flowey's Save/Load rule) run before it and fall through to it.
import wz_ai
wz_ai.install()
import deltacards.content.loader as _dc_loader
from deltacards.content.loader import load_standard_catalog, _import_standard_modules
from deltacards.content.registration import registrations_from_module, registration_of
from importlib import import_module

# Engine changes that aren't in rashidsh's Deltacards (each skips itself once they are). Runtime only.
# (Card changes don't belong here: they go on the dc-update branch, see packages/deltacards/engine.js.)
from deltacards.model.enums import Ability
# Runtime version of the TriggerAbility change.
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

CATALOG = load_standard_catalog()
WZ_STANDARD = CATALOG
WZ_IMPLEMENTED = sorted({r.content_id for m in _import_standard_modules() for r in registrations_from_module(m) if r.kind == 'card'})

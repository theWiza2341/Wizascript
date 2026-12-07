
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

# Deltacards fixes for the live game, in Deltacards' own style (py/cards_live.py, the same classes as
# the pull request to rashidsh/deltacards), written to content/cards/ by runtime.js. Anything it redoes
# loses its upstream class first: the catalog rejects duplicate ids. Runtime only; the engine's files
# stay untouched. Skipped when the file is gone (e.g. after the pull request is merged upstream).
import os as _os
WZ_CARD_PATCHES = tuple(m for m in ('deltacards.content.cards.cards_live',)
                        if _os.path.exists('/dc/' + m.replace('.', '/') + '.py'))
def _wz_patch_cards():
    patched = {(r.kind, r.content_id) for m in WZ_CARD_PATCHES for r in registrations_from_module(import_module(m))}
    for name in _dc_loader.CONTENT_MODULES:
        mod = import_module(name)
        for attr, value in list(mod.__dict__.items()):
            if isinstance(value, type) and value.__module__ == mod.__name__:
                r = registration_of(value)
                if r is not None and (r.kind, r.content_id) in patched:
                    delattr(mod, attr)
    _dc_loader.CONTENT_MODULES = tuple(_dc_loader.CONTENT_MODULES) + WZ_CARD_PATCHES
_wz_patch_cards()
CATALOG = load_standard_catalog()
WZ_STANDARD = CATALOG
WZ_IMPLEMENTED = sorted({r.content_id for m in _import_standard_modules() for r in registrations_from_module(m) if r.kind == 'card'})

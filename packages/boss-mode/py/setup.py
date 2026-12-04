
import sys, types, asyncio, json
sys.path.insert(0, '/dc')
st = types.ModuleType('starlette'); stw = types.ModuleType('starlette.websockets')
class _WS: pass
class _WSD(Exception): pass
stw.WebSocket = _WS; stw.WebSocketDisconnect = _WSD; st.websockets = stw
sys.modules.setdefault('starlette', st); sys.modules.setdefault('starlette.websockets', stw)
# Extra text for the page from boss/custom files (e.g. keywords UC doesn't have: kw-<id>, kw-<id>-desc).
wz_text = types.ModuleType('wz_text'); wz_text.ENTRIES = {}; sys.modules['wz_text'] = wz_text
from deltacards.content.loader import load_standard_catalog, _import_standard_modules
from deltacards.content.registration import registrations_from_module
CATALOG = load_standard_catalog()
WZ_STANDARD = CATALOG
WZ_IMPLEMENTED = sorted({r.content_id for m in _import_standard_modules() for r in registrations_from_module(m) if r.kind == 'card'})

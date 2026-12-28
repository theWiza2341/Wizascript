"""Loads every card, artifact, enchantment and soul of the Deltacards in the given folder. Exit code 1 = it doesn't load."""
import collections, os, sys, types
os.chdir(sys.argv[1]); sys.path.insert(0, sys.argv[1]); sys.dont_write_bytecode = True
st, ws = types.ModuleType('starlette'), types.ModuleType('starlette.websockets')   # the web server part, not used in a browser
ws.WebSocket, ws.WebSocketDisconnect = type('WebSocket', (), {}), type('WebSocketDisconnect', (Exception,), {})
st.websockets = ws; sys.modules.update({'starlette': st, 'starlette.websockets': ws})
from deltacards.content import loader
from deltacards.content.registration import registrations_from_module
seen = collections.defaultdict(list)
for m in loader._import_standard_modules():
    for r in registrations_from_module(m): seen[(r.kind, r.content_id)].append(f'{m.__name__}.{r.implementation.__name__}')
twice = {k: v for k, v in seen.items() if len(v) > 1}
if twice:
    print('Two pieces with the same id:'); [print(f'  {k[0]} {k[1]}: {" and ".join(v)}') for k, v in twice.items()]; sys.exit(1)
import deltacards.engine.runner, deltacards.actions.standard, deltacards.scripted  # noqa: F401
n = collections.Counter(k for k, _ in seen)
print('It loads: ' + ', '.join(f'{v} {k}s' for k, v in sorted(n.items())) + '.')

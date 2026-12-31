# All the scenarios, played with the BLOCK versions of the gallery cards.   python3.14 run_blocks.py <blocks folder> <deltacards checkout>
import sys, os, json, types
B, DC = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DC); sys.path.insert(0, '/home/claude/tools/blocks'); os.chdir(DC)
import wz_ir_ext as W
from deltacards.content.loader import load_standard_catalog
import deltacards.dsl.api as api
base = load_standard_catalog(); ids = {}
for s in ('events', 'gallery'):
    for f in sorted(os.listdir(f'{B}/{s}')):
        if f.startswith('pack-'):
            b = W.build_override_catalog(json.load(open(f'{B}/{s}/{f}')), base=base); base = b.catalog
            ids.update(getattr(b, 'assigned_ids', {}))
man = json.load(open(f'{B}/gallery/manifest.json'))['entities']
M = types.SimpleNamespace(**{k: getattr(api, k) for k in api.__all__}); M.IDS, M.ARTIFACTS = {}, {}
M.SWITCH_SOUL = 'WZS71000000000040008000000000000001'
for k, e in man.items():
    i = ids.get(e['contentId'])
    (M.ARTIFACTS if e['kind'] == 'artifact' else M.IDS)[k[2:]] = (i, e['name'])
src = open(f'{here}/scenarios.py').read(); head = src[:src.index('# ---------------------------------------------------------------- tests')]
head = head.replace("sys.path.insert(0, '/dc'); os.chdir('/dc')", '').replace("CAT = load(content_paths=[Path('/dc/custom_content')])", 'CAT = base').replace("M = next(m for m in list(sys.modules.values()) if hasattr(m, 'IDS') and hasattr(m, 'NOTES'))", '')
tests = src[src.index('# ---------------------------------------------------------------- tests'):src.rindex("print('\\n'.join(out))")]
exec(compile(head + tests, 'scenarios.py', 'exec'))
for f in ('scen4a.py', 'scen4b.py', 'scen5.py', 'scen6.py'): exec(compile(open(f'{here}/{f}').read(), f, 'exec'))
print('\n'.join(out)); print(f"{sum(results)}/{len(results)} passed with blocks")

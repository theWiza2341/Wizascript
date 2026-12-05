import sys, os
sys.path.insert(0, '/dc'); os.chdir('/dc')
from pathlib import Path
from deltacards.content.loader import load
cat = load(content_paths=[Path('/dc/custom_content')])
mod = next(m for m in list(sys.modules.values()) if hasattr(m, 'IDS') and hasattr(m, 'NOTES'))
ids = [cid for cid, _ in mod.IDS.values()]
def has(cid):
    try:
        return cat.cards.get(cid) is not None
    except Exception:
        return False
missing = [i for i in ids if not has(i)]
print('cards loaded:', len(ids) - len(missing), 'of', len(ids), 'missing:', missing)
tr = cat.presentation.localization_entries('en')
for k in ('card-7100006', 'card-7100008', 'card-7100014', 'card-7100054'):
    print(k, '=>', tr.get(k))

# The dc-update branch's engine.json as a folder export.py can read.   python unpack_engine.py <engine.json> <folder>
# Prints what to record as the engine version.
import json, os, sys

data = json.load(open(sys.argv[1], encoding='utf-8'))
for path, text in data['files'].items():
    target = os.path.normpath(os.path.join(sys.argv[2], path))
    if not target.startswith(os.path.normpath(sys.argv[2]) + os.sep):
        raise SystemExit(f'Bad path: {path}')
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, 'w', encoding='utf-8') as f:
        f.write(text)
print('dc-update ' + data['id'])

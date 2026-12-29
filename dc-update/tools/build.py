#!/usr/bin/env python3
"""Stacks the updates in dc-update/updates/ over rashidsh/deltacards and writes dc-update/engine.json (what Wizascript loads: the
whole engine, one download) and bundle.json (only the updated files: this script reads it back, and so do older Wizascripts).

    python dc-update/tools/build.py <deltacards clone, with history> [dc-update folder]

Updates go on top of each other in the order of their names, so the newest version of every file wins. Players only get the
result if it passes every check; otherwise both files stay as they are and REPORT.md says what to fix. Exit code 1 = not updated.
"""
import ast, functools, hashlib, io, json, pathlib, re, subprocess, sys, tarfile, tempfile

DC = pathlib.Path(sys.argv[1]).resolve()
ROOT = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else 'dc-update').resolve()
SKIP = {'deltacards/__main__.py', 'deltacards/app/cli.py'}   # the command line's own files, not used in a browser
problems, notes = [], []


def git(*a, ok=False):
    r = subprocess.run(['git', '-C', str(DC), *a], capture_output=True)
    if r.returncode and not ok:
        sys.exit(f'git {" ".join(a)}: {r.stderr.decode()}')
    return r.stdout.decode('utf-8') if not r.returncode else None

def clean(text): return text.replace('\r\n', '\n').lstrip('\ufeff')
@functools.cache
def files_at(sha):
    """Every engine file of a commit of rashidsh's repo: {path: text}."""
    tar = subprocess.run(['git', '-C', str(DC), 'archive', sha, 'deltacards'], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        return {m.name: clean(t.extractfile(m).read().decode('utf-8')) for m in t if m.isfile() and m.name.endswith('.py') and m.name not in SKIP}
def at(sha, path): return files_at(sha).get(path)
def natural(name): return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', name)]

def pieces(text):
    """What a file has, {key: (class name, its code)}: cards, artifacts... by their id ("card 50"), the rest by name."""
    out = {}
    for n in ast.parse(text).body:
        if not isinstance(n, (ast.ClassDef, ast.FunctionDef)): continue
        ids = [f'{d.func.id} {d.args[0].value}' for d in n.decorator_list if isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.args and isinstance(d.args[0], ast.Constant)]
        out[ids[0] if ids else n.name] = (n.name, ast.dump(n))
    return out
def told(key, name, gone): return key in gone or name in gone
def shown(key, name): return f'`{name}`' + (f' ({key})' if key != name else '')


# ---- the updates, oldest first ----
layers = []   # [(name, {path: text or None (deleted)}, {names it may drop})]
for d in sorted((p for p in (ROOT / 'updates').glob('*') if p.is_dir()), key=lambda p: natural(p.name)):
    files, gone = {}, set()
    for f in sorted(d.rglob('*')):
        if not f.is_file(): continue
        rel = f.relative_to(d).as_posix()
        if rel == 'removed.txt':
            gone = {x.strip() for x in f.read_text('utf-8').splitlines() if x.strip() and not x.startswith('#')}
        elif rel.startswith('deltacards/') and rel.endswith('.py'):
            if rel in SKIP: notes.append(f'`{d.name}`: `{rel}` is left out (not used in the browser).'); continue
            files[rel] = clean(f.read_text('utf-8-sig'))
            try: ast.parse(files[rel])
            except SyntaxError as e: problems.append(f'`{d.name}`: `{rel}` has an error on line {e.lineno}: {e.msg}.')
        elif '/' in rel and not rel.startswith(('deltacards/', 'tests/', 'docs/')):
            problems.append(f'`{d.name}`: `{rel}` is in the wrong place. The update\'s folder has to hold the `deltacards` folder itself.')
        else: notes.append(f'`{d.name}`: `{rel}` is left out.')
    files.update({g: None for g in gone if g.startswith('deltacards/')})
    if files: layers.append((d.name, files, {g for g in gone if '/' not in g}))
    else: notes.append(f'`{d.name}` has no engine files.')

# ---- which commit of rashidsh's repo they go on ----
try: before = json.loads((ROOT / 'bundle.json').read_text('utf-8'))
except (OSError, ValueError): before = None
head = git('rev-parse', 'HEAD').strip()
fixed = (ROOT / 'base.txt').read_text('utf-8').split('#')[0].strip() if (ROOT / 'base.txt').exists() else ''
if fixed:
    base = (git('rev-parse', '--verify', fixed + '^{commit}', ok=True) or '').strip()
    if not base: problems.append(f'base.txt: `{fixed}` is not a commit of rashidsh/deltacards.'); base = head
else: base = head

stacked, newest = {}, {}   # path -> text / the update it's from
for n, fs, _g in layers:
    for p, t in fs.items(): stacked[p], newest[p] = t, n

def fit(base, made_on):
    """Our files on a commit: rashidsh's changes to them since we made ours go in where they fit, as in a pull request."""
    out, stuck, merged = dict(stacked), [], []
    for p, ours in sorted(stacked.items()):
        old, new = at(made_on.get(newest[p], base), p), at(base, p)
        if old == new or new == ours or any(fs.get(p) == new for _, fs, _g in layers if p in fs): continue
        if None in (old, new, ours): stuck.append(p); continue
        with tempfile.TemporaryDirectory() as t:
            for n, x in (('ours', ours), ('old', old), ('new', new)): pathlib.Path(t, n).write_text(x, 'utf-8', newline='\n')
            r = subprocess.run(['git', 'merge-file', '-p', 'ours', 'old', 'new'], cwd=t, capture_output=True)
        if r.returncode: stuck.append(p)
        elif clean(r.stdout.decode('utf-8')) != ours: out[p] = clean(r.stdout.decode('utf-8')); merged.append(p)
    return out, stuck, merged

# made_on: the commit that was the newest when an update arrived
known = lambda sha: bool(sha) and git('cat-file', '-t', sha, ok=True) is not None
made_on = {n: sha for n, sha in ((before or {}).get('madeOn') or {}).items() if known(sha)}
for n, _f, _g in layers: made_on.setdefault(n, base)
files, stuck, merged = fit(base, {} if fixed else made_on)
if stuck and before and known(before['base']):
    base = before['base']; files, _s, merged = fit(base, made_on)
    notes.append('**Deltacards has a newer commit, but these files were changed there and here in the same spots, so the updates stay on the older one:** '
                 + ', '.join(f'`{p}`' for p in stuck) + '. Put the new version of them (with both changes) in your newest update, and write the new commit in `base.txt`.')
if merged: notes.append('rashidsh changed these too; his changes were added to ours: ' + ', '.join(f'`{p}`' for p in merged))
tree = sorted(files_at(base))

# ---- nothing may get lost: a later update's file has to have everything the version before it had, as it was changed there ----
now = dict(files_at(base))
first = {k: v[1] for t in now.values() for k, v in pieces(t).items()} if not problems else {}
changed = {}   # key -> (code, update): what earlier updates changed or added
AGAIN = 'It was probably made from an older copy: start from the newest one, in `dc-update/current/`. On purpose? List the names in the update\'s `removed.txt`.'
for name, fs, gone in layers:
    if problems: break
    then = dict(now); then.update(fs); then = {p: t for p, t in then.items() if t is not None}
    have = {k: v for t in then.values() for k, v in pieces(t).items()}
    for p, t in fs.items():
        had = pieces(now[p]) if now.get(p) else {}
        lost = [shown(k, v[0]) for k, v in had.items() if k not in have and not told(k, v[0], gone)]
        if lost: problems.append(f'`{name}`: its `{p}` doesn\'t have {", ".join(lost)}, which the version before it has. {AGAIN}')
        back = [f'{shown(k, v[0])} from `{changed[k][1]}`' for k, v in pieces(t or '').items() if k in changed and k in first and v[1] == first[k] != changed[k][0] and not told(k, v[0], gone)]
        if back: problems.append(f'`{name}`: its `{p}` undoes the change to {", ".join(back)}. {AGAIN}')
    for k, v in have.items():
        if v[1] != changed.get(k, (first.get(k),))[0]: changed[k] = (v[1], name)
    now = then

merged_up = [n for n, fs, _g in layers if all(at(base, p) == t or files[p] == at(base, p) for p, t in fs.items())]
for n in merged_up: notes.append(f'Everything in `{n}` is in Deltacards now: you can delete its folder.')
over = {p: t for p, t in sorted(files.items()) if t is not None and t != at(base, p)}
lst = sorted((set(tree) | set(over)) - {p for p, t in files.items() if t is None})

# ---- it has to load ----
if not problems:
    with tempfile.TemporaryDirectory() as t:
        for p in lst:
            f = pathlib.Path(t, p); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(over.get(p, at(base, p)) or '', 'utf-8', newline='\n')
        r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('check.py')), t], capture_output=True, text=True, timeout=600)
        if r.returncode: problems.append('Deltacards doesn\'t load with these updates:\n\n```\n' + (r.stdout + r.stderr).strip()[-2500:] + '\n```')
        else: notes.append(r.stdout.strip())

# ---- write ----
ident = base[:7] + ('+' + hashlib.sha256(json.dumps([lst, over], sort_keys=True).encode()).hexdigest()[:8] if over or lst != tree else '')
report = [f'# Deltacards updates\n', '❌ **Not updated: players keep the version from before.**\n' if problems else f'✅ Players get engine `{ident}`.\n']
report += [f'- {p}' for p in problems] + ['']
report += [f'On rashidsh/deltacards `{base[:7]}` ({git("log", "-1", "--format=%ad, %s", "--date=short", base).strip()}).', '']
if layers: report += ['| Update (oldest first) | Files | Still newest here |', '|---|---|---|'] + [f'| {n} | {len(fs)} | {sum(1 for p in fs if [m for m, g, _x in layers if p in g][-1] == n and p in over)} |' for n, fs, _g in layers] + ['']
else: report += ['No updates: the engine comes straight from rashidsh/deltacards.', '']
report += [f'- {n}' for n in notes]
(ROOT / 'REPORT.md').write_text('\n'.join(report) + '\n', 'utf-8', newline='\n')
print('\n'.join(report))
if problems: sys.exit(1)
bundle = {'format': 1, 'id': ident, 'base': base, 'madeOn': {n: made_on[n] for n, _f, _g in layers}, 'updates': [n for n, _f, _g in layers if n not in merged_up], 'list': lst, 'files': over}
(ROOT / 'bundle.json').write_text(json.dumps(bundle, ensure_ascii=False, separators=(',', ':')), 'utf-8', newline='\n')
whole = {'format': 1, 'about': 'The files of https://github.com/rashidsh/deltacards (GPL-3.0, see LICENSE) with the updates of this branch', 'id': ident, 'base': base, 'updates': bundle['updates'], 'list': lst, 'files': {p: over.get(p, at(base, p)) for p in lst}}
(ROOT / 'engine.json').write_text(json.dumps(whole, ensure_ascii=False, separators=(',', ':')), 'utf-8', newline='\n')
licence = git('show', f'{base}:LICENSE', ok=True)
if licence: (ROOT / 'LICENSE').write_text(licence, 'utf-8', newline='\n')
# current/: the newest version of every file there's an update for, to start the next update from
cur = ROOT / 'current'
if cur.exists():
    for f in sorted(cur.rglob('*'), reverse=True): f.rmdir() if f.is_dir() else f.unlink()
    cur.rmdir()
for p, t in over.items():
    f = cur / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t, 'utf-8', newline='\n')

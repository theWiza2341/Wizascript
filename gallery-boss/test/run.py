# Runs scenarios.py (gallery-boss) in CPython 3.14 against a gallery-boss folder.   python3.14 run.py <gallery-boss folder>
import sys, os, re, shutil
g = sys.argv[1]; cc = '/dc/custom_content'
shutil.rmtree(cc, ignore_errors=True); os.makedirs(cc + '/art')
src = open(g + '/cards.py').read(); open(cc + '/gallery_boss.py', 'w').write(src)
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c020000000b4944415478da6364600000000600023081d02f0000000049454e44ae426082")
for a, b in set(re.findall(r'"([0-9a-z]+):(\d+)": ', src)): open(f'{cc}/art/{a}-{b}.png', 'wb').write(PNG)
here = os.path.dirname(os.path.abspath(__file__)); body = open(os.path.join(here, 'scenarios.py')).read(); cut = body.rindex("print('\\n'.join(out))")
only = sys.argv[2:] and sys.argv[2]
exec(compile(body[:cut] if not only else body[:body.index('# ---------------------------------------------------------------- tests')], 'scenarios.py', 'exec'))
for f in ('scen4a.py', 'scen4b.py', 'scen5.py', 'scen6.py'):
    if os.path.exists(os.path.join(here, f)): exec(compile(open(os.path.join(here, f)).read(), f, 'exec'))
exec(body[cut:])

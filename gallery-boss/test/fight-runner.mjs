// Runs a Python test against Deltacards + gallery-boss/cards.py in Pyodide (Node).
// Usage: node gallery-boss/test/runner.mjs <script.py>
import { loadPyodide } from '/home/claude/boss/rt/node_modules/pyodide/pyodide.mjs';
import fs from 'fs'; import path from 'path';
const DC = '/home/claude/dl/deltacards';
const walk = (d, o = []) => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, e.name); if (e.isDirectory()) walk(p, o); else if (e.name.endsWith('.py')) o.push(p); } return o; };
const py = await loadPyodide();
for (const f of [...walk(DC + '/deltacards'), ...walk(DC + '/tests')]) { const rel = path.relative(DC, f); py.FS.mkdirTree('/dc/' + path.dirname(rel)); py.FS.writeFile('/dc/' + rel, fs.readFileSync(f)); }
py.FS.writeFile('/dc/AllCards.json', fs.readFileSync('/home/claude/boss/allCards.json'));
py.FS.mkdirTree('/dc/custom_content/art');
py.FS.writeFile('/dc/custom_content/gallery_cards.py', fs.readFileSync('/home/claude/boss/gallery-boss/cards.py'));
py.FS.writeFile('/dc/custom_content/boss_gallery.py', fs.readFileSync('/home/claude/wizascript/packages/boss-mode/py/gallery.py'));
py.FS.writeFile('/dc/custom_content/gallery_pool.json', fs.readFileSync('/home/claude/boss/gallery-boss/pool.json'));
py.runPython("import sys, types; m = types.ModuleType('wz_text'); m.ENTRIES = {}; sys.modules['wz_text'] = m");
// 1x1 PNG for every art path the file names
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');
const SRC = fs.readFileSync('/home/claude/boss/gallery-boss/cards.py', 'utf8');
for (const m of SRC.matchAll(/art\/[0-9a-z]+-\d+\.png/g)) py.FS.writeFile('/dc/custom_content/' + m[0], PNG);
for (const m of SRC.matchAll(/"([0-9a-z]+):(\d+)": /g)) py.FS.writeFile(`/dc/custom_content/art/${m[1]}-${m[2]}.png`, PNG);
const src = fs.readFileSync(process.argv[2], 'utf8');
const t0 = Date.now();
try { console.log(await py.runPythonAsync(src)); } catch (e) { console.log(String(e).split("\n").slice(-80).join('\n')); process.exit(1); }
console.error(`(${Date.now() - t0} ms)`);

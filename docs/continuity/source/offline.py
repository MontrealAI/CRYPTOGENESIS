"""Run with the same two arguments as build.py. Reuse its exact reviewed membership code."""
import base64
import hashlib
import html
import json
import runpy
import sys
from io import BytesIO
from pathlib import Path
from subprocess import run
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2]/'scripts'))
import portable_test as portable

source = runpy.run_path(str(here/'build.py'))
assets = portable.export(source['bundle'].read_bytes())
data = assets[portable.PROOF]
# Offsets refer to the exact digest-checked package. All members are plain data, stored.
with ZipFile(BytesIO(data)) as archive:
    ranges = {}
    for entry in archive.infolist():
        if entry.compress_type or entry.extra or entry.flag_bits:
            raise ValueError(entry.filename)
        start = entry.header_offset + 30 + len(entry.filename)
        ranges[entry.filename] = [start, start + entry.file_size]

code = source['code']
header = code[:code.index('const table =')]
certificates = code[code.index('const net=verifyProfile'):code.index('\n}\nself.onmessage')]
worker = header + (here/'offline.mjs').read_text().replace('/* CHECK CERTIFICATES */', certificates)
worker = worker.replace('/* ZIP */', json.dumps(dict(length=len(data), digest=portable.digest(data))))
worker = worker.replace('/* RANGES */', json.dumps(ranges))
modules = source['modules']
output = run([modules/'node_modules/.bin/esbuild', '--bundle', '--minify', '--platform=browser'],
             input=worker.encode(), cwd=modules, check=True, capture_output=True).stdout
markup = (here/'offline.html').read_text()
markup = markup.replace('@@WORKER@@', base64.b64encode(output).decode())
markup = markup.replace('@@NOTICES@@', html.escape((here.parent/'notices-h7.txt').read_text()))
markup = markup.replace('@@ZIP@@', portable.digest(data)).replace('@@FIRST@@', portable.FIRST)
script = markup.split('<script>')[1].split('</script>')[0]
markup = markup.replace('@@SCRIPT@@', base64.b64encode(hashlib.sha256(script.encode()).digest()).decode())
(here.parent/portable.VERIFIER).write_text(markup)
for name, raw in {**assets, portable.VERIFIER: markup.encode()}.items():
    print(portable.digest(raw), len(raw), name)
with ZipFile(source['bundle']) as z:
    helper = z.read('replay.py').decode()
if portable.digest(helper.encode()) != '5609523fac02509107ee0eecb7022ccf06e9ed4254e8c10ec75a87a5a3402bac':
    raise ValueError('Unexpected replay source')
import textwrap
helper = (here/'replay-prefix.txt').read_text() + textwrap.indent(helper[helper.index('sys.path.insert'):], '    ')
helper += "\n\nif __name__ == '__main__':\n    replay(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))\n"
(here.parent/'replay-h7-v1.py').write_text(helper)
print(portable.digest(helper.encode()), 'replay-h7-v1.py')

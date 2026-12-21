"""Assemble the closed preview only. No profile, endpoint or activation argument."""
from pathlib import Path
import base64
import hashlib
import shutil
import sys

src, stock, out = [Path(s).resolve() for s in sys.argv[1:]]
here = Path(__file__).resolve().parent

def checked(path, pin):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError(path.name)
    return raw.decode()

def sri(raw):
    return 'sha384-' + base64.b64encode(hashlib.sha384(raw).digest()).decode()

base = checked(src/'verify.js','cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3')
if base.count('const PROFILE = null') != 1 or base.count('  offerEditor()') != 1:
    raise ValueError('Closed profile required')
bridge = """  import('./entrance.mjs').then(({mount})=>{
    mount(el('walletCandidate'),document.documentElement.lang,PROFILE,recover,payment,null)
  }).catch(()=>{})
  offerEditor()"""
script = base.replace('  offerEditor()',bridge).encode()
out.mkdir(mode=0o700)
(out/'verify.js').write_bytes(script)
for name,pin in [('index.html','d48db89c956995541effb9ebe41376d57e032311282239cbdd0e4e845a096306'),
                 ('fr.html','5ca02fef029dd03cba425091ef07853addedee0a54b4c554b84a0268b1c6dcff')]:
    page = checked(src/name,pin)
    if page.count(sri(base.encode())) != 1 or page.count('</header>') != 1:
        raise ValueError(name)
    page = page.replace(sri(base.encode()),sri(script)).replace('</header>','</header><div id="walletCandidate"></div>')
    (out/name).write_text(page)
for name in ['local.mjs','entrance.mjs','journey.mjs','wallet.mjs']:
    shutil.copyfile(here/name,out/name)
import json
inventory, _ = json.JSONDecoder().raw_decode(base.split('const INVENTORY = ', 1)[1])
for name,(size,pin) in inventory.items():
    data = (stock/'candidate/web'/name).read_bytes()
    if len(data)!=size or hashlib.sha256(data).hexdigest()!=pin:
        raise ValueError(name)
    dest = out/'runtime'/name
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(data)
print('Closed EN/FR preview. No profile or submission hooks.')
for path in sorted(out.iterdir()):
    if path.is_file():
        print(hashlib.sha256(path.read_bytes()).hexdigest(),path.name)

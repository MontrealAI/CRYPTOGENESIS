"""Build the keyless HTML template. Binding pins the approved profile and checkpoint."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from pathlib import Path
from subprocess import run
from sys import argv

here = Path(__file__).resolve().parent
browser, target = (Path(v).resolve() for v in argv[1:])
app = (here/'app.mjs').read_text()
membership = app[app.index('function membership(network)'):app.index('// Read certified pages')]
worker = (here/'carry.mjs').read_text().replace('/* SHARED MEMBERSHIP */', membership)
output = run([browser/'node_modules/.bin/esbuild', '--bundle', '--minify', '--platform=browser'],
             input=worker.encode(), cwd=browser, check=True, capture_output=True).stdout
notices = (here.parents[2]/'docs/WALLET-LICENCE.md').read_text()
for package in ('@noble/ciphers', '@noble/curves', '@noble/hashes', '@noble/post-quantum', '@scure/bip39'):
    notices += '\n' + package + '\n' + (browser/'node_modules'/package/'LICENSE').read_text()
page = (here/'carry.html').read_text().replace('@@NOTICES@@', escape(notices))
page = page.replace('@@WORKER@@', b64encode(output).decode())
script = page.split('<script>')[1].split('</script>')[0]
target.write_text(page.replace('@@SCRIPT@@', b64encode(sha256(script.encode()).digest()).decode()))

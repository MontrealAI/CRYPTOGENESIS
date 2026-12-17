"""Assemble a local-file TEST reader. Only previously published #215 evidence is accepted."""
import base64
import hashlib
import json
import lzma
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE.parent/'genesis_test/join/native/multiuser/live/continuous/commission/integrated/evidence'
PINS = {
    'history.json.xz': '2f5b15850bb46b122422a39411bb16823001f59f6a407d70a77aeb57436679ab',
    'ledger.json': '8f04927c96f19334cd2e6ec78c063fdf41e47138e67d5c31f92cd65359f60f34',
    'links.json': '6a15189d75f8bf1cc005e6fe264dc1338f8660fc391cccd614e096d76177d966',
}


def checked(name):
    b = (DATA/name).read_bytes()
    if hashlib.sha256(b).hexdigest() != PINS[name]:
        raise ValueError(name)
    return b


def assemble(include_sample=True, desktop=False, native=False):
    ui = HERE/'ui'
    raw = lzma.decompress(checked('history.json.xz'))
    if not raw.isascii() or any(c in raw for c in (b"<", b"'", b"\\", b"\n", b"\r")):
        raise ValueError('Expected canonical single-line ASCII fixture')
    sample = raw.decode('ascii') if include_sample else ''
    anchors = dict(ledger=json.loads(checked('ledger.json')), links=json.loads(checked('links.json')))
    script = (HERE/'verify.js').read_text().replace('/*ANCHORS*/', json.dumps(anchors)).replace('/*SAMPLE*/', sample)
    script += '\n;\n' + (ui/'app.js').read_text()
    if '</script' in script.lower():
        raise ValueError('Unexpected end tag')
    style = (ui/'style.css').read_text()
    page = (ui/'index.html').read_text()
    if desktop:
        script = script.replace('. Sharing is off.', '.').replace(' Le partage est désactivé.', '')
        fragment = (HERE/'desktop/panel.html').read_text()
        page = page.replace('<h2 data-i="unavailable"></h2>','').replace('<p data-i="privacy"></p>','')
        page = page.replace('<p data-i="consent"></p>',fragment)
        page = page.replace("default-src 'none';", "default-src 'none'; connect-src 'self';")
        script += '\n;\n' + (HERE/'desktop/panel.js').read_text()
        style += (HERE/'desktop/panel.css').read_text()
    if native:
        if not desktop:
            raise ValueError('Use native mode with desktop')
        page = page.replace("connect-src 'self';", "connect-src 'self'; worker-src 'self';")
        script = script.replace("  return {height:11, network", """  await nativeHistory({profile,pins,target,rows},receipts,onProgress)
  return {height:11, network""")
        script += '\n;\n' + (HERE/'ubuntu/replay.js').read_text()
        script = script.replace('It did not verify validator signatures.', 'Native replay verified certificates, checkpoints and settlement.')
        script = script.replace('sans vérifier les signatures des validateurs.', 'et vérifié les certificats, points de contrôle et règlements par réexécution native.')
        script = script.replace('onProgress(height,rows.length)', 'onProgress(0,rows.length)')
        script = script.replace('} catch {\n      failed = true','} catch (error) {\n      console.error(error.message); failed = true')
    for name, payload in [('style', style), ('script', script)]:
        digest = base64.b64encode(hashlib.sha256(payload.encode()).digest()).decode()
        marker = '/*' + name.upper() + '*/'
        directive = name + "-src 'unsafe-inline'"
        if page.count(marker) != 1 or page.count(directive) != 1:
            raise ValueError(name)
        page = page.replace(directive, name + "-src 'sha256-" + digest + "'").replace(marker, payload)
    return page.encode()


if __name__ == '__main__':
    with open(sys.argv[1], 'xb') as f:
        f.write(assemble())

"""Deterministic TEST-Y offline wallet and local history verifier."""
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import re

LOCAL = 'WALLET-TEST-Y-H15.zip'
PAGE = 'WALLET-TEST-Y.html'


def csp(raw):
    return "'sha256-" + b64encode(sha256(raw.encode()).digest()).decode('ascii') + "'"


def offline(root, read, table, net, files):
    from test_y_portal import SOURCE, GENESIS, HISTORY, archive, digest

    def text(path):
        return read(root, SOURCE + 'identity/' + path).decode('utf-8')

    info = {'files': [row[:3] for row in table], 'genesis': GENESIS, 'chain': net['chain_id'],
            'receipts': [{'id': r['id'], 'height': r['height']} for r in net['receipts']
                         if r['kind'] != 'transfer'],
            'bytes': len(files[HISTORY]), 'sha256': digest(files[HISTORY])}
    script = '\n;\n'.join([files['proof.js'].decode(), text('identity.js'),
                          'const snapshot = ' + json.dumps(info, sort_keys=True, separators=(',', ':')),
                          read(root, SOURCE + 'transfers.js').decode(), text('local.js')])
    css = text('local.css')
    if re.search(r'</(?:script|style)', css + script, re.I) or '\r' in css + script:
        raise ValueError('unexpected inline delimiter or line ending')
    notices = list(dict.fromkeys([text('notices.txt'), files['proof-notices.txt'].decode()]))
    fields = {'css': css, 'script': script, 'genesis': GENESIS, 'notices': escape('\n'.join(notices)),
              'css_hash': csp(css), 'script_hash': csp(script)}
    template = text('local.html')
    if sorted(re.findall(r'@@(\w+)@@', template)) != sorted(fields):
        raise ValueError('wallet template markers')
    page = re.sub(r'@@(\w+)@@', lambda m: fields[m.group(1)], template).encode()
    return archive({PAGE: page, HISTORY: files[HISTORY], 'README.md': text('README.md').encode()})

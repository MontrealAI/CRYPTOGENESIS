"""Publish a closed TEST-Y checkpoint. No cloud, wallet or signer input."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile, ZipInfo

from test_y_wallet import LOCAL, offline

SOURCE = 'docs/test-y/'
SERVICE = 'cf97c8d2372962af6139e35fb7949cb2ed088c83'
PAIRED = '531461ada34801c945e6c947523819f7952b7063'
REPO = 'https://github.com/MontrealAI/CRYPTOGENESIS/'
EVIDENCE = REPO + 'issues/188#issuecomment-8194268693'
GENESIS = '49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8'
HISTORY = 'TEST-Y-H15.zip'
OBSERVER = 'TEST-Y-Observer.zip'
HISTORY_PIN = 'c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d'
NODE = 'SOVEREIGN-NODE-RC9-531461ada348-TEST.zip'
WALLET = 'SOVEREIGN-WALLET-RC9-531461ada348-TEST.zip'
KITS = {NODE: 'faf81c4c45c502b249cbf57caf16f9ac77868c518bd2a54c83164b62922ccfd2',
        WALLET: '2a9a83f9c25857b370888cd69c380bc118fee48c14c2395fd32ace73afdfa23c'}
RECORDS = ('genesis.json',) + tuple(f'{kind}-{n}' for n in range(1, 16) for kind in ('block', 'witness'))
TOOLS = ('README.md', 'build.sh', 'run.sh', 'verify.py', 'checks.py', 'transition.py')
STATIC = ('portal.css', 'portal.js', 'proof.js', 'proof-notices.txt', 'transition.json')
FILES = (*STATIC, LOCAL, HISTORY, OBSERVER, *KITS, 'network.json', 'SHA256SUMS',
         'index.html', 'fr.html', 'check.js')


def digest(data):
    return sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def archive(data):
    out = BytesIO()
    with ZipFile(out, 'w') as z:
        for name, raw in data.items():
            entry = ZipInfo(name)
            entry.create_system = 3
            z.writestr(entry, raw)
    return out.getvalue()


def snapshot(root, read):
    # The reviewed inventory is closed. Do not glob an operator directory.
    items = {name: read(root, SOURCE + 'ledger/' + name) for name in RECORDS}
    packed = archive(items)
    if digest(packed) != HISTORY_PIN or digest(items['genesis.json']) != GENESIS:
        raise ValueError('changed TEST-Y history')
    genesis = json.loads(items['genesis.json'])
    table = []
    with ZipFile(BytesIO(packed)) as z:
        for info in z.infolist():
            table.append([info.filename, info.header_offset + 30 + len(info.filename), info.file_size,
                          digest(items[info.filename])])
    receipts = []
    for height in range(1, 16):
        block = json.loads(items[f'block-{height}'])
        proof = json.loads(items[f'witness-{height}'])
        tx, = block['body']['transactions']
        body = tx['body']
        row = {'height': height, 'id': digest(canonical(tx)), 'kind': body['kind'],
               'actor': body['actor'], 'block': proof['claim']['tip'],
               'state_root': proof['claim']['state_root'], 'witness_sha256': digest(items[f'witness-{height}']),
               'validators': sorted(block['certificate']), 'witnesses': sorted(proof['proof'])}
        if body['kind'] == 'transfer':
            row.update(body['payload'])
        receipts.append(row)
    net = {'schema': 'sovereign.test-y.checkpoint.v1', 'name': genesis['name'],
           'chain_id': proof['claim']['chain'], 'height': 15, 'genesis_sha256': GENESIS,
           'profile_sha256': genesis['constitutional_test']['mandate']['build'],
           'checkpoint_date_utc': '2026-12-29', 'freshness': 'unknown', 'public_admission': False,
           'mode': 'snapshot', 'peer_endpoints': [], 'submission_endpoints': [], 'permissions': [],
           'asset': genesis['native_asset'], 'supply_atoms': '1000000000000000000',
           'service_source': SERVICE, 'rc9_source': PAIRED, 'receipts': receipts, 'evidence': EVIDENCE}
    return packed, table, net


def publish(root, read):
    files = {name: read(root, SOURCE + name) for name in STATIC}
    files[HISTORY], table, net = snapshot(root, read)
    gate = files['transition.json']
    if digest(gate) != '6ae8313d2fe4e178afbfad4ff0a9ef642bb1ded6d860cc122a9359e349875ed0':
        raise ValueError('changed TEST-Y predecessor measurement')
    net['transition'] = {'status': 'HOLD', 'report': 'transition.json', 'sha256': digest(gate)}
    files[OBSERVER] = archive({name: read(root, SOURCE + 'observer/' + name) for name in TOOLS})
    for name, expected in KITS.items():
        files[name] = read(root, SOURCE + 'downloads/' + name)
        if digest(files[name]) != expected:
            raise ValueError('changed RC9 kit ' + name)
    files[LOCAL] = offline(root, read, table, net, files)
    net['downloads'] = {n: {'sha256': digest(files[n]), 'bytes': len(files[n])}
                        for n in (HISTORY, OBSERVER, NODE, WALLET, LOCAL)}
    files['network.json'] = canonical(net) + b'\n'
    config = {'files': table, 'zip': HISTORY, **net['downloads'][HISTORY]}
    files['check.js'] = (b'const pin = ' + canonical(config) + b';\n'
                         + read(root, SOURCE + 'transfers.js') + b'\n;\n'
                         + read(root, SOURCE + 'worker.js'))
    from test_y_pages import render
    for lang, home in [('en', 'index.html'), ('fr', 'fr.html')]:
        files[home] = render(lang, home, net).encode()
    files['SHA256SUMS'] = ''.join(f'{digest(files[n])}  {n}\n' for n in sorted(files)).encode()
    if set(files) != set(FILES):
        raise ValueError('TEST-Y publication mismatch')
    return files

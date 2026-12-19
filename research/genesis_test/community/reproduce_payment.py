"""Reproduce the four archived example files using only Python 3 and pinned inputs.

Use the r2 archive from #199 and the rebuilt or installed r4 checker template.
No signing, wallet code, web server, network or archive execution.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ARCHIVE = '78ed3156dccd6386db92c3797131355d38e241d548aa7cbc1fb49fa9bbc5f151'
TEMPLATE = '909fc9ef4379b9a80e1f394ee94fc768448ef9cdcfe0f6026ce887352ffd1797'
EXPECTED = {
    'trust.json': '4fd308119dedb3fe94366eee8b6c78f2d2ad9a5e9ee574b1e3e3d2c5b261d76b',
    'verify-payment.html': '97f59319c0382c1f4b51eb51594ad56be33baebbe38e6ef95ab6b98b241a7d62',
    'TEST-fc13629f2dbd-h4.jsonl': '64e8dc8bf544c0196fb7abb42ed68c9ace8aec32afc1088d0c2741d68f8fcacd',
    'TEST-fc13629f2dbd-h7.jsonl': 'f4f8779f581e5bf1b00d15c73d6dc6b9825a0df480ed45f8e49179d37efc9af7'
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def reproduce(archive, template, target):
    from io import BytesIO
    data = archive.read_bytes()
    html = template.read_bytes()
    if sha(data)!=ARCHIVE or sha(html)!=TEMPLATE:
        raise ValueError('wrong r2 archive or r4 checker')
    with ZipFile(BytesIO(data)) as z:
        def read(name):
            return json.loads(z.read(name+'.json'))
        pins = read('pins')
        trust = canonical(dict(profile=read('profile'),first=read('1')))
        files = {'trust.json':trust, 'verify-payment.html':html.replace(
            b'@@TRUST@@',sha(trust).encode()).replace(b'@@PROFILE@@',pins['profile'].encode())}
        history = z.read('history.jsonl').splitlines()
        receipt = canonical(read('before'))
        for h in (4,7):
            body = b'\n'.join([receipt,canonical(read(str(h))),*history[1:h+1]])+b'\n'
            header = dict(anchor=pins['first'],chain=pins['chain'],format='sovereign.test.payment.v1',
                          verifier='payment-v1',height=4,id=pins['before'],receipt=sha(receipt),
                          sha256=sha(body),through=h)
            files[f'TEST-fc13629f2dbd-h{h}.jsonl'] = canonical(header)+b'\n'+body
    if {key:sha(value) for key,value in files.items()}!=EXPECTED:
        raise ValueError('bytes differ from wallet downloads')
    target.mkdir()
    for key,value in files.items():
        (target/key).write_bytes(value)
        print(sha(value),key)
    print('Reproduced files only. Check operator pins separately and verify offline.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('archive','template','target'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    reproduce(args.archive,args.template,args.target)

"""Build twice, verify the delta, run offline component tests, remove temporary sites."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import ROOT, STATIC, build


def check(source):
    decoder = ROOT/'cryptogenesis/wallet_web/scan-qr.js'
    if sha256(decoder.read_bytes()).hexdigest() != 'bc40c8a15196236b2314db0856f72ca0b49980cd5413b8c852a7349f5fee0859':
        raise ValueError('Unexpected offline decoder')
    with TemporaryDirectory() as tmp:
        first, second = Path(tmp)/'first', Path(tmp)/'second'
        digest = build(source, first)
        if digest != build(source, second):
            raise ValueError('Different manifests')
        before = json.loads((source/'STATIC.json').read_bytes())['files']
        after = json.loads((first/'PAYMENTS.json').read_bytes())['files']
        if {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)} != {
                'wallet.html', 'phone.js', 'requests.js'}:
            raise ValueError('Unexpected changes in site')
        for output in (first, second):
            actual = {str(p.relative_to(output/'site')): sha256(p.read_bytes()).hexdigest()
                      for p in (output/'site').rglob('*') if p.is_file()}
            if after != actual:
                raise ValueError('Readback mismatch')
        # Re-use the built copies for negative checks without changing the source.
        (first/'STATIC.json').write_bytes((source/'STATIC.json').read_bytes())
        try:
            build(first, Path(tmp)/'reject')
        except ValueError as e:
            if 'Changed static input' not in str(e):
                raise
        else:
            raise ValueError('Wrong parent site accepted')
        subprocess.run(['node', '--max-old-space-size=28', HERE/'test_requests.cjs', second], check=True)
        print('PASS', STATIC, '->', digest, len(after), 'files')


if __name__ == '__main__':
    check(Path(sys.argv[1]))

"""Exercise installed TEST transports. No operational identity or network permission."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from installed import bind
from witness import SPEC, check, keys, read, report, sha


def main(app, source):
    os.umask(0o077)
    bind(app)
    keys()
    os.environ['PYTHONPATH'] = os.pathsep.join(x for x in sys.path if x.startswith(str(app)+'/'))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/'ipfs').mkdir(mode=0o700)
        for name, original, key in [('pins','pins.json','pins_sha256'),('floor','target-516.json','target_sha256')]:
            data = read(source/original,16384)
            check(sha(data)==SPEC[key], 'Original archive required')
            (root/name).write_bytes(data)
        for n, phase in enumerate(('first','restart'),1):
            result = json.loads(subprocess.check_output(['node', HERE/'check_bootstrap.mjs',app,
                source if n == 1 else root/'absent',root,phase], timeout=210))
            matrix = {(i,via) for i in range(3) for via in ('direct','relay')}
            for run in result['runs']:
                i, via = run['down'], run['via']
                matrix.remove((i,via))
                check(run['folder']==f'{phase}-{i}-{via}', 'Unexpected trial')
                history = report(root/run['folder'],root/'pins',via,run)
                check(history['payload_bytes']==1515347 and history['current_balance'] is None, 'Wrong payload')
            check(not matrix and result['direct']==result['relayed']==27*n and
                  result['bytes']==6*n*1515347, 'Missing deliveries')
            print(json.dumps(dict(phase=phase, source_reads=result['pulls'], verified=len(result['runs']),
                  cumulative_direct=result['direct'], cumulative_relay=result['relayed'],
                  cumulative_bytes=result['bytes'], loopback=True, field=False)),flush=True)


if __name__=='__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))

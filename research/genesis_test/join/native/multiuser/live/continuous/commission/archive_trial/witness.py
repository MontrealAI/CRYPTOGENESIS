"""One cold native receipt read. Never infer a physical outage or a browser result."""
import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from installed import bind
from release import SPEC, approved, check, read, sha

VERIFIER = 'b12aa7c815d4a20ca35908ed496a6fddf6dcd6d7574db5bdd89ab3a5dbd89098'


def verify(folder, anchor):
    import runpy
    source = HERE.parents[1]/'mesh/passage/retention/verify_receipt.py'
    check(sha(read(source, 16384)) == VERIFIER, 'Receipt verifier changed')
    v = runpy.run_path(str(source))
    check((v['LINK'],v['TX'],v['RECEIPT'],v['PINS']) ==
          tuple(SPEC[x] for x in ('link','tx','receipt','pins_sha256')), 'Archive pins')
    with redirect_stdout(io.StringIO()):
        v['check'](folder,anchor)


def keys():
    data = read(HERE/'objects.json',2048)
    check(sha(data) == 'e468ac6c13a0db13e75827c4b8188c04aa81f1a9c1821983cfc06b70d2e8a51d', 'Different receipt path')
    return json.loads(data)


def report(folder, anchor, via, result):
    observations = result['objects']
    check([r['cid'] for r in observations] == keys(), 'Missing or repeated object')
    for r in observations:
        check(r['path'] == via and type(r['bytes']) is int and
              r['bytes'] == (folder/r['cid']).stat().st_size, 'Path or size mismatch')
    verify(folder,anchor)
    return dict(archive='closed-h516', build=SPEC['source'], package_sha256=SPEC['sha256'],
                state='verified_history', height=2, receipt=SPEC['receipt'], link=SPEC['link'],
                tx=SPEC['tx'], grant_TEST=100, path=via, reads=[dict(o) for o in observations],
                payload_bytes=sum(o['bytes'] for o in observations),
                current_balance=None, writes=False, physical_acceptance=None)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('app','zip','signature','pins','trust'):
        p.add_argument(arg,type=Path)
    p.add_argument('public_key')
    p.add_argument('trust_sha256')
    p.add_argument('mirror_sha256')
    p.add_argument('via',choices=('direct','relay'))
    p.add_argument('--expect-unavailable', type=int, choices=range(1,7),
                   help='Observe one missing directory response by 1-based index. Never disables an origin.')
    args = p.parse_args()
    start = time.monotonic()
    approved(args.zip, args.public_key, args.signature)
    app = args.app.resolve()
    bind(app)
    checked = time.monotonic()
    pins = read(args.pins,16384)
    check(sha(pins) == SPEC['pins_sha256'], 'Different archive')
    keys()
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        anchor = root/'pins'
        anchor.write_bytes(pins)
        folder = root/'proofs'
        folder.mkdir(mode=0o700)
        cmd = ['node',HERE/'retrieve.mjs',app,folder,args.trust,args.trust_sha256,
               args.mirror_sha256,args.via,anchor,HERE/'objects.json',str(args.expect_unavailable or 0)]
        child = subprocess.run(cmd, capture_output=True, timeout=90)
        check(child.returncode == 0 and len(child.stdout) < 8192, 'Private route unavailable')
        result = json.loads(child.stdout)
        data = report(folder,anchor,args.via,result)
        end = time.monotonic()
        print(json.dumps(dict(data, directory_version=result['version'],
            bootstrap=result['origins'], expected_unavailable=args.expect_unavailable,
            mirror_sha256=args.mirror_sha256, physical_source_off=None, mirror_rebooted=None,
            discovery_ms=result['discoveryMs'], through_transfer_ms=result['transportMs'],
            preflight_ms=round(1000*(checked-start)), verified_ms=round(1000*(end-start)),
            files_allocated_bytes=sum(p.stat().st_blocks*512 for p in folder.iterdir()),
            native_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            max_child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            route_trust_sha256=args.trust_sha256)))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.exit('No verified receipt / Aucun reçu vérifié')

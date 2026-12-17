"""No validator, distribution key, network access, or authorization conferred."""
import base64
import binascii
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from release import SPEC, approved, authentication, check, inspect, install, read, readback, runtime, sha, statement


def refuse(call, *args):
    try:
        call(*args)
    except (ValueError, OSError, binascii.Error, subprocess.CalledProcessError):
        return
    raise AssertionError('Missing refusal')


def controls(tmp):
    check(statement() == read(HERE/'mirror2.json', 8192), 'Changed statement')
    root = HERE.parents[1]/'mesh/passage/mirror'
    check(sha(read(root/'review.json', 16384)) == SPEC['review_sha256'], 'Wrong source')
    # Signature of a throwaway string only. Never sign the candidate or a TEST block.
    probe = b'not a release'
    sample = subprocess.check_output(['node','--input-type=module','-e',"""
        import {generateKeyPairSync,sign} from 'node:crypto'
        const {publicKey,privateKey}=generateKeyPairSync('ed25519')
        console.log(publicKey.export({format:'jwk'}).x,
                    sign(null,Buffer.from('not a release'),privateKey).toString('base64'))
    """]).decode().split()
    key, sig = sample[0], base64.b64decode(sample[1])
    authentication(key,sig,probe)
    refuse(authentication,key,sig,statement())
    refuse(authentication,key,sig[:-1],probe)
    refuse(authentication,key,b'0'*64,probe)
    refuse(authentication,key+'=',sig,probe)
    refuse(authentication,'A'*43,sig,probe)
    refuse(authentication,key,sig,probe+b'\0')
    archive = tmp/'archive'
    archive.write_bytes(b'wrong archive')
    signature = tmp/'test'
    signature.write_bytes(sig)
    refuse(approved,archive,key,signature)
    refuse(inspect,archive)
    bad = tmp/'symlink'
    bad.symlink_to(archive)
    refuse(read,bad,100)
    print('PASS statement, private dummy signature, 9 refusals. Distribution unsigned.')


def readback_test(tmp, archive, proofs):
    from installed import bind
    from witness import keys, report
    runtime()
    # Author-side disposable install. The real setup CLI has no such mode.
    data = inspect(archive)
    root = tmp/'installation'
    check(install(data,root) == 8576, 'Unexpected installation')
    refuse(install,data,root)
    app = root/'app'
    check(not list((root/'state').iterdir()), 'Settings or transport key created')
    bind(app)
    result = dict(objects=[dict(cid=k,path='offline',bytes=(proofs/k).stat().st_size) for k in keys()])
    anchor = proofs/'pins.json'
    out = report(proofs,anchor,'offline',result)
    check(out['payload_bytes'] == 1515347 and out['physical_acceptance'] is None, 'Archive')
    refuse(report,proofs,anchor,'relay',result)
    result['objects'].pop()
    refuse(report,proofs,anchor,'offline',result)
    # Tamper only with disposable copies.
    altered = tmp/'objects'
    altered.mkdir()
    for k in keys():
        (altered/k).write_bytes((proofs/k).read_bytes())
    receipt = altered/SPEC['receipt']
    original = receipt.read_bytes()
    receipt.write_bytes(b'!'+original[1:])
    from witness import verify
    refuse(verify,altered,anchor)
    (app/'MIRROR.sha256').write_bytes(b'changed')
    refuse(readback,app)
    check([o['cid'] for o in out['reads']] == keys() and
          sum(r['bytes'] for r in out['reads']) == out['payload_bytes'], 'Changed evidence')
    print(json.dumps(out,sort_keys=True))


if __name__ == '__main__':
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as temp:
        controls(Path(temp))
        if len(sys.argv) > 1:
            readback_test(Path(temp),*map(Path,sys.argv[1:]))

"""Positive and refusal checks. Use a fresh propagation trial's stopped h11 store only."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from helia_receipt import bind, check, replay


def main(app, run):
    os.umask(0o077)
    bind(app)
    from follow import native, raw
    record = json.loads(native.bounded(run/'propagation.json', 65536))
    first = record['cold_grant']
    pins = record['pins']
    target = record['browser']['target']
    check(target['height']==11 and first['height']==2, 'Expected a closed h11 trial')
    key, request = first['cid'], first['ids'][0]
    digest = lambda t: sha256(raw(t)).hexdigest()
    check(native.pinned(run/'verified/pins.json',digest(pins))==pins and
          native.pinned(run/'target.json',digest(target))==target, 'Different lab records')
    with tempfile.TemporaryDirectory() as work:
        store = Path(work).resolve()/'ipfs'
        shutil.copytree(run/'helia', store, symlinks=True)
        check(not any(p.is_symlink() for p in store.rglob('*')), 'Indirect path')

        def read(head=target, tx=request):
            return replay(app,store,64<<20,pins,head,key,tx)

        result = read()
        check(result['proof']==first and not result['writes'] and
              result['current_balance'] is None, 'Unexpected receipt')
        for fault, reason in ((dict(tx='0'*64),'Receipt not established'),
                (dict(head=dict(target,tip=pins['tip'])),'Unwitnessed target'),
                (dict(head=dict(target,chain='other')),'Target or network mismatch')):
            try:
                read(**fault)
            except ValueError as exc:
                check(str(exc)==reason, 'Unexpected refusal')
            else:
                raise ValueError('Incorrect evidence accepted')
        check(read()['proof']==first, 'Original proof no longer verifiable')
        print(json.dumps(dict(result=result,refused=['transaction','tip','chain'],
                              repeated=True,field_verified=False),indent=2))


if __name__=='__main__':
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))

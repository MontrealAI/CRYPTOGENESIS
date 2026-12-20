"""Smoke standard-native Compute queue on a disposable one-seat fixture.

For verified local inputs only: run with the reviewed interpreter, the build's
candidate directory, the original test_native_compute.py, and the verified
Wasmtime wheel. No public identity, transport, activation, or certification.
"""
import ast
import contextlib
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import zipfile

FIXTURE_SHA = 'a7f1cdd7d694cd93723d3445009e282bf4724abaaec787ced8425a6f517ad1a3'
WHEEL_SHA = 'cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c'

def need(ok, label):
    if not ok:
        raise ValueError(label)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    candidate, fixture, wheel = (Path(raw).resolve(strict=True) for raw in sys.argv[1:])
    need(sha(fixture)==FIXTURE_SHA and sha(wheel)==WHEEL_SHA,'unexpected public fixture or Wasmtime wheel')
    with tempfile.TemporaryDirectory(prefix='test-only-compute-') as scratch:
        root = Path(scratch)
        with zipfile.ZipFile(wheel) as z:
            z.extractall(root/'deps')
        sys.path.insert(0,str(candidate/'baseline'))
        sys.path.insert(0,str(root/'deps'))
        os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']=str(candidate/'lib/libcrypto.so.3')
        os.environ['CRYPTOGENESIS_LIBSODIUM']=str(candidate/'lib/libsodium.so.23')
        raw={'__name__':'review','__file__':str(candidate/'guard.py')}
        for rel in ('guard.py','web/port.py','web/field.py'):
            exec(compile((candidate/rel).read_bytes(),rel,'exec'),raw)
        # Execute just the admission function, never the commissioning service.
        module=ast.parse((candidate/'service.py').read_bytes())
        nodes=[f for f in module.body if isinstance(f,ast.FunctionDef) and f.name=='admit_once']
        need(len(nodes)==1,'expected one admission function')
        exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),'admission-only','exec'),raw)
        symbols={'__name__':'fixture'}
        exec(compile(fixture.read_bytes(),'original-local-test-fixture','exec'),symbols)
        fixture_class=symbols['NativeComputeTests']
        fixture_class.setUpClass()  # generated ephemeral TEST keys; never persisted
        case=fixture_class('test_profile_is_opt_in_and_financial_genesis_refuses_it')
        case.setUp()
        seat=raw['Seat'].__new__(raw['Seat'])
        seat.identity=fixture_class.validators[0]
        seat.keys=fixture_class.keys[seat.identity]
        seat.server=raw['SimpleNamespace'](sealed={})
        seat.db=seat.store=seat.seal=None
        item=case.sign(case.body('member','job_commission',fixture_class.commission))
        with contextlib.chdir(root):
            seat.path_base=Path('fixture')
            seat.path_base.mkdir(mode=0o700)
            seat.bind({'genesis':fixture_class.genesis})
            op=raw['Operator'].__new__(raw['Operator'])
            op.node=seat
            op.chain=seat.ledger.fork()
            initial=(seat.ledger.height,seat.ledger.tip)
            admit=raw['admit_once']
            first=admit(op,[item])
            need(first['accepted'] and not first['duplicate'],'first intent not admitted')
            retry=admit(op,[item])
            need(retry['accepted'] and retry['duplicate'] and retry['id']==first['id'],'retry not idempotent')
            need(not admit(op,[dict(item,proof={'unexpected':True})])['accepted'],'conflicting pending accepted')
            need(seat.queue.pending()==[item],'changed pending bytes')
            need((seat.ledger.height,seat.ledger.tip)==initial,'unexpected certification')
            seat.db.close()
            seat.queue.close()
            seat.store.close()
            seat._open()
            need(seat.queue.pending()==[item] and (seat.ledger.height,seat.ledger.tip)==initial,'pending recovery')
            seat.queue.close()
            seat.store.close()
    print('PASS real Compute pending + exact retry + reopen; ZERO certified blocks, NO listener, no authority')
if __name__=='__main__':
    main()

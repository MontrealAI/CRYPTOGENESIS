"""Offline QA, historical #197 TEST bundles and explicitly supplied historical times.
Run with the externally verified runtime interpreter and -ISB, passing
the extracted candidate/service.py and original public #197 receipt folder.
The proof files are pinned individually below. No wall-clock claim, key, signer,
local Genesis, approval, network, seat restoration or service operation.
"""
from pathlib import Path
from copy import deepcopy
from tempfile import TemporaryDirectory
import hashlib
import json
import runpy
import sys

assert __debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
service = Path(sys.argv[1]).resolve()
folder = Path(sys.argv[2]).resolve()
assert len(sys.argv) == 3
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
runtime = sha(service.parent / 'runtime.json')
sys.argv = [str(service), runtime, 'check', 'disabled']
scope = runpy.run_path(str(service))
history = scope['history']
hr = scope['history_renewal']
backend = scope['c']
wallet = scope['wallet']
digest = scope['digest']
def load(name, expected):
    p = folder / (name + '.json')
    assert sha(p) == expected
    return scope['loads'](p.read_bytes())
profile = load('profile', 'ad3d372a2204dea6070a847869272f9afe76969a6c7b5de6c5d2cf8332560394')
old = load('3', 'c323018f2ec70333856b3a3a7e1ca1f968016ef0b0981ef14a45e19998adb450')
new = load('head', 'b030b01470049ca6178c5b3cce808b4c9e06de1e4069f0ed5a5407975e75d7ff')
prior = load('2', '53ee4abce71fb119e0be1da931d26ab17534578c6c9fef4005574989157f6a71')
policy, pin = profile['witness_policy'], profile['witness_pin']
cfg = {'policy': policy, 'pin': pin}
history.require_dual_family_witnesses(policy)
assert policy['witness_threshold'] == 2 and len(policy['witnesses']) == 3
t0, t1 = old['statement']['issued_at'], new['statement']['issued_at']
assert old['statement']['valid_until'] < t1
a0, keys = history.authenticate(policy, pin, old, at_unix=t0, minimum_height=1, backend=backend)
assert a0['height'] == 3
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    # Historical native verification only. No state is installed on an operator.
    evidence = hr._evidence(policy, old, None, t0, None)
    stored = hr._save_evidence(root, evidence)
    record = hr._record(policy, a0, 1, t0, old['statement']['valid_until'], stored)
    wallet.write_json(root / hr.STATE_NAME, record)
    advanced, _, mode, previous, witness_keys = hr._prepare_advance(
        root, new, backend, at_unix=t1, new_policy=None, renewal=None, minimum_height=1)
    assert mode == 'same-policy' and previous == a0 and witness_keys == keys
    a1 = advanced['anchor']
    assert a1['issued_at'] > a0['issued_at'] and a0 == dict(a1, issued_at=a0['issued_at'])
    assert wallet.read_json(root / hr.STATE_NAME) == record

func = scope['authenticate_restore']
d0, d1 = digest(old), digest(new)
assert d0 != d1
pair = dict(retained=old,renewed=new)
assert func(cfg, old, d0, t0) == (a0, keys, d0)
assert func(cfg, pair, d0, t1) == (a1, keys, d1)
assert func(cfg, new, d1, t1) == (a1, keys, d1)
cases=[]
def reject(name, item, floor=d0, now=t1, config=cfg):
    try:
        func(config, item, floor, now)
    except ValueError:
        cases.append(name)
        return
    raise AssertionError('accepted ' + name)
reject('expired original',old)
reject('duplicate renewal', dict(retained=old,renewed=old),now=t0)
reject('renewed lacks retained proof',new)
reject('future renewal',pair,now=t1-1)
reject('expired renewal',pair,now=new['statement']['valid_until'])
reject('retained floor changed',pair,floor=d1)
reject('earlier height',dict(retained=old,renewed=prior))
reject('different height',dict(retained=prior,renewed=new),floor=digest(prior))
reject('wrong policy pin',pair,config=dict(cfg,pin='0'*64))
reject('unapproved extra field',dict(pair,other=True))
for side in ('retained','renewed'):
    changed = deepcopy(pair)
    changed[side]['approvals'].popitem()
    reject('missing witness '+side,changed,floor=digest(changed['retained']))
print(json.dumps(dict(scope='historical TEST #197, supplied historical times, no signing',
    runtime=runtime, entry_sha256=sha(service), simulated_times=[t0,t1], native_renewal_mode=mode, height=a1['height'],
    same_block_and_state=True,old_floor=d0,renewed_floor=d1,refusals=cases),sort_keys=True))

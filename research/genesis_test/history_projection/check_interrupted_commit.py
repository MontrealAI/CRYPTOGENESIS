"""Offline regression on the pinned #197 three-block historical TEST archive.
Use the authenticated candidate interpreter with -ISB. Pass candidate/service.py
and the original #197 receipt folder. No participant data or new signing.
"""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile

if not (__debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    raise SystemExit('Require -ISB and assertions')
entry = Path(sys.argv[1]).resolve()
folder = Path(sys.argv[2]).resolve()
runtime = 'b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984'
assert hashlib.sha256(entry.read_bytes()).hexdigest() == 'cd051da665979c78d3082a6af13cbdd4b6a0b4965adfb3b015931e9a18cc863e'
sys.argv = [str(entry), runtime, 'check', 'disabled']
scope = runpy.run_path(str(entry))
sys.path.append(str(Path(__file__).resolve().parent))
from interrupted_commit import inspect_transition, digest
from cryptogenesis import history
from cryptogenesis.codec import loads, canonical
from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
from qualification.unified_network import verify_certified

def read(name, pin):
    data=(folder/(name+'.json')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == pin
    return loads(data)

profile = read('profile','ad3d372a2204dea6070a847869272f9afe76969a6c7b5de6c5d2cf8332560394')
previous = read('2','53ee4abce71fb119e0be1da931d26ab17534578c6c9fef4005574989157f6a71')
last = read('3','c323018f2ec70333856b3a3a7e1ca1f968016ef0b0981ef14a45e19998adb450')
renewed = read('head','b030b01470049ca6178c5b3cce808b4c9e06de1e4069f0ed5a5407975e75d7ff')
seals = [read('seal-'+str(i), pin) for i,pin in enumerate((
    '4d492ae52f6b03a144c5afef4d110ca7b6886909dd25be43ba5ca7028035d8c2',
    'a0af4f6dc313866b90e00c9814ddf2ea388c50ffb75dc55ce9ef7cd15a19ad6f',
    '6f6eed1a221a6ed38c6c4217cc9f97c00778921e1d5669a9101f4eaeb4f3b406'),1)]
policy, pin = profile['witness_policy'], profile['witness_pin']
crypto = scope['c']
keys = history.validate_policy(policy, pin, crypto)
now = renewed['statement']['issued_at']
failures=[]
with tempfile.TemporaryDirectory() as tmp:
    def reopen():
        return closing(StandardNativeStore(Path(tmp)/'observer', profile['genesis'], crypto=crypto))
    with reopen() as native:
        replay = StandardNativeLedger(profile['genesis'], crypto)
        history._observes_history(keys)(replay, None)
        for i,seal in enumerate(seals,1):
            if i == 3:
                parent = replay.fork()
            replay = verify_certified(replay, seal, witness_keys=keys)
            history._observes_history(keys)(replay, seal['native_block'])
            native.commit(seal['native_block'])
            assert native.ledger.tip == replay.tip and native.validator is None
    with reopen() as cold:
        assert cold.validator is None and cold.keys is None
        snapshot = canonical(cold.export())
        block = cold.block(3)
        params=dict(parent=parent,stored=cold.ledger,stored_block=block,policy=policy,pin=pin,
                    floor=digest(previous),retained=previous,seal=seals[-1],checkpoint=renewed,
                    backend=crypto,now=now)
        result = inspect_transition(**params)
        assert result['matches'] and result['stored']==3 and not result['restore_authorized']
        def reject(label, **changes):
            try:
                inspect_transition(**(params|changes))
            except ValueError:
                failures.append(label)
                return
            raise AssertionError('accepted '+label)
        reject('old floor altered',floor='0'*64)
        reject('policy mismatch',pin='0'*64)
        reject('expired new checkpoint',checkpoint=last)
        reject('future checkpoint',now=now-1)
        reject('missing transition',stored=parent)
        reject('wrong parent',parent=cold.ledger)
        reject('wrong seal',seal=seals[1])
        reject('wrong stored block',stored_block=seals[1]['native_block'])
        reduced=deepcopy(renewed)
        reduced['approvals'].popitem()
        reject('insufficient witness quorum',checkpoint=reduced)
        reduced=deepcopy(seals[-1])
        reduced['precommits']['signatures'].popitem()
        reject('insufficient native precommits',seal=reduced)
        reduced=deepcopy(seals[-1])
        reduced['native_block']['certificate'].popitem()
        reject('insufficient application certificate',seal=reduced,stored_block=reduced['native_block'])
        assert canonical(cold.export()) == snapshot
        assert cold.db.execute('SELECT count(*) FROM votes').fetchone() == (0,)
        assert cold.ledger.tip == replay.tip and cold.ledger.state_commitment() == replay.state_commitment()
        print(json.dumps(dict(result, negatives=failures, historical_time=now, votes_written=0)))

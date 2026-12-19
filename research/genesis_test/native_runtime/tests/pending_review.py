"""Replay only two previously certified TEST transactions through native storage.

Run with CANDIDATE/python/bin/python3.12 -ISB pending_review.py
CANDIDATE MANIFEST_SHA256 SOVEREIGN-Consensus-25-Evidence.zip after independent
candidate verification. Tests the admission helper with an inert dispatch
target. No signer, listener, authorization or new block is created. This tests the actual TransferQueue, its disk state and
retry semantics. It does not exercise a commissioned service or a live vote.
"""
import sys
from pathlib import Path
from contextlib import closing, chdir
from types import SimpleNamespace
from copy import deepcopy
import runpy
import hashlib
from io import BytesIO
import json
import os
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if not (__debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    raise SystemExit("Expected -ISB with assertions enabled")

RUNTIME="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
ENTRY="cd051da665979c78d3082a6af13cbdd4b6a0b4965adfb3b015931e9a18cc863e"
def sha(b):
    return hashlib.sha256(b).hexdigest()

root, pin, bundle = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve()
manifest=(root/"MANIFEST.json").read_bytes()
assert sha(manifest)==pin
report=json.loads(manifest)
assert report["activation"] is False and report["authority"] is None and report["genesis"] is None
assert report["runtime"]==RUNTIME==sha((root/"candidate/runtime.json").read_bytes())
assert report["entry"]==ENTRY==sha((root/"candidate/service.py").read_bytes())
data=bundle.read_bytes()
assert sha(data)=="baaf3aa58e84abd9d4702a0437ec59cd718170314ada5462e01d004e912c5029"
with ZipFile(BytesIO(data)) as arc:
    prefix="integration-candidate/"
    genesis=arc.read(prefix+"genesis.json")
    seals=[arc.read(prefix+"seals/%08d.json"%n) for n in (1,2)]

os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']=str((root/'candidate/lib/libcrypto.so.3').resolve())
os.environ['CRYPTOGENESIS_LIBSODIUM']=str((root/'candidate/lib/libsodium.so.23').resolve())
entry = root/"candidate/service.py"
sys.argv = [str(entry),report["runtime"],"check","disabled"]
# Same inert import as the package's own adapter tests. No service.run().
admit_once = runpy.run_path(str(entry))["admit_once"]
from cryptogenesis.codec import loads
from cryptogenesis.ledger import LedgerError, EXPANDED_TEST_PROFILE
from qualification.live_admission import TransferQueue
from qualification.unified_network import verify_certified, StandardCrypto
from qualification.unified_rules import StandardNativeLedger

def reject(queue,current,item):
    try:
        queue.admit(current,item)
    except LedgerError:
        return
    raise AssertionError("Unexpected acceptance")

current=StandardNativeLedger(loads(genesis),StandardCrypto())
assert current.genesis["validator_capacity"]==EXPANDED_TEST_PROFILE and current.validator_count==24
checked=[]
with TemporaryDirectory() as tmp, chdir(tmp):
    db=Path(tmp)/'pending.db'
    def pending(ledger):
        return closing(TransferQueue(db,ledger,governed=True))
    for kind,raw in zip(('add_validator','transfer'),seals,strict=True):
        seal=loads(raw,max_bytes=current.round_envelope_budget)
        advanced=verify_certified(current,seal)
        item,=seal["native_block"]["body"]["transactions"]
        assert item["body"]["kind"]==kind
        before=current.state_commitment()
        wrong=deepcopy(item)
        wrong["body"]["nonce"]+=1
        # The only dispatch target is the native disk queue. It cannot sign
        # or start a round. The active-state argument is a test sentinel.
        def operator(queue,active):
            node=SimpleNamespace(db=(object() if active else None),ledger=current,queue=queue)
            return SimpleNamespace(node=node,chain=current,admit=lambda it:queue.admit(current,it))
        folder=Path(tmp)/kind
        folder.mkdir()
        with chdir(folder):
            marker=Path("active.json")
            with pending(current) as queue:
                assert queue.pending()==[]
                op=operator(queue,False)
                assert not admit_once(op,[wrong])['accepted']
                assert queue.pending()==[] and not marker.exists()
                first=admit_once(op,[item])
                assert first['accepted'] and not first['duplicate']
                assert loads(marker.read_bytes())==current.height+1
                assert queue.pending()==[item]
            with pending(current) as queue:
                assert queue.pending()==[item]
                op=operator(queue,True)
                second=admit_once(op,[dict(reversed(list(item.items())))])
                assert second=={**first,'duplicate':True}
                assert not admit_once(op,[wrong])['accepted']
                assert queue.pending()==[item]
                assert loads(marker.read_bytes())==current.height+1
        # On reopening against the already-certified successor the old intent
        # is stale. No second settlement is manufactured by this replay.
        with pending(advanced) as queue:
            assert queue.pending()==[]
            reject(queue,advanced,item)
            assert queue.pending()==[]
        assert current.state_commitment()==before
        checked.append(dict(kind=kind,height=advanced.height,same_id=True,after_commit_pending=0,invalid_marker=False,changed_retry=False))
        current=advanced
print(json.dumps(dict(scope="retained v2 24 to 25 native queue only",signing=False,live=False,
                      fresh_payment=False,checked=checked),indent=2))

"""Check only the new report binding. No live authority or signer."""
import sys,tempfile
from pathlib import Path
from types import SimpleNamespace
from community_persistence import Evidence, receipt
from community_h5_guest import expected, SEATS
from community_owner_pipe import encode,parse
from community_public_coordinator import Coordinator
from community_ubuntu import launch
from guarded_h2_round import GuardedRound
from recover_h5 import recover
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import verify_certified
from cryptogenesis.crypto import OpenSSLCrypto
from hashlib import sha256

profile,rows=recover(Path(sys.argv[2]))
head=StandardNativeLedger(profile["genesis"],OpenSSLCrypto())
for seal,cp in rows:
    head=verify_certified(head,seal)
reports={s:expected(s,head,profile,cp,Path(sys.argv[1]))[1] for s in SEATS}
ids={s:r["identity"] for s,r in reports.items()}
window=SimpleNamespace(run="1"*64,stop=2,guard=lambda:1)
with tempfile.TemporaryDirectory() as tmp:
    rounds=GuardedRound(Path(tmp),dict.fromkeys(SEATS),ids,reports[SEATS[0]]["profile"],"a"*64,2)
    summaries={s:rounds.measure(s,head,r) for s,r in reports.items()}
    doc=receipt(window,head,cp,summaries)
    evidence=Evidence(Path(tmp),window,profile,rows,ids)
    altered=parse(encode(doc))
    altered["rows"][SEATS[0]]["pending"]=["test"]
    try:evidence.record(head,cp,altered)
    except ValueError:pass
    else:raise AssertionError("pending accepted")
    evidence.record(head,cp,parse(encode(doc)))
    assert evidence.committed(5,head.tip,head.state_commitment())
    assert not evidence.committed(5,"changed",head.state_commitment())
    assert len(evidence.history()["seals"])==5
    print("PASS | four report bindings | wrong tip and pending refused | no signing")

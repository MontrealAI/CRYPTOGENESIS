"""Original U2 peers, with read-only signed vote collection after service."""
from pathlib import Path
from contract import read, loads, encode, check
import l1
import native


UPSTREAM=Path(__file__).resolve().parents[1]/'ubuntu184/u2/native.py'
original=l1.module('integrated_control',UPSTREAM)
replay=original.replay


def complete(work,out):
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    parent=StandardNativeLedger(read(out/'genesis.json'))
    tape=out/'certificates.jsonl'
    prior=work/'original-outboxes.jsonl'
    result=work/'augmented.jsonl'
    # Retain the exact old record even if augmentation stops partway through.
    with tape.open('rb') as src,result.open('xb') as dest:
        for raw in src:
            check(raw.endswith(b'\n'),'torn control tape')
            record=loads(raw)
            seal=record['seal']
            child=verify_certified(parent,seal)
            packets=native.take_packets(work/'peers',parent,seal)
            for role,originals in record['outboxes'].items():
                check(role in packets and all(x in packets[role] for x in originals)
                      and len({x['kind'] for x in originals})==len(originals),'original outbox mismatch')
            # Validate all additional signatures against this exact certified parent.
            original.duties(parent,seal,packets)
            record['outboxes']=packets
            dest.write(encode(record)+b'\n')
            parent=child
    check(not prior.exists() and parent.height>0,'control already captured or empty')
    tape.rename(prior)
    result.rename(tape)


def run(work,out,cfg,cell,library,phase):
    original.run(work,out,cfg,cell,library,phase)
    complete(work,out)

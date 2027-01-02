"""Signatures and exact state of V2 H65 replayed under bounded record archive."""
import argparse,json,shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from cryptogenesis import codec
from registry_group_native_lab import RegistryBound
from committee_record_frames import read_record,write_record,KINDS
from committee_framed_transport import hashof,need
from verify_native_round import wire
def main(root):
    ledger=RegistryBound(read_record(root/'bound.json'))
    for h in range(1,65):
        row=read_record(root/str(h));receipt=ledger.commit(row['block']);need(receipt==row['receipt'] and ledger.state==row['state'],'PREFIX_REPLAY')
    row=read_record(root/'65');native=codec.canonical(row['block']);old=False
    try:codec.canonical(row)
    except codec.CodecError:old=True
    need(old,'LEGACY_ARCHIVE_OVER_LIMIT')
    staged=ledger.fork();need(staged.commit(row['block'])==row['receipt'] and staged.state==row['state'] and staged.validator_count==49,'EXACT_NATIVE_49_ROSTER')
    rejected=0
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'record';write_record(p,row)
        for k in KINDS:
            f=p/(k+'.json');b=f.read_bytes()
            for changed in (b[:-1],b'!'+b[1:]):
                f.write_bytes(changed)
                try:read_record(p)
                except ValueError:rejected+=1
                else:raise ValueError('BAD_COMPONENT_ACCEPTED')
            f.write_bytes(b)
        m=p/'manifest.json';b=m.read_bytes();d=codec.loads(b);d['components'].reverse();m.write_bytes(codec.canonical(d))
        try:read_record(p)
        except ValueError:rejected+=1
        else:raise ValueError('REORDERED_MANIFEST_ACCEPTED')
        m.write_bytes(b);need(read_record(p)==row,'EXACT_RECOVERY')
        # Recomputed transport hashes cannot make a changed state authentic.
        bad=deepcopy(row);v=next(iter(bad['state']['accounts']));bad['state']['accounts'][v]['balance']+=1
        q=Path(tmp)/'bad';write_record(q,bad)
        got=read_record(q);check=ledger.fork();check.commit(got['block']);need(check.state!=got['state'],'REHASHED_STATE_NOT_REJECTED')
    print(json.dumps(dict(scope='native replay of distinct V2 H65 and exact bounded research archive record; no peer settlement',origin=ledger.chain_id,tip=staged.tip,height=staged.height,roster=staged.validator_count,native_block_bytes=len(native),receipt_bytes=len(codec.canonical(row['receipt'])),state_bytes=len(codec.canonical(row['state'])),legacy_combined_archive_bytes=len(wire(row)),legacy_combined_archive_refused=old,record_component_tamper_refusals=rejected,rehash_state_mutation_detected=True),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)

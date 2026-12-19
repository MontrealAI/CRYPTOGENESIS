"""Compare a signer-free public replay with the surviving archive, in fresh scratch."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sys
import tempfile

from report import report
from seat.pages import page
from eternal.archive import Archive, check, cid, raw
from edge import linked_front as link


def cold(copy, second, expected, first, end):
    # Only use separately retained, closed public inputs. Never modify either source.
    audit=report(copy, first, end)
    check(audit['chain']==expected['chain'] and audit['tip']==expected['tip']
          and audit['height']==expected['height'], 'External floor mismatch')
    def read(key):
        check(link.CID.fullmatch(key), 'Invalid CID')
        data=link.read(copy/key)
        check(cid(data)==key, 'Changed public input')
        return json.loads(data)
    m=read(first)
    profile=read(m['profile'])
    cp=read(m['checkpoints'][0])
    pins=dict(height=1,cid=first,chain=profile['chain'],pin=profile['pin'],
              head=link.sha(raw(cp)),tip=cp['statement']['block_id'])
    with tempfile.TemporaryDirectory() as tmp:
        isolated=Path(tmp)/'replica.db'
        shutil.copyfile(second,isolated)
        with closing(Archive(isolated,profile,pins,expected,budget=256<<20)) as replica:
            check(replica.chain.state_commitment()==audit['state'] and replica.legacy_root()==end,
                  'Native state or history mismatch')
            for event in audit['events']:
                h,payload=replica.lookup(event['txid'])
                row=json.loads(payload)
                check(h==event['height'] and cid(raw(row['receipts']))==event['receipt'] and
                      cid(raw(row['seals']))==event['seal'] and
                      cid(raw(row['checkpoints']))==event['checkpoint'], 'Changed certificate or receipt')
            audit['verified_replica_floor']=replica.floor()
            audit['indexed_proofs']=len(audit['events'])
            replacement=Path(tmp)/'replacement.db'
            with closing(Archive(replacement,profile,pins,None,budget=256<<20)) as target:
                while True:
                    result=page(replica,target,expected)
                    if result['complete']:
                        break
                    check(result['blocks']>0,'Stalled transfer')
                check(target.floor()==expected,'Incomplete replacement')
        isolated.unlink()
        with closing(Archive(replacement,profile,pins,expected,budget=256<<20)) as recovered:
            check(recovered.chain.state_commitment()==audit['state'] and recovered.legacy_root()==end,
                  'Reopened replacement mismatch')
            for event in audit['events']:
                check(recovered.lookup(event['txid'])[0]==event['height'],'Rebuilt index mismatch')
            audit['recovered_floor']=recovered.floor()
    return audit


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('cold.py PUBLIC_COPY CLOSED_REPLICA FLOOR_JSON FIRST_CID FINAL_CID')
    copy,second,floor=map(Path,sys.argv[1:4])
    print(json.dumps(cold(copy,second,json.loads(floor.read_bytes()),*sys.argv[4:]),indent=2))

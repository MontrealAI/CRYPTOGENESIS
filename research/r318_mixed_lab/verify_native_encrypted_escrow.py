"""Detached direct OpenSSL native+transport acknowledgment verifier. No recipient keys required."""
import argparse,json,hashlib,base64
from pathlib import Path
from tempfile import TemporaryDirectory
from verify_registry_escrow_recovery import verify as verify_native
from verify_native_round import verify_bundle,wire,need
from registry_escrow_recovery_lab import WITNESSES
DOMAIN=b'R318/research/share-transport/1\0'
def load(p):
    raw=p.read_bytes();obj=json.loads(raw);need(wire(obj)==raw,'canonical');return obj
def verify(root):
    result=verify_native(root)
    bound=load(root/'bound.json')
    cp=bound['envelope']['instrument']['checkpoint_policies']
    key_records=load(root/'delivery-keys.json')
    need(set(key_records)==set(WITNESSES),'holder keys')
    count=0;ack_count=0;packets=0;seen=set();commits={}
    for h in range(1,result['height']+1):
        row=load(root/str(h));body=row['block']['body'];item,=body['transactions'];op=item['body']
        if op.get('action')=='registry_commit':
            d=op['data'];commits[d['epoch']]=(h,body['parent_hash'],d['share_commitments'])
    need(set(commits)=={1,2,3,4},'all native commit epochs')
    with TemporaryDirectory() as tmp:
        t=Path(tmp)
        for who,k in key_records.items():
            obj=k['body'];need(obj['holder']==who and obj['chain']==result['origin'] and obj['algorithm']=='ML-KEM-768','holder key scope')
            count+=verify_bundle(cp[who],k['signatures'],DOMAIN+b'key\0'+wire(obj),t)
        for ep,(h,parent,shares) in commits.items():
            rows=load(root/f'delivery-{ep}.json')
            need(len(rows)==9,'all delivered shares')
            for row in rows:
                p=row['packet'];b=p['body'];header=b['header'];dealer=header['contributor'];holder=header['holder']
                need(dealer in WITNESSES and holder in WITNESSES,'role')
                keyhash=hashlib.sha256(base64.b64decode(key_records[holder]['body']['public_der'],validate=True)).hexdigest()
                expected=dict(schema=1,chain=result['origin'],parent=parent,epoch=ep,contributor=dealer,holder=holder,recipient_key=keyhash,share_hash=shares[dealer][holder])
                need({k:v for k,v in header.items() if k!='kem_ciphertext'}==expected,'signed native share hash')
                need(len(base64.b64decode(header['kem_ciphertext'],validate=True))==1088 and len(base64.b64decode(b['nonce'],validate=True))==12 and len(base64.b64decode(b['ciphertext'],validate=True))==82,'wire sizes')
                identity=(ep,dealer,holder);need(identity not in seen,'duplicate');seen.add(identity)
                count+=verify_bundle(cp[dealer],p['signatures'],DOMAIN+b'packet\0'+wire(b),t)
                ack=row['ack'];need(ack==dict(scope=expected,packet_sha256=hashlib.sha256(wire(p)).hexdigest(),result='authenticated-and-share-hash-matched'),'ack exact')
                ack_count+=verify_bundle(cp[holder],row['ack_signatures'],DOMAIN+b'ack\0'+wire(ack),t);packets+=1
    need(packets==36 and ack_count==72 and count==78,'terminal delivery')
    result.update(scope='separate local native TEST using actual encrypted delivery with signed off-chain acknowledgments; external verifier does not decrypt packets; no PVSS, independent custody, bias, real user or production claim',encrypted_packets=packets,native_key_and_packet_signatures=count,delivery_ack_signatures=ack_count,all_authentic_signatures=result['signatures_verified']+count+ack_count,all_bit_alterations_refused=result['one_bit_mutations_refused']+count+ack_count,native_commit_delivery_contexts=4)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(verify(a.root),indent=2))

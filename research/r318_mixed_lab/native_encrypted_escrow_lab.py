"""Distinct signed native TEST with off-chain encrypted committed-share delivery.
Existing native rules unchanged; actual transport acknowledgments archived outside consensus.
"""
import argparse,secrets,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from cryptogenesis import codec,validator_registry as vr,ledger as L
from research.operational_sovereignty.engine import exercise as e
from registry_escrow_recovery_lab import (RegistryTrial,record_for,commitment,share_set,share_pin,seed_of,pin_for_draw,WITNESSES,FIELD)
from transport_lab import need
from century_lab import utc
import encrypted_escrow_transport as et
class Delivery:
    def __init__(self,t,root):
        self.t=t;self.root=root;self.temp=TemporaryDirectory(prefix='native-escrow-transfer-')
        self.dir=Path(self.temp.name);self.ks={w:et.keygen(self.dir,w,t.crypto,t.keys[w],t.origin) for w in WITNESSES};self.replay=set();self.count=0
        out={w:dict(body=obj,signatures=s) for w,(pr,obj,s) in self.ks.items()}
        (root/'delivery-keys.json').write_bytes(codec.canonical(out))
    def distribute(self,epoch,parent,input_shares):
        t=self.t;rows=[];decoded={}
        for dealer,shares in sorted(input_shares.items()):
            received={}
            for holder,val in sorted(shares.items()):
                pr,obj,proof=self.ks[holder]
                et.verify(t.crypto,et.public(t.keys[holder]),proof,b'key\0',obj)
                header=dict(schema=1,chain=t.origin,parent=parent,epoch=epoch,contributor=dealer,holder=holder,recipient_key=hashlib.sha256(et.dec(obj['public_der'])).hexdigest(),share_hash=share_pin(t.origin,parent,epoch,dealer,holder,val))
                p=et.pack(self.dir,t.crypto,t.keys[dealer],header,val,obj['public_der'])
                opened=et.unpack(self.dir,t.crypto,et.public(t.keys[dealer]),header,p,pr,self.replay)
                need(opened==val,'EXACT_ENCRYPTED_DELIVERY')
                ack=dict(scope=header,packet_sha256=hashlib.sha256(codec.canonical(p)).hexdigest(),result='authenticated-and-share-hash-matched')
                sig=et.signatures(t.crypto,t.keys[holder],b'ack\0',ack)
                et.verify(t.crypto,et.public(t.keys[holder]),sig,b'ack\0',ack)
                rows.append(dict(packet=p,ack=ack,ack_signatures=sig));received[holder]=opened;self.count+=1
            decoded[dealer]=received
        need(decoded==input_shares,'DELIVERY_SET')
        (self.root/f'delivery-{epoch}.json').write_bytes(codec.canonical(rows))
        return decoded
    def close(self):self.temp.cleanup()

def main(root,source):
    t=RegistryTrial(root,e.manifest(source));t.utc=utc(2027)
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    channel=Delivery(t,root)
    t.do('owner',dict(ref='escrow-initial-fund',recipient='provider',amount=10000000,fee=9))
    for n in ('visitor','agent'):
        p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000000,fee=14,policy=p)),n))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    reg=vr.ValidatorRegistry()
    for who,row in sorted(t.pd['registry_control']['rows'].items()):reg=reg.add(row['member'])
    for i in range(5,8):
        who=f'v{i}';p=t.new(who);d=dict(role=who,policy=p,member=record_for(who,p),prior=reg.summary,proof=reg.prove_role(who))
        t.submit(t.registry_item('registry_admit',d));reg=reg.add(d['member'])
    recovered_count=0;rotations=[]
    for size,missing in ((7,WITNESSES[0]),(4,WITNESSES[1]),(7,WITNESSES[2])):
        epoch=t.pd['registry_control']['epoch']+1;parent=t.ledger.tip
        original={n:secrets.token_hex(32) for n in WITNESSES}
        shares={n:share_set(value) for n,value in original.items()}
        shares=channel.distribute(epoch,parent,shares)
        commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in original.items()}
        checks={n:{holder:share_pin(t.origin,parent,epoch,n,holder,share) for holder,share in row.items()}for n,row in shares.items()}
        data=dict(epoch=epoch,size=size,registry=reg.summary,commitments=commitments,share_commitments=checks,sizing_evidence=codec.digest('escrow-conditional-size',[epoch,size]))
        t.refuse('missing escrow commitment consent',lambda:t.ledger.prepare_block([t.registry_item('registry_commit',data,(missing,))]))
        t.submit(t.registry_item('registry_commit',data))
        direct={k:v for k,v in original.items() if k!=missing}
        holders=[h for h in WITNESSES if h!=missing]
        recovered={missing:{h:shares[missing][h] for h in holders}}
        # Direct opening and live custody signature capability of one role disappear.
        # Remaining authenticated preimages are the only data recovery input.
        value=original.pop(missing);missing_keys=t.keys.pop(missing)
        try:
            t.refuse('one share cannot reconstruct',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered={missing:{holders[0]:shares[missing][holders[0]]}})))
            bad=deepcopy(recovered);a=holders[0];s=bad[missing][a];bad[missing][a]=('1' if s[0]=='0' else '0')+s[1:]
            t.refuse('altered escrow share',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=bad)))
            swap=deepcopy(recovered);swap[missing][holders[0]],swap[missing][holders[1]]=swap[missing][holders[1]],swap[missing][holders[0]]
            t.refuse('share-holder substitution',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=swap)))
            t.refuse('no replacement seed or draw',lambda:t.registry_item('registry_commit',data))
            pending=deepcopy(t.pd['registry_control']['pending'])
            t.submit(t.add_native(t.ledger.transaction('transfer','visitor',dict(to='agent',amount=epoch,fee=9))))
            need(t.pd['registry_control']['pending']==pending,'PAYMENT_CHANGED_COMMITTED_DRAW')
            item=t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=recovered))
            need(missing not in item['signatures'],'UNAVAILABLE_CONTRIBUTOR_SIGNED')
            t.submit(item);recovered_count+=1
            seed=t.pd['registry_control']['pending']['seed']
            need(seed==seed_of(t.origin,parent,epoch,{**direct,missing:value}),'RECONSTRUCTED_ORIGINAL_SEED')
        finally:t.keys[missing]=missing_keys
        rank=vr.committee_ordinals(reg.summary,size,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
        t.submit(t.registry_item('registry_rotate',dict(epoch=epoch,proofs=[reg.prove(x) for x in rank])),interrupt=True)
        h=t.ledger.height
        t.submit(t.add_native(t.ledger.transaction('transfer','agent',dict(to='visitor',amount=epoch,fee=9))),interrupt=True)
        rotations.append(dict(epoch=epoch,missing=missing,height=h,active=size,quorum=t.ledger.quorum,payment_height=t.ledger.height))
    # A malicious dealer can commit individually consistent hashes to mutually
    # inconsistent shares. These are not publicly verifiable sharing proofs.
    # Recovery MUST HOLD; neither altered original nor alternate seed can finalize.
    epoch=4;parent=t.ledger.tip;original={n:secrets.token_hex(32) for n in WITNESSES};shares={n:share_set(v) for n,v in original.items()}
    dealer=WITNESSES[0];holders=WITNESSES[1:];holder=holders[0];share=shares[dealer][holder]
    shares[dealer][holder]=format((int(share,16)+1)%FIELD,'0132x')
    shares=channel.distribute(epoch,parent,shares)
    data=dict(epoch=epoch,size=4,registry=reg.summary,commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in original.items()},share_commitments={n:{holder:share_pin(t.origin,parent,epoch,n,holder,v)for holder,v in row.items()}for n,row in shares.items()},sizing_evidence=codec.digest('malicious-escrow-test',[epoch,4]))
    t.submit(t.registry_item('registry_commit',data))
    direct={k:v for k,v in original.items() if k!=dealer};recovered={dealer:{h:shares[dealer][h]for h in holders}}
    t.refuse('individually committed but inconsistent shares refuse opening',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=recovered)))
    t.refuse('inconsistent dealer cannot trigger a replacement draw',lambda:t.registry_item('registry_commit',data))
    pending=deepcopy(t.pd['registry_control']['pending'])
    t.submit(t.add_native(t.ledger.transaction('transfer','visitor',dict(to='agent',amount=4,fee=9))))
    need(t.pd['registry_control']['pending']==pending and pending['seed'] is None,'FAILED_RECOVERY_ALTERED_SEED')
    t.replay();channel.close()
    result=dict(scope='distinct local native TEST with actual encrypted share dispatch and dual signed acknowledgments; common administration, no PVSS, independent physical custody, unbiased entropy or production qualification',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,recovered_openings=recovered_count,encrypted_deliveries=channel.count,rotations=rotations,inconsistent_dealer_rotation_hold=True,ordinary_payment_continues=True,refusals=t.failures,supply_atoms=10**18)
    (root/'summary.json').write_bytes(codec.canonical(result));print('ESCROW_REPLAY_PASS',t.ledger.height,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)

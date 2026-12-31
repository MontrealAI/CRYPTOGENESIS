"""Independent post-opening signature readback. No producer or transition-engine import.
For the authorized custodian of the 12 original private history archives.
Use only with an inventory-checked history that also passes check_history.py.
"""
import json, sys, base64
from pathlib import Path
from cryptogenesis.crypto import OpenSSLCrypto
from check_history import digest, wire, check
from collections import Counter

def run(root):
    evp=OpenSSLCrypto()
    check(evp.memory is not None,'explicit OpenSSL library required')
    count=Counter()
    def signed(p,ss,msg,label):
        check(set(ss)==set(p['keys'])=={'ml-dsa-65','slh-dsa-sha2-128f'} and p['threshold']==2,'policy')
        for suite,sig in ss.items():
            public=p['keys'][suite]
            check(evp.verify(suite,public,sig,msg),'signature H'+str(h))
            raw=base64.b64decode(sig,validate=True)
            altered=base64.b64encode(bytes([raw[0]^1])+raw[1:]).decode('ascii')
            check(not evp.verify(suite,public,altered,msg),'negative control')
            count[label]+=1
    ref=json.loads(Path(__file__).with_name('v5-readback.json').read_bytes())
    inst=json.loads((root/'bound.json').read_bytes())['envelope']['instrument']
    head=origin=digest('os-instrument',inst)
    check(head==ref['origin'],'wrong origin')
    members=inst['genesis']['validators'].copy()
    keys={k:a['policy'] for k,a in inst['genesis']['accounts'].items()}
    keys.update(inst['roles'])
    for h in range(1,1954):
        row=json.loads((root/str(h)).read_bytes())
        block=row['block'];b=block['body']
        tx,=b['transactions'];op=tx['body'];c=block['certificate']
        check(len(c)==3 and b['parent_hash']==head and b['height']==h and b['chain_id']==origin,'chain')
        head=digest('block',b)
        check(row['receipt']['block_hash']==head,'receipt')
        message=b'CRYPTOGENESIS/finality/v1\0'+wire(b)
        for who,pair in c.items():
            signed(members[who],pair,message,'validator')
        if op['kind']=='isolated-operating':
            action=op['action'];d=op['data']
            signers={**keys,**members}
            if 'policy' in d:signers['incoming']=d['policy']
            if action=='renew':signers.update({'next-'+k:v for k,v in d['backups'].items()})
            for who,pair in tx['signatures'].items():
                signed(signers[who],pair,b'OS/isolated-test/1\0'+wire([who,op]),'constitutional')
            if action=='appoint':keys[d['seat']]=d['policy']
            if action=='restore':keys[d['target']]=d['policy']
            if action=='renew':keys.update({'backup-'+k:v for k,v in d['backups'].items()})
            if action=='validatorhandoff':
                del members[d['outgoing']]
                members[d['incoming']]=d['policy']
        else:
            d=op['payload']
            signed(keys[op['actor']],tx['signatures'],b'CRYPTOGENESIS/transaction/v1\0'+wire(op),'participant')
            if op['kind']=='sponsor_account':
                signed(d['policy'],tx['proof'],b'CRYPTOGENESIS/possession/v1\0'+wire(op),'possession')
                keys[d['account']]=d['policy']
            else:check(op['kind']=='transfer','unexpected operation')
            if h==8:check(d['amount']==888 and op['actor']=='centuryvisitor' and d['to']=='centuryagent','first transfer')
        if h%100==0:print('checked',h,file=sys.stderr,flush=True)
    check(head==ref['tip'] and sum(count.values())==27890,'terminal')
    return dict(scope='Post-opening signature components. Original and one bit-flipped control per component. No state transition engine.',blocks=h,origin=origin,tip=head,components=count,verified=sum(count.values()),alterations_refused=sum(count.values()))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=2))

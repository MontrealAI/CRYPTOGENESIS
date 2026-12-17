"""Independent, read-only accounting checks on native TEST replay. No spending authority."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from contextlib import closing
import tempfile
import os


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(value):
    from follow import raw
    return sha256(raw(value)).hexdigest()


class Accounts:
    """Deliberately narrow to the private Compute activation, grants and TEST payments."""
    def __init__(self, genesis):
        self.expected={k:dict(balance=v['balance'],nonce=0,policy=digest(v['policy']))
                       for k,v in genesis['accounts'].items()}
        require({k:v['balance'] for k,v in self.expected.items()}==
                dict(alice=100,bob=100,fees=0,recipient=1,sponsor=9799),'Unexpected funding')
        require(genesis['native_fees']==dict(collector='fees',registration=14,transfer=9),'Fee policy')
        self.fixed=None
        self.height=0

    def confirm(self, tx, reader):
        # Only call following the independently authenticated native transition.
        chain=reader.chain
        require(chain.height==self.height+1==reader.height and tx['chain_id']==chain.chain_id,'Chain')
        state=chain.state
        accounts=state['accounts']
        frozen=digest({k:v for k,v in state.items() if k!='accounts'})
        p=tx['payload']
        if not self.height:
            require(tx['actor']=='governance' and tx['kind']=='advance_profile'
                    and p['stage']=='compute' and not state['compute']['jobs'],'Expected activation')
            self.fixed=frozen
        else:
            require(frozen==self.fixed,'Changed obligation, governance or validator state')
            actor=tx['actor']
            sender=self.expected[actor]
            require(tx['nonce']==sender['nonce'],'Wrong nonce')
            if tx['kind']=='sponsor_account':
                require(actor=='sponsor' and p['fee']==14 and p['amount']==100
                        and p['account'] not in self.expected,'Grant mismatch')
                target=p['account']
                self.expected[target]=dict(policy=digest(p['policy']),balance=0,nonce=0)
            else:
                require(tx['kind']=='transfer' and actor.startswith('guest-') and p['fee']==9
                        and p['amount']>0,'Payment mismatch')
                target=p['to']
            sender['balance']-=p['amount']+p['fee']
            require(sender['balance']>=0,'Overspend')
            sender['nonce']+=1
            self.expected[target]['balance']+=p['amount']
            self.expected['fees']['balance']+=p['fee']
        observed={k:dict(balance=v['balance'],nonce=v['nonce'],policy=digest(v['policy']))
                  for k,v in accounts.items()}
        require(observed==self.expected and sum(a['balance'] for a in observed.values())==10000,
                'Balance, owner, nonce or supply mismatch')
        self.height=chain.height
        sponsor=observed['sponsor']
        return dict(height=self.height,tip=chain.tip,accounts=len(observed),supply=10000,
                    accounts_sha256=digest(observed),non_account_state_sha256=frozen,
                    sponsor=sponsor['balance'],sponsor_nonce=sponsor['nonce'],
                    fees=observed['fees']['balance'],jobs=len(state['compute']['jobs']),
                    guest_balance_nonce=sorted([v['balance'],v['nonce']] for k,v in observed.items()
                                               if k.startswith('guest-')))


def verify(app, source, first, last, heights):
    from mesh import bind, QUOTA, produce
    bind(app)
    from follow import Follower, PARTS, local
    def read(key):
        return json.loads(local(source,key))
    m=read(last)
    initial=read(first)
    profile=read(initial['profile'])
    cp=read(initial['checkpoints'][0])
    pins=dict(height=1,chain=profile['chain'],cid=first,pin=profile['pin'],
              head=digest(cp),tip=cp['statement']['block_id'])
    n=len(m['seals'])
    require(all(len(m[k])==n for k in PARTS) and n==max(heights) and min(heights)>=1,'Range')
    tracker=Accounts(profile['genesis'])
    reports=[]
    target=None
    from follow import cid, raw
    with tempfile.TemporaryDirectory() as tmp:
        for end in sorted(set(heights)):
            with closing(Follower(Path(tmp),pins,QUOTA,floor=target)) as reader:
                if target:
                    prior=reader.recover()
                    require(prior['target']==target,'Cold start')
                for h in range(reader.height+1,end+1):
                    refs={name:m[name][h-1] for name in PARTS}
                    target=produce(reader,source,h,target,m['profile'],refs)
                    item,=read(refs['seals'])['native_block']['body']['transactions']
                    report=tracker.confirm(item['body'],reader)
                legacy=cid(raw(dict(m,**{k:m[k][:end] for k in PARTS})))
                require(read(legacy)==dict(m,**{k:m[k][:end] for k in PARTS}),'Prefix')
                reports.append(dict(report,legacy=legacy,linked=target['root']))
    require(reports[-1]['legacy']==last,'End root')
    return dict(history='closed TEST',first=first,writes=False,checkpoints=reports)


if __name__=='__main__':
    os.umask(0o077)
    require(len(sys.argv)>=6 and os.geteuid()!=0,'Use python -I -B reconcile.py APP OBJECTS FIRST LAST HEIGHT ...')
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    result=verify(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),
                  sys.argv[3],sys.argv[4],list(map(int,sys.argv[5:])))
    print(json.dumps(result,indent=2))

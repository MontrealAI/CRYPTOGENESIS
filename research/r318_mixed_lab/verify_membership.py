"""Standalone detached replay, exact predecessor/successor and durable journals."""
import argparse, sqlite3
from pathlib import Path
from copy import deepcopy
from cryptogenesis import codec, ledger as L
from research.operational_sovereignty.engine import exercise as e
import membership_lab as lab

def refuse(label,call):
    try: call()
    except ValueError as ex:
        print('REFUSED',label,str(ex),flush=True)
    else: raise ValueError('UNEXPECTED_ACCEPTANCE '+label)

def check(a):
    terminal=lab.replay(a.root,a.source,a.origin,a.tip,a.height,a.checkpoint_pin)
    rows=[e.read(a.root/str(h)) for h in range(1,a.height+1)]
    changes=[r for r in rows if r['block']['body']['transactions'][0]['body'].get('action')=='validatorhandoff']
    lab.need(len(changes)==1,'HANDOFF_COUNT');row=changes[0]
    block=row['block']; b=block['body']; h=b['height']
    lab.need(h>=2 and h<a.height,'HANDOFF_HEIGHT')
    # Replay up to the exact certified predecessor, using explicit external pins.
    env=e.read(a.root/'origin');pre=lab.MembershipLab(env,a.origin,e.manifest(a.source))
    for r in rows[:h-1]: pre.commit(r['block'])
    before=pre.state; old=block['body']['transactions'][0]['body']['data']['outgoing']; new=block['body']['transactions'][0]['body']['data']['incoming']
    lab.need(old in before['validators'] and new not in before['validators'] and old in block['certificate'],'PREDECESSOR_CERTIFIERS')
    lab.need(new not in block['certificate'],'INCOMING_PREMATURE_CERTIFIER')
    # Authenticated body mutation and fabricated incoming prior certificate.
    item=deepcopy(b['transactions'][0]);item['signatures'].pop('founder')
    refuse('missing Founder signature at exact predecessor',lambda:pre.prepare_block([item]))
    item=deepcopy(b['transactions'][0]);item['body']['data']['facts']['control']='independent-field-qualified'
    refuse('evidence claims unsupported real independence',lambda:pre.prepare_block([item]))
    cert=deepcopy(block);cert['certificate'][new]=cert['certificate'].pop(old)
    refuse('incoming substituted for predecessor validator',lambda:pre.commit(cert))
    lab.need(pre.state==before,'REFUSAL_MUTATED_PREDECESSOR')
    # Read-only durable locks; actual signatures independently validated
    # under their historical PRE-block policy, not latest roster.
    def local_lock(name,height,expected_body,ledger):
        db=a.root/name/'ledger.sqlite3'
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as conn:
            saved=conn.execute('SELECT data FROM votes WHERE height=?',(height,)).fetchone()
            lab.need(saved is not None,'LOCK_MISSING')
            record=codec.loads(saved[0])
            lab.need(record['format']=='cryptogenesis.vote-lock.v1' and record['proposal']==expected_body,'LOCK_MISMATCH')
            ledger.validate_vote(expected_body,record['vote'])
            anchor=conn.execute("SELECT value FROM metadata WHERE key='membership_bootstrap'").fetchone()
        return codec.loads(anchor[0]) if anchor else None
    lab.need(local_lock(old,h,b,pre) is None,'OUTGOING_ANCHOR')
    pre.commit(block)
    lab.need(pre.state['accounts']==before['accounts'],'HANDOFF_CHANGED_OWNERSHIP')
    lab.need(old in pre.state['retired_validators'] and new in pre.state['validators'],'ROSTER_TRANSITION')
    expected_revoked={codec.digest('revoked-validator-key',k) for k in before['validators'][old]['keys'].values()}
    lab.need(expected_revoked<=set(pre.state['revoked_validator_keys']),'FORMER_KEYS_NOT_REVOKED')
    following=rows[h]['block']
    lab.need(new in following['certificate'] and old not in following['certificate'],'SUCCESSOR_CERTIFIERS')
    anchor=local_lock(new,h+1,following['body'],pre)
    lab.need(anchor==dict(validator=new,height=h,tip=pre.tip),'INSTALLED_ANCHOR')
    bad=deepcopy(following);bad['certificate'][old]=bad['certificate'].pop(new)
    refuse('retired validator substituted in subsequent certificate',lambda:pre.commit(bad))
    pre.commit(following)
    lab.need(terminal.state['validators']==pre.state['validators'],'TERMINAL_ROSTER')
    print('DETACHED MEMBERSHIP VERIFIED',terminal.height,'blocks; predecessor and successor native certificates; revoked keys; two historical durable locks; exact membership anchor; 4 negative fixtures',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    p.add_argument('--origin',required=True);p.add_argument('--tip',required=True);p.add_argument('--height',type=int,required=True);p.add_argument('--checkpoint-pin',required=True)
    check(p.parse_args())

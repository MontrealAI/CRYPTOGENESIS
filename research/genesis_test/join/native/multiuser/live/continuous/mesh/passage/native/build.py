"""Synthetic payment regression, one isolated machine. Ephemeral roles, no listeners."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from port import SEATS, policy, fresh, wallet, ledger, c, submission, transaction_id, digest, history
from proof_mirror import raw, cid, require, publish, LIMIT
from qualification.unified_network import SUSTAINED_SEAL_FORMAT
from qualification.unified_rules import Routes
from qualification.distributed_peer import leader, signed_message

def load_roles(web):
    env = dict(__name__='passage_roles')
    for name, pin in [('port.py','ff47239999cdbe878ffc3209e9dcf23a9cb1730d9d790ec76bafce7d23f91808'),
                      ('field.py','ab8ff2fc7a48301b80b0e3c3df36ba47206af4e3f84eba62a74b77a8aa5aa559')]:
        b=(web/name).read_bytes()
        require(hashlib.sha256(b).hexdigest()==pin, 'Unexpected browser base')
        exec(compile(b,name,'exec'),env)
    return env

def run(web,work):
    env=load_roles(web)
    out=work/'public'
    out.mkdir(mode=0o700)
    validators={n:fresh() for n in SEATS}
    parties={n:env['Party'](n) for n in sorted(env['PARTIES'])}
    lab=env['StagedCouncil']({n:policy(k) for n,k in validators.items()},
                             {n:policy(p.keys) for n,p in parties.items()})
    profile={k:v for k,v in lab.profile().items() if k not in ('seals','checkpoints')}
    require(env['browser_access'].test_network(lab.current),'Valueless TEST only')

    def put(obj):
        b=raw(obj)
        require(len(b)<=LIMIT,'Object bound')
        k=cid(b)
        publish(out/k,b)
        return k

    def renew():
        ch=lab.current
        now=int(time.time())
        st=dict(schema=history.STATEMENT,chain_id=ch.chain_id,policy_digest=profile['pin'],
                policy_version=lab.wp['version'],height=ch.height,block_id=ch.tip,
                state_root=ch.state_commitment(),issued_at=now,valid_until=now+lab.wp['maximum_age_seconds'])
        return history.assemble([history._sign(n,lab.wk[n],st,lab.wp,c)
                                 for n in list(lab.wk)[:lab.wp['witness_threshold']]])

    def feed(cp=None,closed=False):
        now=int(time.time()*1000)
        publish(out/'feed',raw(dict(entries=entries,closed=closed,pending=None,
            online=0 if closed else 3,until=0 if closed else now+45000,beat=now,
            renewal=None if closed else put(cp or renew()),tip=lab.current.tip)))

    def wait(name):
        start=time.monotonic()
        last=start
        while time.monotonic()-start<7200:
            if (work/'stop').exists():
                return None
            if (work/'renew').exists() or time.monotonic()-last>14.0:
                feed()
                (work/'renew').unlink(missing_ok=True)
                last=time.monotonic()
            if name and (work/name).is_file():
                req=work/name
                require(req.stat().st_size<=128000,'Request too large')
                rec=json.loads(req.read_bytes())
                key='request' if name=='grant' else 'intent'
                item=rec['item']
                require(rec['key']==key and rec['id']==digest(item['body'] if name=='grant' else item),'Envelope ID')
                require(name=='grant' or item['body']['kind']=='transfer' and item['body']['actor']==guest,'Only guest payment')
                env['actor']=parties['sponsor']
                env['actor'].current=lab.current
                result=env['dispatch']('admission',key,item)
                require(result is not None,'Admission refused')
                return result
            time.sleep(.15)

    profile_id=put(profile)
    v1=dict(schema='join-native-history-1',profile=profile_id,seals=[],checkpoints=[],receipts=[])
    entries=[]
    previous=None
    started=time.monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for height in range(1,517):
            if (work/'stop').exists():
                break
            requests=[]
            if height==1:
                item=lab.stage('compute',dict(scope='private synthetic browser regression'))
            elif height==2:
                item=wait('grant')
                if item is None:
                    break
                guest=item['body']['payload']['account']
                requests=[digest(item['body'])]
            elif height==516:
                item=wait('payment')
                if item is None:
                    break
            else:
                parties['sponsor'].current=lab.current
                item=parties['sponsor'].payment('recipient',1)
            body = lab.current.prepare_block([item])
            rules = Routes(lab.current, [body], prepared_timeouts=True)
            selected = ledger.block_id(body)
            proposer = leader(SEATS, 0, height)
            packet = dict(kind='proposal', round=0, prior=-1, proposal=selected, validator=proposer)
            propose = pool.submit(wallet.sign_message, c, validators[proposer], signed_message(rules, packet))
            signatures = {}
            for phase in ('prevote', 'precommit', 'application'):
                message = ledger.block_message(body) if phase == 'application' else signed_message(
                    rules, dict(kind=phase, round=0, proposal=selected))
                signatures[phase] = {n: pool.submit(wallet.sign_message, c, validators[n], message)
                                     for n in SEATS[:3]}
            signed = {phase: {n: f.result() for n, f in jobs.items()} for phase, jobs in signatures.items()}
            seal = dict(format=SUSTAINED_SEAL_FORMAT, candidates=[body], anchor=rules.anchor,
                        lock_observations=[], timeouts=[], prior_prevotes=None,
                        proposal=dict(packet, signatures=propose.result()),
                        native_block=dict(body=body, certificate=signed['application']))
            for phase in ('prevote', 'precommit'):
                seal[phase+'s'] = dict(phase=phase, round=0, proposal=selected, signatures=signed[phase])
            checkpoint = lab.advance(seal)
            tx = transaction_id(item)
            packet = submission.browser_settlement(lab.current, checkpoint, lambda h: body, tx, height,
                                                   at_unix=checkpoint['statement']['issued_at'])
            row = dict(seals=put(seal), checkpoints=put(checkpoint),
                       receipts=put([dict(packet=packet, certificate=signed['application'])]))
            chunk = dict(schema='node-native-chunk-1', profile=profile_id, height=height,
                         previous=previous, **row)
            previous = put(chunk)
            for name,key in row.items():
                v1[name].append(key)
            root=put(v1)
            if height==1:
                pins=dict(chain=profile['chain'],pin=profile['pin'],height=1,head=digest(checkpoint),
                          cid=root,tip=lab.current.tip)
                for name in ('pins','pins.json'):
                    publish(out/name,raw(pins))
            target=dict(schema='node-native-target-1',chain=profile['chain'],first=pins['cid'],
                        height=height,root=previous,tip=lab.current.tip)
            publish(out/('target-%d.json'%height),raw(target))
            entries.append(dict(height=height,chain=profile['chain'],cid=root,chunk=previous,
                                tip=lab.current.tip,ids=[tx],requests=requests))
            if height<=2 or height%8==0 or height>=510:
                feed(checkpoint)
                print(height,round(time.monotonic()-started,3),previous,tx,row['receipts'],flush=True)
        else:
            wait(None)
    if entries:
        feed(closed=True)

if __name__=='__main__':
    os.umask(0o077)
    run(*map(Path,sys.argv[1:]))

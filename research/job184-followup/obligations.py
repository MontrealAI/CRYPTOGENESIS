"""Read-only cut reconciliation for the three interrupted TEST histories in issue 184.

Only public certified histories are needed. The optional local journal inventory
matches a stopped fixture to its two preflight digests. It never opens the original
SQLite databases as a connection, exports signer data or grants restart authority.
"""
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import re
import shutil
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'scripts' / 'scale_test'))
import tail_audit as audit
from tail_audit import SHA, READ, ROOT, require, old, prior
from qualification.live_admission import LiveRoutes
from qualification.distributed_peer import check_packet, signed_message, leader, DOMAIN
from qualification.round_transcript import PHASES
from cryptogenesis import native_federation as fed, codec

PIN = 'ced6f9548ffe5af097fb2b6757442b1585b82d632059739e2b1d03b8d58e8f08'


def original(reference, histories):
    path = histories / reference['name']
    require(SHA(path) == reference['sha256'], 'wrong history')
    return path


def obligations(index):
    chains = [index.history._sources[i] for i in range(2)]
    totals = fed.reconcile(chains, index.history.registry)
    jobs, outputs = [], []
    for i, chain in enumerate(chains):
        for job, rec in sorted(chain._state.get('compute', {}).get('jobs', {}).items()):
            if rec['escrow']:
                require(rec['status'] == 'submitted' and rec['escrow'] == rec['amount'] == 15,
                        'unexpected pending Job')
                jobs.append(dict(slot=i, id=job, **{k:rec[k] for k in (
                    'sponsor','reviewer','worker','arbiter','expires','status','escrow','spec','evidence')},
                    earliest_expiry_refund_height=rec['expires']+1))
        for key, rec in sorted(chain._state[fed.FIELD]['outgoing'].items()):
            if rec['status'] != 'reserved':
                continue
            dst = rec['destination']
            remote = chains[dst]._state[fed.FIELD]['incoming'].get(key)
            status = remote['status'] if remote else 'pending'
            outputs.append(dict(origin=i, destination=dst, id=key, decision=status,
                owner=rec['owner'], recipient=rec['recipient'], amount=rec['amount'],
                in_transit=0 if status == 'claimed' else rec['amount'],
                next_step={'pending':'recipient decision required', 'claimed':'source settle with claim proof',
                           'cancelled':'source refund with cancellation proof'}[status]))
    require(sum(j['escrow'] for j in jobs)==totals['application_escrow']
            and sum(o['in_transit'] for o in outputs)==totals['in_transit']
            and totals['supply']==120000, 'different outstanding cut')
    return dict(totals=totals, jobs=jobs, outputs=outputs, heads=[c.tip for c in chains],
                heights=[c.height for c in chains], authorized_to_resume=False)


def footprint(root):
    result={}
    for i in (0,1):
        directory=root/f'private-{i}'/'votes'
        require(directory.is_dir() and not directory.is_symlink(), 'expected stopped vote store')
        for path in sorted(directory.iterdir()):
            require(path.is_file() and not path.is_symlink() and
                    re.fullmatch(fr'p{i}-s[0-8]-[0-9]+\.sqlite3(-journal)?',path.name),
                    'unrecognized vote store, do not open')
            result[str(path.relative_to(root))]=SHA(path)
    return result


def snapshot(root, item, temp):
    for i in (0,1):
        pin=SHA(root/f'public-{i}'/'rotation-preflight.json')
        require(f'preflight {i} {pin}' in item['observed'], 'different stopped chain')
    files=footprint(root)
    for name, digest in files.items():
        target=temp/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(root/name,target)
        require(SHA(target)==digest,'unstable journal copy')
    require(files==footprint(root),'original changed during copy')
    return files


def verify_commitment(routes, role, packet):
    """Authenticate only the signed parent, phase and digest. No body acceptance."""
    phase=packet['kind']
    require(packet['validator']==role and packet['round']==0 and
            phase in ('proposal','prevote','precommit'), 'unexpected unsealed packet')
    if phase=='proposal':
        require(role==leader(sorted(routes.state['validators']),0,routes.anchor['height'])
                and packet['prior']==-1,'unexpected proposal leader')
        message=signed_message(routes,packet)
    else:
        message=DOMAIN + codec.canonical(dict(routes.anchor,round=0,phase=phase,proposal=packet['proposal']))
    policy=routes.state['validators'][role]
    require(set(packet['signatures'])==set(audit.SUITES)==set(policy['keys']),'wrong family set')
    routes.ledger._authorize(policy,packet['signatures'],message,routes.state['retired_families'],
                             all_keys=True,exclude_retired=True)


def examine(temp, chain, slot, height, block):
    directory=temp/f'private-{slot}'/'votes'
    dbs=sorted(directory.glob(f'*-{height}.sqlite3'))
    if not dbs:
        require(block is None,'missing journal')
        return None
    routes=LiveRoutes(chain,governed=True)
    body=block['body'] if block is not None else None
    allowed=routes.add(body) if body else None
    counts=Counter()
    commitments=set()
    identities=set()
    for path in dbs:
        role=path.name.rsplit('-',1)[0]
        require(role in routes.state['validators'] and role not in identities,'wrong signer roster')
        identities.add(role)
        # SQLite may resolve a rollback journal on the disposable copy only.
        with closing(sqlite3.connect(path)) as db:
            require(db.execute("PRAGMA integrity_check").fetchall()==[('ok',)],'journal integrity')
            db.execute('PRAGMA query_only=ON')
            anchor=codec.loads(db.execute("SELECT data FROM anchor WHERE id=1").fetchone()[0])
            require(anchor==dict(fixture=routes.anchor,validator=role),'wrong signer or certified parent')
            for number, phase, proposal, signatures in db.execute('SELECT * FROM votes'):
                kind=PHASES[phase]
                commitments.add(proposal)
                if body:
                    require(proposal==allowed,'unmatched vote')
                    packet=routes.vote_packet(role,number,kind,proposal)
                    check_packet(routes,dict(packet,signatures=codec.loads(signatures)))
                else:
                    packet=routes.vote_packet(role,number,kind,proposal)
                    verify_commitment(routes,role,dict(packet,signatures=codec.loads(signatures)))
                counts[kind]+=1
            for (record,) in db.execute("SELECT record FROM peer_outbox"):
                packet=codec.loads(record)
                require(packet['validator']==role,'outbox owner changed')
                commitments.add(packet['proposal'])
                if body:
                    check_packet(routes,packet,{allowed:body})
                    if packet['kind']=='application':
                        require(block['certificate'][role]==packet['signatures'],'application differs')
                elif packet['kind']!='application':
                    verify_commitment(routes,role,packet)
                counts[packet['kind']]+=1
    if body:
        require(identities==set(block['certificate']) and
                counts==dict(proposal=1,prevote=4,precommit=4,application=4),'incomplete certified journal')
    require(len(commitments)==1,'conflicting proposal commitments')
    return dict(slot=slot,height=height,journals=len(dbs),counts=dict(counts),
                signed_headers_checked=sum(counts[k] for k in ('proposal','prevote','precommit')),
                application_rows_without_body=0 if body else counts['application'],
                commitments=sorted(commitments),verified_against_certified_body=bool(body))


def inspect(item, public, local=None):
    with TemporaryDirectory() as pool, TemporaryDirectory() as snapshot_dir:
        directory,temp=Path(pool),Path(snapshot_dir)
        prior.unpack(public,directory,histories=True)
        if local:
            files=snapshot(local,item,temp)
        index=audit.audit.busy.Index(directory,READ(directory/'geneses.json'))
        journals=[]
        for slot,height in READ(directory/'order.json'):
            if local and height>27:
                chain=index.history._sources[slot]
                block=old.read_item(directory,(slot,height))[0]
                journals.append(examine(temp,chain,slot,height,block))
            index.update(slot,height)
        result=obligations(index)
        result['archive']=dict(name=public.name,sha256=SHA(public))
        if local:
            excess=[]
            for i,h in enumerate(result['heights']):
                extra=examine(temp,index.history._sources[i],i,h+1,None)
                if extra:
                    excess.append(extra)
            require(footprint(local)==files,'source bytes changed')
            result['local']=dict(unchanged=True, inventory_sha256=old.b.pin(files),
                rollback_sidecars=sum(key.endswith('-journal') for key in files),
                matched_certified_journals=sum(row['journals'] for row in journals),
                checked_packets=dict(sum((Counter(row['counts']) for row in journals),Counter())),
                extra_uncertified_rows=excess)
        return result


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('wheel',type=Path)
    p.add_argument('histories',type=Path)
    p.add_argument('--stopped-roots',nargs=3,type=Path)
    args=p.parse_args()
    from contextlib import redirect_stdout
    with redirect_stdout(sys.stderr):
        old.useful_regression.check(args.wheel,audit.audit.OLD)
    require(SHA(ROOT/'inventory.json')==PIN,'wrong inventory')
    for key,digest in READ(ROOT/'inventory.json').items():
        require(key==Path(key).name and SHA(ROOT/key)==digest,'input differs')
    results=[]
    for i,(item,replay) in enumerate(zip(READ(ROOT/'interruption.json')['attempts'],
                                      READ(ROOT/'signed.json')['interrupted'],strict=True)):
        path=original(item,args.histories)
        row=inspect(item,path,args.stopped_roots[i] if args.stopped_roots else None)
        require(row['totals']==replay['totals'] and row['heads']==replay['heads'] and
                row['heights']==item['heights'],'different verified chain')
        results.append(row)
    print(json.dumps(results,indent=2,sort_keys=True))


if __name__=='__main__':
    main()

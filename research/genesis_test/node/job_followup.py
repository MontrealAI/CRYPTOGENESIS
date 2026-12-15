"""Non-gating local TEST campaign. Distinct reviewer keys, same administrator."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from zipfile import ZipFile
import json

from cryptogenesis import application_storage as storage, evolution_constitution as constitution
from cryptogenesis import evolution_registry as registry, evolution_archive, ledger, wallet, sdk
from cryptogenesis.codec import canonical, digest, loads
from qualification.unified_network import verify_certified, StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign as jobs, native_sdk, omega_campaign
from engine import require, validate_archive, read

SOURCE='e555d866a85fbebf918fcf0761ec62bbf0dba388'
ROOT=Path(__file__).resolve().parent


def table(files):
    rows=[]
    for height in range(1,7):
        seal=read(files/f'seal-{height}.json')
        counted=set(seal['precommits']['signatures']) & set(seal['native_block']['certificate'])
        rows.append(dict(height=height,counted=sorted(counted)))
    return rows


def gaps(rows):
    seats=sorted({s for row in rows for s in row['counted']})
    return {s:intervals([r['height'] for r in rows if s in r['counted']]) for s in seats}


def intervals(heights):
    return [[a,b] for a,b in zip(heights,heights[1:]) if b>a+1]


def retained_asset(path,rights,reviewed):
    # Only public rows may be reused. Verify against accepted terms and
    # independently recomputed data, never against a self-declared digest.
    expected=dict(schema='omega-test-duty-table-v1',rights=rights,
                  spec=digest('duty-table-v1',rights),rows=reviewed,
                  evidence=digest('deliverable-v1',reviewed))
    raw=path.read_bytes()
    require(raw==canonical(expected)+b'\n','asset differs from accepted output or rights')
    return loads(raw)['rows']


def exercise(folder, output=None):
    started_wall, started_cpu = perf_counter_ns(), process_time_ns()
    if output is not None:
        output.mkdir(mode=0o700)

    pack=ROOT/'node-test-evidence.zip'
    pin='1d65b5909a121646dc80a7b93d056e9feaaafd919d726f39904f6d7d3c651a11'
    require(sha256(pack.read_bytes()).hexdigest()==pin,'archive')
    with ZipFile(pack) as z:
        z.extractall(folder)
    crypto,seats,keys,g=jobs.material()
    g['native_asset']=dict(symbol='TEST',decimals=0)
    omega_campaign.policies(g)
    parts={**registry.BASE,storage.COMPONENT:storage.GENESIS}
    experts={k:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for k in parts}
    dep=digest('local-dependencies-v1',{'source':SOURCE,'archive':pin})
    evidence=digest('local-study-v1',sha256(Path(__file__).read_bytes()).hexdigest())
    g[registry.FIELD]=dict(constitution=constitution.pin(),history=evolution_archive.PROFILE,
          active={k:registry.descriptor(v,SOURCE,dep,evidence,evidence) for k,v in parts.items()},
          reviewers={k:ledger.make_policy(pair.values()) for k,pair in experts.items()})
    fixture=SealingFixture(StandardNativeLedger(g,crypto),seats,keys)
    initial=sdk.native_supply(fixture.ledger)['total']
    def submit(phase,i,spec,proof=None):
        actor,fields=jobs.commands(phase,i,g)
        if 'spec' in fields:
            fields['spec']=spec
        if 'evidence' in fields:
            fields['evidence']=proof
        if 'verdict' in fields:
            fields['verdict']=digest('local-check-v1',dict(deliverable=proof,spec=spec))
        chain=fixture.ledger
        if phase=='job_commission':
            fields['expires']=chain.height+1+250
        payload=native_sdk.proposal(chain,actor,phase,fields)['payload']
        body=chain.transaction('compute',actor,payload,valid_for=1)
        fixture.include(ledger.envelope(body,wallet.sign_message(crypto,keys[actor],ledger.tx_message(body))))
        require(sdk.native_supply(fixture.ledger)['total']==initial,'supply drift')
    def snapshot():
        return fixture.ledger.state['compute']['jobs']
    def finish(i,spec,answer,check):
        proof=digest('deliverable-v1',answer)
        submit('job_submit',i,spec,proof)
        require(answer==check(),'review failed')
        for phase in jobs.PHASES[2:]:
            submit(phase,i,spec,proof)
        settled=fixture.ledger.tip
        settled_state=fixture.ledger.state_commitment()
        identical=fixture.seals[-1]['native_block']['body']['transactions'][0]
        try:
            fixture.ledger.prepare_block([identical])
        except ledger.LedgerError as error:
            require('expired' in str(error) or 'nonce' in str(error),'unexpected identical retry refusal')
        else:
            raise ValueError('identical settlement accepted twice')
        require(fixture.ledger.state_commitment()==settled_state,'retry changed state')
        try:
            submit('job_settle',i,spec)
        except ledger.LedgerError as error:
            require('already resolved' in str(error),'unexpected refusal')
        else:
            raise ValueError('duplicate payment')
        require(fixture.ledger.tip==settled and snapshot()[f'verification-{i}']['status']=='settled','not settled')
    rights=dict(owner='sponsor-0',permission='reuse the public duty table for TEST audits',archive=pin)
    spec=digest('duty-table-v1',rights)
    submit('job_commission',0,spec)
    before=loads(canonical(snapshot()))
    require(before['verification-0']['escrow']==jobs.REWARD,'missing escrow')
    chain=fixture.ledger
    old=chain.compute_config()['storage']
    motion=storage.prepare(chain,pages=old['pages']+1,reserved_bytes=old['reserved_bytes'],
                           source=SOURCE,dependencies=dep,evidence=evidence)
    approvals={n:wallet.sign_message(crypto,keys[n],ledger.tx_message(motion))
               for n in sorted(g['governors'])[:chain.quorum]}
    signature=wallet.sign_message(crypto,experts[storage.COMPONENT],ledger.proof_message(motion))
    fixture.include(ledger.envelope(motion,approvals=approvals,proof=signature))
    require(snapshot()==before and fixture.ledger.compute_config()['storage']['pages']==old['pages']+1,
            'terms, rights commitment or escrow changed')
    validate_archive(folder)
    rows=table(folder)
    def review():
        return [dict(height=h,counted=sorted(s for s in seal['native_block']['certificate']
                   if s in seal['precommits']['signatures']))
                for h in range(1,7) for seal in [read(folder/f'seal-{h}.json')]]
    finish(0,spec,rows,review)
    asset=ROOT/'duty-table.TEST.json'
    rows=retained_asset(asset,rights,review())
    for field in ('rights','rows'):
        changed=read(asset)
        changed[field]=[] if field=='rows' else dict(rights,owner='sponsor-1')
        wrong=folder/(field+'.json')
        wallet.write_json(wrong,changed)
        try:
            retained_asset(wrong,rights,review())
        except ValueError:
            pass
        else:
            raise ValueError('changed asset accepted')
    # A different task. Charge index creation to reuse and recheck the answer from
    # raw certificates each time. Both arms have the original authenticated inputs.
    spec2=digest('duty-gaps-v1',dict(rights=rights,task='find gaps between certified duties'))
    submit('job_commission',1,spec2)
    ordinary_file=folder/'ordinary.json'
    wallet.write_json(ordinary_file,rows)
    original_pin=sha256(ordinary_file.read_bytes()).digest()
    start=perf_counter_ns()
    by_seat={}
    for row in rows:
        for seat in row['counted']:
            by_seat.setdefault(seat,[]).append(row['height'])
    index=folder/'index.json'
    wallet.write_json(index,by_seat)
    index_pin=sha256(index.read_bytes()).digest()
    build=perf_counter_ns()-start
    times=[[],[]]
    for i in range(6):
        for arm in (i%2,1-i%2):
            start=perf_counter_ns()
            if arm:
                raw=index.read_bytes()
                require(sha256(raw).digest()==index_pin,'wrong retained index')
                answer={seat:intervals(points) for seat,points in loads(raw).items()}
            else:
                raw=ordinary_file.read_bytes()
                require(sha256(raw).digest()==original_pin,'wrong ordinary table')
                answer=gaps(loads(raw))
            require(answer==gaps(review()),'second review failed')
            times[arm].append(perf_counter_ns()-start+(build if arm else 0))
    finish(1,spec2,answer,lambda:gaps(review()))
    started=perf_counter_ns()
    # Disallow all signing and key generation for the final replay.
    class Reader(StandardCrypto):
        def sign(self,*args,**kwargs):
            raise RuntimeError('unexpected signing')
        generate=sign
    replay=StandardNativeLedger(g,Reader())
    for seal in fixture.seals:
        replay=verify_certified(replay,seal)
    require(replay.tip==fixture.ledger.tip and replay.state_commitment()==fixture.ledger.state_commitment()
            and sdk.native_supply(replay)['job_escrow']=='0','replay mismatch')
    recovery=perf_counter_ns()-started
    ordinary,retained=[median(series)+recovery for series in times]
    fees=sum(seal['native_block']['body']['transactions'][0]['body']['payload'].get('fee',0)
             for seal in fixture.seals)
    balances={actor:data['balance'] for actor,data in replay.state['accounts'].items()}
    require(fees==30 and balances['collector']==fees,'fee mismatch')
    for i in (0,1):
        require([balances[f'{role}-{i}'] for role in ('sponsor','worker','reviewer')]
                ==[19979,20009,19997],'unexpected net balances')
    if output is not None:
        # Only public fixture material leaves the process. Never serialize keys.
        pins=dict(format='omega.test.jobs.v1',chain=replay.chain_id,tip=replay.tip,
                  root=replay.state_commitment(),height=replay.height,balances=balances)
        (output/'pins.json').write_bytes(canonical(pins))
        with (output/'jobs.jsonl').open('xb') as stream:
            for record in [g,read(asset),*[s['native_block'] for s in fixture.seals]]:
                stream.write(canonical(record)+b'\n')
        with (output/'rounds.jsonl').open('xb') as stream:
            for seal in fixture.seals:
                stream.write(canonical(seal)+b'\n')
    report=dict(chain=replay.chain_id,root=replay.state_commitment(),fees=fees,balances=balances,
        identical_retries_refused=2,wall_ns=perf_counter_ns()-started_wall,cpu_ns=process_time_ns()-started_cpu,
        reuse_comparisons=['tie' if x==y else 'loss' if y>x else 'win' for x,y in zip(*times)],
        unmeasured=['independent reviewer time','external operations','long-term maintenance','beneficiary value'],
        scope='local, common admin, no independent decision',blocks=replay.height,
        asset_sha256=sha256(asset.read_bytes()).hexdigest(),asset_bytes=asset.stat().st_size,
        spec=spec,evidence=digest('deliverable-v1',rows),rights_and_rows_tampering_refused=True,
        escrow=jobs.REWARD,settlements=2,duplicates_refused=2,archive=pin,tip=replay.tip,
        measurement='saved rows vs seat index, warm reads + review + common final replay, full index creation',
        index_bytes=index.stat().st_size,build_ns=build,
        adoption='undecided, independent review and full operating costs outstanding',
        ordinary_ns=ordinary,retained_ns=retained,recovery_ns=recovery,samples_ns=times,
        result='tie' if ordinary==retained else 'loss' if retained>ordinary else 'lower median')
    if output is not None:
        (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    from argparse import ArgumentParser
    parser=ArgumentParser()
    parser.add_argument('--export',type=Path,help='new directory for public TEST materials')
    args=parser.parse_args()
    with TemporaryDirectory() as folder:
        exercise(Path(folder),args.export)

"""Apply the installed-parser controls to the delivery-integrated unarmed source.

Use the synthetic route timing fixture from the exact checkout. Nothing measured
here can supply a predecessor pin, a host allocation or a qualifying run.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import budget_path as b

SOURCE='ea066470bfdc4327fbcacfcc621e6e353a5d40ea'
TREE='38293e19aca962dfdfd9056e50e952268fbeb976'


def delivery():
    initial=b.synthetic(256,False)
    record=observation()
    prior=initial['request']['previous']
    projection=initial['projection']
    b.demand(prior==record['previous'],'fixture changed')
    cfg=route.estimate(record,prior,dict(bytes=record['unpacked_public_bytes'],pack_s=18,restore_s=12))
    host=initial['host']
    start=host['sampled_at']-300
    def apply(c):
        machine=dict(host,**route.producer(host,projection,c,start))
        return b.exact.budget(initial['request'],projection,machine,SOURCE,TREE)
    plan=apply(cfg)
    reserve=cfg['producer_reserve_s']
    b.demand(plan['host']['stop_at']==start+route.JOB_SECONDS-reserve,'missing packaging time')
    with TemporaryDirectory() as d:
        normal=b.parse(Path(d),plan)
    holds={}
    for key,large,why in [
        ('verifier_job_s',route.JOB_SECONDS+1,'missing_replay_seconds'),
        ('verifier_download_space',projection['staging_replay_bytes']+1,'missing_group_staging_bytes'),
        ('producer_reserve_s',route.JOB_SECONDS-300-initial['projected_seconds']+1,
         'additional_campaign_seconds')]:
        refusal=apply(dict(cfg,**{key:large}))
        b.demand(refusal['deficits'][why]==1,'wrong single-unit boundary')
        try:
            with TemporaryDirectory() as d:
                b.parse(Path(d),refusal)
        except ValueError as e:
            b.demand('invalid exact TEST envelope' in str(e),'unexpected shell failure')
            holds[why]=1
        else:
            raise ValueError('refused plan reached parser')
    results=[]
    for restored in (False,True):
        def estimate(h,actual):
            return route.verifier(h,cfg,start,projection['staging_replay_bytes'],
                    projection['peak_pss_kib'],restored,actual=actual,reference_cores=host['effective_cores'])
        nominal=cfg['verifier_download_space']
        ordinary=estimate(host,nominal)
        expanded=estimate(host,2*nominal)
        b.demand(not ordinary['hold'] and not expanded['hold'],'fixture too small')
        b.demand(expanded['space']-ordinary['space']==(0 if restored else nominal),
                 'materialized copy counted twice or omitted')
        deadline=start+route.JOB_SECONDS-expanded['needed_s']
        edge=estimate(dict(host,sampled_at=deadline),2*nominal)
        late=estimate(dict(host,sampled_at=deadline+1),2*nominal)
        b.demand(not edge['hold'] and late['hold'] and late['deficits']['time_s']==1,
                 'reader time limit drift')
        results.append(dict(restored=restored,ordinary_space_bytes=ordinary['space'],
                doubled_archive_space_bytes=expanded['space'],ordinary_seconds=ordinary['needed_s'],
                doubled_archive_seconds=expanded['needed_s'],one_second_late_held=late['hold']))
    return dict(fixture='tests.test_route_gate.observation',producer_reserve_s=reserve,
        normal_parsed=normal,refusals=holds,reader=results)


if __name__=='__main__':
    b.demand(len(sys.argv)==2,'pass exact installed wheel')
    b.SOURCE,b.TREE=SOURCE,TREE
    installed=b.verify(Path(sys.argv[1]))
    sys.path.insert(0,str(b.S))
    from qualification import committee_rotation_campaign
    import exact_ladder
    import successor_capacity
    import subset_evidence
    import route_budget as route
    b.exact,b.sc,b.campaign,b.subsets=exact_ladder,successor_capacity,committee_rotation_campaign,subset_evidence
    b.demand(b.campaign.source_identity()==(SOURCE,TREE),'changed unarmed source')
    # Only test helpers are imported from the source checkout.
    sys.path.append(str(Path.cwd()))
    from tests.test_route_gate import observation
    previous=json.loads((HERE/'budget-path.json').read_bytes())
    fresh=[b.inspect(n) for n in (256,512,1024,2048,4096)]
    b.demand(previous['controls']==fresh, 'change in scale controls')
    result=dict(source=SOURCE,tree=TREE,application=b.WHEEL,files=installed,inventory=b.INVENTORY,
            parent_controls_sha256=sha256((HERE/'budget-path.json').read_bytes()).hexdigest(),
            identical_parent_controls=True,qualifying_trials=0,dispatch=False,
            delivery_256_synthetic=delivery())
    print(json.dumps(result,sort_keys=True,indent=2))

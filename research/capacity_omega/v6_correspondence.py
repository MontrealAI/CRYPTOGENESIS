import importlib.util, random
from pathlib import Path
from hashlib import sha256
p=Path(__file__).resolve().parents[2] / "sovereign_compute/capacity_policy_v6.py"
assert sha256(p.read_bytes()).hexdigest()=="5c72891293b779bf737f70c45ac89ad36c05ceb926acc39150cf3e2d6f72be2b", "reviewed policy changed"
spec=importlib.util.spec_from_file_location("capacity",p); c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
source="a93b29922301099f4ffc07eec8412dd1275f0281"
rng=random.Random(318)
counts={"valid":0,"qualified_refusal":0,"stale_refusal":0,"old_height_refusal":0,"failed_accounting":0,"exhaustion":0,"overflow_refusal":0}
def expect(f,k):
    try: f()
    except c.CapacityError: counts[k]+=1
    else: raise AssertionError(k)
for i in range(500):
    t={k:rng.randrange(1,10000) for k in c.DIMS}
    b={k:v+rng.randrange(0,10000) for k,v in t.items()}
    e={"schema":"capacity-measurement-v1","mode":c.NATIVE,"source_commit":source,"measurement_sha256":"1"*64,"tx_qualified":t,"block_qualified":b}
    p={"schema":c.PROFILE,"mode":c.NATIVE,"source_commit":source,"predecessor":"2"*64,"activation_height":i+1,"evidence":c.commitment(e),"tx":t,"block":b,"rates":{k:rng.randrange(1,50) for k in t},"base_fee":1}
    assert c.admit_transition(None,p,e,next_height=i+1,outgoing_policy_commitment="2"*64)==c.commitment(p)
    expect(lambda:c.admit_transition(None,p,e,next_height=i+1,outgoing_policy_commitment="3"*64),"stale_refusal")
    expect(lambda:c.admit_transition(None,p,e,next_height=i+2,outgoing_policy_commitment="2"*64),"old_height_refusal")
    for d in c.DIMS:
        bad={**e,"tx_qualified":{**t,d:t[d]-1}}
        expect(lambda:c.verify_policy({**p,"evidence":c.commitment(bad)},bad),"qualified_refusal")
    r={k:rng.randrange(0,v+1) for k,v in t.items()}
    a={k:rng.randrange(0,v+1) for k,v in r.items()}
    for status in ("success","reverted"):
        if status=="reverted": a["storage_growth_bytes"]=0
        s=c.settle(p,reservation=r,actual=a,outcome=status,worker_gas_used=a["gas"])
        prefund=1+sum(r[k]*p["rates"][k] for k in c.DIMS)
        fee=1+sum(a[k]*p["rates"][k] for k in c.DIMS)
        bal=prefund+123456; other=42; collector=33; value=100 if status=="success" else 0
        assert s["reserved_fee"]==prefund and s["charged_fee"]==fee and s["refund"]==prefund-fee
        assert (bal-prefund-value+s["refund"])+(other+value)+(collector+fee)==bal+other+collector
        assert s["commit_effects"]==(status=="success")
        counts["valid" if status=="success" else "failed_accounting"]+=1
    for d in c.DIMS:
        actual={**a,d:r[d]+1}
        s=c.settle(p,reservation=r,actual=actual,outcome="resource-exhausted")
        assert not s["commit_effects"] and s["refund"]==0 and s["charged_fee"]==s["reserved_fee"]
        counts["exhaustion"]+=1
    expect(lambda:c.fee({**p,"base_fee":c.MAX_INT},t),"overflow_refusal")
print(counts)

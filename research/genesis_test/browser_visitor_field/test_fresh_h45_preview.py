"""Private, offline diagnostic packaging. No live operations."""
from test_fresh_h45_transport import fixture
from fresh_h45_preview_delivery import preview_wire,fixed_preview_command,h
from fresh_h45_preflight_inputs import preflight_files
from cryptogenesis.codec import canonical
from fresh_h45_active_delivery import REMOTE as ACTIVE

def exercise(proofs,index,manifest_pin,index_pin):
    kw=fixture((None,None,None,index))
    kw["observation_raw"]=canonical(kw.pop("observation"))
    kw["route_evidence"]=kw.pop("route")
    kw["gateway_instance"]=kw.pop("gateway")
    kw.pop("who")
    compile(ACTIVE,"<closed-h45>","exec")
    for seat in kw["plan"]["seats"]:
        p=preflight_files(**kw,seat=seat,proof_bytes=proofs,proof_manifest_sha=manifest_pin,
                          seat_index_bytes=index,seat_index_sha=index_pin)
        args=(p["bootstrap_sha"],kw["plan"]["run"],seat,kw["decision_sha"])
        raw,pin=preview_wire(p["files"],*args)
        cmd=fixed_preview_command(raw,pin,*args)
        if "h45-inactive" not in cmd or "--approved-read-only-preflight" not in cmd:
            raise ValueError("wrong bootstrap selection")
        try:
            preview_wire(dict(p["files"],**{"data/seal-3.json":b"changed"}),*args)
        except ValueError:
            continue
        raise ValueError("changed historical seal accepted")

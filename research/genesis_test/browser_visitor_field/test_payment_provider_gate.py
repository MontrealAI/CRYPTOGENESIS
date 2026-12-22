"""Deterministic provider readback fixture; never uses AWS."""
from copy import deepcopy
from payment_provider_gate import ACTION,GENESIS,H3,RUNTIME,SEATS,digest,inspect,verify

def refuses(f):
    try:f()
    except ValueError:return
    raise AssertionError("invalid provider evidence accepted")

def run():
    row=lambda i:dict(host=f"{i:064x}",volume=f"{i+10:064x}",fingerprint=f"{i+20:064x}",
                      binding=f"{i+30:064x}",approval=f"{i+40:064x}")
    seats={n:row(i) for i,n in enumerate(SEATS,1)}
    gateway={"host":"e"*64,"fingerprint":"f"*64}
    p=dict(schema="community-00001-private-h4-provider-plan/1",run="a"*64,runtime=RUNTIME,
        genesis=GENESIS,floor=H3,bundle="b"*64,bootstrap="c"*64,gateway_build="d"*64,
        owner_source="1"*64,seats=seats,gateway=gateway,baseline="2"*64,
        stop=dict(control="3"*64,targets=[x["host"] for x in seats.values()]+[gateway["host"]],at=200),
        cleanup=dict(control="4"*64,at=200),approved_from=100,expires=200,action=ACTION)
    assert inspect(p)["can_activate"] is False
    ch="5"*64
    def report(phase):
        running=phase in ("validators-only","gateway-ready")
        h={r["host"]:dict(volume=r["volume"],fingerprint=r["fingerprint"],
                          status="running" if running else "stopped") for r in seats.values()}
        h[gateway["host"]]=dict(volume=None,fingerprint=gateway["fingerprint"],
                               status="running" if phase=="gateway-ready" else "stopped")
        return dict(challenge=ch,plan_sha=digest(p),observed_at=120,hosts=h,
           stop=dict(p["stop"],armed=phase!="closed"),cleanup=dict(p["cleanup"],armed=phase!="closed"),
           baseline=p["baseline"],temporary_rules=phase=="gateway-ready",budget_cad_cents=0,
           free_plan=True,phase=phase,gateway_private=phase=="gateway-ready")
    for phase in ("stopped","validators-only","gateway-ready","closed"):
        obs=report(phase)
        assert verify(p,obs,ch,phase,119,120)==obs
    obs=report("stopped")
    refuses(lambda:verify(p,obs,ch,"stopped",121,122))
    refuses(lambda:verify(p,obs|{"free_plan":False},ch,"stopped",119,120))
    refuses(lambda:verify(p,obs|{"budget_cad_cents":1},ch,"stopped",119,120))
    refuses(lambda:verify(p,obs|{"baseline":"0"*64},ch,"stopped",119,120))
    drift=deepcopy(obs);drift["stop"]["targets"].pop()
    refuses(lambda:verify(p,drift,ch,"stopped",119,120))
    drift=deepcopy(obs);drift["hosts"][row(2)["host"]]["volume"]=row(3)["volume"]
    refuses(lambda:verify(p,drift,ch,"stopped",119,120))
    refuses(lambda:verify(p,report("gateway-ready")|{"gateway_private":False},ch,"gateway-ready",119,120))
    refuses(lambda:verify(p,report("closed")|{"temporary_rules":True},ch,"closed",119,120))
    refuses(lambda:inspect(p|{"action":dict(ACTION,public_opening=True)}))
    print("PASS: four provider phases; stale, incorrect host/volume/STOP, spend, public exposure and incomplete cleanup refused")
if __name__=="__main__":run()

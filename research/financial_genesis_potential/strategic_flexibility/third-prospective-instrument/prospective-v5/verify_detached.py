"""Keyless separate native replay and full-seat/clock/recovery observations."""
from pathlib import Path
import sys,json,argparse
p=argparse.ArgumentParser();p.add_argument("--evidence",type=Path,required=True);a=p.parse_args()
sys.path.insert(0,str(Path(__file__).resolve().parent/"source"))
from qualification.native_history import NativeHistory
from qualification.unified_network import verify_certified
from qualification.checkpoint_sync import state_head
from cryptogenesis import strategic_composed_research as S, prospective_continuity_v5 as CV, sdk
from cryptogenesis.ledger import LedgerError,block_id
from sovereign_compute import capacity_v7_renewal as V
root=a.evidence;g=json.loads((root/"genesis.json").read_bytes())
ag=json.loads((root/"summary-aggregate.json").read_bytes());height=ag["height"]
last=json.loads((root/f"seal-{height}.json").read_bytes())["native_block"]["body"]
head=dict(chain_id=last["chain_id"],height=height,block_id=block_id(last),state_root=last["state_root"])
h=NativeHistory(g,head["chain_id"],lambda n:json.loads((root/f"seal-{n}.json").read_bytes()))
l=h.ledger;observed=[];restorations=[];prior=None
for i in range(1,height+1):
 old=l.state[S.FIELD];n=old["continuity_v5"]["notice"]
 seal=h.read_seal(i);l=verify_certified(l,seal)
 s=l.state;m=s[S.FIELD];c=CV.core(m)
 if m["retired_at"] is not None:
  threshold=CV.q(c["seats"])
  assert len(c["seats"])==4 and threshold==3
  assert CV.active(c)==set(s["governors"])
  try:l._quorum(s,{},b"keyless test no votes",governance=True)
  except LedgerError as ex:assert "3 distinct governor approvals" in str(ex)
  else:raise AssertionError("empty approval unexpected")
  if prior!=len(s["governors"]):observed.append(dict(height=i,full=len(c["seats"]),active=len(s["governors"]),required=threshold))
  prior=len(s["governors"])
 if c["history"] and c["history"][-1]["height"]==i and c["history"][-1]["action"]=="restore-governors":
  assert n is not None and c["notice"] is None and l.state["certified_time"]["timestamp"]>=n["deadline"]
  if n["challenge"]:assert n["appeal_result"] and n["appeal_result"]["decision"]=="dismiss"
  restorations.append(dict(height=i,full=len(c["seats"]),threshold=CV.q(c["seats"]),active=len(s["governors"]),permanent_unfilled=len(c["vacancies"]),notice_full_days_passed=True,appeal_determined=bool(n["challenge"])))
assert state_head(l)==head and V.active(l.state)
assert len(restorations)==2 and CV.core(l.state[S.FIELD])["generation"]==2
print(json.dumps(dict(height=height,detached_exact_root=True,required3_even_active2=any(x["active"]==2 and x["required"]==3 for x in observed),roster_change_observations=observed,restorations=restorations,source_import_local=str(Path(S.__file__).resolve()).startswith(str(Path(__file__).resolve().parent/"source")),scope="keyless replay of signed synthetic TEST timeline; no real calendar duration or actual legal event"),indent=2))

"""Keyless replay of both finished origins and adversarial state/snapshot checks."""
from pathlib import Path
import sys,json
from copy import deepcopy
from cryptogenesis import ledger as L,potential_research as P,sdk
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import _validate_state
from qualification.unified_rules import StandardNativeLedger
def audit(d):
    def load(name):return json.loads((d/name).read_bytes())
    g=load("genesis.json");p=load("summary.json")["head"]
    H=NativeHistory(g,p["chain_id"],lambda n:load(f"seal-{n}.json"))
    l,_=H.advance(p["height"],p["block_id"],checkpoint=p)
    cases=[]
    def deny(label,mut):
        state=l.state
        mut(state)
        try:P.expected_supply(state)
        except L.LedgerError as e:cases.append(dict(case=label,reason=str(e)))
        else:raise AssertionError(label)
    deny("invented lifetime issuance",lambda s:s[P.FIELD]["issued"].update(FRONTIER=P.LIMIT))
    deny("unbacked reservation",lambda s:s[P.FIELD]["reserved"].update(SECURITY=P.CAP["SECURITY"]))
    deny("erased escrow reconciliation",lambda s:s[P.FIELD]["escrow"].update(SEC=1))
    deny("changed earned terms",lambda s:s[P.FIELD]["claims"]["AB"].update(terms="none"))
    deny("false advancement",lambda s:s[P.FIELD]["progress"].update(doublings=50))
    try:_validate_state(StandardNativeLedger(g),l.state,l.height)
    except L.LedgerError as e: assert "exact H1" in str(e);cases.append(dict(case="later monetary snapshot without suffix",reason=str(e)))
    else:raise AssertionError("late snapshot accepted")
    if l.state[P.FIELD]["claims"].get("ECO",{}).get("status")=="earned":
        deny("erase earned but unpaid claim",lambda s:s[P.FIELD]["claims"].pop("ECO"))
    marker=l.state[P.FIELD]["optional_reapproval"]
    if marker:
        deny("fallback scope tampering",lambda s:s[P.FIELD]["optional_reapproval"]["scope"].update(terms="none"))
        deny("fallback consumption tampering",lambda s:s[P.FIELD]["optional_reapproval"].update(consumed=not marker["consumed"]))
    if marker and marker["consumed"]:
        deny("erase required fallback proof",lambda s:s[P.FIELD].update(optional_reapproval=None))
    assert l.state_commitment()==p["state_root"]
    return dict(origin=p["chain_id"],checks=cases,total=sdk.native_supply(l))
if __name__=="__main__":print(json.dumps([audit(Path(p)) for p in sys.argv[1:]],indent=2,sort_keys=True))

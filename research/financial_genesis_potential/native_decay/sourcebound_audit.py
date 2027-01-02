import sys,json
from pathlib import Path
from copy import deepcopy
from cryptogenesis import potential_research as P,ledger as L
from qualification.unified_rules import StandardNativeLedger
sys.path.insert(0,str(Path(__file__).resolve().parent))
from invariant_audit import audit
results=[]
for p in sys.argv[1:]:
    d=Path(p);g=json.loads((d/"genesis.json").read_bytes())
    assert g[P.FIELD]["candidate_source_sha256"]==P.candidate_hashes()
    for label,mut in (("changed exact source hash",lambda x:x[P.FIELD]["candidate_source_sha256"].update({"cryptogenesis/ledger.py":"0"*64})),
                      ("changed immutable ceiling",lambda x:x[P.FIELD].update(lifetime_cap_atoms=P.LIMIT+1)),
                      ("non-TEST monetary profile",lambda x:x["native_asset"].update(symbol="SOV")),
                      ("unapproved decay half-life",lambda x:x[P.FIELD]["decay_policy"].update(half_life=2)),
                      ("changed fallback source manifest",lambda x:x[P.FIELD].update(c1_optional_override_manifest="0"*64))):
        variant=deepcopy(g);mut(variant)
        try:StandardNativeLedger(variant)
        except L.LedgerError as e:results.append(dict(case=label,reason=str(e)))
        else:raise AssertionError(label)
    results.append(audit(d))
print(json.dumps(results,indent=2,sort_keys=True))

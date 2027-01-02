"""Run with PYTHONPATH pointing to exact v2 candidate and its synthetic fixture."""
from pathlib import Path
from copy import deepcopy
import importlib.util,json,sys
from hashlib import sha256
from cryptogenesis import strategic_allocation_research as S,ledger as L,custody
from cryptogenesis.codec import canonical,digest
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
spec=importlib.util.spec_from_file_location("review",Path(__file__).parent/"qualification/strategic_control_review.py")
R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
fixture=Path(sys.argv[1]);summary=json.loads((fixture/"summary.json").read_text())
genesis=json.loads((fixture/"genesis.json").read_text());inst=genesis[S.FIELD]["instrument"];pins=summary["source_sha256"]
assert S.pins()==pins
def draft(timing,purpose,scope,evidence,amount,funding):
    return dict(schema=R.DRAFT,authority="none",network="synthetic-TEST-only",editor_source_revision=R.BASE,
        constitutional_basis="separate-unadopted-research-alternative",timing=timing,purpose_reference=purpose,
        scope_reference=scope,evidence_reference=evidence,optional_atoms=str(amount),fixed_personal_atoms=str(S.OPEN),
        lifetime_ceiling_atoms=str(S.LIMIT),rights="unverified",funding=funding,native_request=False,production_activation=False)
def refuse(f):
    try:f()
    except (ValueError,KeyError,L.LedgerError):return
    raise AssertionError("unsafe input accepted")
base=S.unsigned(genesis);rows=inst["opening"];assert len(rows)==1
row=rows[0];roles={k:inst[k] for k in ("founder","personal","operator","reviewers","candidates","through")}
op=draft("opening",row["purpose"],row["lot"],row["evidence"],row["atoms"],dict(status="unverified",no_service_or_procurement_promised=False))
pin=sha256(canonical(base)).hexdigest()
opening=R.opening(op,base,roles,rows,expected_genesis_sha256=pin,source_pins=pins)
assert opening["body"]==inst
assert opening["native_transcript_sha256"]==sha256(S.prior_message(inst)).hexdigest()
assert opening["authority"]=="none"
refuse(lambda:R.opening(op,base,roles,rows,expected_genesis_sha256="0"*64,source_pins=pins))
refuse(lambda:R.opening({**op,"optional_atoms":str(S.LIMIT)},base,roles,rows,expected_genesis_sha256=pin,source_pins=pins))
history=NativeHistory(genesis,summary["head"]["chain_id"],lambda h:json.loads((fixture/f"seal-{h}.json").read_text()))
try:
    l,_=history.advance(summary["head"]["height"],summary["head"]["block_id"])
    head=state_head(l);assert head==summary["head"]
    m=l.state[S.FIELD];before=l.state_commitment();claims=list(m["claims"].values());assert claims
    prior=claims[0]["terms"];purpose=prior["purpose"];payer=prior["payer"];payee=prior["recipient"]
    gross=1;matched=min(gross,l.state["accounts"][payer]["balance"]);net=gross-matched
    evidence=digest("synthetic-ui-review",["not-an-entitlement",head])
    award=dict(lot="fixture-ui-award-preview",purpose=purpose,recipient=payee,payer=payer,gross=gross,max_residual=net,evidence=evidence,
               basis="independently-justified-discretionary-TEST-award",necessity=digest("synthetic-necessity","not a claim"))
    ad=draft("award",purpose,award["lot"],evidence,gross,{"status":"unverified","no_service_or_procurement_promised":True})
    a=R.later(ad,l,award,expected_head=head,source_pins=pins)
    assert a["body"]["payload"]["action"]=="award" and a["context"]["approvals_verified"] is False
    assert a["context"]["residual_atoms"]==str(net) and a["context"]["authority_stage"]=="ordinary-quorum-required"
    assert a["native_transcript_sha256"]==sha256(L.tx_message(a["body"])).hexdigest()
    assert R.verify_exact(a,R.later(ad,l,award,expected_head=head,source_pins=pins))["match"]
    altered=deepcopy(a);altered["body"]["payload"]["input"]["gross"]+=1;refuse(lambda:R.verify_exact(a,altered))
    refuse(lambda:R.later(ad,l,{**award,"gross":2},expected_head=head,source_pins=pins))
    refuse(lambda:R.later(ad,l,award,expected_head={**head,"height":head["height"]+1},source_pins=pins))
    refuse(lambda:R.later(ad,l,{**award,"lot":prior["lot"]},expected_head=head,source_pins=pins))
    menu=[dict(id="zero",atoms=0,lower=0,upper=0)]
    if net: menu.append(dict(id="residual",atoms=net,lower=2,upper=3))
    service={k:v for k,v in award.items() if k not in ("basis","necessity")};service.update(lot="fixture-ui-service-preview",menu=menu)
    sd=draft("service",purpose,service["lot"],evidence,gross,{"source_reference":payer,
        "illustrative_matched_atoms":str(matched),"illustrative_unmatched_max_atoms":str(net)})
    s=R.later(sd,l,service,expected_head=head,source_pins=pins)
    assert s["body"]["payload"]["action"]=="reserve"
    refuse(lambda:R.later(sd,l,service,expected_head=head,source_pins={}))
    assert l.state_commitment()==before
    refuse(lambda:custody.prepare_request(l,S.KIND,inst["operator"],s["body"]["payload"],valid_for=1))
finally:history.close()
print("PASS: exact v2 native opening instrument/transcript reproduced, independently pinned H12 replay, unsigned award and service bodies, authority stage, residue and exact-packet readback, 8 adverse refusals, no state change; account-only wallet still refuses strategic kind.")

"""Independent arithmetic/readback audit of FAST TAKEOFF model; no native or real money action."""
from collections import Counter,deque
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json
import chronos_fast_transition as m

def assert_(v,label):
    if not v:raise ValueError(label)
def digest(v):return sha256(json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).hexdigest()
def p(n,d):return str(Decimal(max(n,0))*100/Decimal(d))
def usd(n):return str(Decimal(n)/100)
def audit(case):
    t=m.simulate(case); money=m.OPEN.copy();money["personal"]-=1_000_000*m.ATOM+m.SOV_MODEL_FEE;money["buyer"]+=1_000_000*m.ATOM;money["fees"]+=m.SOV_MODEL_FEE
    cum=Counter();agi=Counter();trail=deque(maxlen=12);cash=case.assumed_open_cash;ids=set();receipts=1
    prev=digest({"case":case.__dict__,"phase_params":[q.__dict__ for q in m.PHASES],"genesis":m.OPEN})
    for i,row in enumerate(t["rows"]):
        phase=0 if i<case.agi_month else 1 if i<case.asi_month else 2
        delta=row["delta"];a,b,c,d,e=(delta[n] for n in ("attempted","accepted","collected","entitled","recorded"))
        assert_(0<=e<=d<=c<=b<=a,"ownership/evidence gates")
        permitted=row["modeled_custody_available"] and row["modeled_independent_deployment_gate"]
        assert_(a==(min(row["reachable"],row["physical_lots"],row["affordable_lots"],row["token_fundable_lots"]) if permitted else 0),"binding demand/supply/funding gates")
        price=row["price_cents"];cost=delta["full_operating_cost_cents"]
        assert_(cost==min(cash,m.PHASES[phase].open_cost)+a*row["unit_cost_cents"],"upfront full cost")
        assert_(delta["gross_collected_cents"]==c*price and delta["gross_qualified_cents"]==e*price and delta["qualified_net_cents"]==e*price-cost,"recognized cash")
        reinvest=delta["reinvestment_cents"]
        assert_(0<=reinvest<=max(0,e*price-cost)*case.reinvest_bps//10000,"earned-funding bound")
        assert_(row["cash_open"]==cash,"opening cash")
        cash+=c*price-cost-reinvest; assert_(cash==row["cash_close"]>=0,"closing cash")
        cum.update(delta);assert_(dict(cum)==row["cumulative"],"cumulative arithmetic")
        if phase==1:agi.update(delta)
        assert_(agi["qualified_net_cents"]==row["agi_era_cumulative_net_cents"] and p(agi["qualified_net_cents"],m.AGI_REF)==row["agi_era_reference_percent"],"AGI stock-reference calculation")
        assert_(p(agi["qualified_net_cents"]-agi["reinvestment_cents"],m.AGI_REF)==row["agi_era_net_after_reinvestment_reference_percent"],"AGI retained net")
        if phase==2:
            net=e*price-cost;trail.append(net)
            assert_(row["asi_month_runrate_cents_per_year"]==12*net and row["asi_imf_annualized_percent"]==p(12*net,m.ASI_REF) and row["asi_worldbank_annualized_percent"]==p(12*net,m.ASI_ALT_REF),"annualized units")
            value=sum(trail) if len(trail)==12 else None
            assert_(row["asi_trailing_12_net_cents"]==value and row["asi_imf_trailing_12_percent"]==(p(value,m.ASI_REF) if value is not None else None) and row["asi_worldbank_trailing_12_percent"]==(p(value,m.ASI_ALT_REF) if value is not None else None),"trailing 12 units")
        else:assert_(row["asi_imf_annualized_percent"] is None and row["asi_trailing_12_net_cents"] is None,"era separation")
        claimid=f"{case.name}:{row['month']}:unique-cohort"
        assert_(claimid not in ids,"duplicate cohort");ids.add(claimid)
        assert_(row["claim_commitment"]==digest({"id":claimid,"scope":"hypothetical-model-cohort-only","counts":[a,b,c,d,e],"price":price,"operating_cost":cost}),"claim commitment")
        expected=None;turnover=None
        if e:
            amount=e*m.SOV_MODEL_LOT;money["buyer"]-=amount+m.SOV_MODEL_FEE;money["worker"]+=amount;money["fees"]+=m.SOV_MODEL_FEE;receipts+=1
            expected=digest({"id":claimid+":record","from":"buyer","to":"worker","atoms":amount,"fee":m.SOV_MODEL_FEE,"scope":"MODELED SOV"})
            recirc=min(amount*case.sov_turnover_bps//10000,max(0,money["worker"]-m.SOV_MODEL_FEE))
            if recirc:
                money["worker"]-=recirc+m.SOV_MODEL_FEE;money["buyer"]+=recirc;money["fees"]+=m.SOV_MODEL_FEE;receipts+=1
                turnover=digest({"id":claimid+":separate-turnover","from":"worker","to":"buyer","atoms":recirc,"fee":m.SOV_MODEL_FEE,"scope":"MODELED SOV"})
        assert_(row["modeled_payment_receipt"]==expected and row["separate_modeled_turnover_receipt"]==turnover,"modeled receipt recomputation")
        assert_(row["modeled_sov_atom_balances"]==money and sum(money.values())==10**18 and min(money.values())>=0,"modeled SOV ledger")
        q=dict(row);tip=q.pop("commitment");assert_(q["parent"]==prev and digest(q)==tip,"row chain");prev=tip
    assert_(t["tip"]==prev and t["modeled_receipts"]==receipts,"terminal and receipts")
    return {"name":case.name,"months":len(t["rows"]),"model_claims":len(ids),"model_receipts":receipts,"tip":prev,"end_agi_net_cents":agi["qualified_net_cents"],"end_agi_reference_pct":t["rows"][-1]["agi_era_reference_percent"],"end_asi_rolling_pct":t["rows"][-1]["asi_imf_trailing_12_percent"],"month_2030_12_asi_trailing_pct":t["rows"][47]["asi_imf_trailing_12_percent"],"month_2031_12_asi_trailing_pct":t["rows"][59]["asi_imf_trailing_12_percent"],"phase_assumptions":[q.__dict__ for q in m.PHASES]}
def main():
    cases=m.scenarios();r=[audit(c) for c in cases]
    core=m.CASES[0]
    same=replace(core,name="100k-same-terms",assumed_open_cash=100_000*m.USD)
    r.append(audit(same))
    original=m.PHASES
    try:
        # All other phase assumptions held fixed, cap physical growth at 1% monthly.
        m.PHASES=tuple(replace(q,physical_growth_bps=100) for q in original)
        r.append(audit(replace(core,name="1pct-physical-growth")))
        # A different lean opportunity bundle with the same intelligence dates;
        # prices/costs/build outlay 1000x smaller; fixed overhead 100000x smaller;
        # one hundred assumed pre-existing capacity cells, $100k opening cash.
        m.PHASES=tuple(replace(q,price=q.price//1000,cost=q.cost//1000,floor=q.floor//1000,open_cost=q.open_cost//100000,build_cost=q.build_cost//1000,physical_growth_bps=100) for q in original)
        r.append(audit(replace(core,name="100k-lean-1pct-growth",assumed_open_cash=100_000*m.USD)))
    finally:m.PHASES=original
    x=m.simulate(core);ag=[row for row in x["rows"] if row["phase"]=="conditional-AGI"];tot=Counter()
    for row in ag:tot.update(row["delta"])
    out={"status":"PASS","scope":"independent arithmetic and local commitments only; no economic calibration or real currency",
         "scenario_count":len(r),"monthly_rows":sum(q["months"] for q in r),"modeled_unique_claims":sum(q["model_claims"] for q in r),
         "source_sha256_expected":"1e6d2d0f18e817dd373ac507c86f5bf9a398c48c91f5970bfa6e0303c0b4a028",
         "core_AGI_months":len(ag),"core_AGI_totals":dict(tot),"core_AGI_net_to_opening_cash_multiple":str(Decimal(tot["qualified_net_cents"])/core.assumed_open_cash),
         "core_AGI_terminal_capacity":{"cells":ag[-1]["capacity_cells_close"],"deployed_lots_per_cell":ag[-1]["deployed_lots_per_cell"],"reachable":ag[-1]["reachable"],"price_cents":ag[-1]["price_cents"],"unit_cost_cents":ag[-1]["unit_cost_cents"]},
         "scenarios":r}
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()

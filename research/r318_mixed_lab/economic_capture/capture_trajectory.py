"""CHRONOS / MILLENNIUM economic capture research. No financial authority."""
from dataclasses import dataclass, replace
from hashlib import sha256
from decimal import Decimal
from collections import Counter
import json, sys

D=15*10**15*100  # US reference cents, constant reference price; not valuation
ATOM=10**9
OPEN={"frontier":500_000_000*ATOM,"security":200_000_000*ATOM,
      "ecosystem":150_000_000*ATOM,"treasury":97_800_000*ATOM,
      "personal":52_200_000*ATOM,"buyer":0,"worker":0,"fees":0}
FEE=9  # expressly illustrative model atoms, not an adopted SOV fee policy
PAY=ATOM  # illustrative modeled-SOV payment per recorded mission, not USD price
def require(ok,reason):
    if not ok: raise ValueError(reason)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def frac(cents):return str(Decimal(max(0,cents))*100/Decimal(D))
@dataclass(frozen=True)
class Case:
    name:str; seed_cash:int; capacity:int; start_demand:int; slope:int; limit:int
    price:int; variable:int; fixed:int; accepted:int; collected:int
    entitled:int; recorded:int; upgrade:int; reinvest:int; wear:int; recirculate:int
    stress:bool=False
CASES=[
 Case("low",1_000_000,20,30,10,2_000,10_000,6_000,10_000,9000,9000,10000,9000,100_000,2500,100,5000),
 Case("base",10_000_000,100,200,200,100_000,50_000,25_000,100_000,9000,9000,9500,9000,200_000,5000,100,8000),
 Case("high",100_000_000,500,1000,3000,2_000_000,100_000,30_000,1_000_000,9500,9500,9800,9500,500_000,6500,100,9500),
 Case("stress",10_000_000,100,200,200,100_000,50_000,25_000,100_000,9000,9000,9500,9000,200_000,5000,100,8000,True),
 # Conditional civilization-scale enterprise lots, NOT calibrated market forecast.
 Case("frontier",100_000_000_000,10,30,100,100_000,10_000_000_000,2_500_000_000,1_000_000_000,9500,9500,9800,9500,5_000_000_000,6500,100,9999),
 Case("frontier-stress",100_000_000_000,10,30,100,100_000,10_000_000_000,2_500_000_000,1_000_000_000,9500,9500,9800,9500,5_000_000_000,6500,100,9999,True)]
class CaptureBook:
    """Model-only unique underlying entitlement: price and counts cannot be mutated by retry."""
    def __init__(self):self.entries={}
    def record(self,scenario,year,counts,price,cost):
        require(type(year)==int and 2028<=year<=3027,"modeled claim year")
        require(len(counts)==5 and all(type(v)==int and v>=0 for v in counts),"claim cohort counts")
        attempted,accepted,collected,entitled,recorded=counts
        require(recorded<=entitled<=collected<=accepted<=attempted,"evidence gate violated")
        require(type(price)==int and price>=0 and type(cost)==int and cost>=0,"claim costs")
        identity=f"{scenario}:{year}:unique-model-service-cohort"
        require(identity not in self.entries,"duplicate underlying earning")
        claim={"id":identity,"scope":"HYPOTHETICAL ONLY","counts":list(counts),"price_cents":price,"all_costs_cents":cost,
               "gross_cents":recorded*price,"net_cents":recorded*price-cost}
        claim_hash=sha256(canon(claim)).hexdigest()
        self.entries[identity]=claim_hash
        return claim,claim_hash
def simulate(p,years=1000):
    require(type(years)==int and 0<=years<=1000,"year range")
    require(all(0<=v<=10000 for v in (p.accepted,p.collected,p.entitled,p.recorded,p.reinvest,p.wear,p.recirculate)),"invalid basis points")
    require(all(v>=0 for v in (p.seed_cash,p.capacity,p.start_demand,p.slope,p.limit,p.fixed,p.price)) and p.variable>0 and p.upgrade>0,"invalid costs")
    b=OPEN.copy(); receipts={}; book=CaptureBook();cash=p.seed_cash;cap=p.capacity;upcarry=0;cum=Counter()
    rows=[]; tip=sha256(canon({"scenario":p.__dict__,"opening":b})).hexdigest()
    def transfer(sender,to,amount,identity):
        require(identity not in receipts,"duplicate modeled receipt")
        require(amount>0 and sender!=to and b[sender]>=amount+FEE,"unfunded modeled payment")
        b[sender]-=amount+FEE;b[to]+=amount;b["fees"]+=FEE
        rec={"id":identity,"from":sender,"to":to,"atoms":amount,"fee_atoms":FEE}
        receipts[identity]=sha256(canon(rec)).hexdigest()
        require(sum(b.values())==10**18,"modeled supply")
        return receipts[identity]
    transfer("personal","buyer",1_000_000*ATOM,"assumed-personal-funding")
    for n in range(1,years+1):
        year=2027+n; cash_open=cash
        # Finite exogenous reachable demand; no fixed fraction of opportunity.
        demand=min(p.limit,p.start_demand+p.slope*n)
        a,c,e,r=p.accepted,p.collected,p.entitled,p.recorded
        if p.stress and (25<=n<=35 or 200<=n<=220):
            demand//=5;a=a//2;c=c//3;r=r//2
        # Loss of legal/settlement evidence: halt attributed recognition.
        if p.stress and 500<=n<=510:e=0
        if p.stress and 750<=n<=760:r=0
        # Upfront complete operating cash and worst-case modeled SOV funding.
        slots=max(0,(b["buyer"]-FEE)//PAY)
        affordable=max(0,(cash-p.fixed)//p.variable)
        attempted=min(demand,cap,slots,affordable)
        cost=p.fixed+attempted*p.variable if attempted else min(cash,p.fixed)
        accepted=attempted*a//10000;collected=accepted*c//10000
        entitled=collected*e//10000;recorded=entitled*r//10000
        collected_cash=collected*p.price;qualified_gross=recorded*p.price
        claim,claim_pin=book.record(p.name,year,(attempted,accepted,collected,entitled,recorded),p.price,cost)
        captured_net=claim['net_cents']  # all operation costs assigned conservatively
        cash+=collected_cash-cost
        assert cash>=0
        pay_id=None; recirc_id=None
        if recorded:
            pay_id=transfer("buyer","worker",recorded*PAY,f"{year}:accepted-collected-rights-verified")
            recycle=recorded*PAY*p.recirculate//10000
            # Separate hypothetical ordinary purchase elsewhere; not captured income.
            recycle=min(recycle,max(0,b["worker"]-FEE))
            if recycle:recirc_id=transfer("worker","buyer",recycle,f"{year}:independent-model-turnover")
        # Invest only newly qualified positive net; actual lost cash cannot be assumed available.
        # Cap spending at remaining finite buildable capacity; carry residual investment
        # to next verified unit, not another claim on captured cash.
        available=max(0,captured_net)*p.reinvest//10000
        buildable=max(0,(p.limit-cap)*p.upgrade-upcarry)
        invested=min(available,max(0,cash-p.fixed),buildable); cash-=invested
        upcarry+=invested;added,upcarry=divmod(upcarry,p.upgrade)
        lost=(cap*p.wear+9999)//10000 if cap else 0
        cap=min(p.limit,max(0,cap-lost)+added)
        cum.update({"attempted":attempted,"accepted":accepted,"collected":collected,
         "entitled":entitled,"recorded":recorded,"not_collected_validated":accepted-collected,
         "collected_cents":collected_cash,"qualified_gross_cents":qualified_gross,
         "complete_operating_cost_cents":cost,"qualified_net_cents":captured_net,
         "reinvested_cents":invested,"modeled_paid_atoms":recorded*PAY})
        require(cash==p.seed_cash+cum["collected_cents"]-cum["complete_operating_cost_cents"]-cum["reinvested_cents"],"cash reconciliation")
        require(sum(b.values())==10**18 and all(b[k]>=0 for k in b),"supply conservation")
        require(all(b[k]==OPEN[k] for k in ("frontier","security","ecosystem","treasury")),"untouched institutional allocations")
        row={"year":year,"reachable":demand,"capacity_after":cap,"attempted":attempted,
             "accepted":accepted,"collected":collected,"entitled":entitled,"recorded":recorded,
             "cost_cents":cost,"qualified_net_cents":captured_net,"reinvested_cents":invested,
             "cash_open":cash_open,"cash_close":cash,"cumulative":dict(cum),
             "annual_reference_percent":frac(captured_net),"fraction_of_reference_percent":frac(cum["qualified_net_cents"]),
             "participation_percent":str(Decimal(attempted)*100/demand) if demand else "0",
             "retention_of_qualified_gross_percent":str(Decimal(cum["qualified_net_cents"])*100/cum["qualified_gross_cents"]) if cum["qualified_gross_cents"] else None,
             "post_reinvestment_net_cash_percent":frac(cum["qualified_net_cents"]-cum["reinvested_cents"]),
             "modeled_sov_atoms":b.copy(),"payment_receipt":pay_id,"turnover_receipt":recirc_id,"claim":claim,"claim_commitment":claim_pin,"parent":tip}
        tip=sha256(canon(row)).hexdigest();row["commitment"]=tip;rows.append(row)
    return {"case":p.__dict__,"years":years,"reference_us_cents":D,"verified_real_usd_cents":0,
            "scope":"Hypothetical constant-reference aggregate comparison only. No actual SOV, USD price, valuation or settlement.",
            "modeled_supply_atoms":sum(b.values()),"modeled_receipt_count":len(receipts),"tip":tip,"rows":rows}
def tests():
    for p in CASES:
        x=simulate(p);y=simulate(p)
        require(x==y,"nondeterministic")
        prev=sha256(canon({"scenario":p.__dict__,"opening":OPEN})).hexdigest()
        for row in x["rows"]:
            q=dict(row);actual=q.pop("commitment")
            require(q["parent"]==prev and sha256(canon(q)).hexdigest()==actual,"chain linkage")
            prev=actual
            require(0<=row["recorded"]<=row["entitled"]<=row["collected"]<=row["accepted"]<=row["attempted"],"qualification gates")
            require(sum(row["modeled_sov_atoms"].values())==10**18,"fixed modeled supply")
        require(x["tip"]==prev,"terminal commitment")
    stress=simulate(next(p for p in CASES if p.name=="stress"))
    require(all(r["recorded"]==0 for r in stress["rows"] if 2527<=r["year"]<=2537 or 2777<=r["year"]<=2787),"evidence loss refuses recognition")
    zero=simulate(replace(CASES[1],accepted=0),100)
    require(all(r["recorded"]==0 for r in zero["rows"]),"failed work refusal")
    require(frac(0)=="0" and frac(D)=="100","denominator arithmetic")
    book=CaptureBook()
    book.record("model",2028,(10,9,8,7,6),100,200)
    for args in [("model",2028,(10,9,8,7,6),100,200),("model",2028,(10,9,8,7,6),900,200),("model",2029,(10,9,8,7,8),100,200)]:
        try:book.record(*args)
        except ValueError:pass
        else:raise ValueError("duplicate, mutated or unearned claim accepted")
    try:simulate(replace(CASES[0],recorded=10001),1)
    except ValueError:pass
    else:raise ValueError("accepted invalid evidence probability")
    return "PASS: deterministic replay, per-year commitments, fixed modeled supply, protected allocations, gated cohorts, duplicate/mutated/unearned claim refusals, evidence-loss and failed-work refusal, cash and reference arithmetic"
def run():
    out={"tests":tests(),"scenario_results":[]}
    for p in CASES+[replace(CASES[1],name="matched-base-no-reinvestment",reinvest=0),replace(CASES[1],name="static-capacity-comparator",reinvest=0,wear=0),replace(CASES[4],name="matched-frontier-no-reinvestment",reinvest=0)]:
        x=simulate(p)
        short=[]
        for n in (1,10,25,100,250,500,750,1000):
            r=x["rows"][n-1];short.append({"year":r["year"],"capacity":r["capacity_after"],"cumulative":r["cumulative"],"cash_cents":r["cash_close"],"ref_pct":r["fraction_of_reference_percent"],"retained_cash_pct":r["post_reinvestment_net_cash_percent"],"annual_ref_pct":r["annual_reference_percent"],"annual_participation_pct":r["participation_percent"],"cumulative_retention_pct":r["retention_of_qualified_gross_percent"]})
        out["scenario_results"].append({"name":p.name,"tip":x["tip"],"modeled_receipt_count":x["modeled_receipt_count"],"milestones":short})
    print(json.dumps(out,indent=2))
if __name__=="__main__":run()

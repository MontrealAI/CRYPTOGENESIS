"""CHRONOS fast-transition V2. Monthly hypothetical economic cohorts; no actual issuance.
Run python -B chronos_fast_transition.py (standard library only).
Reference ratios compare distinct economic units; no SOV/USD conversion.
"""
from dataclasses import dataclass,replace
from hashlib import sha256
from decimal import Decimal
from collections import Counter,deque
import json,csv,argparse

ATOM=10**9
USD=100
AGI_REF=15*10**15*USD  # cumulative hypothetical capitalized opportunity reference
ASI_REF=128*10**12*10**6*USD  # IMF Oct 2026 WEO approximate annual reference
ASI_ALT_REF=118350166039396*10**6*USD  # World Bank 2025 via FRED, annual
OPEN={"frontier":500_000_000*ATOM,"security":200_000_000*ATOM,
      "ecosystem":150_000_000*ATOM,"treasury":97_800_000*ATOM,
      "personal":52_200_000*ATOM,"buyer":0,"worker":0,"fees":0}
SOV_MODEL_FEE=9       # illustrative atoms per aggregate event, not admitted actual fee
SOV_MODEL_LOT=1000    # illustrative atom movement per recorded model lot, not USD pricing
SOURCES={
 "AGI_stock_reference":"https://github.com/MontrealAI/CRYPTOGENESIS/issues/82",
 "IMF_Oct2026_GDP":"https://www.imf.org/external/datamapper/NGDPD@WEO",
 "World_Bank_2025_GDP":"https://data.worldbank.org/indicator/NY.GDP.MKTP.CD?locations=1W",
 "World_Bank_exact_readback":"https://fred.stlouisfed.org/series/NYGDPMKTPCDWLD",
 "Flywheel_modeled_reinvestment":"https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/issues/54",
 "Flywheel_delivered_awaiting_settlement":"https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/issues/417",
 "Alpha_bounded_synthetic":"https://github.com/MontrealAI/AGI-Alpha-Agent-v0/issues/4850",
 "AI2027_timing":"https://ai-2027.com/research/timelines-forecast",
 "AI2027_takeoff":"https://ai-2027.com/research/takeoff-forecast",
 "Situational_Awareness_capability":"https://situational-awareness.ai/from-gpt-4-to-agi/",
 "Situational_Awareness_takeoff":"https://situational-awareness.ai/from-agi-to-superintelligence/",
 "Situational_Awareness_industry":"https://situational-awareness.ai/racing-to-the-trillion-dollar-cluster/"}
SOURCE_NOTE="Author-authored economic populations, prices, costs, deployment and funding assumptions are not sourced forecasts. AI 2027 separates uncertain superhuman coding timelines from conditional rapid AI R&D takeoff; Situational Awareness discusses accelerating algorithms and large industrial/energy constraints. Neither source establishes economic realization, these author-authored price/demand assumptions, or a guaranteed date."
def req(ok,why):
    if not ok:raise ValueError(why)
def wire(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def pin(v):return sha256(wire(v)).hexdigest()
def pct(n,d):return str(Decimal(max(0,n))*100/Decimal(d))
def dollars(n):return str(Decimal(n)/USD)
def month_name(n):return f"{2027+n//12:04d}-{n%12+1:02d}"
@dataclass(frozen=True)
class Phase:
    name:str; price:int; cost:int; floor:int; lot_per_cell:int; max_cells:int; max_reach:int
    open_cost:int; build_cost:int; proof_growth_bps:int; physical_growth_bps:int; learning_bps:int
    accept_bps:int; collect_bps:int; legal_bps:int; anchor_bps:int
# All values below are deliberately authored assumptions, NOT project calibration,
# not predictions, not a claim that AGI or ASI meets these parameters.
# "Lots" are homogeneous reference-dollar bundles of possible enterprise activity,
# not literal known customers, measured physical devices, or actual invoices.
PHASES=(
 Phase("pre-transition",1_000_000*USD,600_000*USD,400_000*USD,1,100_000,1_000_000,
       5_000_000*USD,2_000_000*USD,1500,1500,100,9000,8500,9800,9500),
 Phase("conditional-AGI",10_000_000*USD,3_000_000*USD,1_000_000*USD,100,1_000_000,100_000_000_000,
       10_000_000*USD,5_000_000*USD,10000,5000,600,9500,9300,9800,9500),
 Phase("conditional-ASI",100_000_000*USD,15_000_000*USD,3_000_000*USD,10000,10_000_000,100_000_000_000,
       50_000_000*USD,50_000_000*USD,15000,5000,800,9800,9600,9800,9800))
@dataclass(frozen=True)
class Case:
    name:str; agi_month:int; asi_month:int; months:int=408
    assumed_open_cash:int=1_000_000_000*USD
    initial_cells:int=100; initial_reach:int=200
    reinvest_bps:int=6500; sov_turnover_bps:int=9999
    demand_scale_bps:int=10000; physical_scale_bps:int=10000
    price_scale_bps:int=10000; cost_scale_bps:int=10000
    evidence_scale_bps:int=10000; stress:bool=False
    deployment_growth_bps:int=30000; qualification_hold_months:int=1
CASES=(Case("FAST-TAKEOFF",6,36),Case("faster-2-years",6,24),Case("few-years",12,48),
       Case("later",60,120),Case("no-transition",10**6,10**6),
       Case("few-years-stress",12,48,stress=True))
class Book:
    def __init__(self):self.b=OPEN.copy();self.ids=set()
    def event(self,id,src,dst,amount):
        req(id not in self.ids,"duplicate model event")
        req(src!=dst and type(amount)is int and amount>0 and self.b[src]>=amount+SOV_MODEL_FEE,"insufficient modeled atoms")
        self.ids.add(id);self.b[src]-=amount+SOV_MODEL_FEE;self.b[dst]+=amount;self.b["fees"]+=SOV_MODEL_FEE
        self.check();return pin({"id":id,"from":src,"to":dst,"atoms":amount,"fee":SOV_MODEL_FEE,"scope":"MODELED SOV"})
    def check(self):
        req(sum(self.b.values())==10**18 and min(self.b.values())>=0,"modeled monetary invariant")
        req(all(self.b[k]==OPEN[k] for k in ("frontier","security","ecosystem","treasury")),"protected allocations")
class Claims:
    def __init__(self):self.ids=set()
    def add(self,id,counts,price,cost):
        req(id not in self.ids,"duplicate earning identity")
        req(len(counts)==5 and all(type(v)is int and v>=0 for v in counts),"counts")
        a,b,c,d,e=counts;req(e<=d<=c<=b<=a,"unsupported attributed receipt")
        req(type(price)is int and price>=0 and type(cost)is int and cost>=0,"amount")
        self.ids.add(id)
        return pin({"id":id,"scope":"hypothetical-model-cohort-only","counts":counts,"price":price,"operating_cost":cost})
def simulate(case):
    req(0<=case.agi_month<=case.asi_month and 1<=case.months<=12000,"phase or horizon")
    req(all(0<=n<=10000 for n in (case.reinvest_bps,case.sov_turnover_bps,case.evidence_scale_bps)),"basis points")
    req(all(n>0 for n in (case.assumed_open_cash,case.initial_cells,case.initial_reach,case.demand_scale_bps,
        case.physical_scale_bps,case.price_scale_bps,case.cost_scale_bps)),"invalid assumptions")
    req(0<=case.deployment_growth_bps<=100000 and 0<=case.qualification_hold_months<=24,"deployment assumptions")
    book=Book();claims=Claims()
    book.event("assumed-model-personal-funding","personal","buyer",1_000_000*ATOM)
    cash=case.assumed_open_cash;cells=case.initial_cells;reach=case.initial_reach
    stage=-1;unitcost=0;cap_progress=0;prev_valid=False;deployed_productivity=1;phase_start=0
    cum=Counter();agi=Counter();asi_months=deque(maxlen=12);rows=[]
    tip=pin({"case":case.__dict__,"phase_params":[p.__dict__ for p in PHASES],"genesis":OPEN})
    for m in range(case.months):
        t=0 if m<case.agi_month else 1 if m<case.asi_month else 2
        phase=PHASES[t];date=month_name(m)
        # A date changes conditional capability scope only; it does not mint funds
        # or create physical capacity, customers, demand, rights, or legal authority.
        price=phase.price*case.price_scale_bps//10000
        floor=phase.floor*case.cost_scale_bps//10000
        if t!=stage:
            stage=t;phase_start=m;unitcost=phase.cost*case.cost_scale_bps//10000;cap_progress=0  # conservative: no assumed transfer of partial construction across distinct eras
            asi_months.clear()
        elif prev_valid:
            unitcost=max(floor,unitcost*(10000-phase.learning_bps)//10000)
        req(unitcost>0,"positive marginal cost")
        if prev_valid and m>phase_start:
            deployed_productivity=min(phase.lot_per_cell,deployed_productivity+max(1,deployed_productivity*case.deployment_growth_bps//10000))
        qualified_deployment=(t==0 or m-phase_start>=case.qualification_hold_months)
        # Expand reach only after previously qualified positive net activity.
        max_reach=phase.max_reach*case.demand_scale_bps//10000
        maxcells=phase.max_cells*case.physical_scale_bps//10000
        if prev_valid:reach=min(max_reach,reach+max(1,reach*phase.proof_growth_bps//10000))
        reached=min(reach,max_reach);available_cells=min(cells,maxcells)
        a,c,e,r=phase.accept_bps,phase.collect_bps,phase.legal_bps,phase.anchor_bps*case.evidence_scale_bps//10000
        custody=True
        if case.stress:
            # Stipulated interruptions relative to phase timing; no date predictions.
            if case.agi_month+4<=m<case.agi_month+10 or case.asi_month+6<=m<case.asi_month+18:
                reached//=5;available_cells//=3;c//=2
            if case.asi_month+20<=m<case.asi_month+25: custody=False
            if case.asi_month+36<=m<case.asi_month+48:r=0
        opening=cash
        # Full upfront liability, including unsuccessful work; no unfunded operations.
        affordable=max(0,(cash-phase.open_cost)//unitcost)
        token_capacity=max(0,(book.b["buyer"]-SOV_MODEL_FEE)//SOV_MODEL_LOT)
        physical=available_cells*deployed_productivity
        attempted=min(reached,physical,affordable,token_capacity) if custody and qualified_deployment else 0
        # Existing operating overhead continues even when custody or demand holds work.
        cost=min(cash,phase.open_cost)+attempted*unitcost
        accepted=attempted*a//10000;collected=accepted*c//10000
        entitled=collected*e//10000;recorded=entitled*r//10000
        collectedcash=collected*price;eligiblegross=recorded*price
        net=eligiblegross-cost;cash+=collectedcash-cost
        req(cash>=0,"cash cannot go negative")
        claimid=f"{case.name}:{date}:unique-cohort"
        claim=claims.add(claimid,(attempted,accepted,collected,entitled,recorded),price,cost)
        receipt=None;turnover=None
        if recorded:
            amount=recorded*SOV_MODEL_LOT
            receipt=book.event(claimid+":record","buyer","worker",amount)
            recycled=min(amount*case.sov_turnover_bps//10000,max(0,book.b["worker"]-SOV_MODEL_FEE))
            if recycled:turnover=book.event(claimid+":separate-turnover","worker","buyer",recycled)
        # Reinvented capacity only through new qualified earnings and affordable
        # physical deployment; prior chain commitment, not a forced growth curve.
        ceiling=min(max(0,maxcells-cells),max(1,cells*phase.physical_growth_bps//10000))
        remaining_budget=max(0,ceiling*phase.build_cost-cap_progress)
        invest=min(max(0,net)*case.reinvest_bps//10000,max(0,cash-phase.open_cost),remaining_budget)
        cash-=invest;cap_progress+=invest;add,cap_progress=divmod(cap_progress,phase.build_cost)
        req(add<=ceiling,"physical deployment ceiling")
        cells+=add
        prev_valid=recorded>0 and net>0 and custody
        delta={"attempted":attempted,"accepted":accepted,"collected":collected,"entitled":entitled,"recorded":recorded,
               "gross_collected_cents":collectedcash,"gross_qualified_cents":eligiblegross,
               "full_operating_cost_cents":cost,"qualified_net_cents":net,"reinvestment_cents":invest}
        cum.update(delta)
        if t==1:agi.update(delta)
        if t==2:asi_months.append(net)
        if t!=2:annualized=None;trailing=None
        else:
            annualized=net*12  # contemporaneous modeled run rate, not annual actual
            trailing=sum(asi_months) if len(asi_months)==12 else None
        book.check()
        req(cash==case.assumed_open_cash+cum["gross_collected_cents"]-cum["full_operating_cost_cents"]-cum["reinvestment_cents"],"operating cash reconciliation")
        req(cum["qualified_net_cents"]==cum["gross_qualified_cents"]-cum["full_operating_cost_cents"],"no double-counted proceeds")
        row={"month":date,"phase":phase.name,"precondition_scope":"scenario hypothesis, no actual AGI/ASI qualification",
             "reachable":reached,"physical_lots":physical,"affordable_lots":affordable,"token_fundable_lots":token_capacity,
             "modeled_custody_available":custody,"modeled_independent_deployment_gate":qualified_deployment,
             "conditional_capability_lots_per_cell":phase.lot_per_cell,"deployed_lots_per_cell":deployed_productivity,"capacity_cells_close":cells,"price_cents":price,"unit_cost_cents":unitcost,
             "cash_open":opening,"cash_close":cash,"delta":delta,"cumulative":dict(cum),
             "agi_era_cumulative_net_cents":agi["qualified_net_cents"],
             "agi_era_reference_percent":pct(agi["qualified_net_cents"],AGI_REF),
             "agi_era_net_after_reinvestment_reference_percent":pct(agi["qualified_net_cents"]-agi["reinvestment_cents"],AGI_REF),
             "asi_month_runrate_cents_per_year":annualized,
             "asi_imf_annualized_percent":None if annualized is None else pct(annualized,ASI_REF),
             "asi_worldbank_annualized_percent":None if annualized is None else pct(annualized,ASI_ALT_REF),
             "asi_trailing_12_net_cents":trailing,
             "asi_imf_trailing_12_percent":None if trailing is None else pct(trailing,ASI_REF),
             "asi_worldbank_trailing_12_percent":None if trailing is None else pct(trailing,ASI_ALT_REF),
             "participation_percent":pct(attempted,reached) if reached else "0",
             "retention_percent":str(Decimal(net)*100/eligiblegross) if eligiblegross else None,
             "modeled_sov_atom_balances":book.b.copy(),"claim_commitment":claim,
             "modeled_payment_receipt":receipt,"separate_modeled_turnover_receipt":turnover,"parent":tip}
        tip=pin(row);row["commitment"]=tip;rows.append(row)
    return {"case":case.__dict__,"phase_assumptions":[p.__dict__ for p in PHASES],"sources":SOURCES,"tip":tip,
            "references_cents":{"agi_constant_stock":AGI_REF,"asi_imf_annual":ASI_REF,"asi_worldbank_annual":ASI_ALT_REF},
            "actual_expenditure":0,"actual_currency_activation":False,"scope":"all model flows are hypothetical, not actual money, prices, issuance or forecasts",
            "modeled_sov_supply_atoms":sum(book.b.values()),"modeled_receipts":len(book.ids),"rows":rows}
def tests():
    req(AGI_REF==1_500_000_000_000_000_000 and ASI_REF==12_800_000_000_000_000_000_000,"reference units")
    req(ASI_ALT_REF==11_835_016_603_939_600_000_000,"alternative annual reference")
    for c in CASES:
        x=simulate(c);req(x==simulate(c),"deterministic replay")
        parent=pin({"case":c.__dict__,"phase_params":[p.__dict__ for p in PHASES],"genesis":OPEN})
        seen=set();agifreeze=None
        for i,row in enumerate(x["rows"]):
            rr=dict(row);got=rr.pop("commitment")
            req(rr["parent"]==parent and pin(rr)==got,"receipt chain")
            parent=got
            req(row["claim_commitment"] not in seen,"duplicate claim");seen.add(row["claim_commitment"])
            a,b,c0,d,e=[row["delta"][n] for n in ("attempted","accepted","collected","entitled","recorded")]
            req(e<=d<=c0<=b<=a,"evidence gates")
            req(sum(row["modeled_sov_atom_balances"].values())==10**18,"conservation")
            if row["phase"]!="conditional-ASI":req(row["asi_imf_annualized_percent"] is None,"annual reference must remain separate")
            else:
                frozen=row["agi_era_cumulative_net_cents"]
                if agifreeze is None:agifreeze=frozen
                req(frozen==agifreeze,"AGI period not frozen")
                req(row["asi_month_runrate_cents_per_year"]==row["delta"]["qualified_net_cents"]*12,"annualized arithmetic")
                if i<c.asi_month+11:req(row["asi_trailing_12_net_cents"] is None,"partial year masquerading as trailing year")
            if not row["modeled_custody_available"] or not row["modeled_independent_deployment_gate"]:req(a==0 and e==0,"custody or deployment gate must abstain")
            req(row["deployed_lots_per_cell"]<=row["conditional_capability_lots_per_cell"],"deployed exceeds capability")
        req(parent==x["tip"],"terminal")
    c=replace(CASES[0],name="failed-evidence",months=120,evidence_scale_bps=0)
    x=simulate(c);req(all(r["delta"]["recorded"]==0 and r["delta"]["reinvestment_cents"]==0 for r in x["rows"]),"failed evidence or spend")
    cl=Claims();cl.add("a",(4,3,2,2,1),100,20)
    for args in [("a",(4,3,2,2,1),100,20),("a",(4,3,2,2,1),1000,20),("b",(4,3,2,2,3),100,20)]:
        try:cl.add(*args)
        except ValueError:pass
        else:raise ValueError("duplicate or unearned claim")
    bk=Book();bk.event("a","personal","buyer",1)
    try:bk.event("a","personal","buyer",1)
    except ValueError:pass
    else:raise ValueError("duplicate modeled money event")
    return "PASS: units, monthly deterministic commitments, exact 1B supply, protected allocations, no duplicate/unearned claims, cash, separation of stock-reference and annualized flows, custody and evidence loss"
def required_conditions():
    # Pure hurdle arithmetic: constant annual output reference and AGI stock-like reference are not interchangeable.
    return {"agi_reference_monthly_net_hurdles_cents":[{"months":n,"share_percent":s,"required_monthly_net_cents":(AGI_REF*s//100+n-1)//n} for n in (24,36,60) for s in (1,10,100)],
            "asi_reference_annual_net_hurdles_cents":[{"share_percent":s,"annual_net_cents":ASI_REF*s//100} for s in (1,10,100)]}
def scenarios():
    base=CASES[0]
    return list(CASES)+[replace(base,name="ten-percent-reach",demand_scale_bps=1000),replace(base,name="ten-percent-physical",physical_scale_bps=1000),replace(base,name="half-eligible-receipts",evidence_scale_bps=5000),replace(base,name="double-cost",cost_scale_bps=20000),replace(base,name="no-reinvestment",reinvest_bps=0),replace(base,name="low-turnover",sov_turnover_bps=0),replace(base,name="slow-safe-deployment",deployment_growth_bps=2500,qualification_hold_months=6)]
def report():
    S=[]
    for c in scenarios():
        x=simulate(c);ids={0,2,5,11,23,35,47,59,71,95,119,155,203,len(x["rows"])-1,c.agi_month,c.asi_month,c.asi_month+11}
        S.append({"case":c.__dict__,"tip":x["tip"],"modeled_receipts":x["modeled_receipts"],"milestones":[r for i,r in enumerate(x["rows"]) if i in ids]})
    return {"tests":tests(),"source_note":SOURCE_NOTE,"sources":SOURCES,"hurdles":required_conditions(),"phase_assumptions":[p.__dict__ for p in PHASES],"scenarios":S}
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--annual-data",action="store_true")
    args=parser.parse_args()
    if args.annual_data:
        w=csv.writer(__import__("sys").stdout);w.writerow(["scenario/scenario","month/mois","phase/phase","reachable/accessibles","attempted/entreprises","recorded/inscrites","net_USD_month/value_nette_mensuelle_USD","AGI_cumulative_reference_pct/pct_AGI_cumule","ASI_annualized_IMF_pct/pct_ASI_annualise_FMI","ASI_rolling_IMF_pct/pct_ASI_12_mois_FMI","ASI_rolling_WB_pct/pct_ASI_12_mois_BM","participation_pct/participation_pct","retention_pct/retention_pct","modeled_supply_atoms/offre_modelee_atomes","commitment/engagement"])
        for c in scenarios():
            for r in simulate(c)["rows"]:
                w.writerow([c.name,r["month"],r["phase"],r["reachable"],r["delta"]["attempted"],r["delta"]["recorded"],dollars(r["delta"]["qualified_net_cents"]),r["agi_era_reference_percent"],r["asi_imf_annualized_percent"],r["asi_imf_trailing_12_percent"],r["asi_worldbank_trailing_12_percent"],r["participation_percent"],r["retention_percent"],sum(r["modeled_sov_atom_balances"].values()),r["commitment"]])
    else:print(json.dumps(report(),indent=2))
if __name__=="__main__": main()

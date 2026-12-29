"""One disposable R3.11 history. All signing roles are ephemeral test fixtures."""
import json
from copy import deepcopy
from functools import partial
from pathlib import Path
import sys
from zipfile import ZipFile
from cryptogenesis import codec, ledger as L
import aur_run as previous
from aur_run import G, R, ALL, check, read
import rise as X
from rise import commitment, work


def summary(chain):
    s = chain.state
    r, a, b = s["rise"], s["aur"], s["a27"]
    money = {k:v["balance"] for k,v in s["accounts"].items()}
    check(money == dict(human=76, agent=114, provider=27, reserve=83), "funds")
    check(not r["grant"] and not r["claim"] and len(r["rounds"]) == 2 and len(r["adverse"]) == 1,
          "delivery and adverse evidence")
    check(X.reserved(r) == (0,0) and r["stopped"] == "material change" and r["study"] and r["available"] == sum(v["net"] for v in r["rounds"]) == 10
          and r["comparison"] == work.comparison(), "final checks")
    check(r["rounds"][0]["net"] == r["rounds"][1]["reused"] == 5, "reinvestment")
    check(b["mode"] == "G" and b["due"] == 0 and b["remaining"] == 3 and len(b["seats"]) == 5
          and a["missions"]["horizon"] == "gov-1" and not s["a28"]["dispute"], "rights and roles")
    return dict(tip=chain.tip,height=chain.height,balances=money,**X.F.status(b),
                undertaking=commitment(r), receipts=[v["receipt"] for v in r["rounds"]])


def continue_trial(ledger, decision, seal, refuse, pay, assign, sign):
    actors = sorted(X.APPROVALS)+G[1:]+R

    def current():
        return ledger().state["rise"]

    def step(action, roles, **values):
        r = current()
        data = dict(version=r["version"],generation=len(r["rounds"])+1,**values)
        return decision("rise-"+action,data,roles)

    def open_work():
        return X.mandate(ledger().state,ledger().height+48)

    def reservation(pair):
        check(X.reserved(current()) == pair, "conditional funding")

    def transfer(amount):
        body = ledger().transaction("transfer","human",dict(to="agent",amount=amount))
        return L.envelope(body,sign("human",L.tx_message(body)))

    def submit(alter=False):
        r = current()
        record = work.propose(ledger().chain_id,len(r["rounds"])+1,X.prior(r))
        if alter:
            record["loss"] += 1
        return step("submit",["agent"],proposal=record)

    def review(action, roles):
        return step(action,roles,evidence=commitment(current()["submission"]))

    def settle():
        return step("settle",["admitter"],claim=commitment(current()["claim"]))

    for field, value in (("votes",1),("compensation",1),("powers","appoint"),("asset","owner"),
                         ("custody","provider"),("veto",True),("ratify",True)):
        refuse("title implies "+field,decision("rise-advice",dict(X.ADVICE,**{field:value}),["agent"]),
               "advisory scope")
    seal(decision("rise-advice",X.ADVICE,["agent"]))
    plan = open_work()
    for field,change in [("route","A"),("demand","none"),("duties","weekly"),("approvals",8),("source",X.A.PACKAGE),("tools",["spend"]),
                         ("independent","agent"),("ownership","worker"),("lead","title")]:
        refuse("wrong "+field,decision("rise-open",dict(plan,**{field:change}),actors),"scope")
    for name in ("human","agent","provider","admitter","founder","review1","gov-3"):
        refuse("absent "+name,decision("rise-open",plan,[n for n in actors if n!=name]),
               "quorum" if name in ("review1","gov-3") else "capacity")
    refuse("inventor self review",decision("rise-open",plan,actors+["gov-1"]),"recused")
    refuse("office name as assent",decision("rise-open",plan,["agent"]),"capacity")
    for key in ("adopt","amend","ratify","activate-sov","extra-vote","eight-required","real-independence",
                "unbounded","universal-access"):
        refuse("unadmitted "+key,decision(key,{},[]),"outside disposable TEST")
    for key in ("issue","assume-adoption","award-forecast","guaranteed-return","stellar-capacity",
                "superintelligence","operational-field-claim","permanent-funding"):
        refuse("unadmitted "+key,decision(key,{},[]),"outside disposable TEST")
    seal(decision("rise-open",plan,actors))
    reservation((19,4))
    refuse("unilateral Governor suspension",step("release",["gov-2"]),"no stop")
    seal(step("release",["human"]))
    reservation((0,0))
    refuse("revoked work",submit(),"no available")
    seal(decision("rise-open",open_work(),actors))
    seal(assign(1,""))
    reservation((0,0))
    refuse("lead retired",submit(),"no available")
    seal(assign(1,"plenum"))
    seal(decision("rise-open",open_work(),actors))
    refuse("spend held fee",transfer(80),"reserved obligations")
    # Existing unrelated advice is not a dependency of the signed job.
    seal(assign(4,"axiom"))
    reservation((19,4))
    seal(assign(4,"axiom concord"))
    reservation((19,4))
    seal(submit(alter=True))
    refuse("incorrect objective",review("accept",R),"evidence failed")
    seal(review("refuse",["review4"]),restart=True)
    refuse("ignore dissent",review("accept",R),"approval withheld")
    refuse("conflicted appeal",review("appeal",["agent","review4"]+R[:2]),"disinterested")
    dispute = dict(office="watch1",finding="unverified-schedule")
    seal(decision("contest",dispute,["holder"]))
    refuse("under independent challenge",review("appeal",["agent"]+R),"no available")
    seal(pay("human","agent",1))
    resolution = dict(dispute,decision="corrected")
    refuse("resolution without quorum",decision("resolve",resolution,G[2:]+R),"Governor quorum")
    refuse("conflicted resolution",decision("resolve",resolution,ALL),"inventor recused")
    seal(decision("resolve",resolution,G[1:]+R))
    seal(review("appeal",["agent"]+R))
    for n in (1,2):
        proposed = submit()
        bad = deepcopy(proposed["body"]["data"])
        bad["proposal"]["scope"] = "external action"
        refuse("expanded agent scope "+str(n),decision("rise-submit",bad,["agent"]),"scope")
        seal(proposed)
        refuse("duplicate submission "+str(n),submit(),"occupied")
        refuse("self award "+str(n),review("accept",["agent"]),"capacity")
        refuse("mission replaces independent reviewer "+str(n),review("accept",R[:2]+["gov-3"]),"capacity")
        refuse("stale evidence "+str(n),step("accept",R,evidence="previous"),"stale evidence")
        refuse("unfounded refusal "+str(n),review("refuse",["review4"]),"unsubstantiated")
        seal(review("accept",R),restart=(n==2))
        refuse("wrong payee "+str(n),step("settle",["admitter"],
                claim=commitment(current()["claim"]),beneficiary="agent"),"matching claim")
        if n == 1:
            # Accrued amounts and the conditional second order survive advisory changes.
            before = current()["claim"]
            seal(assign(3,"aeon praxis"))
            check(current()["claim"] == before,"claim lost")
        else:
            before = current()["claim"]
            seal(assign(1,""))
            check(not current()["grant"] and current()["claim"]==before,"material retirement lost claim")
            reservation((10,5))
            refuse("withdraw accrued fees",transfer(80),"reserved obligations")
            refuse("erase debt",step("release",["human"]),"inactive grant")
            seal(assign(1,"plenum"))
        receipt = settle()
        seal(receipt)
        refuse("duplicate receipt "+str(n),receipt,"stale")
        if n == 1:
            reservation((10,0))
            earned = commitment(current()["rounds"][0])
            refuse("automatic reinvestment",submit(),"no available")
            refuse("exceed first net",step("invest",["provider"],amount=6,earned=earned),"no available")
            seal(step("invest",["provider"],amount=5,earned=earned))
        reservation((10,5) if n==1 else (0,0))
    refuse("unauthorized third job",step("submit",["agent"],proposal={}),"no available")
    study = X.causal.study(ledger().chain_id,*[v["proposal"] for v in current()["rounds"]])
    finding = dict(study=study,disposition="retain evidence, retire trial",award=0,external_value=0)
    for key,value in (("award",1),("external_value",1),("disposition","accelerate")):
        refuse("unsupported "+key,step("study",["provider"]+R,**dict(finding,**{key:value})),"unsupported")
    seal(step("study",["provider"]+R,**finding))
    refuse("duplicate gain",step("study",["provider"]+R,**finding),"closed")
    comparison = work.comparison()
    refuse("unnecessary bureau",step("compare",ALL+["admitter"],route="B",
           study=dict(comparison,recommendation="distinct")),"protection")
    refuse("AI changes its mandate",step("compare",["agent"],route="B",study=comparison),"capacity")
    refuse("beneficiary votes on combination",step("compare",ALL+["admitter"],route="B",
           study=comparison),"interested holder")
    seal(step("compare",G[1:]+R+["admitter"],route="B",study=comparison))
    check(comparison["recommendation"] == "combined","comparison winner")
    seal(assign(0,"horizon noesis"))
    return summary(ledger())


def inspect(chain):
    return summary(chain), chain.state["rise"]


def main(mode, wheel, root):
    check(X.sha256(wheel.read_bytes()).hexdigest() == X.WHEEL,"wrong installed build")
    site = Path(X.E.__file__).resolve().parents[1]
    with ZipFile(wheel) as z:
        for name in z.namelist():
            check((site/name).read_bytes() == z.read(name),"installed "+name)
    manifest = X.manifest()
    for name,digest in manifest["modules"].items():
        check(X.sha256((site/name).read_bytes()).hexdigest()==digest,"module "+name)
    build = commitment(manifest)
    if mode == "run":
        (root.parent/"companion.json").write_bytes(codec.canonical(manifest))
        return previous.run(root,build,X.Ascent,partial(previous.extend,continuation=continue_trial))
    check(mode == "replay","command")
    trust = read(root/"trust")
    check(read(root.parent/"companion.json")==manifest and trust["build"]==build,"profile")
    observed = json.loads((root.parent/"run.json").read_text())["observation"]
    (result, ascent),history,decisions = previous.cold(root,trust,observed["result"]["height"],X.Ascent,inspect)
    check(result==observed["result"],"replay")
    timing = root.parent/"timing.json"
    if not timing.exists():
        timing.write_text(json.dumps(work.timing(trust["origin"]),indent=2))
    ascent.update(timing=json.loads(timing.read_text()), adverse=[x["reason"] for x in ascent["adverse"]])
    causal_time = root.parent/"causal-timing.json"
    if not causal_time.exists():
        causal_time.write_text(json.dumps(X.causal.timing(trust["origin"],
            *[v["proposal"] for v in ascent["rounds"]]),indent=2))
    ascent["causal_timing"] = json.loads(causal_time.read_text())
    viewer = dict(advisory=ascent["advice"],history=history,decisions=decisions,refusals=observed["refusals"],origin=trust["origin"],
                  tip=result["tip"],build=build,source=X.BASE,proposal=X.A.REFERENCE,
                  solar=X.A.aur_cases.solar(),governance=X.A.aur_cases.governance(),ascent=ascent,
                  design=json.loads((root.parent/"design.json").read_text()),scopes=json.loads((root.parent/"scopes.json").read_text()))
    (root.parent/"viewer.json").write_text(json.dumps(viewer,indent=2))
    return result


if __name__=="__main__":
    print(json.dumps(dict(observation=main(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))),indent=2))

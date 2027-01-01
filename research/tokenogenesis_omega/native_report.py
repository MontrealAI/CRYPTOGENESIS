"""Independent arithmetic, fresh R6 replay and exact readback of acquired public histories."""
from pathlib import Path
from hashlib import sha256
from itertools import product
import json
import subprocess
import sys
from native_trial import FEE, SOURCE, RUNS, funding, need, produce, verify
from research.service_cash.coverage import review
from qualification.tokenogenesis import evolution_native as r6
from cryptogenesis import wallet


def screen(reviewer, supporter, *, consent=False, reserved=0, unrelated=False):
    """Prospective only. No order, no control of another account, no dependence on verdict content."""
    quote = funding("advance", reviewer, supporter, consent=consent, held=reserved)
    if quote["decision"] == "HOLD" or (quote["helper_debit"] and unrelated is not True):
        return {"decision":"HOLD", "committed":0}
    return {**quote,"committed":0}


def exhaustive():
    count = augmented = baseline = conditional = 0
    for r,h,held,consent,independent in product(range(16),range(19),range(4),(False,True),(False,True)):
        cash = max(0,h-held) if independent and consent else 0
        # Independent integer transfer and sponsored-action enumeration.
        amounts = [x for x in range(cash+1) if r+x>=12 and (not x or x+3<=cash)]
        options = [n for n in range(5) if r>=3*(4-n) and 3*n<=cash]
        quote = screen(r,h,consent=consent,reserved=held,unrelated=independent)
        other = funding("cosign",r,h,consent=consent and independent,held=held)
        need(quote["committed"]==0 and (quote["decision"]=="COVERED_ONLY")==bool(amounts),"transfer coverage")
        need((other["decision"]=="COVERED_ONLY")==bool(options),"conditional coverage")
        if amounts:
            need(quote["helper_debit"]==(min(amounts)+3 if min(amounts) else 0) and
                 not quote["verdict_dependent"],"minimum prepayment")
        if options:
            need(other["helper_debit"]==min(options)*3,"minimum sponsored fees")
        count += 1
        baseline += r>=12
        augmented += bool(amounts)
        conditional += bool(options)
    return dict(cases=count, self_only=baseline, upfront_including_self=augmented,
                cosign_including_self=conditional,
                short_support=screen(2,12,consent=True,unrelated=True),
                adequate_support=screen(2,13,consent=True,unrelated=True),
                one_reserved=screen(2,13,consent=True,unrelated=True,reserved=1),
                no_consent=screen(2,13,unrelated=True), no_independence=screen(2,13,consent=True))


def summarize_r6(root):
    pin=wallet.read_json(root/"pin.json")
    record=wallet.read_json(root/"evolution.json")
    coverage=review(root,pin)
    jobs=record["job_records"]
    checks=[(jobs[name]["status"],jobs[name]["amount"]) for name in (r6.OLD_JOB,r6.NEW_JOB,r6.REFUND_JOB)]
    need(checks==[("settled",55),("settled",65),("refunded",25)] and record["source"]==SOURCE and
         record["financial_activation"] is False and record["validator_identities"]==4 and
         record["finality_quorum"]==3 and len(record["steps"])==37 and
         all(sum(step["balances"].values())+step["escrow"]==700 for step in record["steps"]),"R6 R3 control")
    need((coverage["gross"],coverage["worker_net"],sum(coverage["fees"].values()))==(207,183,60) and
         coverage["observations"]["repeat"]["deficits"]=={"service-payer":26, "service-reviewer":10},"R6 economics")
    return dict(height=37,supply=700,gross=207,worker_net=183,fees=60,escrow=0,legacy_paid=55,
                recovery_paid=65,expired_refund=25,activated_fixture_height=record["activation"]["height"],
                pin_sha256=sha256((root/"pin.json").read_bytes()).hexdigest(), keyless=True,
                repeat=coverage["observations"]["repeat"],receipt=pin)


def main():
    mode,path=sys.argv[1],Path(sys.argv[2])
    need(mode in ("run","verify"),"choose run or verify")
    need(subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==SOURCE, "must run from source")
    need(not subprocess.check_output(["git","status","--porcelain","--untracked-files=all","--",
                "cryptogenesis","sovereign_compute","qualification","research/service_cash"]).strip(), "dirty inputs")
    plan_hash=sha256(Path(__file__).with_name("native-plan.md").read_bytes()).hexdigest()
    need(plan_hash=="865ae2d40a6c059eb1a704142b4f114297b387cf2317dd8d0dc99bd16a9ff5a6","changed trial plan")
    if mode=="run":
        path.mkdir()
        pin=r6.create(path/"r6", SOURCE,stress=True)
        wallet.write_json(path/"r6"/"pin.json",pin)
        for case in RUNS:
            produce(path/case,case)
    result={"source":SOURCE, "plan_sha256":plan_hash, "authority":"NONE", "grid":exhaustive(),
            "ordinary":[verify(path/case,case) for case in RUNS], "r6":summarize_r6(path/"r6")}
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main()

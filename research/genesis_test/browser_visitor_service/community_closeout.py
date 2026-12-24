"""Observe actual EC2 shutdown and original firewall after scheduled fallback.
Remove only the matching expired jobs after a successful readback.
"""
import json,time,os
from pathlib import Path
from secrets import token_hex
from fresh_h45_cloud import collect,digest,need,public_status
from community_protections import backups,specification
from fresh_h45_schedule import request

def closeout(aws,path,expected):
    plan=json.loads((path/"active.json").read_bytes())
    need(digest(plan)==expected)
    cfg,spec=plan["cloud"],plan["controls"]
    need(spec==specification(cfg,plan["run"],plan["role"],plan["stop"],plan["rule_ids"]))
    jobs=[request(spec,row) for row in [spec["stop"],*spec["cleanup"]]]+backups(cfg,spec,False)
    names={j["Name"]:j for j in jobs}
    need(len(names)==7 and set(names)==set(cfg["schedules"]))
    def read(config):
        before=int(time.time())
        nonce=token_hex(32)
        observed=collect(aws,config,digest(config),nonce)
        states=public_status(observed,config,digest(config),nonce,before,int(time.time()))
        return observed,set(states.values())=={"stopped"} and digest(observed["rules"])==plan["baseline_pin"]
    # The live session is never extended. Allow provider transitions to complete.
    while time.time()<plan["stop"]+125:time.sleep(min(30,max(0,plan["stop"]+125-time.time())))
    review=dict(cfg,expires=int(time.time())+1200)
    while True:
        raw,clean=read(review)
        if clean:break
        if time.time()>=plan["stop"]+600:raise ValueError("STOP or firewall restoration unconfirmed")
        time.sleep(10)
    scheduler=aws.client("scheduler",region_name="us-east-2")
    for row in raw["schedules"]:
        need(all(row.get(k)==v for k,v in names[row["Name"]].items()))
    with (path/"stopped.json").open("x") as f:
        json.dump(raw,f,sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    for name,wanted in names.items():
        ref=dict(GroupName=spec["group"],Name=name)
        row=scheduler.get_schedule(**ref)
        need(all(row.get(k)==v for k,v in wanted.items()))
        scheduler.delete_schedule(**ref)
    end,clean=read(dict(review,schedules=[]))
    need(clean and not end["schedules"])
    with (path/"closeout.json").open("x") as f:
        json.dump(dict(plan=expected,stopped=5,baseline=plan["baseline_pin"],remaining=0,
                       observed=end["observed_at"],evidence=digest(end)),f,sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    print("VERIFIED | 5 stopped | original firewall | schedule group empty",flush=True)

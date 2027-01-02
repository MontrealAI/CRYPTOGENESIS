"""Verify only public-safe aggregate claims; not a ledger-signature verifier."""
import argparse,collections,csv,hashlib,io,itertools,json
from pathlib import Path

FILES={"README.md","README.fr.md","cases.csv","summary.json","joint_public.py","verify.py","joint-fresh.json"}
JOINT={"loss","returned","joint_receipt_atoms","joint_receipt_height","joint_earned_height","joint_paid_height",
       "joint_input","joint_prefix","joint_refusals","physical","custody"}

def require(ok,label):
    if not ok: raise ValueError(label)

def verify_payload(files,fresh=None):
    require(set(files)==FILES|{"SHA256SUMS"},"unexpected public inventory")
    manifest={}
    for line in files["SHA256SUMS"].decode("ascii").splitlines():
        dig,name=line.split("  ",1)
        require(name not in manifest and name in FILES,"manifest path")
        manifest[name]=dig
    require(manifest=={k:hashlib.sha256(files[k]).hexdigest() for k in FILES},"manifest digest")
    summary=json.loads(files["summary.json"])
    rows=list(csv.DictReader(io.StringIO(files["cases.csv"].decode("utf-8"))))
    cases=["".join(t) for t in itertools.combinations("1234567",3)]
    require([r["loss"] for r in rows]==cases,"all 35 loss triples once, in canonical order")
    returns=collections.Counter(r["returned"] for r in rows)
    require(returns=={"V"+i:5 for i in "1234567"},"every original seat exercised five times")
    expected=[]
    for row in rows:
        loss=row["loss"]; v=row["returned"]
        require(v[1:] in loss and v[0]=="V","only original lost seat restored")
        require(row["local_crash"]=="PASS" and row["physical"]==row["custody"]=="HOLD","scope")
        require(int(row["due_before_atoms"])==3000000001 and int(row["due_after_atoms"])==0,"earned obligation settlement")
        require(int(row["founder_TEST_atoms"])==52_200_000*10**9,"Founder fixture balance")
        require(int(row["journal_events"]) in (6,8,10),"journal event count")
        require(int(row["local_ceremony_views"])==8 and int(row["local_ceremony_boot_tags"])==1,"local ceremony")
        xs=list(map(int,loss)); prefix=list(itertools.accumulate(xs))
        require(row["joint_input"]=="|".join(map(str,xs)) and row["joint_prefix"]=="|".join(map(str,prefix)),"capability arithmetic")
        expected.append(dict(loss=loss,returned=v,joint_input=xs,joint_prefix=prefix,
                             joint_earned_height=2,joint_paid_height=3,joint_receipt_height=4,
                             joint_receipt_atoms=2300,joint_refusals=9,physical="HOLD",custody="HOLD"))
        for k in ("joint_earned_height","joint_paid_height","joint_receipt_height","joint_receipt_atoms","joint_refusals"):
            require(int(row[k])==expected[-1][k],k)
    report=summary["original_records"]
    require(report["crash_histories"]==report["local_ceremonies"]==report["joint_store_histories"]==len(rows),"population")
    require(report["joint_store_refusals"]==sum(int(r["joint_refusals"]) for r in rows),"refusal sum")
    require(report["physical_trial_acceptance"]==0 and report["physical_trial_required"]==35,"field HOLD")
    require(summary["qualification"]["production"]=="HOLD" and summary["qualification"]["financial_genesis"]=="HOLD","no readiness inference")
    archived=json.loads(files["joint-fresh.json"])
    require(archived==expected,"archived fresh rerun differs from original sanitized aggregate")
    require(summary["qualification"]["fresh_aggregate_sha256"]==hashlib.sha256(files["joint-fresh.json"]).hexdigest(),"fresh aggregate hash")
    if fresh is not None:
        require(type(fresh) is list and all(type(r) is dict and set(r)==JOINT for r in fresh),"fresh aggregate shape")
        require(fresh==expected,"fresh rerun differs from original sanitized aggregate")
    return {"files_verified":len(FILES),"cases_verified":len(rows),"archived_fresh_comparison":True,"fresh_joint_comparison":fresh is not None,
            "original_private_signature_verification":False,"production":"HOLD"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fresh",type=Path,help="fresh full 35-case public joint runner output")
    a=p.parse_args()
    root=Path(__file__).resolve().parent
    files={k:(root/k).read_bytes() for k in FILES|{"SHA256SUMS"}}
    fresh=json.loads(a.fresh.read_text()) if a.fresh else None
    print(json.dumps(verify_payload(files,fresh),sort_keys=True,indent=2))

if __name__=="__main__":main()

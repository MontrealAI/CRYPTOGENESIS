"""Exercise the installed verifier and the evidence checks on isolated copies."""
import json
from pathlib import Path
import shutil
from subprocess import run, PIPE
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from nine_read import need,read,check,duty,index


def controls(root,pin):
    index(root,pin)
    rejected=[]
    with TemporaryDirectory() as tmp:
        native=Path(tmp)/"native"
        shutil.copytree(root/"native",native)
        run(["bash",str(HERE/"replay.sh"),sys.executable,str(native)],check=True)
        audit=read(root/"audit.json")
        good=check(root,native,audit)
        command=[sys.executable,"-IB",str(HERE/"audit_duties.py"),str(native)]
        need(run(command,stdout=PIPE,check=True).stdout==(root/"audit.json").read_bytes(),"invalid starting audit")
        path=native/"duties/00000021.json"
        original=path.read_bytes()
        for family in sorted(duty.FAMILIES):
            votes=duty.parse(original)
            need("seat-8" not in votes["included"],"expected a vote outside the certificate")
            pair=votes["performed_outbox"]["seat-8"]
            pair[family]=("B" if pair[family][0]=="A" else "A")+pair[family][1:]
            path.write_text(json.dumps(votes))
            trial=run(command,capture_output=True)
            need(trial.returncode!=0 and b"LedgerError: invalid cryptographic signature" in trial.stderr,
                 f"wrong failure for {family}: {trial.stderr[-160:]}")
            rejected.append(f"h21 seat-8 changed {family}")
        path.write_bytes(original)
        def reject(label,op):
            try:
                op()
            except ValueError:
                rejected.append(label)
            else:
                raise ValueError("accepted "+label)
        for key,bad in (("queued_17_test",[16,16]),("observed_heights",[19,30]),("successor_signed",{}),
                        ("exit_events",[]),("handoff",dict(disjoint=False,height=15))):
            reject(key,lambda:check(root,native,audit|{key:bad}))
        for filename,key,bad in [
            ("cold-proof-recovery","recovery_ms",30001),("cold-proof-recovery","refetched_seals",1),
            ("parked-restart","wallet_calls",1),("parked-restart","unchanged_journals",0),
            ("parked-restart","signing_keys_loaded",True),("public-retention","campaign_body_completed",False),
            ("keyless-reconstruction","native_signer",True),("observed-refusals","retired TLS leaf",dict(accepted=True))]:
            path=native/(filename+".json")
            original=path.read_bytes()
            path.write_text(json.dumps(duty.parse(original)|{key:bad}))
            reject(filename+"."+key,lambda:check(root,native,audit))
            path.write_bytes(original)
        path=native/"local-runtime-samples.jsonl"
        original=path.read_bytes()
        for key in ("pid","active","tip"):
            rows=[duty.parse(r) for r in original.splitlines()]
            workers=rows[20]["runtimes"]
            workers["seat-8"][key]=dict(pid=workers["seat-0"]["pid"],active=not workers["seat-8"]["active"],
                                         tip="wrong")[key]
            path.write_text("".join(json.dumps(r)+"\n" for r in rows))
            reject("runtime."+key,lambda:check(root,native,audit))
        path.write_bytes(original)
        need(check(root,native,audit)==good,"positive control changed")
    index(root,pin)
    return dict(rejected=rejected,count=len(rejected),inventory=pin,hosted_credit=False)


if __name__=="__main__":
    need(sys.flags.isolated and __debug__,"isolated TEST only")
    print(json.dumps(controls(Path(sys.argv[1]).resolve(),sys.argv[2]),indent=2,sort_keys=True))

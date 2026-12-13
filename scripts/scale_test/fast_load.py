"""Four-core sensitivity check. Three reference readers compete during recovery."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
from subprocess import PIPE, Popen
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import fast_measure as fm

gap=fm.gap
need=fm.need


def read(public):
    gap.rotation_readback.install(public)
    print("ready",flush=True)
    need(sys.stdin.readline()=="go\n","no paired reader")
    out=fm.audit_history(public,Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    print(json.dumps(out),flush=True)


def ticks(worker):
    need(worker.poll() is None,"reader ended before recovery")
    stat=Path(f"/proc/{worker.pid}/stat").read_text().rsplit(")",1)[1].split()
    return int(stat[11])+int(stat[12])  # fields 14, 15 (user & system CPU)


def measure(public,mode):
    need(mode in ("reference","candidate") and len(os.sched_getaffinity(0))==4,"expected four CPUs")
    with ExitStack() as stack:
        workers=[stack.enter_context(Popen([sys.executable,"-IB",str(Path(__file__).resolve()),
                 str(public),"reader"],stdin=PIPE,stdout=PIPE,text=True)) for _ in range(3)]
        for worker in workers:
            need(worker.stdout.readline()=="ready\n","reader startup failed")
        marks=[]
        samples=[]
        original=gap.clock
        def observe():
            # Five cold_gap boundaries. Release loads just before construction,
            # after fixture setup. Sample from the parent, never suspend a reader.
            if len(marks)==1:
                samples.append([ticks(w) for w in workers])
                for w in workers:
                    w.stdin.write("go\n")
                    w.stdin.flush()
            now=original()
            marks.append(now)
            if len(marks)==5:
                samples.append([ticks(w) for w in workers])
            return now

        original_probe=gap.probe
        def probe(*args):
            # Exclude the two compiler clocks in fast_measure.run.
            with patch.object(gap,"clock",observe):
                return original_probe(*args)

        with patch.object(gap,"probe",probe):
            out=fm.run(public,mode,"gap")
        need(len(marks)==5 and gap.delta(marks[1],marks[4])==out["result"]["recovery"],"wrong load window")
        loads=[]
        for i,worker in enumerate(workers):
            row=json.loads(worker.stdout.readline())
            need(worker.wait(timeout=30)==0 and row["audit_sha256"]==fm.DUTY_PIN,"bad reference load")
            loads.append(dict(cpu_ticks=samples[1][i]-samples[0][i],sha256=row["audit_sha256"],
                              total_verifications=row["total_verifications"]))
        need(all(x["cpu_ticks"]>0 for x in loads),"idle load")
        need(gap.ladder_index.index(public,gap.INDEX)==gap.INDEX,"input changed")
        out["load"]=dict(scope="three concurrent installed reference audits during one local recovery",
                         script=gap.digest(Path(__file__)),hz=os.sysconf("SC_CLK_TCK"),readers=loads)
        return out


if __name__=="__main__":
    need(sys.flags.isolated and __debug__ and len(sys.argv)==3,"isolated TEST only")
    public=Path(sys.argv[1]).resolve()
    if sys.argv[2]=="reader":
        read(public)
    else:
        print(json.dumps(measure(public,sys.argv[2]),indent=2,sort_keys=True))

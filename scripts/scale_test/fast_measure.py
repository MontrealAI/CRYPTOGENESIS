"""Matched signer-free TEST comparisons. Never a hosted launch or qualification."""
from contextlib import nullcontext, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import platform
import resource
import runpy
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import cold_gap as gap
import fast_public as fast
from qualification.component_consensus import ComponentCrypto
from qualification.unified_rules import StandardNativeLedger

DUTY_PIN="d688a062ced5cb92e4f34822eead442d2f964429ad50643b4a919572a9153231"
need=gap.need


def audit_history(public,lib):
    """Run the installed signer-free duty script, including the outbox checks.
    Inject the same worker crypto implementation in both arms. Time the
    complete observed duty window from the first proof load through output.
    """
    src=public/"stage-250/native"
    entry=HERE/"audit_duties.py"
    output=StringIO()
    original=StandardNativeLedger.__init__
    load=gap.proofs.load
    starts=[]
    observations=[]
    backend=ComponentCrypto(lib)
    def ledger(self,genesis,crypto=None):
        need(crypto is None,"unexpected verifier override")
        original(self,genesis,backend)

    def measured(folder,*args,**kwargs):
        if folder.parent==src/"seals":
            h=int(folder.name)
            need(h==len(observations)+1,"gapped history")
            if h==501:
                starts.append((gap.clock(),backend.verification_calls,backend.verification_backend_cpu_ns))
            observations.append(h)
        return load(folder,*args,**kwargs)

    start=gap.clock()
    with (patch.object(StandardNativeLedger,"__init__",ledger),patch.object(gap.proofs,"load",measured),
          patch.object(sys,"argv",[str(entry),str(src)]),redirect_stdout(output)):
        runpy.run_path(str(entry),run_name="__main__")
    end=gap.clock()
    raw=output.getvalue().encode()
    digest=sha256(raw).hexdigest()
    need(digest==DUTY_PIN and observations==list(range(1,707)) and len(starts)==1,"altered duty receipt")
    data=json.loads(raw)
    first,calls,cpu=starts[0]
    return dict(audit_sha256=digest,counts=data["counts"],roles={k:len(v) for k,v in data["duty_identities"].items()},
                checkpoint=data["checkpoint"],prefix=gap.delta(start,first),duty=gap.delta(first,end),
                duty_heights=206,duty_verifications=backend.verification_calls-calls,
                duty_backend_cpu_ns=backend.verification_backend_cpu_ns-cpu,
                total_verifications=backend.verification_calls,cache_hits=backend.verification_cache_hits)


def run(public,mode,experiment):
    need(sys.flags.isolated and __debug__ and sys.version_info[:2]==(3,12),"isolated engine required")
    need(mode in ("reference","candidate","audit") and experiment in ("gap","duties"),"invalid TEST arm")
    lib=Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    need(gap.ladder_index.index(public,gap.INDEX)==gap.INDEX,"wrong inventory")
    gap.rotation_readback.install(public)
    # Compile outside the timed worker, in both arms, with the same compiler.
    init=gap.clock()
    native=fast.compile_local()
    build=gap.delta(init,gap.clock())
    with (nullcontext() if mode=="reference" else fast.installed(native,audit=mode=="audit")) as stats:
        result=gap.probe(public,lib) if experiment=="gap" else audit_history(public,lib)
    need(gap.ladder_index.index(public,gap.INDEX)==gap.INDEX,"input changed")
    return dict(mode=mode,experiment=experiment,affinity=sorted(os.sched_getaffinity(0)),
                python=platform.python_version(),inventory=gap.INDEX,provider=gap.digest(lib),
                sources={s:gap.digest(HERE/s) for s in ("fast_measure.py","fast_public.py","public_json.c",
                                                        "cold_gap.py","audit_duties.py")},
                native=native.build,build=build,checked=stats,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                result=result,qualification_credit=False,dispatch=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve(),*sys.argv[2:]),sort_keys=True,indent=2))

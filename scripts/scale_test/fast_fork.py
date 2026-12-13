"""Verify inherited TEST worker bindings on a cold read without a signing wallet.

Only the child CLI entry is replaced by the fixed h498–500 public fixture.
The installed launcher's fork, lifetime fence, gc, poll and cleanup remain.
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
from subprocess import Popen
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import fast_worker as worker
from qualification import committee_rotation_campaign as campaign, component_worker_pool as pool

need=worker.fast_public.require


def read_child(*,denial_cursor):
    import cold_gap as gap
    from cryptogenesis import codec,ledger
    need(denial_cursor is None and len(sys.argv)==3,"wrong keyless worker")
    need(codec.canonical is not worker.fast_public.CANON and ledger.block_id is not worker.fast_public.BLOCK
         and ledger.deepcopy is not worker.fast_public.deepcopy and
         gap.rp.component.ComponentBlockStore is worker.first_join.JoinStore
         and gap.rp.ObservedComponentNode is worker.first_join.JoinNode,"lost worker bindings")
    result=gap.probe(Path(sys.argv[1]),Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    pins={p:gap.digest(HERE/p) for p in ("fast_fork.py","fast_worker.py","first_join.py",
                                         "fast_public.py","public_json.c","cold_gap.py")}
    with Path(sys.argv[2]).open("x") as f:
        json.dump(dict(result=result,sources=pins,scope="one forked worker with a public probe replacing CLI",
                       qualification_credit=False,dispatch=False),f)


def check(public):
    with ExitStack() as cleanup:
        root=Path(cleanup.enter_context(TemporaryDirectory()))
        receipt=root/"result.json"
        log=root/"probe.log"
        with (worker.trial(), patch.object(worker,"Popen",lambda *_,**kw:
              Popen([sys.executable,"-IB",str(Path(__file__).resolve()),"fixture-launcher"],**kw))):
            # Test the same adapter factory as exact_io, without invoking a controller.
            launcher=worker.first_join.pool_type(campaign)()
        cleanup.callback(launcher.close)
        child=campaign.SharedOperator(launcher,[str(public),str(receipt)],log)
        deadline=monotonic()+300
        while (code:=child.poll()) is None and monotonic()<deadline:
            sleep(.2)
        if code!=0:
            raise RuntimeError("public child failed",code,log.read_text()[-850:])
        result=json.loads(receipt.read_bytes())
    need(launcher.server.returncode==0,"launcher failure")
    return result


if __name__=="__main__":
    need(sys.flags.isolated and __debug__ and len(sys.argv)==2,"isolated TEST only")
    if sys.argv[1]=="fixture-launcher":
        with patch.object(pool,"operator_main",read_child):
            worker.serve()
    else:
        print(json.dumps(check(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))

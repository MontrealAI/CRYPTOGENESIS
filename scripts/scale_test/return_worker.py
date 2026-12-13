"""Unregistered, opt-in TEST launcher for an indexed cold open.

The registered producer never imports this adapter. Rehearsal callers may
enter trial() around exact_io.producer(...). No reader, control or voter
is selected for CPU placement here.
"""
from contextlib import contextmanager
import json
from pathlib import Path
from subprocess import PIPE,Popen
import sys
from tempfile import TemporaryDirectory
from time import monotonic,sleep
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import fast_worker as worker

need=worker.fast_public.require
join=worker.first_join


class Returning(join.JoinNode):
    # Use the same library passed by the installed operator. Never export
    # provider state, any key handle or the journal to a helper thread.
    def __init__(self,*args,memory_library,**options):
        self._opening_provider=memory_library
        try:
            super().__init__(*args,memory_library=memory_library,**options)
        finally:
            self._opening_provider=None

    def _open_store(self,genesis,crypto):
        if (self._opening_provider is None or self.store_type is not join.JoinStore
                or self.base_height or not self.disk_history or not hasattr(self,"_before_committee_block")
                or genesis.get("validator_capacity")!=join.cc.COMMITTEE_TEST_PROFILE
                or genesis.get("native_asset",{}).get("symbol")!="TEST" or "financial_authority" in genesis
                or getattr(self,"federation_feed",None) is not None):
            return super()._open_store(genesis,crypto)
        # Only in a forked worker, before the server starts. Keyless provider
        # instances live until the executor joins, before _open_store returns.
        from early_seal import overlap
        with overlap(self._opening_provider,2) as (_,stats):
            store=super()._open_store(genesis,crypto)
        self._completed_open(stats)
        return store

    def _completed_open(self,stats):
        pass


def pool_type(campaign,*,fixture=False):
    class ReturnPool(campaign.OperatorPool):
        def __init__(self):
            command="fixture" if fixture else "worker"
            self.server=Popen([sys.executable,"-IB",str(Path(__file__).resolve()),command],
                              stdin=PIPE,stdout=PIPE,text=True)
    return ReturnPool


@contextmanager
def trial():
    need(sys.flags.isolated and __debug__,"isolated TEST required")
    with patch.object(join,"pool_type",pool_type):
        yield


def fixture_child(*,denial_cursor):
    # A child CLI substitute that can only read the pinned a3 public archive.
    # The live launcher does not install this instrumentation.
    from qualification import unified_network
    from cryptogenesis.crypto import OpenSSLCrypto
    import fast_fork
    original=unified_network.verify_certified,OpenSSLCrypto.verify
    reports=[]
    def ended(node,stats):
        need(original==(unified_network.verify_certified,OpenSSLCrypto.verify),"verifier still patched")
        reports.append(dict(stats))
    with patch.object(Returning,"_completed_open",ended):
        fast_fork.read_child(denial_cursor=denial_cursor)
    need(len(reports)==1 and reports[0]["consumed"]>0 and reports[0]["unused"]==0,
         "no complete opening")
    path=Path(sys.argv[2]).with_suffix(".work")
    with path.open("x") as f:
        json.dump(reports[0],f)


def probe(public):
    from qualification import committee_rotation_campaign as campaign
    from hashlib import sha256
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        receipt=root/"observed.json"
        log=root/"probe.log"
        launcher=pool_type(campaign,fixture=True)()
        try:
            child=campaign.SharedOperator(launcher,[str(public),str(receipt)],log)
            deadline=monotonic()+300
            while (code:=child.poll()) is None and monotonic()<deadline:
                sleep(.2)
            if code!=0:
                raise RuntimeError("keyless worker failed",code,log.read_text()[-850:])
            row=json.loads(receipt.read_bytes())
            row["opening_work"]=json.loads(receipt.with_suffix(".work").read_bytes())
        finally:
            launcher.close()
    need(launcher.server.returncode==0,"launcher failure")
    row["sources"].update({p:sha256((HERE/p).read_bytes()).hexdigest()
                           for p in ("return_worker.py","early_seal.py","concurrent_restart.py")})
    return row


if __name__=="__main__":
    need(sys.flags.isolated and __debug__,"isolated TEST required")
    if sys.argv[1:]==["worker"]:
        with patch.object(join,"JoinNode",Returning):
            worker.serve()
    elif sys.argv[1:]==["fixture"]:
        from qualification import component_worker_pool
        with patch.object(join,"JoinNode",Returning),patch.object(component_worker_pool,"operator_main",fixture_child):
            worker.serve()
    else:
        need(len(sys.argv)==3 and sys.argv[1]=="probe","wrong invocation")
        print(json.dumps(probe(Path(sys.argv[2]).resolve()),indent=2,sort_keys=True))

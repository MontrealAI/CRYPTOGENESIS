"""Two local keyless readers on one CPU. No vote, transport, private DB or stage."""
from collections import Counter
from contextlib import closing
import json
from multiprocessing import get_context
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns, thread_time_ns
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import postjoin_profile as pp
from postjoin_profile import require, digest
from qualification.live_admission import LiveNode
from first_join import JoinStore
from exact_ladder import geometry
import follower_phases as phases


class Replay(LiveNode):
    """Use installed poll and native checks. Replace network and signer endpoints."""
    def __init__(self, role, store, ledger):
        self.identity, self.store, self.ledger = role, store, ledger
        self.checkpoint_witnesses = ()

    def _admit_local(self):
        pass

    def _certificate_neighbors(self):
        return ()

    def _fetch_peers(self, identities, path):
        require(path == f"/certified/{self.ledger.height+1}", "unexpected request")
        return (self.seal,)

    def _install(self, seal, source, *, advanced):
        require(source=="peer-sync" and not self.active and self.identity not in advanced._state["validators"],
                "expected a continuous nonvoter")
        block = seal["native_block"]
        self.store.commit(block)
        require(self.store.block(advanced.height)==block, "indexed bytes changed")
        self.ledger = advanced
        self._report()

    def _report(self):
        pass

    def _after_install(self):
        pass


def child(directory, role, barrier, fd, expected):
    allowed = os.sched_getaffinity(0)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    g = pp.rp.wallet.read_json(directory/"genesis.json")
    require(g["native_asset"]["symbol"]=="TEST" and "financial_authority" not in g, "wrong genesis")
    crypto = pp.rp.component.ComponentCrypto(lib)
    counts = Counter()
    native = pp.OpenSSLCrypto.verify

    def count(provider, algorithm, *args, **kwargs):
        counts[algorithm] += 1
        return native(provider, algorithm, *args, **kwargs)

    stage = geometry(250)
    rows = []
    with pp.source.fast_public.installed(pp.source.fast_public.compile_local()), \
            patch.object(pp.OpenSSLCrypto,"verify",count), \
            phases.instrument(Replay, JoinStore, fd, stage) as Metered, \
            closing(JoinStore(directory/role,g,crypto=crypto)) as store:
        peer = Metered(role, store, pp.StandardNativeLedger(g,crypto))
        try:
            for h,tip in enumerate(expected,1):
                if h == 601:
                    os.sched_setaffinity(0,{min(allowed)})
                    require(os.sched_getaffinity(0)=={min(allowed)}, "placement unavailable")
                    barrier.wait(timeout=60)
                    start = monotonic_ns()
                    cpu = thread_time_ns()
                seal = pp.parts.load(directory/"seals"/f"{h:08d}","seal",pp.parts.anchor(peer.ledger))["seal"]
                if h <= 600:
                    peer.ledger = pp.un.verify_certified(peer.ledger,seal)
                    store.commit(seal["native_block"])
                    require(store.block(h)==seal["native_block"],"bad prefix index")
                else:
                    peer.seal = seal
                    peer.poll()
                    row = phases.read(fd,250,[role])[role]
                    require(row[:2]==(h,os.getpid()) and min(row[2:])>0, "missing poll observation")
                    rows.append([h,*row[2:]])
                require(peer.ledger.height==store.ledger.height==h and peer.ledger.tip==store.ledger.tip==tip
                        and store.keys is None and store.validator is None,"replay mismatch")
            used = thread_time_ns()-cpu
            end = monotonic_ns()
        finally:
            os.sched_setaffinity(0,allowed)
            require(os.sched_getaffinity(0)==allowed,"CPU mask restoration failed")
        require(counts=={k:13177 for k in pp.parts.SUITES} and crypto.verification_calls==41996
                and crypto.verification_cache_hits==15642, "wrong original verification counts")
        record = dict(role=role, start=start, end=end, cpu_ns=used, rows=rows,
                      restored=True, backend_calls=dict(counts), tip=peer.ledger.tip)
        (directory/(role+".json")).write_text(json.dumps(record))


def run(root, groups):
    require(sys.flags.isolated and __debug__,"isolated TEST only")
    pp.source.rotation_readback.install(root)
    with TemporaryDirectory(dir="/tmp") as tmp, phases.channel(250) as fd:
        directory = Path(tmp)
        ix = pp.extract(root,groups,directory)
        path = "stage-250/native/local-runtime-samples.jsonl"
        require(digest(root/path)==ix[path][1], "wrong runtime")
        expected = [json.loads(line)["tip"] for line in (root/path).read_bytes().splitlines()]
        require(len(expected)==706, "wrong a3 prefix")
        ctx = get_context("fork")
        barrier = ctx.Barrier(2)
        roles = ("seat-0","seat-10")
        children = [ctx.Process(target=child,args=(directory,r,barrier,fd,expected)) for r in roles]
        for p in children:
            p.start()
        for p in children:
            p.join()
        require(all(p.exitcode==0 for p in children), "incomplete local pair")
        records = [json.loads((directory/(r+".json")).read_text()) for r in roles]
        overlap = min(x["end"] for x in records)-max(x["start"] for x in records)
        require(overlap>0,"no overlap")
        for x in records:
            x["wall_ns"] = x.pop("end")-x.pop("start")
        return dict(inventory=pp.PIN, groups=pp.source.PINS, source=digest(Path(__file__)),
                    meter=digest(HERE/"follower_phases.py"), columns=["height","verify_cpu_ns","commit_cpu_ns"],
                    readers=records, overlap_ns=overlap, qualification_credit=False, dispatch=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),list(map(Path,sys.argv[2:]))),sort_keys=True,separators=(",",":")))

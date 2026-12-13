"""A3 public index and local seal input only. No service, wallet, TLS or private votes."""
from contextlib import ExitStack, closing
from hashlib import sha256
import json
import os
from pathlib import Path
from resource import getrusage, RUSAGE_SELF
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import cold_gap as gap
import page_worker
import return_worker as rw
from postjoin_profile import source, require, digest, PIN, rp, parts


def subset(root,groups,dest):
    raw = (root/"inventory.json").read_bytes()
    ix = source.public_segments.entries(raw,PIN)
    stream = iter(source.blocks(groups))
    pending = b""
    for name,(length,pin) in [("inventory.json",(len(raw),PIN)),*ix.items()]:
        target = name.removeprefix("stage-250/native/")
        keep = name.startswith("stage-250/native/") and (target in (
            "genesis.json","contacts/topology.json","cold-proof-recovery.json") or
            target.startswith("contacts/pages/") or target.startswith("seals/") and 1 <= int(target.split("/")[1]) <= 500)
        h = sha256()
        with ExitStack() as stack:
            if keep:
                path = dest/target
                path.parent.mkdir(parents=True,exist_ok=True)
                file = stack.enter_context(path.open("xb"))
            while length:
                if not pending:
                    pending = next(stream)
                piece, pending = pending[:length], pending[length:]
                length -= len(piece)
                h.update(piece)
                if keep:
                    file.write(piece)
            require(h.hexdigest()==pin, "changed member")
    require(not pending and next(stream,None) is None, "wrong stream length")


def probe(src,root,lib,arm):
    audit = gap.wallet.read_json(src/"cold-proof-recovery.json")
    genesis = gap.wallet.read_json(src/"genesis.json")
    role = gap.ROLE
    require(genesis["native_asset"]["symbol"]=="TEST" and "financial_authority" not in genesis
            and role==audit["returning_role"] and role not in genesis["validators"]
            and audit["checkpoint"]["height"]==500, "wrong fixture")
    topology = src/"contacts/topology.json"
    peers = rp.read_component_topology(topology,digest(topology),audit["checkpoint"]["chain_id"]).endpoints
    allowed = os.sched_getaffinity(0)
    with ExitStack() as ctx:
        pool = root/"proofs"
        pool.mkdir(mode=0o700)
        plan = rp.reservation(src,500,root)
        rp.SharedProofReservation.create(pool,plan["capacity"])
        budget = ctx.enter_context(closing(rp.SharedProofReservation(pool,plan["capacity"])))
        gap.fixture(root,src,genesis,lib,audit,budget)
        server = rp.PeerTLSServer.__new__(rp.PeerTLSServer)
        server.sealed,server.allowed_clients,server.wire_pin = {},peers[role].pins(),None
        work = []

        class Local(rw.Returning):
            def _completed_open(self, stats):
                work.append(dict(stats))

            def _fetch_peers(self, identities, path):
                h = self.ledger.height+1
                require(h in (499,500) and path==f"/certified/{h}", "unexpected request")
                return (parts.load(src/"seals"/f"{h:08d}","seal",parts.anchor(self.ledger))["seal"],)

        cls = ctx.enter_context(page_worker.candidate(Local)) if arm=="candidate" else Local
        ctx.enter_context(patch.object(rw.join.cc,"ComponentBlockStore",rw.join.JoinStore))
        start = gap.clock()
        node = ctx.enter_context(closing(cls(role,root,genesis,None,server,peers,
            memory_library=lib,fetch=None,governed=True,coalesced_poll=True,adaptive_poll=True,
            idle_poll=gap.IDLE_POLL,bounded_follower_sync=True,shared_certified_pool=pool,
            shared_page_cache=root/"cache",public_proof_reservation=budget)))
        opened = gap.clock()
        require(node.ledger.height==node.store.ledger.height==node.restart_cost["indexed_verified"]==498
                and node.restart_cost["store_reused"] and len(work)==1 and work[0]["consumed"]>0
                and work[0]["unused"]==0, "wrong opening")
        before = node.crypto.verification_calls
        for h in (499,500):
            node.poll()
            require(node.ledger.height==h and not node.active and node.store.keys is None, "bad poll")
        status = gap.wallet.read_json(root/role/"status.json")
        end = gap.clock()
        require(gap.checkpoint(node.ledger)==gap.checkpoint(node.store.ledger)==audit["checkpoint"]
                and node.crypto.verification_calls>before and node.restart_cost["wallet_calls"]==0
                and status["tip"]==node.ledger.tip and status["height"]==500 and not status["active"]
                and os.sched_getaffinity(0)==allowed, "incomplete public recovery")
        memo = getattr(node,"_test_pages",None)
        require((arm=="candidate")==bool(memo and memo.hits>0),"memo selection")
        return dict(arm=arm, opening=gap.delta(start,opened), local_polls=gap.delta(opened,end),
                    total=gap.delta(start,end), tip=node.ledger.tip, verified_index=498,
                    calls=node.crypto.verification_calls, native_hits=node.crypto.verification_cache_hits,
                    memo_hits=memo.hits if memo else 0, peak_payload_bytes=memo.peak if memo else 0,
                    opening_work=work[0], unchanged_mask=True, wallet_calls=0)


def run(root,groups):
    require(sys.flags.isolated and __debug__, "isolated TEST only")
    gap.rotation_readback.install(root)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    with TemporaryDirectory(dir="/tmp") as folder, rw.worker.fast_public.installed(rw.worker.fast_public.compile_local()):
        src = Path(folder)
        subset(root,groups,src)
        rows = []
        for arm in ["reference","candidate"]:
            with TemporaryDirectory(dir="/tmp") as tmp:
                rows.append(probe(src,Path(tmp),lib,arm))
        require(all(rows[0][k]==rows[1][k] for k in ("calls","native_hits","tip")), "different checks")
        return dict(inventory=PIN, groups=source.PINS, provider=digest(lib), rows=rows,
                    files={name:digest(HERE/name) for name in ("page_worker.py","page_reuse.py","page_open.py")},
                    process_peak_rss_kib=getrusage(RUSAGE_SELF).ru_maxrss, qualification_credit=False,dispatch=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),list(map(Path,sys.argv[2:]))),sort_keys=True,indent=2))

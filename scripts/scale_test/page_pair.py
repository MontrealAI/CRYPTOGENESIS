"""Paired keyless service components on retained a3. No admission or signing."""
from collections import Counter
from contextlib import ExitStack, nullcontext
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import thread_time_ns, monotonic_ns
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from poll_fixture import Replay, JoinStore, phases, pp, geometry, digest, require
from page_reuse import Pages, codec


def run(root, groups):
    require(sys.flags.isolated and __debug__, "isolated TEST only")
    pp.source.rotation_readback.install(root)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    with TemporaryDirectory(dir="/tmp") as tmp, ExitStack() as stack:
        directory = Path(tmp)
        ix = pp.extract(root,groups,directory)
        path = "stage-250/native/local-runtime-samples.jsonl"
        require(digest(root/path)==ix[path][1], "wrong runtime")
        expected = [json.loads(line)["tip"] for line in (root/path).read_bytes().splitlines()]
        require(len(expected)==706, "wrong observed prefix")
        g = pp.rp.wallet.read_json(directory/"genesis.json")
        require(g["native_asset"]["symbol"]=="TEST" and "financial_authority" not in g, "wrong genesis")
        masks = os.sched_getaffinity(0)
        fd = stack.enter_context(phases.channel(250))
        module = pp.source.fast_public.compile_local()
        stack.enter_context(pp.source.fast_public.installed(module))
        Metered = stack.enter_context(phases.instrument(Replay, JoinStore, fd, geometry(250)))
        counters, peers = {}, {}
        for arm in ("reference","candidate"):
            crypto = pp.rp.component.ComponentCrypto(lib)
            counters[crypto] = Counter()
            store = JoinStore(directory/arm,g,crypto=crypto)
            stack.callback(store.close)
            peers[arm] = Metered("seat-0",store,pp.StandardNativeLedger(g,crypto))
        native = pp.OpenSSLCrypto.verify

        def count(provider, algorithm, *args, **kwargs):
            counters[provider][algorithm] += 1
            return native(provider, algorithm, *args, **kwargs)

        stack.enter_context(patch.object(pp.OpenSSLCrypto,"verify",count))
        cache = Pages(codec.MAX_BYTES)
        totals = {}
        observations = []
        for h, tip in enumerate(expected,1):
            interval = "prefix" if h < 497 else "handoff" if h <= 500 else "early" if h <= 600 else "late"
            order = list(peers)
            if h % 4 in (2,3):
                order.reverse()
            for arm in order:
                peer = peers[arm]
                phase = totals.setdefault(interval,{}).setdefault(arm,Counter())
                t, w = thread_time_ns(), monotonic_ns()
                with cache.use() if arm=="candidate" else nullcontext():
                    seal = pp.parts.load(directory/"seals"/f"{h:08d}","seal",pp.parts.anchor(peer.ledger))["seal"]
                    if h <= 600:
                        peer.ledger = pp.un.verify_certified(peer.ledger, seal)
                        peer.store.commit(seal["native_block"])
                        require(peer.store.block(h)==seal["native_block"], "bad public index")
                    else:
                        peer.seal = seal
                        # Clear the shared diagnostic slot before the other arm.
                        os.pwrite(fd,bytes(phases.ROW.size),0)
                        peer.poll()
                        row = phases.read(fd,250,["seat-0"])["seat-0"]
                        require(row[:2]==(h,os.getpid()) and min(row[2:])>0, "missing poll")
                        phase["verify_cpu_ns"] += row[2]
                        phase["commit_cpu_ns"] += row[3]
                    require(peer.ledger.height==peer.store.ledger.height==h
                            and peer.ledger.tip==peer.store.ledger.tip==tip
                            and peer.store.keys is None and peer.store.validator is None,"replay mismatch")
                elapsed, wall = thread_time_ns()-t, monotonic_ns()-w
                phase.update(cpu_ns=elapsed, wall_ns=wall, heights=1)
                if h>=497:
                    observations.append([h, int(arm=="candidate"), elapsed, wall])
        require(os.sched_getaffinity(0)==masks, "CPU mask changed")
        for provider, counts in counters.items():
            require(counts=={k:13177 for k in pp.parts.SUITES} and provider.verification_calls==41996
                    and provider.verification_cache_hits==15642, "wrong original checks")
        return dict(source=digest(Path(__file__)), memo=digest(HERE/"page_reuse.py"), inventory=pp.PIN,
                    groups=pp.source.PINS, provider=digest(lib), native=module.build, tip=expected[-1],
                    backend_checks_per_arm=counts, mask_unchanged=True, times=totals,
                    cache=dict(calls=cache.calls, hits=cache.hits, evictions=cache.evictions,
                               peak_payload_bytes=cache.peak, entries_at_end=len(cache.entries)),
                    columns=["height","candidate","cpu_ns","wall_ns"], observations=observations,
                    qualification_credit=False, dispatch=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),list(map(Path,sys.argv[2:]))),sort_keys=True,separators=(",",":")))

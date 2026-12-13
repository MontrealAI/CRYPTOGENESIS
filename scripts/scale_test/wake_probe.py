"""Serial loopback TEST reads of the first two authenticated producer seals."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
from socket import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic_ns, process_time_ns

sys.path.insert(0, str(Path(__file__).resolve().parent))
import follower_wake as fw
from cryptogenesis.codec import canonical
from qualification import component_transport as transport
from qualification.component_consensus import ComponentCrypto
from qualification.peer_tls_fixture import lab_transport, OBSERVER
from qualification.remote_component_consensus import RemoteComponentNode
from subset_replay import proofs, StandardNativeLedger, verify_certified, checkpoint, wallet


def run_fixture(native, scratch, passes):
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    genesis = wallet.read_json(native/"genesis.json")
    chain = StandardNativeLedger(genesis, ComponentCrypto(lib))
    if not chain.committee_test or genesis["native_asset"]["symbol"]!="TEST" or "financial_authority" in genesis:
        raise ValueError("expected TEST committee")
    def read(parent):
        return proofs.load(native/"seals"/f"{parent.height+1:08d}","seal",proofs.anchor(parent))
    parent = verify_certified(chain,read(chain)["seal"])
    record = read(parent)
    expected = checkpoint(verify_certified(parent, record["seal"]))
    wire = proofs.prepare(record,"seal",proofs.anchor(parent))
    with socket() as sock:
        sock.bind(("127.0.0.1",0))
        transport_fixture = lab_transport(scratch/"tls",{"source":sock.getsockname()[1]})
        with transport_fixture.server("source",sock,transport.ComponentHandler) as server:
            thread = Thread(target=server.serve_forever,kwargs={"poll_interval":.05})
            thread.start()
            try:
                arms = [measure(parent,wire,server,transport_fixture,scratch/str(i),mode,passes,lib)
                        for i,mode in enumerate(("serial","hint","hint","serial","lost"))]
            finally:
                server.shutdown()
                thread.join()
    if any(result["checkpoint"]!=expected for result in arms):
        raise ValueError("different verified checkpoint")
    return dict(arms=arms, scope="one local TLS endpoint and one parked discovery path",
                qualifying=False,code={Path(m.__file__).name:sha256(Path(m.__file__).read_bytes()).hexdigest()
                    for m in (fw,transport,sys.modules[__name__])},cpus=len(os.sched_getaffinity(0)))


def measure(parent, wire, server, network, cache, mode, passes, lib):
    ready = False
    def respond(path,page,seal):
        if not ready:
            return None
        if seal is not None and int(seal[1])==parent.height+1:
            return canonical(wire.manifest)
        if page is not None:
            return wire.pages.get(page[1])
    server.component_read = respond
    wake = fw.Wake()
    try:
        wake.publish(parent.height)
        cls = RemoteComponentNode if mode=="serial" else fw.candidate(RemoteComponentNode,wake)
        # One normal certificate read path, no vote, collector or key access.
        node = cls.__new__(cls)
        node.identity = "unassigned"
        node.ledger = parent.fork()
        node.ledger.crypto = ComponentCrypto(lib)
        node.peer = node.committee_transport = node.federation_feed = None
        node.bounded_follower_sync = node.adaptive_poll = True
        node.shared_page_cache = transport.SharedPageCache(cache)
        node.public_proof_reservation = object()  # No installation in this transport microbenchmark.
        node.inventory_poll = node.coalesced_poll = False
        node.remote_endpoints = network.endpoints
        node.discovery_offsets = {}
        node.initial_discovery_offset = node.next_paged_fallback = 0
        node._scope_ledger = node._scope = node._inbound_context = None
        node.inbound = transport.ComponentPull(network.client(OBSERVER),transport.PageCache(cache/"read"),
                                              seal_cache=node.shared_page_cache)
        with ThreadPoolExecutor(max_workers=1) as node.requests:
            def fetch():
                return list(node._fetch_peers(tuple(network.endpoints),"/certified/2"))
            if fetch() or node.inbound.metrics["requests"]!=1:
                raise ValueError("expected one initial empty read")
            cpu, begin = process_time_ns(), monotonic_ns()
            for _ in range(passes):
                if fetch():
                    raise ValueError("empty endpoint advanced")
            elapsed, spent = monotonic_ns()-begin, process_time_ns()-cpu
            requests = node.inbound.metrics["requests"]-1
            if requests != (passes if mode=="serial" else passes//4):
                raise ValueError("unexpected idle request count")
            if mode!="lost":
                # A future hint alone cannot provide a seal.
                wake.publish(500)
                if fetch() or node.ledger.height != 1:
                    raise ValueError("hint replaced data")
                wake.publish(2)
            ready = True
            for attempt in range(1,5):
                values = fetch()
                if values:
                    break
            if len(values)!=1 or (mode!="lost" and attempt!=1):
                raise ValueError("no verifiable seal on wake or fallback")
            advanced = verify_certified(node.ledger,values[0])
            return dict(mode=mode, idle_passes=passes, requests=requests,
                        idle_elapsed_ns=elapsed, idle_cpu_ns=spent, polls_to_seal=attempt,
                        checkpoint=checkpoint(advanced), transport=node.inbound.metrics)
    finally:
        wake.slot.close()


if __name__=="__main__":
    if not sys.flags.isolated or not __debug__:
        raise ValueError("isolated Python required")
    with TemporaryDirectory() as scratch:
        print(json.dumps(run_fixture(Path(sys.argv[1]),Path(scratch),int(sys.argv[2])),sort_keys=True))

"""Offline one-peer TEST cold-start probe. No private state, peer listener, or service.

Rebuild a disposable, public block index from an externally authenticated,
independently replayed export. No historical vote locks are claimed. The installed
campaign separately exercises durable private journals, TLS and provider loss.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.peer_tls import PeerTLSServer
from qualification import component_consensus as component, proof_components as proofs, unified_network
from qualification.component_operator import ObservedComponentNode
from qualification.component_topology import read_component_topology
from qualification.shared_proof_reservation import SharedProofReservation


def reservation(source, height, destination):
    """Size this keyless probe from its actual selected public prefix and filesystem."""
    if type(height) is not int or height < 1:
        raise ValueError("empty TEST prefix")
    fs = os.statvfs(destination)
    unit = fs.f_frsize
    logical = allocated = objects = 0

    def charge(size, count=1):
        nonlocal logical, allocated, objects
        logical += count * size
        allocated += count * ((size + unit - 1) // unit) * unit
        objects += count

    # No deduplication credit. Each immutable manifest, pair and multi-pair
    # index is linked into the role's local store. Account for both directories.
    for h in range(1, height + 1):
        path = source / "seals" / f"{h:08d}" / "manifest.json"
        manifest = wallet.read_json(path)
        if manifest["anchor"]["height"] != h:
            raise ValueError("wrong TEST prefix height")
        charge(len(canonical(manifest)) + 1)
        for part in manifest["parts"]:
            pairs = part["pairs"]
            if type(pairs) is not int or not 1 <= pairs <= proofs.PAGE_PAIRS:
                raise ValueError("invalid TEST page geometry")
            charge(proofs.PAIR_BYTES, pairs)
            if pairs > 1:
                charge(sha256().digest_size * pairs)
    allocated += 2 * height * unit
    rules = json.loads(Path(__file__).with_name("exact-policy.json").read_bytes())["capacity"]
    # Use the campaign's headroom policy for metadata, transient writes and WAL.
    need = (allocated * (100 + rules["projection_margin_percent"]) + 99) // 100
    free = fs.f_bavail * unit
    floor = (free * rules["storage_headroom_percent"] + 99) // 100
    short = max(0, need + floor - free)
    missing = max(0, objects + 2 * height - fs.f_favail) if fs.f_files else 0
    if short or missing:
        raise ValueError(f"probe space short by {short} bytes and {missing} inodes")
    return dict(capacity=logical, allocated_upper_bytes=allocated, with_margin_bytes=need,
                free_bytes=free, reserve_bytes=floor, objects_upper=objects)


def build(source, role, pool, genesis, crypto, pin):
    """Populate the real compact TEST store with the exported, public seal subset."""
    scope = wallet.read_json(source / "seals/00000001/manifest.json")["anchor"]
    if scope["chain_id"] != pin["chain_id"] or role.name not in genesis["validators"]:
        raise ValueError("wrong public history or nonfounder")
    if role.stat().st_dev != pool.parent.stat().st_dev:
        raise ValueError("public proof links require one filesystem")
    plan = reservation(source, pin["height"], pool.parent)
    store = component.ComponentBlockStore(role / "native", genesis, crypto=crypto, validator=role.name)
    pool.mkdir(mode=0o700)
    capacity = plan["capacity"]
    SharedProofReservation.create(pool, capacity)
    budget = SharedProofReservation(pool, capacity)
    try:
        store.db.execute("BEGIN")
        for height in range(1, pin["height"] + 1):
            name = f"{height:08d}"
            entry = source / "seals" / name
            scope = wallet.read_json(entry / "manifest.json")["anchor"]
            record = proofs.load(entry, "seal", scope)
            block = record["seal"]["native_block"]
            tip = ledger.block_id(block["body"])
            budget.publish(role / "seals" / name, proofs.prepare(record, "seal", scope))
            store.db.execute("INSERT INTO blocks VALUES (?,?,?)",
                             (height, tip, store.reference + sha256(canonical(block)).hexdigest()))
        if tip != pin["tip"]:
            raise ValueError("export differs from expected tip")
        store.db.execute("COMMIT")
    finally:
        store.close()
        budget.close()
    return plan


def probe(source, identity, library, pin):
    genesis = wallet.read_json(source / "genesis.json")
    if genesis["native_asset"]["symbol"] != "TEST" or "financial_authority" in genesis:
        raise ValueError("TEST only")
    topology = source / "contacts/topology.json"
    peers = read_component_topology(topology, sha256(topology.read_bytes()).hexdigest(), pin["chain_id"]).endpoints
    # The operator constructor uses only server attributes. Do not bind a socket.
    server = PeerTLSServer.__new__(PeerTLSServer)
    server.sealed, server.allowed_clients, server.wire_pin = {}, peers[identity].pins(), None
    with TemporaryDirectory() as temp:
        root = Path(temp)
        role = root / identity
        role.mkdir(mode=0o700)
        pool = root / "pool"
        plan = build(source, role, pool, genesis, component.ComponentCrypto(library), pin)
        clocks, calls, cpu_clocks = Counter(), Counter(), Counter()
        def time_method(label, method):
            def timed(*args, **kwargs):
                t, start_cpu = monotonic_ns(), process_time_ns()
                try:
                    return method(*args, **kwargs)
                finally:
                    cpu_clocks[label] += process_time_ns() - start_cpu
                    clocks[label] += monotonic_ns() - t
                    calls[label] += 1
                    if label in ("native_open","discovery","visible"):
                        print(label, calls[label], (monotonic_ns()-start)//1000000, file=sys.stderr, flush=True)
            return timed
        cls = component.ComponentBlockStore
        start, cpu = monotonic_ns(), process_time_ns()
        with (patch.object(cls, "__init__", time_method("native_open", cls.__init__)),
              patch.object(ObservedComponentNode, "_retained_heights", time_method("discovery", ObservedComponentNode._retained_heights)),
              patch.object(ObservedComponentNode, "_report", time_method("visible", ObservedComponentNode._report)),
              patch.object(proofs, "load", time_method("proof_load", proofs.load)),
              patch.object(unified_network, "verify_certified", time_method("round_verification", unified_network.verify_certified))):
            node = ObservedComponentNode(identity,root,genesis,None,server,peers,
                                         memory_library=library,fetch=None,governed=True,
                                         shared_certified_pool=pool,bounded_follower_sync=True)
        try:
            status = wallet.read_json(role / "status.json")
            elapsed = (monotonic_ns()-start)//1000000
            if (status["tip"] != pin["tip"] or status["height"] != pin["height"] or status["active"] is not False
                    or node.store.keys is not None or node.store.ledger.tip != pin["tip"]
                    or node.ledger.state_commitment() != pin["state_root"]):
                raise ValueError("incorrect tip or authority")
            # The installed verifier already counts its provider calls. Its
            # backend interval overlaps round verification and initial setup.
            backend = node.ledger.crypto
            if (node.restart_cost["wallet_calls"] or node.restart_cost["indexed_verified"] != pin["height"]
                    or calls["proof_load"] != pin["height"] or calls["round_verification"] != pin["height"]
                    or not isinstance(backend, component.ComponentCrypto)):
                raise ValueError("incomplete cold verifier observations")
            return dict(scope="one parked TEST founder, public subset, synthesized block index, no wallet or votes",
                        tip=pin["tip"], height=pin["height"], signing=False, active=False, visible_ms=elapsed,
                        cpu_ms=(process_time_ns()-cpu)//1000000, within_100s=elapsed <= 100000,
                        calls=dict(calls), inclusive_ms={k:v//1000000 for k,v in clocks.items()},
                        inclusive_cpu_ms={k:v//1000000 for k,v in cpu_clocks.items()},
                        verification_calls=backend.verification_calls,
                        verification_cache_hits=backend.verification_cache_hits,
                        verification_backend_cpu_ns=backend.verification_backend_cpu_ns,
                        reservation=plan)
        finally:
            node.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--audit", type=Path,required=True)
    parser.add_argument("--audit-sha256",required=True)
    parser.add_argument("--identity",required=True)
    parser.add_argument("--libcrypto",type=Path,required=True)
    args=parser.parse_args()
    data=args.audit.read_bytes()
    if not sys.flags.isolated or not __debug__ or sha256(data).hexdigest()!=args.audit_sha256:
        raise ValueError("require an isolated install with an independently pinned public audit")
    print(json.dumps(probe(args.source,args.identity,args.libcrypto,json.loads(data)["checkpoint"]),sort_keys=True))

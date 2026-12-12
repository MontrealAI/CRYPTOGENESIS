"""Offline TEST-only installed launcher regression on the retained h516 public export.

Use the real fork server, child, compact index, authenticated contact directory and
component node. The archived TLS secrets and private journals are intentionally
absent. Replace only the service entry point with a no-socket constructor, using
disposable copies of the public outboxes. A separate live mTLS smoke is required.
"""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
from sqlite3 import connect
from subprocess import PIPE, Popen
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns, sleep

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.peer_tls import PeerTLSServer
from qualification import component_worker_pool as launcher, component_consensus as consensus, unified_network
from qualification.committee_rotation_campaign import OperatorPool, SharedOperator
from qualification.component_operator import ObservedComponentNode
from qualification.component_topology import read_component_topology

ROLE = "seat-1"
AUDIT = "d1bf406158b993a2b6cce118513ef1bb901e11016d8e95a39b1634e80f7b9679"
LIB = Path("/usr/lib/x86_64-linux-gnu/libcrypto.so.3")


def pin(source):
    raw = (source / "keyless-duty-audit.json").read_bytes()
    if sha256(raw).hexdigest() != AUDIT:
        raise ValueError("wrong public h516 audit")
    return json.loads(raw)["checkpoint"]


def construct(*, denial_cursor):
    source, root = map(Path, sys.argv[1:])
    target = pin(source)
    topology = source / "contacts/topology.json"
    endpoints = read_component_topology(topology, sha256(topology.read_bytes()).hexdigest(), target["chain_id"]).endpoints
    server = PeerTLSServer.__new__(PeerTLSServer)
    server.sealed, server.allowed_clients, server.wire_pin = {}, endpoints[ROLE].pins(), None
    costs = {}
    start, cpu = monotonic_ns(), process_time_ns()

    def time_call(owner, name, label):
        original = getattr(owner, name)
        def timed(*args, **kwargs):
            t = monotonic_ns()
            try:
                return original(*args, **kwargs)
            finally:
                elapsed = monotonic_ns() - t
                counter = costs.setdefault(label, [0, 0])
                counter[0] += 1
                counter[1] += elapsed
                if label in ("open", "bind", "status", "write") or counter[0] % 32 == 0:
                    print(json.dumps([label, counter[0], (monotonic_ns()-start)//1000000]),flush=True)
        setattr(owner, name, timed)

    time_call(consensus.ComponentBlockStore, "__init__", "open")
    time_call(consensus.ComponentBlockStore, "bind_existing", "bind")
    time_call(consensus.components, "load", "load")
    time_call(unified_network, "verify_certified", "verify")
    write = consensus.write_json
    def record_write(path, *args, **kwargs):
        then = monotonic_ns()
        write(path, *args, **kwargs)
        if path.name == "parked-startup.json":
            costs["write"] = [1, monotonic_ns()-then]
    consensus.write_json = record_write
    time_call(unified_network, "write_json", "status")
    time_call(ObservedComponentNode, "_wallet", "wallet")
    node = ObservedComponentNode(ROLE, root, wallet.read_json(source/"genesis.json"), None, server, endpoints,
                                 memory_library=LIB, fetch=None, governed=True, coalesced_poll=True,
                                 adaptive_poll=True, shared_certified_pool=root/"pool",
                                 shared_page_cache=root/"cache", bounded_follower_sync=True)
    try:
        if (node.ledger.tip != target["tip"] or node.ledger.state_commitment() != target["state_root"]
                or node.store.ledger.tip != target["tip"] or node.active or node.store.keys is not None or "wallet" in costs):
            raise ValueError("tip, state or authority mismatch")
        wallet.write_json(root/"done.json", dict(inclusive_calls_ns=costs, cpu_ns=process_time_ns()-cpu,
                                                 state_root=target["state_root"]))
    finally:
        node.close()


def fingerprint(role):
    digest = sha256()
    for p in sorted(role.rglob("*")):
        if p.is_file() and (p.name.startswith("round-") or "seals" in p.parts or p.name=="ledger.sqlite3"):
            digest.update(canonical([str(p.relative_to(role)), sha256(p.read_bytes()).hexdigest()]))
    return digest.hexdigest()


def probe(source):
    genesis = wallet.read_json(source/"genesis.json")
    if genesis["native_asset"]["symbol"] != "TEST" or "financial_authority" in genesis:
        raise ValueError("TEST only")
    target = pin(source)
    if sha256(LIB.read_bytes()).hexdigest() != "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab":
        raise ValueError("wrong provider")
    with TemporaryDirectory() as temp:
        root = Path(temp)
        role = root / ROLE
        role.mkdir(mode=0o700)
        (root/"cache").mkdir(mode=0o700)
        build = runpy.run_path(str(Path(__file__).with_name("restart_probe.py")))["build"]
        build(source, role, root/"pool", genesis, consensus.ComponentCrypto(LIB), target)
        for path in sorted((source/"duties").glob("*.json")):
            duty = wallet.read_json(path)
            if ROLE in duty["performed_outbox"]:
                packet = dict(validator=ROLE, kind="application", proposal=duty["proposal"],
                              signatures=duty["performed_outbox"][ROLE])
                with closing(connect(role/f"round-{duty['height']}.sqlite3")) as db:
                    db.execute("CREATE TABLE peer_outbox (name TEXT PRIMARY KEY, record BLOB)")
                    db.execute("INSERT INTO peer_outbox VALUES (?,?)", ("application/None", canonical(packet)))
                    db.commit()
        before = fingerprint(role)
        log = root/"trace"
        pool = OperatorPool.__new__(OperatorPool)
        pool.server = Popen([sys.executable, "-I", __file__, "--offline-launcher"], stdin=PIPE, stdout=PIPE, text=True)
        try:
            # One equal-priority real competitor on a single logical CPU.
            core = min(os.sched_getaffinity(0))
            os.sched_setaffinity(pool.server.pid, {core})
            load = Popen([sys.executable, "-I", "-c", "import hashlib\nwhile True: hashlib.sha384(bytes(65536)).digest()"])
            os.sched_setaffinity(load.pid, {core})
            try:
                began = monotonic_ns()
                worker = SharedOperator(pool, [str(source), str(root)], log)
                seen = {}
                while True:
                    for key, path in (("status", role/"status.json"), ("receipt", role/"parked-startup.json")):
                        if key not in seen and path.is_file():
                            then = monotonic_ns()
                            doc = wallet.read_json(path)
                            seen[key] = [then-began, monotonic_ns()-then, doc]
                    if worker.poll() is not None:
                        # A child can finish between the last file check and poll.
                        if len(seen) == 2 or not (root/"done.json").exists():
                            break
                    if monotonic_ns()-began > 100_000_000_000:
                        raise TimeoutError("parked TEST worker missed 100 seconds")
                    sleep(.01)
            finally:
                load.terminate()
                load.wait()
        finally:
            pool.close()
        print(log.read_text(),file=sys.stderr)
        result = wallet.read_json(root/"done.json")
        status, receipt = seen["status"][2], seen["receipt"][2]
        if (before != fingerprint(role) or not list(role.glob("round-*.sqlite3"))
                or status["pid"] != worker.pid or status["active"] is not False
                or receipt["signing_keys_loaded"] is not False or receipt["active"] is not False
                or receipt["store_reused"] is not True or receipt["proof_count"] != target["height"]
                or receipt["pid"] != worker.pid or receipt["wallet_calls"] != 0
                or result["inclusive_calls_ns"]["load"][0] != target["height"]
                or result["inclusive_calls_ns"]["verify"][0] != target["height"]
                or status["tip"] != target["tip"] or receipt["tip"] != target["tip"]):
            raise ValueError("changed durable evidence or invalid receipt")
        publication = wallet.read_json(role/"parked-published.json")
        if publication["pid"] != worker.pid or publication["receipt_write_ns"] <= 0:
            raise ValueError("missing worker-bound receipt publication")
        return dict(result, receipt_write_ns=publication["receipt_write_ns"],
                    status_ms=seen["status"][0]//1000000, receipt_ms=seen["receipt"][0]//1000000,
                    receipt_read_ns=seen["receipt"][1], receipt=receipt, durable_sha256=before,
                    unchanged_outboxes=len(list(role.glob("round-*.sqlite3"))),
                    within_limit=max(v[0]+v[1] for v in seen.values()) <= 100000000000)


if __name__ == "__main__":
    if not sys.flags.isolated or not __debug__:
        raise ValueError("require isolated installed interpreter")
    if sys.argv[1] == "--offline-launcher":
        launcher.operator_main = construct
        launcher.gc.disable()
        launcher.gc.freeze()
        launcher.serve()
    else:
        result = probe(Path(sys.argv[1]).resolve(strict=True))
        print(json.dumps(result, sort_keys=True, indent=2))
        sys.exit(0 if result["within_limit"] else 1)

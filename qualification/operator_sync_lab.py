"""Disposable, single-administration TEST experiment. No signing interface.

The first durable certificate supplies a public manifest. A keyless process
reconstructs the compact proof once. Standbys can read its volatile output
but still run the normal native certificate verifier, store and election code.
Only a public archive can seed a replacement process. No wallet, journal,
transport credential or serialized ledger state is an input.
"""
import os
from pathlib import Path
import shutil
from subprocess import DEVNULL, Popen
import sys
from time import monotonic, sleep

from cryptogenesis import codec, wallet
from cryptogenesis.research_storage import read_bounded
from . import proof_components as proofs
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger

LIMIT = 2 * proofs.MAX_PROOF_BYTES
LAB = "SOV_DISPOSABLE_OPERATOR_LAB"


def slot(root, height):
    return root / f"packet-{height % 2}"


def cached(root, scope):
    """An untrusted suggestion only. A miss or bad suggestion permits mTLS fallback."""
    try:
        data = codec.loads(read_bounded(slot(root, scope["height"]), LIMIT), max_bytes=LIMIT)
        if (type(data) is dict and data.get("anchor") == scope and type(data.get("seal")) is dict):
            return data["seal"]
    except (OSError, ValueError, RecursionError):
        pass
    return None


def serve(root, pool, archive, chain_id, floor, tip):
    genesis = wallet.read_json(archive / "genesis.json")
    if "financial_authority" in genesis:
        raise ValueError("TEST proofs only")
    chain = StandardNativeLedger(genesis)
    if not chain.committee_test or chain.chain_id != chain_id:
        raise ValueError("unbound TEST public history")
    for h in range(1, floor + 1):
        proof = proofs.load(archive / "seals" / f"{h:08}", "seal", proofs.anchor(chain))
        chain = verify_certified(chain, proof["seal"])
    if chain.tip != tip:
        raise ValueError("cold operator history diverged")
    wallet.write_json(root / "ready.json", {"height": floor, "tip": chain.tip})
    parent = os.getppid()
    while parent != 1 and os.getppid() == parent:
        height = chain.height + 1
        source = root / f"manifest-{height}"
        if not source.exists():
            sleep(.025)
            continue
        scope = proofs.anchor(chain)
        raw = read_bounded(source, codec.MAX_BYTES + 1)
        if not raw.endswith(b"\n"):
            raise ValueError("torn public manifest")
        packet = proofs.reconstruct(raw[:-1], lambda key, size: proofs.read_page(pool, key, size),
                                    "seal", scope)
        chain = verify_certified(chain, packet["seal"])
        wire = codec.canonical({"anchor": scope, "seal": packet["seal"]}, max_bytes=LIMIT)
        temp = root / "pending"
        temp.write_bytes(wire)
        temp.replace(slot(root, height))
        wallet.write_json(root / "latest.json", {"height": height, "tip": chain.tip}, replace=True)


class Service:
    def __init__(self, peers):
        self.root = peers.private / "operator-public-sync"
        self.child = None
        self.trace = {"mode": "shared", "accepted_by_height": [], "starts": []}
        peers.stack.callback(self.close)
        self.start(peers)

    def close(self):
        if self.child is not None:
            if self.child.poll() is None:
                self.child.kill()
            self.child.wait(timeout=5)
            self.child = None

    def lose(self, peers):
        if self.child is None or self.child.poll() is not None:
            raise RuntimeError("missing shared TEST process before fault")
        self.close()
        shutil.rmtree(self.root)
        self.trace["killed_and_cache_removed_after"] = peers.chain.height

    def start(self, peers):
        before = monotonic()
        self.root.mkdir(mode=0o700)
        chain = peers.chain
        self.child = Popen([sys.executable, "-I", "-m", "qualification.operator_sync_lab",
                            str(self.root), str(peers.public_pool), str(peers.archive), chain.chain_id,
                            str(chain.height), chain.tip], stdin=DEVNULL, stdout=DEVNULL,
                           env={"CRYPTOGENESIS_BUNDLED_LIBCRYPTO": str(peers.library)})
        self.wait("ready", chain)
        self.trace["starts"].append({"keyless_height": chain.height,
                                     "recovery_ms": round((monotonic() - before) * 1000)})

    def wait(self, name, chain):
        start = monotonic()
        path = self.root / (name + ".json")
        while monotonic() - start < 30:
            if self.child.poll() is not None:
                raise RuntimeError("operator TEST service exited")
            if path.exists() and wallet.read_json(path) == {"height": chain.height, "tip": chain.tip}:
                return
            sleep(.02)
        raise RuntimeError("operator TEST service recovery exceeded 30 seconds")

    def observe(self, chain):
        h = chain.height
        if self.child is None:
            if self.root.exists():
                raise RuntimeError("volatile cache returned during operator loss")
            self.trace.setdefault("offline_heights", []).append(h)
            return
        self.wait("latest", chain)
        hits = list(self.root.glob(f"accepted-{h}-*"))
        self.trace["accepted_by_height"].append([h, len(hits)])
        for path in hits + [self.root / f"manifest-{h}"]:
            path.unlink()


if __name__ == "__main__":
    serve(*(Path(value) for value in sys.argv[1:4]), sys.argv[4], int(sys.argv[5]), sys.argv[6])

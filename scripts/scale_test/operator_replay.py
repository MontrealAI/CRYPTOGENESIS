"""Paired keyless TEST microbenchmark. Conditions differ from the live mTLS lab.

Install the operator lab wheel in a fresh environment. Use python -I -B
scripts/scale_test/operator_replay.py ORIGINAL_16590156621.zip LAB.whl
with the pinned CRYPTOGENESIS_BUNDLED_LIBCRYPTO. Warm compact public pages
are the same in every arm. Four independent ledger objects operate serially,
with no network, validators or keys. Include keyless service CPU and startup.
"""
from contextlib import ExitStack, closing
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from statistics import mean
import subprocess
import sys
from sysconfig import get_path
from tempfile import TemporaryDirectory
from time import monotonic, process_time
from types import SimpleNamespace
from zipfile import ZipFile


ARCHIVE = "6a74fb9acd8204b32e580b6fba8c98b676029cc664df676a58873be8106873ab"
INSTALL = "88b24b6f04ea6aa2e06e35f00e770f7ac5c20dd7366f159fbd9b27bb37e05df9"
LAB = "5e3c56ad0754a9ff0b891ffe19c7fc980e247f2b"
TREE = "7954ba9a0e7502c572cfbead28d55cbee6cdcc5a"
PROVIDER = "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check(wheel, library):
    require(sys.flags.isolated and __debug__ and sys.flags.dont_write_bytecode, "use -I -B")
    require(digest(library) == PROVIDER, "provider drift")
    rows = []
    with ZipFile(wheel) as z:
        for name in sorted(z.namelist()):
            if ".dist-info/" in name:
                continue
            raw = z.read(name)
            require((Path(get_path("purelib")) / name).read_bytes() == raw, "installation drift")
            rows.append((name, sha256(raw).hexdigest()))
    require(sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest() == INSTALL, "unexpected build")


def fixture(root, archive):
    from qualification.shared_proof_reservation import SharedProofReservation
    from qualification import proof_components as proofs
    from qualification.unified_network import verify_certified
    from qualification.unified_rules import StandardNativeLedger
    from cryptogenesis import wallet

    require(digest(archive) == ARCHIVE, "unexpected public archive")
    with ZipFile(archive) as z:
        for name in z.namelist():
            if name.startswith(("nine/native/seals/", "nine/native/duties/")) or name in (
                    "nine/native/genesis.json", "nine/native/handoff-intake.json",
                    "nine/native/keyless-duty-audit.json"):
                z.extract(name, root)
    public = root / "nine/native"
    audited = json.loads(subprocess.check_output([sys.executable, "-I", "-B",
                         Path(__file__).with_name("audit_duties.py"), public]))
    require(audited == json.loads((public / "keyless-duty-audit.json").read_bytes()), "duty replay drift")
    require(audited["counts"]["performed_duties"] == 98 and audited["checkpoint"]["height"] == 41,
            "unexpected signed load")
    pool = root / "pool"
    pool.mkdir()
    SharedProofReservation.create(pool, 335544320)
    chain = StandardNativeLedger(wallet.read_json(public / "genesis.json"))
    require(chain.committee_test and "financial_authority" not in chain.genesis, "TEST only")
    snapshots = [SimpleNamespace(tip=chain.tip, height=0, chain_id=chain.chain_id)]
    with closing(SharedProofReservation(pool, 335544320)) as store:
        for h in range(1, 42):
            anchor = proofs.anchor(chain)
            record = proofs.load(public / "seals" / f"{h:08}", "seal", anchor)
            store.publish(root / str(h), proofs.prepare(record, "seal", anchor))
            chain = verify_certified(chain, record["seal"])
            snapshots.append(SimpleNamespace(tip=chain.tip, height=h, chain_id=chain.chain_id))
    require(snapshots[-1].tip == audited["checkpoint"]["tip"], "wrong final tip")
    return public, pool, snapshots, audited


def cpu():
    child = getrusage(RUSAGE_CHILDREN)
    return process_time() + child.ru_utime + child.ru_stime


def measure(root, library, public, pool, snapshots, shared):
    from cryptogenesis import codec, wallet
    from qualification import proof_components as proofs
    from qualification.operator_sync_lab import Service, cached
    from qualification.unified_network import verify_certified
    from qualification.unified_rules import StandardNativeLedger

    digests = [sha256() for _ in range(4)]
    before, start = cpu(), monotonic()
    with ExitStack() as stack:
        sinks = [StandardNativeLedger(wallet.read_json(public / "genesis.json")) for _ in digests]
        peers = SimpleNamespace(private=root, public_pool=pool, stack=stack, library=library,
                                archive=public, chain=snapshots[0])
        service = Service(peers) if shared else None
        for h, expected in enumerate(snapshots[1:], 1):
            if service:
                os.link(root / str(h) / "manifest.json", service.root / f"manifest-{h}")
                service.observe(expected)
            for i, sink in enumerate(sinks):
                anchor = proofs.anchor(sink)
                seal = (cached(service.root, anchor) if service else
                        proofs.load(root / str(h), "seal", anchor)["seal"])
                require(seal is not None, "missing packet")
                digests[i].update(sha256(codec.canonical(seal, max_bytes=2 * proofs.MAX_PROOF_BYTES)).digest())
                sinks[i] = verify_certified(sink, seal)
                require(sinks[i].tip == expected.tip, "subscriber diverged")
        if service:
            service.lose(peers)
    elapsed, charge = monotonic() - start, cpu() - before
    require(len({d.digest() for d in digests}) == 1, "signed packet mismatch")
    return {"mode": "shared" if shared else "direct", "cpu_s": round(charge, 6), "elapsed_s": round(elapsed, 6),
            "signed_trace_sha256": digests[0].hexdigest(), "subscriber_verifications": 4 * 41,
            "additional_service_verifications": 41 if shared else 0}


def main(archive, wheel):
    library = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]).resolve()
    check(wheel, library)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        public, pool, snapshots, audit = fixture(root, archive)
        rows = [measure(root, library, public, pool, snapshots, mode) for mode in (False, True, True, False)]
    require(len({r["signed_trace_sha256"] for r in rows}) == 1, "arms disagree")
    print(json.dumps({
        "scope": "Keyless TEST replay, four serial subscribers. Identical 41 signed seals. Direct compact local "
                 "read vs keyless process plus local packet read. Includes startup, packet hashing and verification. "
                 "Excludes mTLS, voting, durable signing, journal writes and live finality. No scale credit.",
        "source": LAB, "tree": TREE, "wheel_sha256": digest(wheel), "installed_inventory_sha256": INSTALL,
        "provider_sha256": PROVIDER, "archive_sha256": ARCHIVE, "script_sha256": digest(Path(__file__)),
        "archived_duties": audit["counts"], "live_performers": 0, "live_certificate_included": 0,
        "qualifying_trials": 0, "cpu_affinity_count": len(os.sched_getaffinity(0)), "rows": rows,
        "mean_cpu_seconds": {m: round(mean(r["cpu_s"] for r in rows if r["mode"] == m), 6)
                             for m in ("direct", "shared")}}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))

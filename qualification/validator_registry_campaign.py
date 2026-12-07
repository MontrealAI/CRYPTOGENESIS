"""Measure, sign and verify a source-bound TEST registry campaign."""

import argparse
from contextlib import closing
from decimal import Decimal, ROUND_CEILING, localcontext
import hashlib
from pathlib import Path
import platform
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis.codec import MAX_BYTES, canonical
from cryptogenesis.crypto import ALGORITHMS, OpenSSLCrypto
from cryptogenesis.wallet import new_keys, read_json, sign_message, write_json

from . import validator_registry as vr
from .validator_committee_risk import committee_risk, horizon_risk

ALGORITHMS_PQ = ("ml-dsa-65", "slh-dsa-sha2-128f")
SOURCE_FILES = (
    "qualification/validator_registry.py",
    "qualification/validator_committee_risk.py",
    "qualification/validator_registry_campaign.py",
    "tests/test_validator_registry.py",
)
SAMPLES = (1, 4, 7, 13, 31, 100, 1_000, 10_000, 100_000, 10**6, 10**9, vr.CAPACITY - 1, vr.CAPACITY)
SIZES = (127, 256, 511, 1024)
_SCHEMA = "sovereign-test-validator-registry-campaign-v1"


def _hash(label):
    return hashlib.sha256(("SOVEREIGN/TEST/REGISTRY-CAMPAIGN/v1/" + label).encode("ascii")).digest()


def _transcript(body):
    return b"SOVEREIGN/TEST/REGISTRY-CAMPAIGN-RECEIPT/v1/\0" + canonical(body)


def _decimal(fraction):
    with localcontext() as arithmetic:
        arithmetic.prec = 12
        arithmetic.rounding = ROUND_CEILING
        return str(Decimal(fraction.numerator) / Decimal(fraction.denominator))


def _checked(condition, description):
    if not condition:
        raise ValueError(description)


def _elapsed_us(start):
    return (perf_counter_ns() - start) // 1000


def _sources():
    source_root = Path(__file__).resolve().parent.parent
    return {name: hashlib.sha256((source_root / name).read_bytes()).hexdigest() for name in SOURCE_FILES}


def _records(count):
    return [(vr.CAPACITY - 1, _hash("identity/0"))] + [
        ((index * 982_451_653) % vr.CAPACITY, _hash(f"identity/{index}"))
        for index in range(1, count)
    ]


def _load(registry, records):
    root = registry.snapshot()
    for start in range(0, len(records), vr.MAX_BATCH):
        root = registry.apply(root, records[start:start + vr.MAX_BATCH])
    return root


def _independent_partition(registry, root, ordered):
    height = 28
    index = (vr.CAPACITY - 1) >> height
    proof = registry.prove_partition(root, height, index)
    records = [record for record in ordered if record[0] >> height == index]
    # The reconstruction has no access to SQLite or to the other partitions.
    rebuilt = vr.reconstruct_partition(height, index, records)
    _checked(rebuilt == proof.root, "partition reconstruction diverged")
    _checked(vr.verify_partition(root, proof) == len(ordered) - len(records), "partition rank diverged")
    return {"height": height, "index": index, "records": len(records), "digest": rebuilt.digest.hex()}


def _measured(root, registry, ordered, size):
    duty, seed, epoch = _hash("measurement/duty"), _hash("measurement/seed"), 1
    started = perf_counter_ns()
    ranks = vr.committee_ranks(root, size, epoch, duty, seed)
    selection_us = _elapsed_us(started)
    started = perf_counter_ns()
    proofs = tuple(registry.prove_rank(root, rank) for rank in ranks)
    generation_us = _elapsed_us(started)
    encoded = tuple(proof.encode() for proof in proofs)
    started = perf_counter_ns()
    observed = vr.verify_committee(root, size, epoch, duty, seed, tuple(map(vr.Proof.decode, encoded)))
    verification_us = _elapsed_us(started)
    _checked(observed == tuple(ordered[rank][1] for rank in ranks), "committee disagrees with sorted roster")
    return {
        "size": size,
        "selection_us": selection_us,
        "proof_generation_us": generation_us,
        "proof_decode_and_verification_us": verification_us,
        "total_proof_bytes": sum(map(len, encoded)),
        "maximum_proof_bytes": max(map(len, encoded)),
    }


def _representation():
    output = []
    raw_per_voter = sum(ALGORITHMS[alg].signature_bytes for alg in ALGORITHMS_PQ)
    # Current flat framing repeats the two signatures for each of three phase/application maps.
    b64_per_voter = 3 * sum(4 * ((ALGORITHMS[alg].signature_bytes + 2) // 3) for alg in ALGORITHMS_PQ)
    for population in SAMPLES:
        snapshot = _hash(f"synthetic-root/{population}")
        size = min(128, population)
        draws = []
        for _ in range(5):
            started = perf_counter_ns()
            ranks = vr.sample_ranks(population, size, snapshot, 1, _hash("duty"), _hash("seed"))
            draws.append(_elapsed_us(started))
        _checked(len(set(ranks)) == size and all(0 <= rank < population for rank in ranks),
                 "synthetic draw bounds failed")
        quorum = 2 * population // 3 + 1
        output.append({
            "represented_population": population,
            "sample_count": size,
            "median_selection_us": int(median(draws)),
            "rank_vector_sha256": hashlib.sha256(canonical(list(ranks))).hexdigest(),
            "flat_quorum": quorum,
            "flat_fault_budget": (population - 1) // 3,
            "flat_single_dual_pq_map_raw_signature_bytes": raw_per_voter * quorum,
            "flat_three_map_base64_signature_bytes": b64_per_voter * quorum,
        })
    return output


def _risk():
    return [
        {
            "adversarial_percent": share,
            "committee": size,
            "per_draw_upper_decimal": _decimal(committee_risk(vr.CAPACITY, vr.CAPACITY * share // 100, size)),
            "trillion_draw_union_upper_decimal": _decimal(
                horizon_risk(vr.CAPACITY, vr.CAPACITY * share // 100, size, vr.CAPACITY)
            ),
        }
        for share in (10, 20, 25, 30)
        for size in SIZES
    ]


def _snapshot(root):
    return {
        "registry": root.registry.hex(), "revision": root.revision, "count": root.root.count,
        "root": root.root.digest.hex(), "digest": root.digest.hex(),
    }


def _open_snapshot(data):
    root = vr.Snapshot(bytes.fromhex(data["registry"]), data["revision"],
                       vr.Node(bytes.fromhex(data["root"]), data["count"]))
    _checked(_snapshot(root) == data, "noncanonical campaign snapshot")
    return root


def run(count, output):
    if not 2 <= count <= 100_000:
        raise ValueError("campaign materialization bound is 2 through 100,000")
    records = _records(count)
    ordered = sorted(records)
    namespace = _hash("registry")
    duty, seed, epoch = _hash("receipt/duty"), _hash("receipt/seed"), 1
    boundary = vr.CAPACITY - 1
    changes = [(boundary, None), (boundary - 1, records[0][1])]
    with TemporaryDirectory(prefix="sovereign-validator-registry-") as temporary:
        path = Path(temporary) / "registry.db"
        with closing(vr.Registry(path, namespace)) as registry:
            started = perf_counter_ns()
            root = _load(registry, records)
            build_us = _elapsed_us(started)
            _checked(root.root.count == count, "materialized eligible count diverged")
            started = perf_counter_ns()
            _checked(vr.reconstruct_partition(vr.DEPTH, 0, ordered) == root.root,
                     "separate root reconstruction diverged")
            reconstruction_us = _elapsed_us(started)
            partition = _independent_partition(registry, root, ordered)
            measured = [_measured(root, registry, ordered, min(size, count)) for size in (13, 128, 1024)]
            size = min(8, count)
            ranks = vr.committee_ranks(root, size, epoch, duty, seed)
            proofs = tuple(registry.prove_rank(root, rank) for rank in ranks)
            witness = registry.prove(root, boundary)
            replay_target = registry.apply(root, changes)
            _checked(replay_target.root.count == count, "rotation changed eligible count")
        with closing(vr.Registry(path, namespace)) as reopened:
            _checked(reopened.snapshot() == replay_target, "restarted root diverged")
            absence = reopened.prove(replay_target, boundary)
            replacement = reopened.prove(replay_target, boundary - 1)
        started = perf_counter_ns()
        with closing(vr.Registry(path.with_name("restored.db"), namespace)) as restored:
            _checked(_load(restored, records) == root, "cold checkpoint replay diverged")
            _checked(restored.apply(root, changes) == replay_target, "cold transition replay diverged")
        replay_us = _elapsed_us(started)
        storage_bytes = path.stat().st_size

    crypto = OpenSSLCrypto()
    body = {
        "schema": _SCHEMA,
        "scope": "local materialized TEST fixture identities and synthetic cardinality sampling",
        "producer": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                     "machine": platform.machine(), "system": platform.system(), "openssl": crypto.version},
        "sources_sha256": _sources(),
        "materialized_fixture_count": count,
        "build_us": build_us,
        "database_bytes": storage_bytes,
        "cold_keyless_replay_us": replay_us,
        "separate_root_reconstruction_us": reconstruction_us,
        "independent_partition_reconstruction": partition,
        "independently_enrolled_operators": 0,
        "measured_committees": measured,
        "canonical_byte_limit": MAX_BYTES,
        "synthetic_cardinalities": _representation(),
        "selection_risk_model": _risk(),
        "witness": {
            "checkpoint": _snapshot(root),
            "successor": _snapshot(replay_target),
            "epoch": epoch, "duty": duty.hex(), "seed": seed.hex(),
            "committee": [proof.encode().hex() for proof in proofs],
            "prior": witness.encode().hex(), "revoked": absence.encode().hex(),
            "replacement": replacement.encode().hex(),
        },
    }
    keys = new_keys(crypto, ALGORITHMS_PQ)
    public = {algorithm: key.public_key for algorithm, key in keys.items()}
    authority = hashlib.sha256(canonical(public)).hexdigest()
    receipt = {"body": body, "public": public, "signatures": sign_message(crypto, keys, _transcript(body))}
    verify(receipt, authority, crypto)
    write_json(output, receipt)
    return authority


def verify(receipt, authority, crypto, *, replay=False):
    _checked(type(receipt) is dict and set(receipt) == {"body", "public", "signatures"}, "invalid receipt")
    body, public, signatures = (receipt[key] for key in ("body", "public", "signatures"))
    _checked(type(body) is dict and body.get("schema") == _SCHEMA, "incorrect campaign schema")
    _checked(type(public) is dict and type(signatures) is dict
             and set(public) == set(signatures) == set(ALGORITHMS_PQ), "both native PQ families are required")
    _checked(hashlib.sha256(canonical(public)).hexdigest() == authority, "campaign authority pin mismatch")
    transcript = _transcript(body)
    for algorithm in ALGORITHMS_PQ:
        _checked(crypto.verify(algorithm, public[algorithm], signatures[algorithm], transcript),
                 "invalid native PQ campaign signature")
    _checked(body["sources_sha256"] == _sources(), "campaign source files differ")
    witness = body["witness"]
    root, successor = (_open_snapshot(witness[key]) for key in ("checkpoint", "successor"))
    _checked(root.registry == successor.registry and root.revision + 1 == successor.revision
             and root.root.count == successor.root.count == body["materialized_fixture_count"],
             "unexpected campaign checkpoint transition")
    size = min(8, root.root.count)
    _checked(type(witness["committee"]) is list and len(witness["committee"]) == size,
             "incorrect campaign committee size")
    proofs = tuple(vr.Proof.decode(bytes.fromhex(entry)) for entry in witness["committee"])
    vr.verify_committee(root, size, witness["epoch"], bytes.fromhex(witness["duty"]),
                        bytes.fromhex(witness["seed"]), proofs)
    prior, absent, replacement = (
        vr.Proof.decode(bytes.fromhex(witness[key])) for key in ("prior", "revoked", "replacement")
    )
    _checked(prior.slot == absent.slot == vr.CAPACITY - 1 and prior.identity is not None
             and absent.identity is None and replacement.slot == vr.CAPACITY - 2
             and replacement.identity == prior.identity, "incorrect campaign boundary rotation")
    vr.verify_proof(root, prior)
    vr.verify_proof(successor, absent)
    vr.verify_proof(successor, replacement)
    if replay:
        count = root.root.count
        _checked(2 <= count <= 100_000, "campaign replay materialization bound")
        records = _records(count)
        boundary = vr.CAPACITY - 1
        changes = [(boundary, None), (boundary - 1, records[0][1])]
        with TemporaryDirectory(prefix="sovereign-validator-registry-replay-") as temporary:
            path = Path(temporary) / "replay.db"
            with closing(vr.Registry(path, root.registry)) as restored:
                _checked(_load(restored, records) == root, "replayed checkpoint mismatch")
                _checked(restored.apply(root, changes) == successor, "replayed transition mismatch")
        def without_timing(rows):
            return [{key: value for key, value in row.items() if key != "median_selection_us"} for row in rows]

        _checked(without_timing(body["synthetic_cardinalities"]) == without_timing(_representation())
                 and body["selection_risk_model"] == _risk(), "synthetic scaling or sampling-risk model differs")
    return root.digest.hex()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("run")
    start.add_argument("output", type=Path)
    start.add_argument("--records", type=int, default=10_000)
    check = commands.add_parser("verify")
    check.add_argument("receipt", type=Path)
    check.add_argument("--authority", required=True, help="separately retained SHA-256 fingerprint")
    check.add_argument("--replay", action="store_true", help="rebuild both checkpoints from fixture records")
    args = parser.parse_args()
    if args.action == "run":
        print(run(args.records, args.output))
    else:
        print(verify(read_json(args.receipt), args.authority, OpenSSLCrypto(), replay=args.replay))


if __name__ == "__main__":
    main()

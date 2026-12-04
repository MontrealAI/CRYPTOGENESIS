"""Progressively qualify native accounts, live peers and candidate PQ committee costs.

No financial genesis, live production wallet, or existing chain is used.
Larger-committee signature probes are NOT native finality or network benchmarks.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import shutil
from time import perf_counter_ns

# Three reservations on ONE fresh chain per profile. Each profile starts fresh.
PROFILES = {
    "smoke": (64, 256, 1024),
    "pilot": (4096, 16384, 65536),
    "extended": (65536, 131072, 262144),
}
SEATS = (4, 7, 13, 25, 49, 97, 193)
REVIEWED = ("qualification/stellar_state_waves.py", "qualification/civilization_scale_ramp.py")
SCOPE = "Disposable valueless research, common administration; no financial activation"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def committee(n):
    require(type(n) is int and n >= 4 and (n - 1) % 3 == 0, "require n=3f+1")
    f = (n - 1) // 3
    q = 2 * f + 1
    require(2 * q - n > f and n - f == q, "invalid equal-weight quorum arithmetic")
    return f, q


def wire_bytes(obj):
    # Unbounded diagnostic serialization only; do not pass oversized maps to native consensus.
    return len(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))


def fresh(path):
    require(not path.exists(), "select a new output directory")
    require(path.parent.is_dir(), "create the output parent first")


def producer(path, targets, backend, workers):
    from qualification import native_account_expansion as campaign
    from qualification.stellar_state_waves import Waves, inventory
    from cryptogenesis import wallet
    fresh(path)
    # Initial resource guard, not a forecast or a replacement for host monitoring.
    require(shutil.disk_usage(path.parent).free >= (1024**3 + targets[-1] * 100_000),
            "insufficient free disk for conservative history and snapshot allowance")
    waves = Waves(path, targets)
    waves.reviewed = REVIEWED
    result = campaign.certify(path, initial=targets[0], next_capacity=targets[1],
                              backend=backend, state_waves=waves, workers=workers)
    require([item["certified_accounts"] for item in waves.checked] == list(targets),
            "missing authenticated account wave")
    report = {"schema": "sovereign.civilization-scale-ramp.v1", "scope": SCOPE,
              "source": result["source"], "targets": list(targets), "head": result["head"],
              "cohorts": waves.checked, "timings": waves.measurements,
              "refusals": waves.refusals, "inventory": inventory(path),
              "canonical_history_bytes": waves.total_bytes,
              "native_certification": result}
    wallet.write_json(path / "ramp.json", report)
    return report


def cold(path, targets, backend, pin, source):
    from qualification import native_account_expansion as campaign
    from qualification.stellar_state_waves import Waves, inventory
    from qualification.checkpoint_sync import state_head
    from cryptogenesis import ledger, wallet
    from cryptogenesis.codec import canonical
    report = wallet.read_json(path / "ramp.json")
    issued = wallet.read_json(path / "certification.json")
    revision, current_files = campaign._source(campaign.REVIEWED + REVIEWED)
    require(source == revision == report["source"] == issued["source"], "source mismatch")
    require(issued["source_files"] == current_files, "writer file digest mismatch")
    require(report["schema"] == "sovereign.civilization-scale-ramp.v1" and
            report["head"] == issued["head"] == pin and report["targets"] == list(targets),
            "incorrect external head or cohort profile")
    refusals = [f"{i:02d}.json" for i in range(1, 9)]
    require(report["refusals"] == refusals and
            {p.name for p in (path / "refusals").iterdir()} == set(refusals),
            "refusal inventory mismatch")
    controls = [wallet.read_json(path / "refusals" / name) for name in refusals]
    require([item["ordinal"] for item in controls] == list(range(1, len(controls) + 1)),
            "refusal ordering mismatch")
    require(Counter(x["case"] for x in controls) == {
        "wrong storage-review key": 1, "minority governors": 1, "stale migration": 1,
        "same reservation": 1, "missing individual owner proof": 1, "above signed reservation": 3,
    }, "missing refusal evidence")
    waves = Waves(path, targets, record=False)
    checked = []
    def observe(chain, seal):
        waves.observe(chain, len(canonical(seal)))
        for item in controls:
            if item["before"]["height"] != chain.height:
                continue
            require(state_head(chain) == item["before"], "refusal on different prefix")
            try:
                chain.prepare_block([item["input"]])
            except ledger.LedgerError as error:
                require(str(error) == item["reason"] and state_head(chain) == item["before"],
                        "refusal changed state or reason")
                checked.append(item["ordinal"])
            else:
                raise ValueError("replayed invalid proposal was admitted")
    replay = campaign.verify(path, pin, backend=backend, observe=observe)
    require(replay["certified_accounts"] == targets[-1], "terminal count mismatch")
    require(waves.checked == report["cohorts"] and
            [x["certified_accounts"] for x in waves.checked] == list(targets),
            "cold replay did not reproduce each authenticated cohort")
    require(sorted(checked) == list(range(1, len(controls) + 1)), "missing replayed refusals")
    require(waves.total_bytes == report["canonical_history_bytes"] and
            inventory(path) == report["inventory"], "history or inventory differs")
    require(replay["supply"] == issued["terminal_supply"], "supply mismatch")
    return {"schema": "sovereign.civilization-scale-ramp-cold.v1", "source": source,
            "scope": SCOPE, "head": pin, "cohorts": waves.checked, "cold_timings": waves.measurements,
            "native_replay": replay, "refusals_replayed": len(checked)}


def pq_probe(backend, stop):
    from cryptogenesis import ledger, wallet
    from cryptogenesis.codec import canonical, MAX_BYTES
    keys, seen, rows = [], set(), []
    for n in SEATS:
        if n > stop:
            break
        f, q = committee(n)
        begin = perf_counter_ns()
        for _ in range(len(keys), n):
            pair = wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
            for key in pair.values():
                require(key.public_key not in seen, "duplicate public key")
                seen.add(key.public_key)
            keys.append(pair)
        keygen = perf_counter_ns() - begin
        msg = b"SOVEREIGN/civilization-scale-lab/v1\x00" + canonical({"seats": n, "quorum": q})
        begin = perf_counter_ns()
        votes = {f"validator-{i:06d}": wallet.sign_message(backend, keys[i], msg) for i in range(q)}
        signing = perf_counter_ns() - begin
        begin = perf_counter_ns()
        for i, signatures in enumerate(votes.values()):
            require(set(signatures) == set(ledger.PQ_ONLY_ALGORITHMS), "missing PQ family")
            for suite, signature in signatures.items():
                require(backend.verify(suite, keys[i][suite].public_key, signature, msg),
                        "synthetic signature failed verification")
        verification = perf_counter_ns() - begin
        for suite, sig in next(iter(votes.values())).items():
            require(not backend.verify(suite, keys[0][suite].public_key, sig, msg + b"!"),
                    "mutated transcript admitted")
        size = wire_bytes(votes)
        rows.append({"candidate_seats": n, "fault_budget": f, "quorum": q,
                     "native_seat_count_supported": n in (4, 7),
                     "actual_generated_dual_keypairs": n, "verified_signatures": 2*q,
                     "synthetic_vote_map_bytes": size,
                     "fits_current_certificate_reservation": size <= MAX_BYTES - ledger.MAX_BLOCK_BODY_BYTES,
                     "fits_current_max_object_bytes": size <= MAX_BYTES,
                     "incremental_keygen_ns": keygen, "sign_ns": signing, "verify_ns": verification,
                     "mutated_transcript_refused": True, "native_consensus_qualified": False})
    return {"schema": "sovereign.civilization-scale-pq-probe.v1", "scope": SCOPE,
            "kind": "real PQ cryptography over synthetic transcripts; no consensus or network claim",
            "rows": rows}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("certify", "verify", "pq-probe"))
    p.add_argument("directory", type=Path)
    p.add_argument("--profile", choices=tuple(PROFILES), default="smoke")
    p.add_argument("--libcrypto", type=Path, required=True)
    p.add_argument("--workers", type=int, choices=range(1, 17), default=4)
    p.add_argument("--max-seats", type=int, choices=SEATS, default=49)
    p.add_argument("--head", type=Path)
    p.add_argument("--source")
    args = p.parse_args()
    from qualification.unified_network import StandardCrypto
    from cryptogenesis import wallet
    backend = StandardCrypto(memory_library=str(args.libcrypto))
    targets = PROFILES[args.profile]
    if args.action == "certify":
        result = producer(args.directory, targets, backend, args.workers)
    elif args.action == "verify":
        if args.head is None or args.source is None:
            p.error("verify requires a separately retained head and exact source")
        result = cold(args.directory, targets, backend, wallet.read_json(args.head), args.source)
    else:
        fresh(args.directory)
        result = pq_probe(backend, args.max_seats)
        args.directory.mkdir(mode=0o700)
        wallet.write_json(args.directory / "pq-probe.json", result)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

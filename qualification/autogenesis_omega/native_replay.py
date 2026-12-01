"""Replay governed valueless histories with the separately built public-only providers."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
import resource
from time import perf_counter_ns

from qualification.live_migration_campaign import replay
from qualification.reserve_verifier import _ReplayCrypto, open_verifiers


def verify(sqisign, faest, cmake_root, campaigns):
    started = perf_counter_ns()
    with open_verifiers(sqisign, faest, cmake_root=cmake_root) as providers:
        crypto = _ReplayCrypto(*providers)
        records = []
        for directory, chain_id, tip in campaigns:
            path = Path(directory)
            result = replay(path, crypto, chain_id, tip)
            with (path / "ledger.jsonl").open("rb") as ledger:
                result["ledger_sha256"] = file_digest(ledger, "sha256").hexdigest()
            records.append(result)
        identity = [provider.identity for provider in providers]
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"schema": "cryptogenesis.autogenesis-omega.native-replay.v1",
            "providers": identity, "incumbent": crypto.standard.version,
            "records": records, "cost": {"wall_ns": perf_counter_ns() - started,
                                         "own_cpu_seconds": own.ru_utime + own.ru_stime,
                                         "children_cpu_seconds": children.ru_utime + children.ru_stime,
                                         "own_peak_rss_kib": own.ru_maxrss,
                                         "children_largest_rss_kib": children.ru_maxrss},
            "production_authority": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", type=Path, required=True)
    parser.add_argument("--faest-archive", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--campaign", nargs=3, action="append", required=True,
                        metavar=("DIRECTORY", "CHAIN_ID", "TIP"))
    args = parser.parse_args()
    if not 1 <= len(args.campaign) <= 4:
        parser.error("provide one to four public campaigns")
    try:
        result = verify(args.sqisign_archive, args.faest_archive, args.cmake_root, args.campaign)
    except (ValueError, OSError) as error:
        parser.exit(1, f"public migration replay stopped: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

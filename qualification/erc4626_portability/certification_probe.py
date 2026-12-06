from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from inspect import getfile
import json
from pathlib import Path
from subprocess import check_output
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis.ledger import Ledger
from qualification.erc4626_portability import comparison, qualify
from qualification.unified_network import StandardCrypto


def measured(original, name, calls, elapsed):
    def observed(*args, **kwargs):
        start = perf_counter_ns()
        try:
            return original(*args, **kwargs)
        finally:
            elapsed[name] += perf_counter_ns() - start
            calls[name] += 1
    return observed


def main():
    parser = ArgumentParser()
    parser.add_argument("fixture", type=Path)
    parser.add_argument("worker", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--recorded", type=Path)
    parser.add_argument("--libcrypto", type=Path)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    compilation = args.fixture / "compiled.json"
    audit = qualify.Audit(json.loads(compilation.read_bytes()), args.fixture / "inputs")
    results = []
    for trial in range(args.repetitions):
        calls, elapsed = Counter(), Counter()
        directory = args.output / f"trial-{trial + 1}"
        with ExitStack() as scope:
            exchanges = scope.enter_context(comparison.measured_engine("revm", args.worker))
            for owner, name in ((Ledger, "_execute"), (Ledger, "_owned_state_commitment"),
                                (StandardCrypto, "sign"), (StandardCrypto, "verify")):
                scope.enter_context(patch.object(owner, name, measured(getattr(owner, name), name, calls, elapsed)))
            if args.recorded:
                directory.mkdir()
                pins = args.recorded / "native-recipient-pin.json"
                qualify.replay_native(audit, directory, args.recorded / "native-public", pins,
                                      libcrypto=args.libcrypto)
                report = json.loads((directory / "native-keyless.json").read_bytes())
            else:
                backend = StandardCrypto(memory_library=args.libcrypto) if args.libcrypto else None
                report = qualify.execute_native(audit, directory, backend=backend)
        row = {"elapsed_ns": report["elapsed_ns"], "phases": report.get("phase_ns", {}),
               "calls": dict(calls), "inclusive_nanoseconds": dict(elapsed), "worker": exchanges}
        if args.recorded:
            row["replay"] = report
        else:
            row.update({"head": report["head"], "cases": len(report["rows"]), "supply": report["supply"]})
        results.append(row)
        print(json.dumps(row, sort_keys=True), flush=True)
    qualify.record(args.output / "probe.json", {
        "source": check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "ledger_sha256": sha256(Path(getfile(Ledger)).read_bytes()).hexdigest(),
        "fixture_sha256": qualify.hash_file(compilation), "trials": results,
        "libcrypto_sha256": qualify.hash_file(args.libcrypto) if args.libcrypto else None,
    })


if __name__ == "__main__":
    main()

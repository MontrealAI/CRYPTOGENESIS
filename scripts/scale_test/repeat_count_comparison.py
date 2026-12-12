"""Read the original offline joint screen plus the four declared 49-member repeats.

Supply the separate benchmark checkout at 31d49d87a15d02700529bea559ac0c620670683b.
Run with python -I and its original installed wheel. No TEST operators are started.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from qualification.validation_transcendence import require

DATA = "64f7c97d56aa231268f1dc1f5e93fcb6f024c7c32c1b7dbea423796a2123f2b7"
REPORT = "bd8f3122e6c74fd5991ce45e4998f2b90102c8a6b74c2526386a4056482cb4df"
BENCH = "c7e0403725ad0169a99258ac38ed06478424d786189e9b6293d5ce7a53e1dd2a"


def review(checkout, data):
    package = checkout.resolve()/"scripts"/"scale_test"
    saved = package/"receipts"/"joint-screen.zip"
    for path, expected in ((package/"pool_report.py", REPORT), (package/"pool_bench.py", BENCH),
                           (saved, DATA)):
        require(sha256(path.read_bytes()).hexdigest() == expected, "changed comparison inputs")
    sys.path.insert(0, str(package))
    import pool_report as report
    require(Path(report.__file__).resolve() == package/"pool_report.py"
            and Path(report.b.__file__).resolve() == package/"pool_bench.py", "mixed report tools")
    rows, chains = [], set()
    additions = [(p,49,s) for p in (4,8) for s in report.b.SEEDS[1:]]
    original = report.CASES
    try:
        # Only extend the case list in this reader. Preserve the independent
        # report's original build, signatures, duty, settlement and cost rules.
        report.CASES = original + additions
        with ZipFile(saved) as base:
            for case in ((n,49,s) for n in (2,4,8) for s in report.b.SEEDS):
                name = report.folder(case)
                def load(key):
                    path = name+"/"+key+".json"
                    if case in additions:
                        return data[name][key]
                    return report.read(base.read(path))
                plan, receipt = load("plan"), load("receipt")
                rows.extend(report.audit(plan, receipt, case))
                for proof in receipt["proofs"]:
                    chain = proof["checkpoint"]["chain_id"]
                    require(chain not in chains, "duplicate history")
                    chains.add(chain)
    finally:
        report.CASES = original
    require(len(rows) == 63 and len(chains) == 42, "incomplete matched comparison")
    results = list(report.summaries(rows))
    require(all(s["runs"] == 3 and not s["rankable"] for s in results), "misclassified trial")
    return dict(summary=report.csv_bytes(results), windows=report.csv_bytes(rows),
                contrasts=report.csv_bytes(list(report.contrasts(rows))))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    require(sys.flags.isolated, "use isolated Python")
    rows = review(args.checkout, json.loads(args.input.read_bytes()))
    args.output.mkdir(mode=0o700)
    for key, content in rows.items():
        (args.output/(key+".csv")).write_bytes(content)
        print(key, sha256(content).hexdigest())

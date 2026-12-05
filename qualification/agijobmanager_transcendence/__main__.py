"""Generate and audit a valueless funded-Job qualification."""

from argparse import ArgumentParser
import json
from pathlib import Path
import sys

from . import audit, budget, captures, plan


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    freeze = actions.add_parser("freeze", help="write an immutable workload descriptor")
    freeze.add_argument("population", type=int)
    freeze.add_argument("path", type=Path)
    freeze.add_argument("--funded-only", action="store_true", help="freeze a distinct mock capitalization arm")
    freeze.add_argument("--resources", type=Path, help="bind a measured resource envelope and stream the funded checkpoint")
    generate = actions.add_parser("jobs", help="stream the workload records")
    generate.add_argument("plan", type=Path)
    verify = actions.add_parser("audit", help="reconcile one lane's checkpoint observations")
    verify.add_argument("plan", type=Path)
    verify.add_argument("evidence", type=Path)
    verify.add_argument("funded_jobs", type=Path)
    verify.add_argument("--terminal-jobs", type=Path)
    compare = actions.add_parser("compare", help="compare two economic audits")
    compare.add_argument("native", type=Path)
    compare.add_argument("ethereum", type=Path)
    allowance = actions.add_parser("allowance", help="check cumulative ERC-20 authority from an opening capture")
    allowance.add_argument("plan", type=Path)
    allowance.add_argument("terms", type=Path)
    normalize = actions.add_parser("normalize", help="write a normalized economic transcript from adapter captures")
    normalize.add_argument("plan", type=Path)
    normalize.add_argument("lane", choices=("native", "ethereum"))
    normalize.add_argument("capture", type=Path)
    normalize.add_argument("output", type=Path)
    normalize.add_argument("--terminal", action="store_true", help="include the captured terminal checkpoint")
    normalize.add_argument("--native-employer", help="Native EVM employer address from the verified opening binding")
    args = parser.parse_args(argv)
    try:
        if args.action == "freeze":
            resources = audit.load_evidence(args.resources) if args.resources else None
            raw = plan.plan_bytes(args.population, funded_only=args.funded_only, resources=resources)
            with args.path.open("xb") as output:
                output.write(raw)
            return 0
        if args.action == "compare":
            result = audit.compare(audit.load_evidence(args.native), audit.load_evidence(args.ethereum))
        else:
            frozen, pin = plan.load_plan(args.plan)
            if args.action == "jobs":
                for row in plan.jobs(frozen["population"]):
                    print(json.dumps(row, sort_keys=True, separators=(",", ":")))
                return 0
            if args.action == "normalize":
                if args.lane == "native":
                    observations = captures.from_native(args.capture, pin, args.native_employer, args.terminal)
                else:
                    observations = captures.from_geth(args.capture, frozen, pin, args.terminal)
                captures.write(args.output, *observations)
                return 0
            if args.action == "allowance":
                result = budget.allowance_envelope(frozen, pin, audit.load_evidence(args.terms))
            else:
                result = audit.reconcile(frozen, pin, audit.load_evidence(args.evidence), args.funded_jobs, args.terminal_jobs)
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"qualification refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

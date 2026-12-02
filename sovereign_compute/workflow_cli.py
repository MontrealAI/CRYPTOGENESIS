"""Connect a local companion to the evidence-only native Job workbench."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json, write_json
from qualification.native_history import NativeHistory, seal_reader

from .workflow import Workbench


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("enroll", "enroll-milestones", "next", "retain", "retain-artifact", "eligible", "discover", "invalidate"))
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--seals", type=Path, required=True)
    parser.add_argument("--chain", required=True)
    parser.add_argument("--tip", required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--data", type=Path, required=True, help="local companion arguments")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    replay = NativeHistory(read_json(args.genesis), args.chain, seal_reader(args.seals), retain_blocks=False)
    ledger, _ = replay.advance(args.height, args.tip)
    data = read_json(args.data)
    with Workbench(args.store, args.chain) as workbench:
        if args.action in ("enroll", "enroll-milestones", "invalidate"):
            registry = read_json(Path(data["registry"]))
            signed = read_json(Path(data["record"]))
            artifact = Path(data["artifact"])
            if args.action == "enroll":
                result = workbench.enroll(ledger, registry, data["registry_pin"], signed, artifact, **data["mission"])
            elif args.action == "enroll-milestones":
                result = workbench.enroll_milestones(ledger, registry, data["registry_pin"], signed, artifact, **data["mission"])
            else:
                result = {"invalidation": workbench.invalidate(ledger, registry, data["registry_pin"], signed,
                                                              artifact, now=data["now"])}
        elif args.action == "next":
            result = workbench.next(ledger, data["job"], data["actor"], docket=data.get("docket"),
                                    decision=data.get("decision"))
        elif args.action == "retain":
            result = workbench.retain(ledger, data["job"], data["docket"], dependencies=data.get("dependencies", ()))
        elif args.action == "retain-artifact":
            result = workbench.retain_artifact(ledger, data["job"], data["terms"], data["artifact"])
        elif args.action == "discover":
            result = {"matches": workbench.discover(data["use"])}
        else:
            result = {"eligible": workbench.eligible(data["reference"])}
    if args.output:
        write_json(args.output, result)
    else:
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()

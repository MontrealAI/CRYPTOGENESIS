"""Run or verify the bounded STELLAR GENESIS economic specification and exact arithmetic checks."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from qualification import stellar_domain_model as domain, stellar_unit_refinement as refinement


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("qualification/stellar_genesis_bounds.json", "qualification/stellar_domain_model_profile.json",
           "qualification/stellar_domain_model.py", "qualification/stellar_unit_refinement.py",
           "qualification/formal/StellarUnitRefinement.smt2", "qualification/stellar_formal.py")


def results(engine="z3"):
    return {"schema": "sovereign.stellar-genesis.formal-receipt.v1", "financial_authority": False,
            "source_files_sha256": {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in SOURCES},
            "bounds": json.loads(domain.PROFILE.read_bytes()), "escrow": domain.explore(),
            "weakened_abstract_controls": domain.abstract_controls(), "representation": refinement.qualify(engine)}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("ascii")


def main():
    parser = ArgumentParser(description=__doc__)
    choices = parser.add_subparsers(dest="action", required=True)
    create = choices.add_parser("certify")
    create.add_argument("--output", type=Path)
    verify = choices.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    for command in (create, verify):
        command.add_argument("--engine", choices=("z3", "cvc5"), default="z3")
    args = parser.parse_args()
    computed = encode(results(args.engine))
    if args.action == "verify":
        domain.require(args.receipt.read_bytes() == computed, "frozen inputs, formal observations or source differ")
    elif args.output:
        with args.output.open("xb") as stream:
            stream.write(computed)
    else:
        print(computed.decode(), end="")
        return
    print(sha256(computed).hexdigest())


if __name__ == "__main__":
    main()

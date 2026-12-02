"""Export application proofs and verify them against a root obtained separately."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json, write_json

from . import proof_bundle


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    exporter = commands.add_parser("create")
    exporter.add_argument("source", type=Path, help="native genesis and seals directory")
    exporter.add_argument("pins", type=Path, help="separately retained chain, height, tip and state root")
    exporter.add_argument("selection", type=Path, help="JSON list of [section, record] pairs")
    exporter.add_argument("output", type=Path)
    verifier = commands.add_parser("verify")
    verifier.add_argument("bundle", type=Path)
    verifier.add_argument("selection", type=Path)
    verifier.add_argument("--state-root", required=True)
    parser_args = parser.parse_args(argv)
    selected = read_json(parser_args.selection)
    if parser_args.action == "create":
        chain = proof_bundle.load_history(parser_args.source, read_json(parser_args.pins))
        write_json(parser_args.output, proof_bundle.create(chain, selected))
    else:
        result = proof_bundle.verify(read_json(parser_args.bundle), parser_args.state_root, selected)
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()

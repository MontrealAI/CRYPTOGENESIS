"""Verify a detached interval packet with a separately delivered anchor and request."""

from argparse import ArgumentParser
import json
from pathlib import Path

from . import aggregate, group


def _read(path):
    with path.open("rb") as source:
        return source.read(aggregate.MAX_WIRE + 1)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--anchor", required=True, type=Path)
    parser.add_argument("--anchor-sha", required=True)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--packet", required=True, type=Path)
    parser.add_argument("--compressed", action="store_true")
    args = parser.parse_args()
    try:
        group.hex_bytes(args.anchor_sha)
        anchor = aggregate.read_wire(_read(args.anchor))
        if args.anchor_sha != aggregate.digest(anchor):
            raise ValueError("external trust anchor does not match the supplied file")
        request = aggregate.read_wire(_read(args.request))
        packet = aggregate.read_wire(_read(args.packet), compressed=args.compressed)
        result = aggregate.verify(anchor, request, packet)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps({"sums": result}))


if __name__ == "__main__":
    main()

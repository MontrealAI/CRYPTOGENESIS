"""Construct and independently review public observation packets."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.research_storage import read_bounded
from .index import Index, encode
from .review import verify


def write(path, content):
    data = encode(content)
    with path.open("xb") as output:
        output.write(data)


def read(path):
    return loads(read_bounded(path, MAX_BYTES))


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("produce", help="produce a packet and proposed trust anchor from original evidence")
    build.add_argument("domain", choices=("history", "proof"))
    build.add_argument("--output", required=True, type=Path)
    build.add_argument("--root", required=True, type=Path)
    build.add_argument("--mode", choices=("shared", "paths"), default="shared")
    build.add_argument("prefix", nargs="+")
    review = commands.add_parser("review", help="use a trust anchor acquired independently of the packet")
    review.add_argument("--root", required=True, type=Path)
    review.add_argument("--packet", required=True, type=Path)
    review.add_argument("--output", required=True, type=Path)
    review.add_argument("prefix", nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "produce":
            from .sources import SCOPE, SOURCES

            records, _ = SOURCES[args.domain]()
            index = Index(records, SCOPE[args.domain])
            packet = index.disclose(args.prefix, args.mode)
            if args.output.exists() or args.root.exists() or args.root.resolve() == args.output.resolve():
                raise ValueError("choose distinct new files for the proposal and packet")
            write(args.output, packet)
            write(args.root, index.pin)
        else:
            write(args.output, verify(read(args.root), args.prefix, read(args.packet)))
    except (KeyError, TypeError, OSError, ValueError) as error:
        parser.exit(1, f"scoped observation stopped: {error}\n")


if __name__ == "__main__":
    main()

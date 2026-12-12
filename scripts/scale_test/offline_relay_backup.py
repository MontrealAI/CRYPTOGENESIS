"""Convert only the signed full two-pool fixture to the live exchange's feed order.

The original 834-entry feed is retained and verified separately. These inputs
exercise the network worker's 509-record routing, without network or live credit.
"""
from argparse import ArgumentParser
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import wallet
from qualification.validation_transcendence import require
from qualification import federation_rehearsal as drill

if __package__:
    from . import cold_rehearsal as cold
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cold_rehearsal as cold


def route(slot):
    require(type(slot) is int and slot in (0, 1), "two domains only")
    before = 1-slot
    # Each fixture stored slot 0 h1..416, slot 1 h1..416, then the other
    # slot's claim and cancel. Follow qualification.federation_pool.exercise.
    def records(s, start, end):
        return range(416*s+start, 416*s+end+1)
    return [*records(before, 1, 91), *records(slot, 1, 91),
            *records(before, 92, 416), 833, 834]


def prepare(source, request, dest):
    require(request["scope"] == "offline signed TEST only" and request["checkpoint"]["height"] == 420
            and drill.inventory(source) == {k:request["pin"][k] for k in ("bytes","backup_sha256")},
            "fixture inventory changed")
    dest.mkdir(mode=0o700)
    with TemporaryDirectory(dir=source.parent) as tmp:
        root = Path(tmp)
        feed = root/"verified-feed"
        feed.mkdir()
        for path in drill.public_files(source):
            relative = path.relative_to(source)
            if relative.parts[0] == "verified-feed" and path.name[0].isdigit():
                continue
            (root/relative).parent.mkdir(parents=True, exist_ok=True)
            os.link(path, root/relative)
        for step, number in enumerate(route(request["slot"]), 1):
            os.link(source/"verified-feed"/f"{number:012d}.json", feed/f"{step:012d}.json")
        pin = cold.pack(root, dest/"relay.zip")
        wallet.write_json(dest/"request.json", dict(request, pin=pin, fixture_sha256=request["pin"]["archive_sha256"]))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, help="verified original offline backup directory")
    cli.add_argument("request", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    prepare(args.source, wallet.read_json(args.request), args.output)

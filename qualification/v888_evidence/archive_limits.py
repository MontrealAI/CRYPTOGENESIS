"""Run separately against stock and expanded packages. Synthetic framing tests only."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import archive, codec
from cryptogenesis.node import NodeError


class Counter:
    """Exercise native archive framing without claiming block verification."""
    def __init__(self, genesis, *, crypto):
        self.chain_id = "test"
        self.tip = "fixture"
        self.height = 0

    def commit(self, item):
        if item != {}:
            raise ValueError("unexpected fixture")
        self.height += 1


def limits(mib):
    header = codec.canonical(dict(format="cryptogenesis.archive.v1", genesis={})) + b"\n"
    height = mib
    footer = codec.canonical(dict(format="cryptogenesis.archive.end.v1", height=height,
                                  tip="fixture", chain_id="test")) + b"\n"
    with TemporaryDirectory() as temp:
        path = Path(temp) / "archive.jsonl"

        def rejected(reason):
            try:
                archive.verify_archive(path, ledger_type=Counter)
            except NodeError as exc:
                if reason in str(exc):
                    return
                raise
            raise AssertionError("accepted invalid fixture")

        line = b"{}".ljust(1024**2 - 1) + b"\n"
        with path.open("xb") as stream:
            stream.write(header)
            for _ in range(height-1):
                stream.write(line)
            stream.write(line[:-(len(header)+len(footer)+1)] + b"\n")
            stream.write(footer)
        if path.stat().st_size != mib * 1024**2:
            raise AssertionError("wrong boundary")
        if archive.verify_archive(path, ledger_type=Counter).height != height:
            raise AssertionError("incomplete boundary")
        with path.open("r+b") as stream:
            stream.seek(-1, 2)
            stream.write(b" \n")
        rejected("budget")
        path.write_bytes(header + b"{}\n")
        rejected("incomplete")
        path.write_bytes(header + footer)
        rejected("footer")
        path.write_bytes(header + b"x" * (codec.MAX_BYTES + 3))
        rejected("oversized")
        path.write_bytes(header + b"{}\n" * 10001)
        rejected("block verification budget")
    print(mib, "MiB framing | 6 cases passed")


if __name__ == "__main__":
    if sys.argv[1:] not in (["64"], ["128"]):
        sys.exit("usage: archive_limits.py 64|128")
    limits(int(sys.argv[1]))

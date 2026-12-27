"""Reproduce a byte-volume test on the exact #356 public laboratory fixture."""
import hashlib
from pathlib import Path
import sys

SOURCE = "cec057fe689a88b39457cd37b9d79d2adf07d8fb314ff728caecf32d92d76352"


def pad(source, output):
    src = hashlib.sha256()
    dst = hashlib.sha256()
    with source.open("rb") as stream, output.open("xb") as out:
        for i in range(622):
            line = stream.readline(2 * 1024**2 + 2)
            if not line.endswith(b"\n"):
                raise ValueError("invalid fixture")
            src.update(line)
            if 1 <= i <= 620:
                line = line[:-1] + b" " * 131072 + b"\n"
            dst.update(line)
            out.write(line)
        if stream.read(1) or src.hexdigest() != SOURCE:
            raise ValueError("incorrect fixture, discard output")
    return dst.hexdigest(), output.stat().st_size


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: replay_padding.py ORIGINAL_356_HISTORY NEW_FIXTURE")
    print(*pad(Path(sys.argv[1]), Path(sys.argv[2])))

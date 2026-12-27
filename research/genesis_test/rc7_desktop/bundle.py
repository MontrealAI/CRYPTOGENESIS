"""Build a byte-reproducible outer ZIP without changing the reviewed Linux pair."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PAIR = "SOVEREIGN-TEST-RC7-Pair.zip"


def bundle(source, destination):
    data = source.read_bytes()
    if sha256(data).hexdigest() != "3cc5bd8cf766c579e244fdd6c60e4834eb8af89750e58a7c7e50a6a31517b875":
        raise ValueError("RC7 pair mismatch")
    payload = {PAIR: data, "start.py": (HERE / "start.py").read_bytes(), "START.md": (HERE / "START.md").read_bytes()}
    with ZipFile(destination, "x") as archive:
        for name, body in sorted(payload.items()):
            item = ZipInfo("SOVEREIGN-TEST-RC7/" + name)
            item.create_system = 3
            item.external_attr = 0o100600 << 16
            archive.writestr(item, body)
    print(sha256(destination.read_bytes()).hexdigest(), destination.name, sep="  ")


if __name__ == "__main__":
    bundle(Path(sys.argv[1]), Path(sys.argv[2]))

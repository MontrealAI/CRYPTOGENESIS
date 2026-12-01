"""Build the same portable wallet installer from the same wheel and source revision."""

from argparse import ArgumentParser
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile


LAUNCH = b'''from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from cryptogenesis.wallet_app import main

main()
'''
UPDATE = LAUNCH.replace(b"cryptogenesis.wallet_app", b"cryptogenesis.wallet_update")


def build(root, wheel, revision, epoch, output):
    if not re.fullmatch("[a-f0-9]{40}", revision) or not 0 < epoch < 2**32:
        raise ValueError("the package must identify an exact source commit and commit time")
    wheel_data = wheel.read_bytes()
    manifest = {"schema": "cryptogenesis.wallet.install.v1", "source_commit": revision,
                "wheel": wheel.name, "wheel_sha256": sha256(wheel_data).hexdigest()}
    entries = {
        "install-wallet": ((root / "deploy/install-wallet.sh").read_bytes(), 0o755),
        "install.json": ((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("ascii"), 0o644),
        "launch.py": (LAUNCH, 0o644),
        "update.py": (UPDATE, 0o644),
        wheel.name: (wheel_data, 0o644),
    }
    for name in ("WALLET-EN.md", "WALLET-FR.md", "WALLET-LICENCE.md"):
        path = root / "docs" / name
        if path.exists():
            entries[name] = (path.read_bytes(), 0o644)
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / f"SOVEREIGN-WALLET-{revision[:12]}.tar.gz"
    with artifact.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as target:
            for name, (content, mode) in sorted(entries.items()):
                entry = tarfile.TarInfo("SOVEREIGN-WALLET/" + name)
                entry.mode, entry.mtime, entry.size = mode, epoch, len(content)
                target.addfile(entry, BytesIO(content))
    (output / (artifact.name + ".sha256")).write_text(
        f"{sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}\n", encoding="ascii")
    return artifact


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--epoch", required=True, type=int)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    args = parser.parse_args(argv)
    print(build(Path(__file__).resolve().parents[1], args.wheel, args.source, args.epoch, args.output))


if __name__ == "__main__":
    main()

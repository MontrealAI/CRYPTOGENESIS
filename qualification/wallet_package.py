"""Build the same portable wallet installer from the same wheel and source revision."""

from argparse import ArgumentParser
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import plistlib
import re
from stat import S_IFREG
import tarfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


LAUNCH = b'''from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from cryptogenesis.wallet_app import main

main()
'''
UPDATE = LAUNCH.replace(b"cryptogenesis.wallet_app", b"cryptogenesis.wallet_update")


def _identity(revision, epoch):
    if not re.fullmatch("[a-f0-9]{40}", revision) or not 0 < epoch < 2**32:
        raise ValueError("the package must identify an exact source commit and commit time")


def _checksum(artifact):
    (artifact.parent / (artifact.name + ".sha256")).write_text(
        f"{sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}\n", encoding="ascii")
    return artifact


def build(root, wheel, revision, epoch, output):
    _identity(revision, epoch)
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
    return _checksum(artifact)


def build_macos(root, wheel, revision, epoch, output):
    """Build a Finder-installable desktop bundle with external, local runtime dependencies."""
    _identity(revision, epoch)
    bundle = "SOVEREIGN Wallet.app/Contents/"
    plist = {"CFBundleIdentifier": "org.montrealai.SovereignWallet",
             "CFBundleName": "SOVEREIGN Ω Wallet", "CFBundleDisplayName": "SOVEREIGN Ω Wallet",
             "CFBundleExecutable": "sovereign-wallet", "CFBundleInfoDictionaryVersion": "6.0",
             "CFBundlePackageType": "APPL", "CFBundleShortVersionString": "0.1.0",
             "CFBundleVersion": "0.1.0", "SovereignSourceCommit": revision,
             "LSMinimumSystemVersion": "14.0"}
    entries = {bundle + "Info.plist": (plistlib.dumps(plist), 0o644),
               bundle + "MacOS/sovereign-wallet": ((root / "deploy/wallet-macos-launcher.sh").read_bytes(), 0o755),
               bundle + "Resources/launch.py": (LAUNCH, 0o644),
               bundle + "Resources/update.py": (UPDATE, 0o644)}
    for name in ("WALLET-EN.md", "WALLET-FR.md", "WALLET-LICENCE.md"):
        entries[name] = ((root / "docs" / name).read_bytes(), 0o644)
    with ZipFile(wheel) as package:
        for name in package.namelist():
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)+", name):
                raise ValueError("wallet wheel contains an unsafe application resource path")
            target = bundle + "Resources/runtime/" + name
            if target in entries:
                raise ValueError("wallet wheel contains duplicate resources")
            entries[target] = (package.read(name), 0o644)
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / f"SOVEREIGN-WALLET-{revision[:12]}-macos.zip"
    with ZipFile(artifact, "w", compression=ZIP_DEFLATED, compresslevel=9) as target:
        for name, (content, mode) in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (S_IFREG | mode) << 16
            target.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    return _checksum(artifact)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--epoch", required=True, type=int)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    parser.add_argument("--macos", action="store_true", help="build a macOS application ZIP")
    args = parser.parse_args(argv)
    package = build_macos if args.macos else build
    print(package(Path(__file__).resolve().parents[1], args.wheel, args.source, args.epoch, args.output))


if __name__ == "__main__":
    main()

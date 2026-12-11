"""Verify the installed macOS wallet's source, architecture and package identity."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
from platform import machine, system
import plistlib
from zipfile import ZipFile

from qualification.wallet_package import wallet_package_identity


def _checksum(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def verify(root, wheel, archive, bundle, *, source, tree, architecture):
    if system() != "Darwin":
        raise ValueError("installed macOS wallet qualification requires a macOS host")
    if machine() != architecture:
        raise ValueError("macOS wallet was exercised on a different architecture")
    identity = wallet_package_identity(root, wheel)
    contents = bundle / "Contents"
    with (contents / "Info.plist").open("rb") as handle:
        plist = plistlib.load(handle)
    if plist["SovereignSourceCommit"] != source:
        raise ValueError("installed wallet source differs from the selected revision")
    if (plist["CFBundleShortVersionString"] != identity.package_version
            or plist["CFBundleVersion"] != identity.package_version):
        raise ValueError("installed wallet bundle version differs from its package version")

    metadata = identity.dist_info + "/METADATA"
    with ZipFile(wheel) as distribution:
        installed = (contents / "Resources" / "runtime" / metadata).read_bytes()
        if installed != distribution.read(metadata):
            raise ValueError("installed wheel metadata differs from the qualified wheel")

    return {
        "schema": "sovereign.wallet.macos-installed-identity.v1",
        "source_commit": source,
        "tree": tree,
        "architecture": architecture,
        "package_version": identity.package_version,
        "bundle_short_version": plist["CFBundleShortVersionString"],
        "bundle_version": plist["CFBundleVersion"],
        "archive": archive.name,
        "archive_sha256": _checksum(archive),
        "wheel": wheel.name,
        "wheel_sha256": _checksum(wheel),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--architecture", choices=("arm64", "x86_64"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    result = verify(root, args.wheel, args.archive, args.bundle, source=args.source,
                    tree=args.tree, architecture=args.architecture)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

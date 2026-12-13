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
from tomllib import loads as toml_loads
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


LAUNCH = b'''from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from cryptogenesis.wallet_app import main

main()
'''
UPDATE = LAUNCH.replace(b"cryptogenesis.wallet_app", b"cryptogenesis.wallet_update")
WALLET_GUIDES = ("WALLET-EN.md", "WALLET-FR.md", "WALLET-BACKUP-AND-HANDOFF.md", "WALLET-KEY-RC13.md", "WALLET-LICENCE.md")
WINDOWS_INPUTS = {
    "python": ("https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip",
               "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"),
    "sodium": ("https://download.libsodium.org/libsodium/releases/libsodium-1.0.22-msvc.zip",
               "3e03a726fac4bc09cb61d8f29d658ef7a5eca0811de59082130414f7ca2e4279"),
    "sodium_license": ("https://raw.githubusercontent.com/jedisct1/libsodium/"
                       "77e1ce5d6dee871c49ef211222ba18ef0c486bda/LICENSE",
                       "508a76d186356c0dd807a670ef510964f8724557024796a2c426c6c0e19ab683"),
}


def _identity(revision, epoch):
    if not re.fullmatch("[a-f0-9]{40}", revision) or not 0 < epoch < 2**32:
        raise ValueError("the package must identify an exact source commit and commit time")


def _checksum(artifact):
    (artifact.parent / (artifact.name + ".sha256")).write_text(
        f"{sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}\n", encoding="ascii")
    return artifact


def packaged_guide(root, name, identity):
    """Keep the published v1 web instructions separate from the 3.3.3 archives."""
    if identity.package_version == "3.3.3" and name in ("WALLET-EN.md", "WALLET-FR.md"):
        raw = (root / "deploy" / "wallet-guides" / name).read_bytes()
        if (not raw.splitlines() or not raw.splitlines()[0].endswith(b" 3.3.3")
                or b"GENESIS-PARTICIPATION-" in raw or b"v1.0.0" in raw):
            raise ValueError("wrong distribution in packaged wallet guide")
        return raw
    return (root / "docs" / name).read_bytes()


def build(root, wheel, revision, epoch, output):
    _identity(revision, epoch)
    identity = wallet_package_identity(root, wheel)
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
    for name in WALLET_GUIDES:
        entries[name] = (packaged_guide(root, name, identity), 0o644)
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / f"SOVEREIGN-WALLET-{revision[:12]}.tar.gz"
    with artifact.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as target:
            for name, (content, mode) in sorted(entries.items()):
                entry = tarfile.TarInfo("SOVEREIGN-WALLET/" + name)
                entry.mode, entry.mtime, entry.size = mode, epoch, len(content)
                target.addfile(entry, BytesIO(content))
    return _checksum(artifact)


def wallet_package_identity(root, wheel):
    project = toml_loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project.get("version")
    if project.get("name") != "cryptogenesis-omega" or type(version) is not str:
        raise ValueError("invalid source wallet package identity")
    identity = (LEGACY_IDENTITY if version == LEGACY_IDENTITY.package_version
                else RepositoryReleaseIdentity("sovereign-v" + version))
    if identity.package_version != version:
        raise ValueError("source wallet package version differs from the selected release identity")
    identity.verify_wheel(wheel)
    return identity


def build_macos(root, wheel, revision, epoch, output):
    """Build a Finder-installable desktop bundle with external, local runtime dependencies."""
    _identity(revision, epoch)
    identity = wallet_package_identity(root, wheel)
    version = identity.package_version
    bundle = "SOVEREIGN Wallet.app/Contents/"
    plist = {"CFBundleIdentifier": "org.montrealai.SovereignWallet",
             "CFBundleName": "SOVEREIGN Ω Wallet", "CFBundleDisplayName": "SOVEREIGN Ω Wallet",
             "CFBundleExecutable": "sovereign-wallet", "CFBundleInfoDictionaryVersion": "6.0",
             "CFBundlePackageType": "APPL", "CFBundleShortVersionString": version,
             "CFBundleVersion": version, "SovereignSourceCommit": revision,
             "LSMinimumSystemVersion": "14.0"}
    entries = {bundle + "Info.plist": (plistlib.dumps(plist), 0o644),
               bundle + "MacOS/sovereign-wallet": ((root / "deploy/wallet-macos-launcher.sh").read_bytes(), 0o755),
               bundle + "Resources/launch.py": (LAUNCH, 0o644),
               bundle + "Resources/update.py": (UPDATE, 0o644)}
    for name in WALLET_GUIDES:
        entries[name] = (packaged_guide(root, name, identity), 0o644)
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
    # Store successor entries verbatim so Intel and Apple Silicon use the same ZIP bytes.
    compression = ZIP_DEFLATED if identity.legacy else ZIP_STORED
    with ZipFile(artifact, "w", compression=compression, compresslevel=9) as target:
        for name, (content, mode) in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (S_IFREG | mode) << 16
            target.writestr(info, content, compress_type=compression, compresslevel=9)
    return _checksum(artifact)


def _checked_input(path, name):
    data = path.read_bytes()
    if sha256(data).hexdigest() != WINDOWS_INPUTS[name][1]:
        raise ValueError(f"Windows runtime input {name} differs from its pinned release")
    return data


def build_windows(root, wheel, revision, epoch, output, *, python_embed, sodium_msvc, sodium_license):
    """Bundle the exact Win32 x64 runtime, wallet source and per-user installer."""
    _identity(revision, epoch)
    identity = wallet_package_identity(root, wheel)
    entries = {
        "launch.py": (root / "deploy/wallet-windows-launcher.py").read_bytes(),
        "install.py": (root / "deploy/wallet-windows-install.py").read_bytes(),
        "Install-Wallet.cmd": b'@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
                              b'"%~dp0python\\python.exe" -IB "%~dp0install.py" %*\r\n',
        "native/libsodium-LICENSE.txt": _checked_input(sodium_license, "sodium_license"),
    }
    with ZipFile(BytesIO(_checked_input(sodium_msvc, "sodium"))) as release:
        entries["native/libsodium.dll"] = release.read("libsodium/x64/Release/v143/dynamic/libsodium.dll")
    with ZipFile(BytesIO(_checked_input(python_embed, "python"))) as release:
        for name in release.namelist():
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name):
                raise ValueError("invalid pinned Windows runtime entry")
            entries["python/" + name] = release.read(name)
    with ZipFile(wheel) as release:
        for name in release.namelist():
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)+", name):
                raise ValueError("wallet wheel contains an unsafe application resource path")
            target = "wallet/" + name
            if target in entries:
                raise ValueError("wallet wheel contains duplicate resources")
            entries[target] = release.read(name)
    for name in WALLET_GUIDES:
        entries[name] = packaged_guide(root, name, identity)
    entries["runtime-lock.json"] = (json.dumps(WINDOWS_INPUTS, indent=2, sort_keys=True) + "\n").encode("ascii")
    manifest = {"schema": "cryptogenesis.wallet.windows-install.v1", "source_commit": revision,
                "files": {name: sha256(content).hexdigest() for name, content in entries.items()}}
    entries["install.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("ascii")
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / f"SOVEREIGN-WALLET-{revision[:12]}-windows-x64.zip"
    # Store entries verbatim so archive bytes do not depend on the host's zlib.
    with ZipFile(artifact, "w", compression=ZIP_STORED) as target:
        for name, content in sorted(entries.items()):
            info = ZipInfo("SOVEREIGN-WALLET/" + name)
            info.create_system = 3
            info.external_attr = (S_IFREG | 0o644) << 16
            target.writestr(info, content)
    return _checksum(artifact)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--epoch", required=True, type=int)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    platform = parser.add_mutually_exclusive_group()
    platform.add_argument("--macos", action="store_true", help="build a macOS application ZIP")
    platform.add_argument("--windows-x64", action="store_true", help="build a Windows x64 application ZIP")
    parser.add_argument("--python-embed", type=Path)
    parser.add_argument("--sodium-msvc", type=Path)
    parser.add_argument("--sodium-license", type=Path)
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    if args.windows_x64:
        if not (args.python_embed and args.sodium_msvc and args.sodium_license):
            parser.error("Windows builds require the three pinned runtime inputs")
        print(build_windows(root, args.wheel, args.source, args.epoch, args.output,
                            python_embed=args.python_embed, sodium_msvc=args.sodium_msvc,
                            sodium_license=args.sodium_license))
        return
    package = build_macos if args.macos else build
    print(package(root, args.wheel, args.source, args.epoch, args.output))


if __name__ == "__main__":
    main()

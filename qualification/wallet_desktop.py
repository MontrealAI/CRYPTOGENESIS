"""Build a separate desktop-wallet package with pinned, private runtimes."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
import platform
import re
import shutil
from stat import S_IFLNK
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import urllib.request
from zipfile import ZipFile

from qualification.wallet_package import WINDOWS_INPUTS, _identity


_ROOT = Path(__file__).resolve().parents[1]
_PBS = "https://github.com/astral-sh/python-build-standalone/releases/download/20261201/"
_PYTHON = "cpython-3.14.10%2B20261201"
_RUNTIMES = {
    "linux-amd64": ("x86_64-unknown-linux-gnu", "5fb0ad8fb10728de5e0edc7d70b816263cbeed6760cea9d0bcd9846fd2039589"),
    "macos-arm64": ("aarch64-apple-darwin", "3106ec6408d5b9ebbb759ca09a1206e5191223d571af57de5fb34fe8c30fa703"),
    "macos-x64": ("x86_64-apple-darwin", "644e71fbc22f61118444e0efaa3a20ef1d427c4ebe345916acded7f02f44d8ad"),
}
_OPENSSL = (
    "https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz",
    "809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03",
)
_SODIUM = (
    "https://github.com/jedisct1/libsodium/releases/download/1.0.22-RELEASE/libsodium-1.0.22.tar.gz",
    "adbdd8f16149e81ac6078a03aca6fc03b592b89ef7b5ed83841c086191be3349",
)
_WINDOWS_OPENSSL_ROOT = (
    "https://raw.githubusercontent.com/python/cpython-bin-deps/"
    "ef8a8d56d8eb5285bef39a1c6c9887f48b9b9d58/amd64/"
)
_WINDOWS_OPENSSL = {
    "libcrypto-3.dll": (
        _WINDOWS_OPENSSL_ROOT + "libcrypto-3.dll",
        "2e9c9fc7863e9eeb8bc5a75b6e149425fe89e55bd6215928daeedba495baa01a",
    ),
    "libssl-3.dll": (
        _WINDOWS_OPENSSL_ROOT + "libssl-3.dll",
        "bb341d208efc9bd568ee39200c7fe590057a4ffc08f1553978e11cd740e0caa9",
    ),
    "openssl_license": (
        _WINDOWS_OPENSSL_ROOT + "LICENSE.txt",
        "ed72ce2b51ee58f117e5a021e2e04af158857f40269fbc03491f0b2a99dbcc96",
    ),
}
_TARGETS = ("linux-amd64", "macos-arm64", "macos-x64", "windows-x64")
_GUIDES = ("WALLET-DESKTOP.md", "WALLET-BACKUP-AND-HANDOFF.md", "WALLET-KEY-RC13.md", "WALLET-LICENCE.md")
_SAFE_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*")


def _pins(target):
    if target == "windows-x64":
        return {**WINDOWS_INPUTS, **_WINDOWS_OPENSSL}
    architecture, digest = _RUNTIMES[target]
    return {
        "python": (f"{_PBS}{_PYTHON}-{architecture}-install_only_stripped.tar.gz", digest),
        "openssl": _OPENSSL,
        "sodium": _SODIUM,
    }


def _sha256(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def fetch(target, cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in _pins(target).items():
        path = cache / name
        if path.is_file() and _sha256(path) == digest:
            continue
        temporary = cache / (name + ".partial")
        try:
            with urllib.request.urlopen(url, timeout=30) as source, temporary.open("wb") as output:
                shutil.copyfileobj(source, output)
            if _sha256(temporary) != digest:
                raise ValueError(f"exact pinned {name} input did not authenticate")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def _archive(cache, target, name):
    path = cache / name
    if _sha256(path) != _pins(target)[name][1]:
        raise ValueError(f"{name} does not match the checked runtime input")
    return path


def _extract_zip(archive, directory):
    with ZipFile(archive) as source:
        for entry in source.infolist():
            if not _SAFE_PATH.fullmatch(entry.filename) or (entry.external_attr >> 16) & S_IFLNK == S_IFLNK:
                raise ValueError("unsafe wallet archive entry")
            target = directory / entry.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(entry) as original, target.open("xb") as output:
                shutil.copyfileobj(original, output)


def _add_runtime(target, resources, libraries, cache, native, licenses):
    if target == "windows-x64":
        python = resources / "python"
        _extract_zip(_archive(cache, target, "python"), python)
        # Python's TLS extension and native wallet signing use the same DLL pair.
        for name in ("libcrypto-3.dll", "libssl-3.dll"):
            shutil.copyfile(_archive(cache, target, name), python / name)
        shutil.copyfile(_archive(cache, target, "openssl_license"), licenses / "openssl-LICENSE.txt")
        with ZipFile(_archive(cache, target, "sodium")) as source:
            library = libraries / "libsodium.dll"
            library.parent.mkdir()
            library.write_bytes(source.read("libsodium/x64/Release/v143/dynamic/libsodium.dll"))
        shutil.copyfile(_archive(cache, target, "sodium_license"), licenses / "libsodium-LICENSE.txt")
        return
    with tarfile.open(_archive(cache, target, "python")) as runtime:
        runtime.extractall(resources, filter="data")
    with tarfile.open(_archive(cache, target, "openssl")) as source:
        (licenses / "openssl-LICENSE.txt").write_bytes(source.extractfile("openssl-3.5.10/LICENSE.txt").read())
    with tarfile.open(_archive(cache, target, "sodium")) as source:
        (licenses / "libsodium-LICENSE.txt").write_bytes(source.extractfile("libsodium-1.0.22/LICENSE").read())
    names = ("libcrypto.3.dylib", "libsodium.dylib") if target.startswith("macos-") else ("libcrypto.so.3", "libsodium.so")
    libraries.mkdir(parents=True)
    for name in names:
        shutil.copy2(native / name, libraries / name)


def stage(args):
    _identity(args.source, args.epoch)
    if not re.fullmatch(r"[1-9][0-9]{0,5}", str(args.sequence)):
        raise ValueError("invalid desktop release sequence")
    if bool(args.policy) != bool(args.policy_pin):
        raise ValueError("a prepared release policy needs its independent pin")
    if args.output.exists():
        raise ValueError("choose a new staging directory")
    mac = args.target.startswith("macos-")
    resources = args.output / "SOVEREIGN Wallet.app/Contents/Resources" if mac else args.output
    resources.mkdir(parents=True)
    # The relocatable distribution contains both Mach-O files and Python data.
    # Gatekeeper's code-only directories are reserved for the native libraries.
    libraries = resources.parent / "Frameworks/native" if mac else resources / "native"
    licenses = resources / "licenses"
    licenses.mkdir()
    _add_runtime(args.target, resources, libraries, args.cache, args.native, licenses)
    if not mac and args.target != "windows-x64":
        launcher = args.output / "sovereign-wallet"
        shutil.copyfile(_ROOT / "deploy/wallet-desktop-launcher.sh", launcher)
        launcher.chmod(0o755)
    if args.target == "windows-x64":
        shutil.copyfile(_ROOT / "deploy/wallet-desktop.ico", resources / "sovereign-wallet.ico")
    shutil.copyfile(_ROOT / "deploy/wallet-desktop-launch.py", resources / "launch.py")
    for guide in _GUIDES:
        shutil.copyfile(_ROOT / "docs" / guide, resources / guide)
    _extract_zip(args.wheel, resources / "wallet")
    release = {
        "source": args.source,
        "sequence": args.sequence,
        "target": args.target,
        "policy_pin": args.policy_pin,
        "wheel_sha256": _sha256(args.wheel),
        "runtime_inputs": _pins(args.target),
    }
    if args.policy:
        from cryptogenesis.wallet_update import policy_pin
        policy = json.loads(args.policy.read_bytes())
        if policy_pin(policy) != args.policy_pin:
            raise ValueError("wallet release policy disagrees with its independent pin")
        shutil.copyfile(args.policy, resources / "update-policy.json")
    (resources / "desktop-release.json").write_text(json.dumps(release, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if mac:
        _mac_bundle(args, resources.parent)


def _mac_bundle(args, contents):
    import plistlib

    macos = contents / "MacOS"
    macos.mkdir()
    info = {
        "CFBundleIdentifier": "org.montrealai.SovereignWallet",
        "CFBundleName": "SOVEREIGN Wallet",
        "CFBundleDisplayName": "SOVEREIGN Wallet",
        "CFBundleExecutable": "sovereign-wallet",
        "CFBundleIconFile": "AppIcon",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": f"1.0.{args.sequence - 1}",
        "CFBundleVersion": str(args.sequence),
        "CFBundleLocalizations": ["en", "fr"],
        "SovereignSourceCommit": args.source,
        "LSMinimumSystemVersion": "14.0",
        "NSHighResolutionCapable": True,
    }
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    expected = "arm64" if args.target == "macos-arm64" else "x86_64"
    if platform.machine() != expected:
        raise ValueError("native macOS packaging requires the target architecture")
    subprocess.run(("/usr/bin/xcrun", "clang", "-fobjc-arc", "-O2", "-Wall", "-Wextra",
                    "-mmacosx-version-min=14.0", "-framework", "AppKit",
                    str(_ROOT / "deploy/wallet-desktop-macos.m"), "-o", str(macos / "sovereign-wallet")), check=True)
    image = _ROOT / "deploy/wallet-desktop.png"
    with TemporaryDirectory() as temporary:
        icons = Path(temporary) / "AppIcon.iconset"
        icons.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                pixels = str(size * scale)
                name = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "") + ".png"
                subprocess.run(("/usr/bin/sips", "-z", pixels, pixels, str(image), "--out", str(icons / name)),
                               stdout=subprocess.DEVNULL, check=True)
        subprocess.run(("/usr/bin/iconutil", "-c", "icns", str(icons), "-o", str(contents / "Resources/AppIcon.icns")),
                       check=True)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser("fetch")
    staging = commands.add_parser("stage")
    for command in (download, staging):
        command.add_argument("--target", choices=_TARGETS, required=True)
        command.add_argument("--cache", type=Path, required=True)
    staging.add_argument("--native", type=Path)
    staging.add_argument("--source", required=True)
    staging.add_argument("--epoch", required=True, type=int)
    staging.add_argument("--sequence", required=True, type=int)
    staging.add_argument("--wheel", required=True, type=Path)
    staging.add_argument("--output", required=True, type=Path)
    staging.add_argument("--policy", type=Path)
    staging.add_argument("--policy-pin")
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.target, args.cache)
    else:
        if args.target != "windows-x64" and args.native is None:
            parser.error("Unix staging needs the native libraries built from the pinned source")
        stage(args)


if __name__ == "__main__":
    main()

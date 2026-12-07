"""Build a self-contained SOVEREIGN Wallet disk image on native macOS."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
import os
from pathlib import Path
import platform
import shutil
from subprocess import check_output, run
from tarfile import open as open_tar
from tempfile import TemporaryDirectory

from qualification.wallet_package import _checksum, _identity, macos_entries


ROOT = Path(__file__).resolve().parents[1]
APP = "SOVEREIGN Wallet.app"
MIN_MACOS = "14.0"
PYTHON_RELEASE = "https://github.com/astral-sh/python-build-standalone/releases/download/20261201/"
PYTHON_BASE = "cpython-3.14.10%2B20261201"
PYTHON_RUNTIME = {
    "arm64": (
        PYTHON_RELEASE + PYTHON_BASE + "-aarch64-apple-darwin-install_only_stripped.tar.gz",
        "3106ec6408d5b9ebbb759ca09a1206e5191223d571af57de5fb34fe8c30fa703",
    ),
    "x86_64": (
        PYTHON_RELEASE + PYTHON_BASE + "-x86_64-apple-darwin-install_only_stripped.tar.gz",
        "644e71fbc22f61118444e0efaa3a20ef1d427c4ebe345916acded7f02f44d8ad",
    ),
}
NATIVE_RUNTIME = {
    "openssl": (
        "https://github.com/openssl/openssl/releases/download/openssl-3.5.9/openssl-3.5.9.tar.gz",
        "603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a",
    ),
    "libsodium": (
        "https://github.com/jedisct1/libsodium/releases/download/1.0.22-RELEASE/libsodium-1.0.22.tar.gz",
        "adbdd8f16149e81ac6078a03aca6fc03b592b89ef7b5ed83841c086191be3349",
    ),
}
MACHO = {bytes.fromhex(value) for value in ("feedface", "cefaedfe", "feedfacf", "cffaedfe",
                                            "cafebabe", "bebafeca", "cafebabf", "bfbafeca")}


def _download(name, url, expected, directory):
    archive = directory / (name + ".tar.gz")
    run(["/usr/bin/curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
         "--proto", "=https", "--proto-redir", "=https", "--max-time", "300", "--output", archive, url], check=True)
    with archive.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != expected:
            raise ValueError(f"{name} differs from its pinned runtime input")
    with open_tar(archive, "r:gz") as source:
        source.extractall(directory, filter="data")


def _relocate(binary, destinations, identity=None):
    command = ["/usr/bin/install_name_tool"]
    if identity:
        command += ["-id", identity]
    # The two dylibs have exact versioned names in the pinned OpenSSL release.
    dependencies = check_output(["/usr/bin/otool", "-L", binary], text=True).splitlines()[1:]
    for line in dependencies[1:] if identity else dependencies:
        dependency = line.strip().split(" (", 1)[0]
        local_name = Path(dependency).name
        if local_name in destinations:
            if dependency != destinations[local_name]:
                command += ["-change", dependency, destinations[local_name]]
        elif not dependency.startswith(("/usr/lib/", "/System/Library/")):
            raise ValueError(f"unexpected native dependency for {binary.name}: {dependency}")
    if len(command) > 1:
        run([*command, binary], check=True)


def _compile_native(work, native, architecture):
    openssl = work / "openssl-3.5.9"
    sodium = work / "libsodium-1.0.22"
    prefix = work / "native-install"
    environment = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(Path.home()),
        "MACOSX_DEPLOYMENT_TARGET": MIN_MACOS,
        "LDFLAGS": "-Wl,-headerpad_max_install_names",
    }
    jobs = str(min(os.cpu_count() or 2, 8))
    run(["/usr/bin/perl", "Configure", f"darwin64-{architecture}-cc", "shared",
         "no-tests", "no-module", f"--prefix={prefix}", "--libdir=lib"],
        cwd=openssl, env=environment, check=True)
    run(["/usr/bin/make", "-j", jobs, "build_sw"], cwd=openssl, env=environment, check=True)
    run([sodium / "configure", f"--prefix={prefix}", "--disable-static", "--enable-shared"],
        cwd=sodium, env=environment, check=True)
    run(["/usr/bin/make", "-j", jobs, "install"], cwd=sodium, env=environment, check=True)
    (native / "bin").mkdir(parents=True)
    (native / "lib").mkdir()
    cli = native / "bin/openssl"
    crypto = native / "lib/libcrypto.3.dylib"
    ssl = native / "lib/libssl.3.dylib"
    sodium_library = native / "lib/libsodium.dylib"
    shutil.copy2(openssl / "apps/openssl", cli)
    shutil.copy2(openssl / crypto.name, crypto)
    shutil.copy2(openssl / ssl.name, ssl)
    shutil.copy2(prefix / "lib/libsodium.dylib", sodium_library)
    _relocate(crypto, {}, "@rpath/libcrypto.3.dylib")
    _relocate(ssl, {crypto.name: "@loader_path/" + crypto.name}, "@rpath/libssl.3.dylib")
    _relocate(cli, {name: "@loader_path/../lib/" + name for name in (crypto.name, ssl.name)})
    _relocate(sodium_library, {}, "@rpath/libsodium.dylib")
    shutil.copy2(openssl / "LICENSE.txt", native / "OpenSSL-LICENSE.txt")
    shutil.copy2(sodium / "LICENSE", native / "libsodium-LICENSE.txt")


def stage_application(root, wheel, revision, directory):
    launcher = root / "deploy/wallet-macos-standalone.sh"
    for name, (content, mode) in macos_entries(root, wheel, revision, launcher).items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(mode)
    return directory / APP


def _sign_application(app, architecture, identity):
    options = ["--options", "runtime", "--timestamp"] if identity else []
    signing = ["/usr/bin/codesign", "--force", "--sign", identity or "-", *options]
    for path in sorted(app.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as item:
            if item.read(4) not in MACHO:
                continue
        if architecture not in check_output(["/usr/bin/lipo", "-archs", path], text=True).split():
            raise ValueError(f"{path.name} does not contain the selected {architecture} architecture")
        run([*signing, path], check=True)
    run([*signing, app], check=True)
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", app], check=True)


def build(wheel, revision, epoch, output, *, identity=None, notary_profile=None):
    _identity(revision, epoch)
    architecture = platform.machine()
    if platform.system() != "Darwin" or architecture not in PYTHON_RUNTIME:
        raise ValueError("build this disk image on native Apple Silicon or Intel macOS")
    if bool(identity) != bool(notary_profile) or identity == "-":
        raise ValueError("public signing requires a Developer ID identity and a notary profile")
    output.mkdir(parents=True, exist_ok=True)
    suffix = architecture if identity else f"{architecture}-qualification"
    artifact = output / f"SOVEREIGN-WALLET-{revision[:12]}-macos-{suffix}.dmg"
    if artifact.exists():
        raise FileExistsError(artifact)
    with TemporaryDirectory(prefix="sovereign-macos-") as temp:
        work = Path(temp)
        image = work / "image"
        app = stage_application(ROOT, wheel, revision, image)
        resources = app / "Contents/Resources"
        runtime_inputs = {"python": PYTHON_RUNTIME[architecture], **NATIVE_RUNTIME}
        for name, (url, digest) in runtime_inputs.items():
            _download(name, url, digest, work)
        shutil.move(work / "python", resources / "python")
        _compile_native(work, resources / "native", architecture)
        lock = {name: {"url": url, "sha256": digest} for name, (url, digest) in runtime_inputs.items()}
        (resources / "runtime-lock.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="ascii")
        _sign_application(app, architecture, identity)
        (image / "Applications").symlink_to("/Applications")
        staged = work / artifact.name
        run(["/usr/bin/hdiutil", "create", "-fs", "HFS+", "-format", "UDZO", "-volname",
             "SOVEREIGN Wallet", "-srcfolder", image, staged], check=True)
        if identity:
            run(["/usr/bin/codesign", "--sign", identity, "--timestamp", staged], check=True)
            run(["/usr/bin/xcrun", "notarytool", "submit", staged, "--keychain-profile", notary_profile,
                 "--wait"], check=True)
            run(["/usr/bin/xcrun", "stapler", "staple", staged], check=True)
            run(["/usr/bin/xcrun", "stapler", "validate", staged], check=True)
            run(["/usr/sbin/spctl", "--assess", "--type", "open", "--context", "context:primary-signature",
                 staged], check=True)
        shutil.copy2(staged, artifact)
    return _checksum(artifact)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--epoch", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--developer-id")
    parser.add_argument("--notary-profile")
    args = parser.parse_args()
    print(build(args.wheel, args.source, args.epoch, args.output,
                identity=args.developer_id, notary_profile=args.notary_profile))


if __name__ == "__main__":
    main()

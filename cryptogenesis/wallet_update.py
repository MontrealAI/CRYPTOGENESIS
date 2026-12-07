"""Verify an exact wallet package against an independently pinned release quorum."""

from argparse import ArgumentParser
from hashlib import file_digest
from hmac import compare_digest
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from . import history, wallet
from .codec import MAX_BYTES, canonical, digest, loads
from .crypto import OpenSSLCrypto
from .ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from .wallet_storage import private_directory, private_lock, regular_fd


POLICY = "cryptogenesis.wallet.release-policy.v1"
RELEASE = "cryptogenesis.wallet.release.v1"
DOMAIN = b"CRYPTOGENESIS/wallet-release/v1\x00"
_SHA256 = re.compile(r"[a-f0-9]{64}")
_GIT = re.compile(r"[a-f0-9]{40}")
_DESKTOP_PACKAGES = {
    "macos-arm64": "-macos-arm64.dmg",
    "macos-x64": "-macos-x64.dmg",
    "windows-x64": "-windows-x64.exe",
    "linux-amd64": "-linux-amd64.deb",
}
_FIRST_INSTALL_PACKAGES = {**_DESKTOP_PACKAGES, "web-browser": "-browser.html",
                           "web-relay": "-browser-relay.html"}
_PACKAGE = re.compile(r"SOVEREIGN-WALLET-([a-f0-9]{12})(?:\.tar\.gz|-(?:macos|windows-x64)\.zip|"
                      + "|".join(map(re.escape, _FIRST_INSTALL_PACKAGES.values())) + ")")
_METADATA = "https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/wallet-updates/"
_RELEASES = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/"
_MIRROR_HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
_MIRROR_PATH = re.compile(r"(?:/[A-Za-z0-9._~-]+)*/?")


def policy_pin(policy):
    return digest("wallet-release-policy-v1", policy)


def message(manifest):
    return DOMAIN + canonical(manifest)


def package_identity(package, size):
    descriptor = regular_fd(package)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != size:
            raise ValueError("wallet package has a different type or size")
        return file_digest(stream, "sha256").hexdigest()


def verify_manifest(policy, pin, signed, filename, *, now, retained=None, backend=None):
    backend = backend if backend is not None else OpenSSLCrypto()
    _object(policy, {"schema", "minimum_sequence", "signers", "threshold"}, "wallet release policy")
    history._commitment(pin, "independent wallet release policy digest")
    if policy["schema"] != POLICY or not compare_digest(policy_pin(policy), pin):
        raise ValueError("wallet release authority differs from the trusted policy")
    signers = _object(policy["signers"], label="release signers")
    if not 3 <= len(signers) <= 7:
        raise ValueError("wallet releases need a roster of three to seven authorities")
    threshold = _integer(policy["threshold"], len(signers) * 2 // 3 + 1, len(signers), "release quorum")
    keys = set()
    for name, entry in signers.items():
        _identifier(name, "release signer")
        _object(entry, set(PQ_ONLY_ALGORITHMS), "release signer keys")
        for suite, public in entry.items():
            if not backend.validate_public_key(suite, public) or public in keys:
                raise ValueError("release authorities require disjoint valid keys")
            keys.add(public)
    _object(signed, {"manifest", "signatures"}, "signed wallet update")
    target = _object(signed["manifest"], {"schema", "sequence", "commit", "issued_at",
                                         "expires_at", "filename", "size", "sha256"}, "wallet update manifest")
    if (target["schema"] != RELEASE or type(target["commit"]) is not str or not _GIT.fullmatch(target["commit"])
            or type(target["filename"]) is not str or not (package_match := _PACKAGE.fullmatch(target["filename"]))
            or package_match[1] != target["commit"][:12]
            or filename != target["filename"] or type(target["sha256"]) is not str
            or not _SHA256.fullmatch(target["sha256"])):
        raise ValueError("wallet manifest does not identify the exact release package")
    floor = _integer(policy["minimum_sequence"], 1, label="minimum release sequence")
    sequence = _integer(target["sequence"], floor, label="release sequence")
    issue = _integer(target["issued_at"], label="release issue time")
    end = _integer(target["expires_at"], issue + 1, issue + 90 * 86400, "release expiration")
    checked = _integer(now, issue, end - 1, "wallet release is expired or not yet valid")
    identity = digest("wallet-release-manifest-v1", target)
    if retained is not None:
        _object(retained, {"policy", "sequence", "manifest", "verified_at"}, "wallet update floor")
        if (retained["policy"] != pin or checked < retained["verified_at"] or sequence < retained["sequence"]
                or (sequence == retained["sequence"] and identity != retained["manifest"])):
            raise ValueError("wallet update would roll back or replace a retained release")
    proofs = _object(signed["signatures"], label="wallet release signatures")
    if not set(proofs) <= set(signers) or len(proofs) < threshold:
        raise ValueError("the wallet update lacks its pinned release quorum")
    transcript = message(target)
    for name, proof in proofs.items():
        _object(proof, set(PQ_ONLY_ALGORITHMS), "wallet release signer proof")
        if not all(backend.verify(suite, signers[name][suite], signature, transcript)
                   for suite, signature in proof.items()):
            raise ValueError("wallet release signature does not match the exact manifest")
    _integer(target["size"], 1, 512 * 1024 * 1024, "wallet package bytes")
    return {"policy": pin, "sequence": sequence, "manifest": identity, "verified_at": checked}


def verify(policy, pin, signed, package, *, now, retained=None, backend=None):
    result = verify_manifest(policy, pin, signed, Path(package).name, now=now, retained=retained, backend=backend)
    target = signed["manifest"]
    if not compare_digest(package_identity(package, target["size"]), target["sha256"]):
        raise ValueError("wallet update bytes differ from the signed digest")
    return result


def _require_platform(filename, suffix):
    if type(filename) is not str or not filename.endswith(suffix):
        raise ValueError("the signed wallet release targets a different platform")


def verify_first_install(policy, pin, signed, package, platform, *, now):
    """Authenticate a local wallet artifact with an independently enrolled release policy."""
    filename = Path(package).name
    _require_platform(filename, _FIRST_INSTALL_PACKAGES[platform])
    result = verify(policy, pin, signed, package, now=now)
    target = signed["manifest"]
    return {**result, "platform": platform, "filename": filename,
            "release": target["commit"], "sha256": target["sha256"]}


def _response(url, hosts):
    def check_endpoint(address):
        endpoint = urlsplit(address)
        origin = endpoint.hostname if endpoint.port in (None, 443) else f"{endpoint.hostname}:{endpoint.port}"
        if endpoint.scheme != "https" or origin not in hosts or endpoint.username is not None:
            raise ValueError("unexpected wallet release host")

    class ReleaseRedirect(HTTPRedirectHandler):
        def redirect_request(self, request, response, code, message, headers, new_url):
            check_endpoint(new_url)
            return super().redirect_request(request, response, code, message, headers, new_url)

    check_endpoint(url)
    return build_opener(ReleaseRedirect()).open(url, timeout=15)


def _mirror(value):
    if type(value) is not str or not 1 <= len(value) <= 512 or not value.isascii() or any(
        ord(ch) <= 32 or ord(ch) == 127 or ch in "?+#\\%" for ch in value
    ):
        raise ValueError("enter an HTTPS wallet mirror directory")
    try:
        endpoint = urlsplit(value)
        host, port = endpoint.hostname, endpoint.port
    except ValueError as error:
        raise ValueError("enter an HTTPS wallet mirror directory") from error
    if (endpoint.scheme != "https" or host is None or not _MIRROR_HOST.fullmatch(host)
            or endpoint.username is not None or port == 0
            or not _MIRROR_PATH.fullmatch(endpoint.path)
            or {".", ".."} & set(endpoint.path.split("/"))):
        raise ValueError("enter an HTTPS wallet mirror directory")
    origin = host if port in (None, 443) else f"{host}:{port}"
    return f"https://{origin}{endpoint.path.rstrip('/')}/"


def _update_source(data, fields, label):
    _object(data, label=label)
    if "mirror" not in data:
        _object(data, fields, label)
        return None
    _object(data, fields | {"mirror"}, label)
    return _mirror(data["mirror"])


def _review_identity(checked, mirror):
    if mirror is None:
        return checked["manifest"]
    return digest("wallet-release-mirror-review-v1", [checked["manifest"], mirror])


class DesktopUpdates:
    """Fetch only product-scoped releases authorized by the installed release quorum."""

    def __init__(self, directory, policy, pin, target, installed):
        self.directory = private_directory(directory, "wallet updates need a private local directory")
        self.policy, self.pin = policy, pin
        self.target, self.installed = target, installed
        self.suffix = _DESKTOP_PACKAGES[target]
        self.floor = self.directory / "update-floor.json"

    def _approval(self, mirror):
        base = mirror or _METADATA
        try:
            with _response(base + self.target + ".json", {urlsplit(base).netloc}) as response:
                signed = loads(response.read(MAX_BYTES + 1))
        except HTTPError as error:
            error.close()
            if error.code == 404:
                return None, None
            raise
        manifest = signed["manifest"]
        filename = manifest["filename"]
        _require_platform(filename, self.suffix)
        retained = None
        if self.floor.exists() or self.floor.is_symlink():
            retained = wallet._read_regular(self.floor, private=True)
        checked = verify_manifest(self.policy, self.pin, signed, filename, now=int(time()), retained=retained)
        return (signed, checked) if checked["sequence"] > self.installed else (None, None)

    def check(self, data):
        mirror = _update_source(data, set(), "wallet update check")
        with private_lock(self.directory / "instance.lock"):
            signed, checked = self._approval(mirror)
        if signed is None:
            return {"update": None}
        update = {"sequence": checked["sequence"], "approval": _review_identity(checked, mirror),
                  "source": signed["manifest"]["commit"], "size": signed["manifest"]["size"]}
        if mirror is not None:
            update["mirror"] = mirror
        return {"update": update}

    def install(self, data):
        mirror = _update_source(data, {"approval"}, "reviewed wallet update")
        with private_lock(self.directory / "instance.lock"):
            signed, checked = self._approval(mirror)
            if checked is None or data["approval"] != _review_identity(checked, mirror):
                raise ValueError("review the current signed wallet update before downloading it")
            target = signed["manifest"]
            filename = target["filename"]
            base = mirror or _RELEASES
            url = f'{base}sovereign-wallet-desktop-{checked["sequence"]}/{filename}'
            with TemporaryDirectory(dir=self.directory) as staging:
                staged = Path(staging) / filename
                self._download(url, staged, target["size"], mirror=mirror)
                current = verify(self.policy, self.pin, signed, staged, now=int(time()), retained=checked)
                package = self.directory / filename
                staged.replace(package)
            wallet.write_json(self.floor, current, replace=self.floor.exists())
            self._open_installer(package)
        return {"sequence": checked["sequence"]}

    @staticmethod
    def _download(url, destination, size, *, mirror=None):
        hosts = ({urlsplit(mirror).netloc} if mirror else
                 {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"})
        with _response(url, hosts) as response, destination.open("xb") as output:
            remaining = size
            while remaining:
                chunk = response.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise ValueError("incomplete signed wallet installer")
                output.write(chunk)
                remaining -= len(chunk)
            if response.read(1):
                raise ValueError("wallet installer exceeds its signed size")

    @staticmethod
    def _open_installer(package):
        if os.name == "nt":
            os.startfile(package)
            return
        opener = "/usr/bin/open" if sys.platform == "darwin" else "/usr/bin/xdg-open"
        subprocess.Popen((opener, str(package)), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--policy-pin", required=True)
    parser.add_argument("--approval", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--floor", type=Path, help="verify an update and retain its rollback floor")
    mode.add_argument("--platform", choices=_FIRST_INSTALL_PACKAGES,
                      help="check a first wallet download for this platform offline and print its verification receipt")
    args = parser.parse_args(argv)
    try:
        policy, signed = wallet.read_json(args.policy), wallet.read_json(args.approval)
        if args.platform is not None:
            result = verify_first_install(policy, args.policy_pin, signed, args.package, args.platform, now=int(time()))
        else:
            directory = private_directory(args.floor.parent, "the update floor needs a private locally owned directory")
            with private_lock(directory / "instance.lock"):
                existed = args.floor.exists() or args.floor.is_symlink()
                retained = wallet._read_regular(args.floor, private=True) if existed else None
                result = verify(policy, args.policy_pin, signed, args.package, now=int(time()), retained=retained)
                wallet.write_json(args.floor, result, replace=existed)
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(result).decode())


if __name__ == "__main__":
    main()

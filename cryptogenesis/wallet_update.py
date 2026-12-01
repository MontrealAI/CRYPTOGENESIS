"""Verify an exact wallet package against an independently pinned release quorum."""

from argparse import ArgumentParser
from hashlib import file_digest
from hmac import compare_digest
import os
from pathlib import Path
import re
import stat
from time import time

from . import history, wallet
from .codec import canonical, digest
from .crypto import OpenSSLCrypto
from .ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object


POLICY = "cryptogenesis.wallet.release-policy.v1"
RELEASE = "cryptogenesis.wallet.release.v1"
DOMAIN = b"CRYPTOGENESIS/wallet-release/v1\x00"
_SHA256 = re.compile(r"[a-f0-9]{64}")
_GIT = re.compile(r"[a-f0-9]{40}")
_PACKAGE = re.compile(r"SOVEREIGN-WALLET-([a-f0-9]{12})(?:\.tar\.gz|-macos\.zip)")


def policy_pin(policy):
    return digest("wallet-release-policy-v1", policy)


def message(manifest):
    return DOMAIN + canonical(manifest)


def package_identity(package, size):
    descriptor = os.open(package, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != size:
            raise ValueError("wallet package has a different type or size")
        return file_digest(stream, "sha256").hexdigest()


def verify(policy, pin, signed, package, *, now, retained=None, backend=None):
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
            or Path(package).name != target["filename"] or type(target["sha256"]) is not str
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
    size = _integer(target["size"], 1, 512 * 1024 * 1024, "wallet package bytes")
    if not compare_digest(package_identity(package, size), target["sha256"]):
        raise ValueError("wallet update bytes differ from the signed digest")
    return {"policy": pin, "sequence": sequence, "manifest": identity, "verified_at": checked}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--policy-pin", required=True)
    parser.add_argument("--approval", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--floor", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        from .wallet_app import desktop_instance

        directory = args.floor.parent
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = directory.stat()
        if directory.is_symlink() or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("the update floor needs a private locally owned directory")
        with desktop_instance(directory):
            existed = args.floor.exists() or args.floor.is_symlink()
            retained = wallet._read_regular(args.floor, private=True) if existed else None
            result = verify(wallet.read_json(args.policy), args.policy_pin, wallet.read_json(args.approval),
                            args.package, now=int(time()), retained=retained)
            wallet.write_json(args.floor, result, replace=existed)
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(result).decode())


if __name__ == "__main__":
    main()

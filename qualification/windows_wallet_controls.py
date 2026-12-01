"""Exercise installed Windows update checks and Windows private storage controls."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
import os
from pathlib import Path
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import wallet, wallet_update
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from cryptogenesis.wallet_sdk import Vault


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("this qualification requires Windows")
    backend = OpenSSLCrypto()
    keys = {f"release-{n}": wallet.new_keys(backend, PQ_ONLY_ALGORITHMS) for n in range(3)}
    policy = {"schema": wallet_update.POLICY, "minimum_sequence": 1, "threshold": 3,
              "signers": {name: {suite: pair.public_key for suite, pair in group.items()}
                          for name, group in keys.items()}}
    source = json.loads((args.install / "install.json").read_bytes())["source_commit"]
    with args.archive.open("rb") as stream:
        checksum = file_digest(stream, "sha256").hexdigest()
    now = int(time())
    with TemporaryDirectory(prefix="sovereign-windows-controls-") as temporary:
        root = Path(temporary)
        vault = Vault(root / "vault", backend)
        vault.create("fixture", "Disposable test passphrase for Windows storage")
        system = Path(os.environ["SystemRoot"]) / "System32/icacls.exe"
        run((str(system), str(vault.root), "/grant", "*S-1-1-0:(OI)(CI)RX"), check=True, capture_output=True)
        try:
            Vault(vault.root, backend)
        except ValueError as error:
            assert "another Windows account" in str(error)
        else:
            raise AssertionError("a broadly readable vault directory was accepted")
        substitute = root / args.archive.name
        copyfile(args.archive, substitute)
        with substitute.open("r+b") as stream:
            stream.seek(-1, 2)
            last = stream.read(1)
            stream.seek(-1, 2)
            stream.write(bytes([last[0] ^ 1]))
        policy_path = root / "policy.json"
        wallet.write_json(policy_path, policy)
        base = (str(args.install / "python/python.exe"), "-IB", str(args.install / "launch.py"),
                "--verify-update", "--policy", str(policy_path), "--policy-pin", wallet_update.policy_pin(policy),
                "--floor", str(root / "updates/floor.json"))

        def approval(sequence):
            manifest = {"schema": wallet_update.RELEASE, "sequence": sequence, "commit": source, "issued_at": now,
                        "expires_at": now + 300, "filename": args.archive.name, "size": args.archive.stat().st_size,
                        "sha256": checksum}
            statement = {"manifest": manifest, "signatures": {
                name: wallet.sign_message(backend, group, wallet_update.message(manifest)) for name, group in keys.items()}}
            path = root / f"approval-{sequence}.json"
            wallet.write_json(path, statement)
            return (*base, "--approval", str(path), "--package")

        current = approval(2)
        verified = run((*current, str(args.archive)), check=True, capture_output=True, text=True)
        assert json.loads(verified.stdout)["sequence"] == 2
        tampered = run((*current, str(substitute)), capture_output=True, text=True)
        assert tampered.returncode == 2 and "signed digest" in tampered.stderr
        rollback = run((*approval(1), str(args.archive)), capture_output=True, text=True)
        assert rollback.returncode == 2 and "roll back" in rollback.stderr
    result = {"source_commit": source, "package_sha256": checksum, "installed_update_verifier": True,
              "broad_vault_acl_refused": True, "modified_package_refused": True, "rollback_refused": True,
              "scope": "Windows runner with disposable release authorities"}
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()

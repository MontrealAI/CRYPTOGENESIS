"""Check the pinned loopback service and copy a stopped TEST volume only."""
import argparse
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import ssl
import stat
import tempfile

from cryptogenesis import archive, codec, history, history_renewal, wallet, wallet_network
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def profile(root, pin):
    info = root.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077,
            "use a private volume owned by the TEST operator")
    data = wallet.read_json(root / "profile.json")
    require(wallet_network.inspect_profile(data, pin) == "research" and
            data["genesis"]["native_asset"] == {"symbol": "TEST", "decimals": 0}, "unexpected chain")
    return data


def health(root, pin, expected_tip):
    from time import time
    data = profile(root, pin)
    deployment = wallet.read_json(root / "deployment.json")
    require(deployment["profile_pin"] == pin and deployment["chain_id"] == data["chain_id"] and
            deployment["gateway"] == "https://127.0.0.1:8543" and
            deployment["site"] == "https://127.0.0.1:8544/CRYPTOGENESIS/test/" and
            deployment["checkpoint"] == sha(root / "1.json") and
            deployment["service"] == sha(Path("service.py")), "deployment mismatch")
    context = ssl.create_default_context(cafile=str(root / "tls.crt"))

    def read(port, path):
        conn = http.client.HTTPSConnection("127.0.0.1", port, timeout=30, context=context)
        try:
            conn.request("GET", path)
            result = conn.getresponse()
            require(result.status == 200, "loopback endpoint unavailable")
            return result.read(2**21)
        finally:
            conn.close()

    for name in ("index.html", "fr.html", "app.js", "style.css"):
        raw = read(8544, "/CRYPTOGENESIS/test/" + name)
        require(hashlib.sha256(raw).hexdigest() == deployment["assets"][name], "asset mismatch")
    require(codec.loads(read(8543, "/profile")) == data, "wrong network profile")
    first, _ = history.authenticate(data["witness_policy"], data["witness_pin"],
        wallet.read_json(root / "1.json"), at_unix=wallet.read_json(root / "1.json")["statement"]["issued_at"])
    head, keys = history.authenticate(data["witness_policy"], data["witness_pin"],
        codec.loads(read(8543, "/head")), at_unix=int(time()), previous=first)
    require(first["height"] == 1 and first["block_id"] == deployment["first_block"], "origin mismatch")
    require(not expected_tip or head["block_id"] == expected_tip, "restored tip differs")
    verify(root, data, head, history._observes_history(keys, first, head))
    for n in range(4):
        status = wallet.read_json(root / "peers" / f"validator-{n}" / "status.json")
        require(status["height"] == head["height"] and status["tip"] == head["block_id"],
                "peer tip differs, wait for convergence")
    print("PASS loopback TLS, assets, profile, witness, archive and four stored peer tips")
    print("CHAIN", data["chain_id"], "HEIGHT", head["height"], "TIP", head["block_id"])


def verify(root, data, head, observe):
    chain = archive.verify_archive(root / "history.jsonl", expected_chain_id=data["chain_id"],
        expected_tip=head["block_id"], observe_state=observe, crypto=StandardCrypto(),
        ledger_type=StandardNativeLedger)
    require(chain.height == head["height"], "history height mismatch")


def inventory(path):
    result = {}
    for p in sorted(path.rglob("*")):
        require(not p.is_symlink(), "unexpected symlink")
        if p.is_dir():
            continue
        require(p.is_file(), "unexpected special file")
        result[str(p.relative_to(path))] = sha(p)
    return hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()


def cold_copy(root, dest, pin, expected):
    data = profile(root, pin)
    require(dest.is_absolute() and not dest.exists() and not dest.is_symlink() and
            not dest.resolve().is_relative_to(root.resolve()), "use a new separate destination")
    with (root / "lock").open("r") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        digest = inventory(root)
        require(not expected or expected == digest, "cold copy differs from operator receipt")
        record = history_renewal._read_state(root / "trust" / history_renewal.STATE_NAME, StandardCrypto())
        floor = history_renewal.retained_checkpoint(root / "trust", at_unix=record["last_verified_at"])
        require(record["policy"] == data["witness_policy"], "unexpected witness policy")
        history_renewal.audit(root / "trust", root / "history.jsonl", data["witness_pin"])
        for n in range(4):
            status = wallet.read_json(root / "peers" / f"validator-{n}" / "status.json")
            require(status["height"] == floor["height"] and status["tip"] == floor["block_id"],
                    "reconcile peer tips before backup")
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / "cold"
            shutil.copytree(root, stage, symlinks=True)
            require(inventory(stage) == digest == inventory(root), "volume changed during copy")
            stage.rename(dest)
        print("COLD_SHA256", digest, "TIP", floor["block_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for operation in ("health", "backup", "restore"):
        sub = commands.add_parser(operation)
        sub.add_argument("volume", type=Path)
        sub.add_argument("pin")
        if operation == "health":
            sub.add_argument("expected_tip", nargs="?")
        else:
            sub.add_argument("destination", type=Path)
            if operation == "restore":
                sub.add_argument("checksum")
    args = parser.parse_args()
    if args.action == "health":
        health(args.volume, args.pin, args.expected_tip)
    else:
        cold_copy(args.volume, args.destination, args.pin, getattr(args, "checksum", None))

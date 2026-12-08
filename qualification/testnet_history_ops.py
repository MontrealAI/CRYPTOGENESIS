"""Check a trusted native testnet checkpoint, back up public evidence and recover a keyless observer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import sys
import time

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, _integer
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, restore, seal_reader


def load_pin(path):
    return checkpoint_pin(read_json(path))


def checkpoint_pin(pin):
    if "tip" not in pin and "block_id" in pin:
        pin = {**pin, "tip": pin["block_id"]}
    if "block_id" in pin and pin["block_id"] != pin["tip"]:
        raise LedgerError("checkpoint tip and block ID disagree")
    return {"chain_id": pin["chain_id"], "height": _integer(pin["height"], label="height"), "tip": pin["tip"]}


def native(genesis, pin, reader):
    if "financial_authority" in genesis:
        raise LedgerError("operator package is restricted to a valueless native testnet")
    return NativeHistory(genesis, pin["chain_id"], reader, retain_blocks=False)


def checked(genesis, reader, pin):
    history = native(genesis, pin, reader)
    history.advance(pin["height"], pin["tip"])
    return history


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, obj):
    with path.open("xb") as dest:
        dest.write(canonical(obj) + b"\n")
        dest.flush()
        os.fsync(dest.fileno())


def snapshot(root, pin):
    return root / f"height-{pin['height']:020d}"


def read_backup(root, pin):
    base = snapshot(root, pin)
    if base.is_symlink() or not base.is_dir() or load_pin(base / "checkpoint.json") != pin:
        raise LedgerError("archived checkpoint differs from the independently supplied checkpoint")
    return read_json(base / "genesis.json"), seal_reader(base / "seals")


def backup(genesis, source, pin, root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink():
        raise LedgerError("choose a real backup directory")
    with (root / ".backup.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        target = snapshot(root, pin)
        snapshots = sorted(root.glob("height-*"))
        prior = None
        if snapshots:
            latest = snapshots[-1]
            prior = load_pin(latest / "checkpoint.json")
            if (latest != snapshot(root, prior) or prior["chain_id"] != pin["chain_id"]
                    or prior["height"] > pin["height"]):
                raise LedgerError("checkpoint would replace or lower the archived network floor")
        if target.exists() or target.is_symlink():
            prior_genesis, reader = read_backup(root, pin)
            checked(prior_genesis, reader, pin)
            checked(genesis, source, pin)
            return target
        with tempfile.TemporaryDirectory(dir=root, prefix="staging-") as directory:
            stage = Path(directory) / "archive"
            stage.mkdir(mode=0o700)
            seals = stage / "seals"
            seals.mkdir(mode=0o700)
            write(stage / "genesis.json", genesis)
            for height in range(1, pin["height"] + 1):
                name = f"{height:08d}.json"
                if prior and height <= prior["height"]:
                    os.link(snapshot(root, prior) / "seals" / name, seals / name)
                else:
                    write(seals / name, source(height))
            history = checked(genesis, seal_reader(seals), pin)
            if prior and history.tip_at(prior["height"]) != prior["tip"]:
                raise LedgerError("new checkpoint does not extend the stored floor")
            write(stage / "checkpoint.json", pin)
            sync_directory(seals)
            sync_directory(stage)
            os.rename(stage, target)
            sync_directory(root)
        return target


class Quarantined(LedgerError):
    """A conflicting certificate pair requires operator review."""


def service_readiness(role):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", role):
        raise LedgerError("invalid enrolled service role")
    services = {
        f"cryptogenesis-native-peer@{role}.service": {"running"},
        f"sovereign-testnet-watch@{role}.service": {"running"},
        f"sovereign-testnet-backup@{role}.timer": {"waiting", "running"},
    }
    for unit, expected in services.items():
        result = subprocess.run(
            ["systemctl", "show", "--property=LoadState,ActiveState,SubState", "--", unit],
            capture_output=True, text=True, timeout=15,
        )
        fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
        if (result.returncode or fields.get("LoadState") != "loaded" or fields.get("ActiveState") != "active"
                or fields.get("SubState") not in expected):
            raise LedgerError(f"required operator unit is not ready: {unit}")
    clock = subprocess.run(["timedatectl", "show", "--property=NTPSynchronized", "--value"],
                           capture_output=True, text=True, timeout=15)
    if clock.returncode or clock.stdout.strip() != "yes":
        raise LedgerError("host clock synchronization is unverified")
    return list(services)


def readiness(genesis, mirror_root, archive_root, pin, role, max_poll_age):
    """Recheck current local observation and recoverable public evidence without signing."""
    _integer(max_poll_age, 1, label="maximum observer poll age")
    quarantine = mirror_root / "conflict.json"
    if quarantine.exists() or quarantine.is_symlink():
        raise Quarantined("keyless monitor quarantined competing certificates")
    poll = read_json(mirror_root / "health.json")
    if poll["chain_id"] != pin["chain_id"]:
        raise LedgerError("observer poll belongs to a different chain")
    height = _integer(poll["height"], pin["height"], label="observer poll height at retained checkpoint")
    observed = _integer(poll["observed_unix"], 1, label="observer poll timestamp")

    def poll_age():
        age = int(time.time()) - observed
        if not 0 <= age <= max_poll_age:
            raise LedgerError("observer poll is stale or from the future")
        return age

    poll_age()
    with closing(native(genesis, pin, seal_reader(mirror_root / "seals"))) as history:
        history.advance(height, poll["tip"], checkpoint={**pin, "block_id": pin["tip"]})
    backup_genesis, reader = read_backup(archive_root, pin)
    with closing(native(backup_genesis, pin, reader)) as history:
        history.advance(pin["height"], pin["tip"])
    services = service_readiness(role)
    if quarantine.exists() or quarantine.is_symlink():
        raise Quarantined("keyless monitor quarantined competing certificates")
    return {"schema": "sovereign.valueless.operator-readiness.v1", "role": role,
            "active_units": services, "verified_checkpoint": pin,
            "observer": {key: poll[key] for key in ("height", "tip", "observed_unix")},
            "observer_poll_age_seconds": poll_age(), "backup_verified": True, "financial_authority": False,
            "scope": "Point-in-time local units and replay of public observer and backup histories"}


def mirror(args, pin):
    from cryptogenesis.genesis_ceremony import verify_native_consents
    from cryptogenesis.peer_tls import Credentials, PeerClient, certificate_pin, read_topology
    from cryptogenesis.wallet import write_json
    from qualification.native_monitor import survey
    from qualification.unified_network import verify_certified

    public = args.directory
    public.mkdir(parents=True, exist_ok=True, mode=0o755)
    seals = public / "seals"
    seals.mkdir(exist_ok=True, mode=0o755)
    with (public / ".monitor.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (public / "conflict.json").exists():
            raise Quarantined("keyless monitor quarantined competing certificates")
        history = checked(read_json(args.genesis), seal_reader(seals), pin)
        ledger = history.ledger
        verify_native_consents(ledger if ledger.height == 0 else native(ledger.genesis, pin, None).ledger,
                               read_json(args.possession))
        for file in sorted(seals.glob("*.json")):
            if int(file.stem) > pin["height"]:
                if file.name != f"{ledger.height + 1:08d}.json":
                    raise LedgerError("public mirror has a missing or unexpected successor")
                ledger = verify_certified(ledger, read_json(file))
        topology = read_topology(args.topology, args.topology_sha256, ledger.chain_id)
        if certificate_pin(args.certificate) not in topology.observer_pins:
            raise LedgerError("public monitoring requires a separately enrolled observer leaf")
        client = PeerClient(Credentials(args.ca, args.certificate, args.tls_key))
        with ThreadPoolExecutor(max_workers=min(7, len(topology.endpoints))) as workers:
            while True:
                candidates, event = survey(ledger, tuple(sorted(topology.endpoints)),
                                           lambda name, path: client.fetch(topology.endpoints[name], path), workers)
                if len(candidates) > 1:
                    write_json(public / "conflict.json", event)
                    for index, (_, seal, _) in enumerate(candidates.values(), start=1):
                        write_json(public / f"conflict-proof-{index}.json", seal)
                    raise Quarantined("competing valid certificates quarantined")
                if candidates:
                    ledger, seal, _ = next(iter(candidates.values()))
                    target = seals / f"{ledger.height:08d}.json"
                    write_json(target, seal)
                    # Certified, public records are consumable by a separate unprivileged backup account.
                    target.chmod(0o644)
                result = {"observed_unix": int(time.time()), "height": ledger.height, "tip": ledger.tip,
                          "chain_id": ledger.chain_id, "poll": event}
                write_json(public / "health.json", result, replace=True)
                (public / "health.json").chmod(0o644)
                if args.once:
                    return result
                if not candidates:
                    time.sleep(5)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("health", "backup", "recover"):
        p = sub.add_parser(action)
        p.add_argument("--pin", required=True, type=Path, help="independently retained chain ID, height and tip")
        if action != "recover":
            p.add_argument("--genesis", required=True, type=Path)
            p.add_argument("--seals", required=True, type=Path)
            p.add_argument("--node-store-seals", action="store_true", help="unwrap peer-store certificate records")
        if action != "health":
            p.add_argument("--archive-root", required=True, type=Path)
        if action == "recover":
            p.add_argument("--observer", required=True, type=Path, help="new keyless observer directory")
    monitor = sub.add_parser("monitor", help="keyless standard native mTLS observer")
    for name in ("pin", "genesis", "possession", "topology", "ca", "certificate", "tls-key", "directory"):
        monitor.add_argument("--" + name, type=Path, required=True)
    monitor.add_argument("--topology-sha256", required=True)
    monitor.add_argument("--once", action="store_true")
    ready = sub.add_parser("readiness", help="read-only local service and public replay checks")
    for name in ("pin", "genesis", "directory", "archive-root"):
        ready.add_argument("--" + name, type=Path, required=True)
    ready.add_argument("--role", required=True)
    ready.add_argument("--max-poll-age", type=int, default=120, help="maximum age in seconds")
    args = parser.parse_args(argv)
    if args.action == "readiness":
        try:
            result = readiness(read_json(args.genesis), args.directory, args.archive_root, load_pin(args.pin),
                               args.role, args.max_poll_age)
        except Quarantined:
            raise
        except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as exc:
            parser.exit(1, f"operator readiness refused: {exc}\n")
        print(json.dumps(result, sort_keys=True))
        return
    pin = load_pin(args.pin)
    if args.action == "monitor":
        result = mirror(args, pin)
        print(json.dumps(result, sort_keys=True))
        return
    if args.action == "recover":
        genesis, reader = read_backup(args.archive_root, pin)
        restore(native(genesis, pin, reader), pin["height"], pin["tip"], args.observer)
    else:
        genesis = read_json(args.genesis)
        source = seal_reader(args.seals, sealed_store=args.node_store_seals)
        if args.action == "backup":
            backup(genesis, source, pin, args.archive_root)
        else:
            checked(genesis, source, pin)
    print(json.dumps({"schema": "sovereign.valueless.public-history-operation.v1", "operation": args.action,
                      "verified_checkpoint": pin, "financial_authority": False}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Quarantined as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)

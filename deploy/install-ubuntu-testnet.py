#!/usr/bin/env python3
"""Stage one standard, valueless native role and its independently pinned backup on Linux."""
import argparse
from contextlib import closing, contextmanager
import fcntl
import json
from hashlib import file_digest, sha256
from ipaddress import ip_address
import os
from pathlib import Path
import re
import subprocess
import shutil
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

REPO = Path(__file__).resolve().parents[1]
ETC = "etc/cryptogenesis-native"
STATE = "/var/lib/cryptogenesis-native"
SYSTEMD = "etc/systemd/system"
PREFIX = "/opt/sovereign-testnet"
RESTART_INPUTS = ("roster_restart", "roster_restart_sha256", "predecessor_topology", "restart_seals")


def fail(message):
    raise ValueError(message)


def sha(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def same_or_new(root, name, value):
    path = root / name
    directories = [p for p in path.parents if p != root and p.is_relative_to(root)]
    if path.is_symlink() or any(p.is_symlink() for p in directories):
        fail(f"refusing symbolic link in {name}")
    for component in (*directories, path):
        if component.exists() and (component.stat().st_uid != os.geteuid() or component.stat().st_mode & 0o022):
            fail(f"installation path has an unexpected owner or writable permissions: {component}")
    if path.exists() and (not path.is_file() or path.read_bytes() != value):
        fail(f"existing installation differs at {name}; preserve it and review a staged upgrade")
    return path


def install_public(path, value):
    if path.exists():
        return
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent) as out:
        out.write(value)
        out.flush()
        os.fchmod(out.fileno(), 0o644)
        os.fsync(out.fileno())
        os.link(out.name, path)


@contextmanager
def exclusive(root):
    lockdir = root / "run/sovereign-testnet-install"
    lockdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    if lockdir.is_symlink() or lockdir.stat().st_uid != os.geteuid() or lockdir.stat().st_mode & 0o077:
        fail("installer lock directory must be private and owned by the installer")
    with (lockdir / "sovereign-testnet-install.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def prepare(args):
    # Snapshot each input before validation and installation so that a replaced source path cannot change the installed bytes.
    with TemporaryDirectory() as temporary:
        private = Path(temporary)
        files = ("genesis", "possession", "topology", "ca", "certificate", "wheel")
        restart = [getattr(args, key) is not None for key in RESTART_INPUTS]
        if any(restart):
            if not all(restart):
                fail("roster restart requires its manifest, independent digest, predecessor topology and public seals")
            files += ("roster_restart", "predecessor_topology")
        for key in files:
            source = getattr(args, key)
            target = private / (source.name if key == "wheel" else key)
            shutil.copyfile(source, target)
            setattr(args, key, target)
        return stage(args)


def stage(args):
    if not re.fullmatch("[a-f0-9]{40}", args.release):
        fail("provide the full authenticated release commit")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", args.role):
        fail("choose a lowercase enrolled role of up to 18 safe account characters")
    if not re.fullmatch("[a-f0-9]{64}", args.wheel_sha256) or sha(args.wheel) != args.wheel_sha256:
        fail("installer wheel differs from the independently authenticated SHA-256")
    if sha(args.ca) != args.ca_sha256:
        fail("CA differs from the independently retained PEM SHA-256")
    listen = str(ip_address(args.listen))
    if "%" in listen:
        fail("a zone-qualified bind address is unsupported")
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", args.python) or ".." in Path(args.python).parts:
        fail("provide an absolute, administrator-controlled Python executable")
    root = args.root.resolve(strict=True)
    if root == Path("/") and os.geteuid() != 0:
        fail("system installation requires root; use --root for an isolated staged test")
    subprocess.run([args.python, "-I", "-c", "import sys; assert sys.version_info >= (3, 12)"], check=True)
    # All imported code belongs to the independently selected public wheel.
    with TemporaryDirectory() as temporary:
        deps = Path(temporary) / "wheel"
        subprocess.run([args.python, "-Im", "pip", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
                        "--no-compile", "--target", str(deps), str(args.wheel.resolve())], check=True)
        if args.prague_workers is not None and not (deps / "qualification/prague_live_launcher.py").is_file():
            fail("the authenticated wheel does not support supervised operator workers")
        if args.watchdog_seconds is not None and not (deps / "qualification/service_supervision.py").is_file():
            fail("the authenticated wheel does not support validator readiness notifications")
        sys.path.insert(0, str(deps))
        from cryptogenesis.genesis_ceremony import verify_native_consents
        from cryptogenesis.peer_tls import certificate_pin, read_topology
        from cryptogenesis.wallet import read_json
        from qualification.unified_network import StandardCrypto
        from qualification.unified_rules import StandardNativeLedger
        genesis = read_json(args.genesis)
        if "financial_authority" in genesis:
            fail("Ubuntu testnet staging refuses financial authority")
        crypto = StandardCrypto()
        ledger = StandardNativeLedger(genesis, crypto)
        if ledger.chain_id != args.chain_id:
            fail("pinned genesis differs")
        verify_native_consents(ledger, read_json(args.possession))
        topology = read_topology(args.topology, args.topology_sha256, args.chain_id)
        restart = None
        if args.roster_restart is not None:
            from qualification.native_history import NativeHistory, seal_reader
            from qualification.roster_restart import read_restart

            # Public stage verifies the same manifest and certified floor as the native
            # peer without reading or creating the operator's local custody files.
            restart = read_restart(Path(temporary), args.roster_restart, args.roster_restart_sha256,
                                   args.predecessor_topology, chain_id=args.chain_id,
                                   topology_pin=args.topology_sha256, ca=args.ca, topology=topology)
            height, tip = restart.floors[0]
            with closing(NativeHistory(genesis, args.chain_id, seal_reader(args.restart_seals),
                                       retain_blocks=False, backend=crypto)) as history:
                history.advance(height, tip)
                restart.check_roster(history.ledger, topology.endpoints)
                ledger = history.ledger
        if (args.role not in ledger.state["validators"] or not ledger.state["validators"].keys() <= topology.endpoints.keys()
                or certificate_pin(args.certificate) not in topology.endpoints[args.role].pins()):
            fail("validator transport roster or certificate differs")
    if subprocess.run(["openssl", "verify", "-CAfile", str(args.ca), str(args.certificate)]).returncode:
        fail("enrolled leaf cannot be verified under the operator CA")
    deploy = REPO / "deploy"
    helper = (REPO / "qualification/testnet_history_ops.py").read_bytes()
    credential_dir = "/" + ETC
    wheel_root = f"{PREFIX}/wheels/{args.wheel_sha256}"
    helper_path = f"{PREFIX}/tools/{sha256(helper).hexdigest()}/history.py"
    wheel_exec = f"{args.python} -IB {wheel_root}/run.py"
    # The wheel is a pure-Python archive. Extract its library files once for modules that read package resources.
    launcher = b"""from pathlib import Path
import runpy
import sys
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'lib'))
mode = sys.argv.pop(1)
if mode == 'peer':
    runpy.run_module('qualification.live_peer', run_name='__main__')
elif mode == 'history':
    runpy.run_path(sys.argv.pop(1), run_name='__main__')
else:
    raise SystemExit('unknown operator entry point')
"""
    native_cmd = (f"{wheel_exec} peer run --identity %i --state {STATE} --listen {listen} --chain-id {args.chain_id}"
                  f" --topology-sha256 {args.topology_sha256} --topology {credential_dir}/topology.json"
                  f" --ca {credential_dir}/ca.pem --certificate {credential_dir}/%i.pem"
                  f" --tls-key {STATE}/%i/peer-key.pem --genesis {credential_dir}/genesis.json"
                  f" --genesis-possession {credential_dir}/genesis-possession.json --governed-migration")
    if args.prague_workers is not None:
        native_cmd += f" --prague-workers {args.prague_workers}"
    if restart is not None:
        native_cmd += (f" --roster-restart {credential_dir}/roster-restart.json"
                       f" --roster-restart-sha256 {restart.pin}"
                       f" --predecessor-topology {credential_dir}/predecessor-topology.json")
    role = args.role
    override = ("[Service]\nWorkingDirectory=/\nEnvironmentFile=\nExecStart=\nExecStart=" + native_cmd
                + "\nLogNamespace=sovereign-testnet\nCPUAccounting=yes\nCPUWeight=200\nIOWeight=200\nTasksMax=128\n")
    if args.watchdog_seconds is not None:
        watchdog = args.watchdog_seconds
        override += (f"Type=notify\nNotifyAccess=main\nWatchdogSec={watchdog}s\n"
                     f"TimeoutStartSec={max(180, 2 * watchdog)}s\n\n"
                     f"[Unit]\nStartLimitIntervalSec={6 * watchdog + 60}s\nStartLimitBurst=5\n")
    backup_unit = (deploy / "sovereign-testnet-backup@.service.in").read_text().replace(
        "@@HISTORY@@", f"{wheel_exec} history {helper_path}")
    watch_unit = (deploy / "sovereign-testnet-watch@.service.in").read_text().replace(
        "@@HISTORY@@", f"{wheel_exec} history {helper_path}")
    records = {
        "etc/sysusers.d/sovereign-testnet-observer.conf":
            b'u sovereign-watch - "Keyless testnet observer" /nonexistent /usr/sbin/nologin\n',
        f"etc/sovereign-testnet/observer-{role}.conf": f"TOPOLOGY_SHA256={args.topology_sha256}\n".encode(),
        f"{SYSTEMD}/sovereign-testnet-watch@{role}.service": watch_unit.replace("%i", role).encode(),
        f"{ETC}/release.json": (json.dumps({"release": args.release, "chain_id": args.chain_id,
                                                "wheel_sha256": args.wheel_sha256}, sort_keys=True) + "\n").encode(),
        f"{ETC}/genesis.json": args.genesis.read_bytes(), f"{ETC}/genesis-possession.json": args.possession.read_bytes(),
        f"{ETC}/topology.json": args.topology.read_bytes(), f"{ETC}/ca.pem": args.ca.read_bytes(),
        f"{ETC}/{role}.pem": args.certificate.read_bytes(),
        f"{SYSTEMD}/cryptogenesis-native-peer@.service": (deploy / "cryptogenesis-native-peer@.service").read_bytes(),
        f"{SYSTEMD}/cryptogenesis-native-peer@{role}.service.d/valueless.conf": override.encode(),
        f"{SYSTEMD}/sovereign-testnet-backup@{role}.service": backup_unit.replace("%i", role).encode(),
        f"{SYSTEMD}/sovereign-testnet-backup@.timer": (deploy / "sovereign-testnet-backup@.timer").read_bytes(),
        f"etc/sysusers.d/sovereign-testnet-{role}.conf":
            f'u cryptogenesis-{role} - "Valueless SOVEREIGN peer" /nonexistent /usr/sbin/nologin\n'.encode(),
        f"etc/tmpfiles.d/sovereign-testnet-{role}.conf":
            f"d {STATE}/{role} 0700 cryptogenesis-{role} cryptogenesis-{role} -\n".encode(),
        "etc/systemd/journald@sovereign-testnet.conf.d/retention.conf":
            b"[Journal]\nStorage=persistent\nSystemMaxUse=256M\nSystemMaxFileSize=16M\nMaxRetentionSec=14day\n",
        "etc/systemd/system/sovereign-research.slice":
            b"[Unit]\nDescription=Best-effort SOVEREIGN research workloads\n[Slice]\nCPUWeight=50\nIOWeight=50\n",
        helper_path.lstrip("/"): helper, wheel_root.lstrip("/") + "/run.py": launcher,
    }
    if restart is not None:
        records[f"{ETC}/roster-restart.json"] = args.roster_restart.read_bytes()
        records[f"{ETC}/predecessor-topology.json"] = args.predecessor_topology.read_bytes()
    from zipfile import ZipFile
    with ZipFile(args.wheel) as wheel:
        for member in wheel.infolist():
            path = Path(member.filename)
            if (member.is_dir() or not path.parts
                    or not (path.parts[0] in {"cryptogenesis", "qualification", "sovereign_compute"}
                            or re.fullmatch(r"cryptogenesis_omega-[A-Za-z0-9_.+-]+\.dist-info", path.parts[0]))):
                continue
            if ".." in path.parts or not path.is_relative_to(path.parts[0]):
                fail("unexpected wheel path")
            name = wheel_root.lstrip("/") + "/lib/" + member.filename
            if name in records:
                fail("duplicate installation path")
            records[name] = wheel.read(member)
    with exclusive(root):
        enrolled = root / STATE.lstrip("/") / role
        if enrolled.is_symlink():
            fail("existing validator state cannot be a symbolic link")
        if (enrolled.exists() and not (root / ETC / "release.json").is_file()
                and any(p.name not in {"wallet-1.json", "peer-key.pem"} for p in enrolled.iterdir())):
            fail("existing signer history has no matching installation record; independently verify and migrate it offline")
        targets = [(same_or_new(root, name, value), value) for name, value in records.items()]
        for path, value in targets:
            install_public(path, value)
    receipt = {"role": role, "chain_id": args.chain_id, "wheel_sha256": args.wheel_sha256, "files": len(targets),
               "financial_authority": False, "service_started": False}
    if restart is not None:
        receipt.update({"roster_restart_sha256": restart.pin, "verified_checkpoint": restart.document["checkpoint"]})
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True)
    parser.add_argument("--release", required=True, help="full source commit from the authenticated release")
    parser.add_argument("--root", type=Path, default=Path("/"))
    parser.add_argument("--python", default="/usr/bin/python3", help="qualified host Python executable with pip")
    parser.add_argument("--prague-workers", type=int, choices=range(1, 9),
                        help="stage an authenticated wheel with supervised Prague V5 execution")
    parser.add_argument("--watchdog-seconds", type=int, choices=range(30, 3601), metavar="30–3600",
                        help="restart a stalled operator loop on its existing signer store")
    parser.add_argument("--roster-restart", type=Path, help="approved active-only transport and checkpoint manifest")
    parser.add_argument("--roster-restart-sha256", help="independently retained exact restart manifest digest")
    parser.add_argument("--predecessor-topology", type=Path, help="transport topology pinned by the restart manifest")
    parser.add_argument("--restart-seals", type=Path, help="public backup seals through the certified restart checkpoint")
    for name in ("genesis", "possession", "topology", "ca", "certificate", "wheel"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("chain-id", "topology-sha256", "ca-sha256", "wheel-sha256", "listen"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", args.python) or ".." in Path(args.python).parts:
        fail("provide an absolute, administrator-controlled Python executable")
    if args.root.resolve(strict=True) == Path("/") and os.geteuid() == 0:
        for path in (Path(args.python), Path(args.python).resolve(strict=True)):
            if any(p.stat().st_uid != 0 or p.stat().st_mode & 0o022 for p in (path, *path.parents)):
                fail("system service Python and its parent directories must be root-controlled")
    if os.path.abspath(sys.executable) != os.path.abspath(args.python):
        os.execv(args.python, [args.python, "-IB", str(Path(__file__).resolve()), *sys.argv[1:]])
    print(json.dumps(prepare(args), sort_keys=True))


if __name__ == "__main__":
    main()

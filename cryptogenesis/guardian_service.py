"""Manage a dedicated TEST validator unit in the current Linux user's systemd session."""

from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from types import SimpleNamespace
import os
import re
import subprocess
import sys

from .codec import loads
from .guardian_test import private_directory
from .ledger import _object
from .research_storage import read_bounded, sha256
from .wallet import load_wallet, read_json
from .wallet_storage import sync_directory
from qualification.component_operator import operate, operator_inputs, test_genesis
from qualification.component_topology import read_component_topology


SCHEMA = "sovereign.guardian-service-test.v1"
FILE_INPUTS = ("genesis", "genesis_possession", "topology", "ca", "certificate", "state", "libcrypto")
FIELDS = {*FILE_INPUTS, "schema", "identity", "chain_id", "topology_sha256", "ca_sha256", "libcrypto_sha256", "listen"}
STATUS_FIELDS = ("LoadState", "ActiveState", "SubState", "MainPID", "MemoryCurrent", "CPUUsageNSec",
                 "FragmentPath", "DropInPaths", "UnitFileState", "NeedDaemonReload", "NRestarts")


@dataclass(frozen=True)
class Service:
    profile: Path
    pin: str
    identity: str
    chain_id: str

    @property
    def name(self):
        return f"sovereign-guardian-{self.identity}.service"

    @property
    def unit(self):
        folder = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        if not folder.is_absolute():
            raise ValueError("the desktop configuration location must be absolute")
        return folder / "systemd/user" / self.name

    def config(self, *, python=None):
        executable = os.path.abspath(python or sys.executable)
        command = " ".join(unit_argument(arg) for arg in (
            executable, "-I", "-m", "cryptogenesis.guardian_service", "run", str(self.profile), self.pin
        ))
        return (
            "[Unit]\nDescription=SOVEREIGN Guardian native TEST validator " + self.identity + "\n"
            "StartLimitIntervalSec=180\nStartLimitBurst=3\n\n"
            "[Service]\nType=notify\nNotifyAccess=main\nExecStart=:" + command + "\n"
            "WatchdogSec=60s\nTimeoutStartSec=150s\nTimeoutStopSec=45s\nRestart=on-failure\nRestartSec=5s\n"
            "UMask=0077\nNoNewPrivileges=yes\nCPUAccounting=yes\nMemoryAccounting=yes\n\n"
            "[Install]\nWantedBy=default.target\n"
        ).encode("utf-8")


def unit_argument(value):
    if not value or any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError("the service path contains an unsupported control character")
    escaped = value.replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped + '"'


def checked(profile_path, expected_sha256):
    profile_path = Path(profile_path).absolute()
    raw = read_bounded(profile_path, 64 * 1024)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256) or sha256(raw) != expected_sha256:
        raise ValueError("the service profile does not match its independently retained SHA-256")
    values = _object(loads(raw), FIELDS, "Guardian TEST service profile")
    name = values["identity"]
    if values["schema"] != SCHEMA or not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", name):
        raise ValueError("the profile must name an enrolled Guardian TEST role")
    folder = profile_path.parent
    args = SimpleNamespace(**{field: folder / values[field] if field in FILE_INPUTS else values[field]
                              for field in FIELDS - {"schema"}})
    args.state = private_directory(args.state)
    args.tls_key = args.state / name / "peer-key.pem"
    chain = test_genesis(read_json(args.genesis), args.chain_id)
    topology = read_component_topology(args.topology, args.topology_sha256, args.chain_id)
    _, state, credentials, _, _ = operator_inputs(args, chain, topology)
    load_wallet(state / "wallet-1.json", chain.crypto)
    credentials.context(server=True)
    return Service(profile_path, expected_sha256, name, chain.chain_id), args, chain, topology


def control(*args, timeout=25):
    result = subprocess.run(["/usr/bin/systemctl", "--user", *args], text=True, capture_output=True,
                            timeout=timeout, check=False)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "the user service manager refused the requested action")
    return result.stdout


def current(service):
    raw = control("show", "--property=" + ",".join(STATUS_FIELDS), "--", service.name)
    values = dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)
    if values.get("LoadState") == "not-found":
        return {"status": "not_installed"}
    if (values.get("LoadState") != "loaded" or values.get("FragmentPath") != str(service.unit)
            or values.get("DropInPaths")):
        raise ValueError("another unit or override owns this service name")
    if (values.get("NeedDaemonReload") == "yes" or read_bounded(service.unit, 8192) != service.config()):
        raise ValueError("the installed service differs from the verified profile")
    numbers = {key: values[key] for key in ("MainPID", "CPUUsageNSec", "MemoryCurrent", "NRestarts")
               if values.get(key, "").isascii() and values.get(key, "").isdecimal()}
    return {"status": "installed", "active": values.get("ActiveState"), "sub_state": values.get("SubState"),
            "enabled": values.get("UnitFileState") == "enabled", **numbers}


def install_and_start(service):
    observed = current(service)
    path = service.unit
    payload = service.config()
    if observed["status"] == "not_installed":
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent) as temporary:
            temporary.write(payload)
            temporary.flush()
            os.fchmod(temporary.fileno(), 0o600)
            os.fsync(temporary.fileno())
            try:
                os.link(temporary.name, path)
            except FileExistsError:
                if read_bounded(path, 8192) != payload:
                    raise ValueError("the service filename already has different content") from None
            sync_directory(path.parent)
        control("daemon-reload")
    current(service)
    # Start first. A failed launch leaves the unit available for inspection
    # and does not configure future automatic starts.
    control("start", "--", service.name, timeout=160)
    control("enable", "--", service.name)
    return current(service)


def restart(service):
    observed = current(service)
    if observed.get("active") != "active":
        raise ValueError("start the managed service before requesting a restart")
    control("restart", "--", service.name, timeout=205)
    return current(service)


def stop(service):
    if current(service)["status"] != "installed":
        raise ValueError("no installed service for this profile")
    control("disable", "--", service.name)
    control("stop", "--", service.name, timeout=55)
    return current(service)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run",))
    parser.add_argument("profile", type=Path)
    parser.add_argument("sha256")
    options = parser.parse_args(argv)
    _, args, chain, topology = checked(options.profile, options.sha256)
    operate(args, chain, topology)


if __name__ == "__main__":
    main()

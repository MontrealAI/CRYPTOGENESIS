"""Stage an isolated real-clock R12 campaign using the archived, pinned toolchain."""

from argparse import ArgumentParser
from contextlib import contextmanager
import fcntl
from hashlib import file_digest
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import stat
from subprocess import Popen, SubprocessError, TimeoutExpired, check_output, run
import sys
from time import time_ns

from cryptogenesis import wallet
from cryptogenesis.wallet_storage import sync_directory

SOURCE = "70c7108b7dffb8efdaac259c203223412c7e3829"
TREE = "e6c8d637e51f876bf2cbd2cf704eb440ff186c9e"
LEGACY = "ff8942df92cbd35d1e6588569a825b8d55187645"
MANAGER = "contracts/AGIJobManager.sol"
SCHEMA = "sovereign.r12.prospective-campaign-preparation.v1"
KIT_PINS = {
    "real-clock/bootstrap_live.py": "790a16886daa7d2d4ef44af8a2f475ab96ca838b1d76ee19dd5743503130e141",
    "real-clock/start_live.py": "24202c8629630c3349b7332a7c2457b67cba4d6ce852201afe3b19de08e26789",
    "real-clock/physical_hold.py": "a5a88cfe9ce48a55b9bf981ab8e7acad9f58eb390bf5b71a9460087d3ed28b73",
    "real-clock/schedule_live.py": "8beecee3311494771fff0efbb4b007fd62856bfcc6781dc4473654f7f061ed74",
    "real-clock/verify_live.py": "c6e8bb67266f4d48a1b187cbc7b69720fcf03427132edb237aaa7f443418f744",
    "journey/abi.cjs": "7303751ce7a875fd8769664dadf1a1d2808205623324a66911aaf0e2efec4890",
    "journey/bootstrap.py": "294b76c1d3216a6370c02051ada361df2ae06da0e78156d302093bc8a5358d7c",
    "journey/certify.py": "e5c6c59dc8839a0c791895353a8b8136570f31bc4d1e744d7bb6b21133e968d0",
    "app/build-sovereign-port.cjs": "6dc958036044239b85dbac5446cff6e10a9f541f0db34c04ec7edca3e3313575",
}
LEGACY_ARTIFACT_SHA = "223d32a5b9a34f170cb54ae2f4aa26becd4bc9d4affc5ac67084b39256d789a4"
SOLC_ARCHIVE_SHA = "00302e918ed569482d92f9f4c42a340fd3b913c1defd12773ef3c430039f727b"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def identify_runtime(source, kit):
    runtime = Path(wallet.__file__).resolve().parents[1]
    require(runtime == source, "run with the exact R12 checkout on PYTHONPATH")
    git = ["git", "-C", str(runtime)]
    result = check_output([*git, "rev-parse", "HEAD", "HEAD^{tree}"], text=True, timeout=15).splitlines()
    require(result == [SOURCE, TREE], "R12 Git source or tree differs from the retained profile")
    require(not check_output([*git, "status", "--porcelain"], timeout=15),
            "use a clean exact-source checkout")
    for name, digest in KIT_PINS.items():
        require(sha256(kit / name) == digest, f"retained kit input differs: {name}")
    for line in (runtime / "sovereign_compute/prague-requirements.txt").read_text().splitlines():
        name, expected = line.split("==")
        require(version(name) == expected, f"installed dependency differs: {name}")


def identify(args):
    identify_runtime(args.source, args.kit)
    require(sha256(args.legacy_artifact) == LEGACY_ARTIFACT_SHA, "original standard artifact differs")
    require(sha256(args.solc) == SOLC_ARCHIVE_SHA, "original Solidity compiler archive differs")
    for name, expected in (("ethers", "6.15.0"), ("@openzeppelin/contracts", "4.9.6")):
        require(wallet.read_json(args.node_modules / name / "package.json")["version"] == expected,
                f"installed Node dependency differs: {name}")


def host_profile(parent):
    filesystem = check_output(["findmnt", "--target", str(parent), "--noheadings", "--output", "FSTYPE"],
                              text=True, timeout=15).strip()
    systemd = run(["systemctl", "is-system-running"], check=False, text=True,
                  capture_output=True, timeout=15).stdout.strip()
    clock = run(["timedatectl", "show", "--property=NTPSynchronized", "--value"],
                check=False, text=True, capture_output=True, timeout=15).stdout.strip()
    durable_candidate = filesystem not in {"", "tmpfs", "ramfs", "overlay"}
    acceptable = durable_candidate and systemd in {"running", "degraded"} and clock == "yes"
    return {"filesystem": filesystem, "systemd": systemd, "ntp_synchronized": clock == "yes",
            "local_host_preflight": "PASS" if acceptable else "BLOCKED"}


def run_input(command, log, env):
    with log.open("xb") as stream:
        run(command, env=env, stdout=stream, stderr=stream, check=True, timeout=1_200)


def runtime_environment(args):
    return os.environ | {
        "PYTHONPATH": os.pathsep.join(map(str, (args.source, args.kit / "journey"))),
        "PYTHONNOUSERSITE": "1",
        "NODE_PATH": str(args.node_modules),
        "AGI_SOURCE": str(args.manager_git),
        "AGI_LOCKED_DEPENDENCIES": str(args.node_modules),
        "AGI_SOLC_TARBALL": str(args.solc),
        "AGI_LEGACY_ARTIFACT": str(args.legacy_artifact),
    }


def prepare(args, host):
    require(args.rehearsal or host["local_host_preflight"] == "PASS",
            "live staging requires durable storage, an active systemd manager and synchronized UTC")
    require(args.root.parent == args.root.parent.resolve(), "campaign parent must use its real path")
    require(not any(args.root.is_relative_to(root) for root in (args.kit, args.source)),
            "use a separate campaign location")
    evidence = args.root / "evidence"
    custody = args.root / "custody"
    args.root.mkdir(mode=0o700)
    evidence.mkdir(mode=0o700)
    custody.mkdir(mode=0o700)
    env = runtime_environment(args)
    run_input([sys.executable, "-B", str(args.kit / "real-clock/bootstrap_live.py"),
               "--output", str(custody / "fixture"), "--private", str(custody / "wallets.json"),
               "--baseline", LEGACY, "--time-anchor", str(time_ns() // 10**9)], evidence / "bootstrap.log", env)
    pins_file = custody / "fixture" / "GENESIS-APPLICATION-PINS.json"
    pins = wallet.read_json(pins_file)
    genesis = wallet.read_json(custody / "fixture" / "GENESIS.json")
    require(pins["fixture"] == "disposable" and genesis["native_asset"]["symbol"] == "TEST"
            and "financial_authority" not in genesis and len(genesis["validators"]) == 4,
            "bootstrap produced a different valueless profile")

    build_dir = evidence / "constructor-build"
    run_input(["node", str(args.kit / "app/build-sovereign-port.cjs"), pins["numeric_chain_id"],
               pins["token"], str(build_dir)], evidence / "build.log", env)
    build = wallet.read_json(build_dir / "BUILD.json")
    require(build["sovereign_chain_id"] == pins["numeric_chain_id"]
            and build["settlement_token"].lower() == pins["token"]
            and build["runtime_template_byte_identical"] is True and build["constructor_abi_identical"] is True,
            "constructor build failed the chain/token or compatibility check")
    bundle = json.loads(args.legacy_artifact.read_bytes())
    manager = json.loads((build_dir / "manager-artifact.json").read_bytes())
    baseline = bundle["contracts"][MANAGER]["AGIJobManager"]
    executable_fields = ("object", "immutableReferences", "linkReferences")
    require(manager["abi"] == baseline["abi"]
            and all(manager["evm"]["deployedBytecode"][field] == baseline["evm"]["deployedBytecode"][field]
                    for field in executable_fields),
            "compiled Manager executable runtime, ABI or link metadata changed")
    bundle["contracts"][MANAGER]["AGIJobManager"] = manager
    artifacts = custody / "application-artifacts.json"
    fd = os.open(artifacts, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(json.dumps(bundle, sort_keys=True, separators=(",", ":")).encode() + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(custody)
    wallet.write_json(evidence / "genesis-application-pins.json", pins)
    result = {
        "schema": SCHEMA, "status": "REHEARSAL_STAGED" if args.rehearsal else "PREPARED_UNFUNDED",
        "source": SOURCE, "source_tree": TREE, "baseline_source": LEGACY,
        "chain_id": pins["chain_id"], "genesis_state_root": pins["genesis_state_root"],
        "numeric_chain_id": pins["numeric_chain_id"], "token": pins["token"],
        "genesis_pins_sha256": sha256(evidence / "genesis-application-pins.json"),
        "genesis_sha256": sha256(custody / "fixture" / "GENESIS.json"),
        "constructor_build_sha256": sha256(build_dir / "BUILD.json"),
        "application_artifacts_sha256": sha256(artifacts),
        "expiry_interval_seconds": 3_600, "approval_challenge_seconds": 86_400, "host": host,
    }
    wallet.write_json(evidence / "PREPARED.json", result)
    return result


@contextmanager
def campaign_fence(custody, *, read_only=False):
    path = custody / "live-supervisor.lock"
    access = os.O_RDONLY if read_only else os.O_RDWR | os.O_CREAT
    fd = os.open(path, access | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "rb") as lock:
        info = os.fstat(lock.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
                and info.st_mode & 0o077 == 0, "campaign fence requires one private operator-owned regular file")
        operation = fcntl.LOCK_SH if read_only else fcntl.LOCK_EX
        fcntl.flock(lock.fileno(), operation | fcntl.LOCK_NB)
        require(os.path.samestat(info, path.stat(follow_symlinks=False)), "campaign fence changed during acquisition")
        if not read_only:
            sync_directory(custody)
        yield


def prepared_campaign(root, retained_sha256):
    require(root == root.resolve(), "campaign directory must use its real path")
    evidence, custody = root / "evidence", root / "custody"
    for item in (root, evidence, custody):
        info = item.stat(follow_symlinks=False)
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and info.st_mode & 0o077 == 0,
                "launch directories must be separate, private and operator-owned")
    prepared = evidence / "PREPARED.json"
    require(re.fullmatch(r"[0-9a-f]{64}", retained_sha256 or "")
            and sha256(prepared) == retained_sha256, "independently retained preparation digest differs")
    record = wallet.read_json(prepared)
    require(record["schema"] == SCHEMA and record["status"] == "PREPARED_UNFUNDED"
            and record["source"] == SOURCE and record["source_tree"] == TREE
            and record["expiry_interval_seconds"] == 3_600 and record["approval_challenge_seconds"] == 86_400,
            "live staging requires the exact unfunded valueless preparation")
    artifacts = custody / "application-artifacts.json"
    for path, digest in (
        (artifacts, record["application_artifacts_sha256"]),
        (custody / "fixture" / "GENESIS-APPLICATION-PINS.json", record["genesis_pins_sha256"]),
        (custody / "fixture" / "GENESIS.json", record["genesis_sha256"]),
        (evidence / "constructor-build" / "BUILD.json", record["constructor_build_sha256"]),
    ):
        require(path.is_file() and not path.is_symlink() and sha256(path) == digest,
                f"retained campaign input differs: {path.name}")
    return evidence, custody, artifacts, record


def launch(args, host):
    require(not args.rehearsal and host["local_host_preflight"] == "PASS",
            "live startup requires the prepared durable host")
    evidence, custody, artifacts, record = prepared_campaign(args.root, args.prepared_sha256)
    history = evidence / "history"
    boundary = evidence / "STARTUP-INTENT.json"
    physical = args.kit / "real-clock" / "physical_hold.py"
    starter = args.kit / "real-clock" / "start_live.py"
    env = runtime_environment(args)
    with campaign_fence(custody):
        require(not any(path.exists() or path.is_symlink() for path in (history, boundary)),
                "prior startup requires certificate, intake and signer-journal reconciliation")
        wallet.write_json(boundary, {"prepared_sha256": args.prepared_sha256, "chain_id": record["chain_id"],
                                    "source": SOURCE, "observed_wall_ns": time_ns()})
        with (custody / "physical-collection.log").open("xb") as log:
            observer = Popen([sys.executable, "-B", str(physical), "--history", str(history),
                              "--private-root", str(custody)], env=env, stdout=log, stderr=log)
            try:
                run_input([sys.executable, "-B", str(starter), "start", "--output", str(history),
                           "--private-root", str(custody), "--artifacts", str(artifacts)],
                          custody / "startup.log", env)
                require(observer.wait(timeout=90) == 0, "physical collection watcher did not retain both anchors")
            finally:
                if observer.poll() is None:
                    observer.terminate()
                    try:
                        observer.wait(timeout=5)
                    except TimeoutExpired:
                        observer.kill()
                        observer.wait()
        start = wallet.read_json(history / "HOLD-START.json")
        observed = wallet.read_json(history / "HOLD-COLLECTION-ANCHORS.json")
        require(start["head"] == observed["head"] and start["head"]["chain_id"] == record["chain_id"]
                and start["artifact_sha256"] == record["application_artifacts_sha256"]
                and start["holds"]["duration_seconds"] == 3_600
                and start["holds"]["original_challenge_seconds"] == 86_400,
                "funded start requires reconciliation against the exact clock and application records")
        result = {"status": "FUNDED_START_AWAITING_INDEPENDENT_PIN", "head": start["head"],
                  "prepared_sha256": args.prepared_sha256, "hold_start_sha256": sha256(history / "HOLD-START.json"),
                  "collection_anchors_sha256": sha256(history / "HOLD-COLLECTION-ANCHORS.json"),
                  "holds": start["holds"]}
        wallet.write_json(evidence / "FUNDED-START.json", result)
        return result


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("preflight", "prepare", "launch"))
    for name in ("root", "kit", "source", "legacy-artifact", "manager-git", "node-modules", "solc"):
        cli.add_argument("--" + name, required=True, type=Path)
    cli.add_argument("--rehearsal", action="store_true", help="stage disposable inputs on a scratch host")
    cli.add_argument("--prepared-sha256", help="independently retained preparation digest for a live launch")
    args = cli.parse_args()
    for name in ("kit", "source", "legacy_artifact", "manager_git", "node_modules", "solc"):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    args.root = args.root.absolute()
    try:
        identify(args)
        host = host_profile(args.root.parent)
        action = {"prepare": prepare, "launch": launch}.get(args.action)
        result = action(args, host) if action else host
    except (KeyError, OSError, ValueError, SubprocessError) as error:
        cli.exit(1, f"prospective campaign staging refused: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 2 if args.action == "preflight" and host["local_host_preflight"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())

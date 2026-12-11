#!/usr/bin/env python3
"""Authenticate successor software and open the enrolled local Genesis case."""

from argparse import ArgumentParser
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
from subprocess import CalledProcessError, SubprocessError, run
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


REPOSITORY = "MontrealAI/CRYPTOGENESIS"
LEGACY_TAG = "sovereign-v1.0.0"
PINS_SCHEMA = "sovereign.genesis-workstation-pins.v1"
LEGACY_RECEIPT = "sovereign.genesis-macos-software-readiness.v1"
RECEIPT = "sovereign.genesis-workstation-software-readiness.v1"
MANIFEST = "repository-software-manifest.json"
LAUNCHER = "sovereign-genesis-control.py"
EXECUTE = ("-I", "-S", "-B")
TAG = re.compile(r"sovereign-v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
GIT_OID = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")
POLICY = re.compile(r"[a-f0-9]{96}:[a-f0-9]{96}")
ASSET_NAME = re.compile(r"[A-Za-z0-9._-]+")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def matches(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def json_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate keys in a recorded JSON object.")
    return result


def load_json(raw):
    record = json.loads(raw, object_pairs_hook=json_object)
    require(type(record) is dict, "Expected a JSON object.")
    return record


def regular(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    stream = os.fdopen(descriptor, "rb")
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise ValueError(f"{path.name} must be a regular file.")
    return stream


def read_small(path):
    with regular(path) as stream:
        payload = stream.read(65537)
    require(len(payload) <= 65536, f"{path.name} exceeds the operator record size bound.")
    return payload


def fingerprint(path):
    with regular(path) as stream:
        return file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Pins:
    tag: str
    release_id: int
    source: str
    tree: str
    manifest_sha256: str
    launcher_sha256: str

    @classmethod
    def parse(cls, value):
        expected = {"schema", "release_tag", "release_id", "source", "tree",
                    "manifest_sha256", "launcher_sha256"}
        require(set(value) == expected and value["schema"] == PINS_SCHEMA,
                "Use an exact workstation pin record retained independently of the download.")
        tag = value["release_tag"]
        version = TAG.fullmatch(tag) if type(tag) is str else None
        require(version is not None and tuple(map(int, version.groups())) >= (1, 0, 0),
                "Use the approved canonical stable release tag.")
        require(type(value["release_id"]) is int and value["release_id"] > 0,
                "A verified published release requires its independently retained numeric release ID.")
        require(all(matches(GIT_OID, value[key]) for key in ("source", "tree"))
                and all(matches(DIGEST, value[key]) for key in ("manifest_sha256", "launcher_sha256")),
                "The release pins need an exact Git commit, tree, manifest and launcher fingerprint.")
        return cls(tag, **{key: value[key] for key in expected - {"schema", "release_tag"}})

    @property
    def version(self):
        return "0.1.0" if self.tag == LEGACY_TAG else self.tag.removeprefix("sovereign-v")

    @property
    def wheel(self):
        return f"cryptogenesis_omega-{self.version}-py3-none-any.whl"

    @property
    def identity(self):
        return {"repository": REPOSITORY, "tag": self.tag, "id": self.release_id,
                "source": self.source, "tree": self.tree, "manifest_sha256": self.manifest_sha256}

    @property
    def readiness(self):
        result = {"release_id": self.release_id, "source": self.source, "tree": self.tree,
                  "manifest_sha256": self.manifest_sha256, "launcher_sha256": self.launcher_sha256}
        if self.tag != LEGACY_TAG:
            result.update(repository=REPOSITORY, release_tag=self.tag)
        return result


def check_receipt(record, pins):
    """Compare a prior receipt to external pins without declaring live readiness."""
    schema = LEGACY_RECEIPT if pins.tag == LEGACY_TAG else RECEIPT
    require(record.get("schema") == schema and all(record.get(key) == value for key, value in pins.readiness.items())
            and type(record.get("release_id")) is int
            and record.get("scope") == "software-preparation-only"
            and type(record.get("asset_count")) is int and record["asset_count"] > 0
            and record.get("publisher_attestation_verified") is True
            and record.get("immutable_release_verified") is True
            and record.get("financial_activation") is False,
            "The saved software receipt does not match these exact release and launcher pins.")
    if pins.tag == LEGACY_TAG:
        require((record.get("platform"), record.get("architecture"), record["asset_count"]) == ("Darwin", "arm64", 16),
                "The historical v1.0.0 receipt needs the Apple Silicon sixteen-asset software record.")
    else:
        require(record.get("financial_admission") is False, "A software receipt cannot grant financial admission.")


def private_directory(path, *, create=False):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
            f"{path.name} must be an owner-only folder without a symbolic link.")
    return path


def ordered_path(path):
    require(path.is_absolute() and path.resolve() == path, "Use an absolute path without symbolic links or aliases.")
    return path


@contextmanager
def locked(root, *, prepare):
    require(not any((root / entry).exists() or (root / entry).is_symlink()
                    for entry in ("ceremony.json", "genesis-package", "intake")),
            "The software location already contains a ceremony. Keep it for protected review.")
    for directory in (root.parent, root, root / "software"):
        private_directory(directory, create=prepare)
    descriptor = os.open(root / "software" / ".prepare.lock", os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
                         | (os.O_CREAT if prepare else 0), 0o600)
    with os.fdopen(descriptor, "rb") as lock:
        info = os.fstat(lock.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o600,
                "The software lock must be a private regular file.")
        flock(lock.fileno(), LOCK_EX | LOCK_NB)
        with TemporaryDirectory(dir=root / "software", prefix=".workspace-") as directory:
            yield Path(directory)


def run_gh(environment, *args):
    return run(["gh", *args], env=environment, check=True, capture_output=True, timeout=120).stdout


def inventory(pins, environment):
    prefix = f"repos/{REPOSITORY}"
    release = load_json(run_gh(environment, "api", f"{prefix}/releases/{pins.release_id}"))
    tag_commit = load_json(run_gh(environment, "api", f"{prefix}/git/ref/tags/{pins.tag}"))["object"]
    commit = load_json(run_gh(environment, "api", f"{prefix}/git/commits/{pins.source}"))
    require(type(release["id"]) is int
            and (release["id"], release["tag_name"], release["target_commitish"]) == (pins.release_id, pins.tag, pins.source)
            and release.get("immutable") is True and release.get("draft") is False and release.get("prerelease") is False
            and (tag_commit.get("type"), tag_commit.get("sha")) == ("commit", pins.source)
            and (commit.get("sha"), commit["tree"].get("sha")) == (pins.source, pins.tree),
            "The published release, Git tag or tree differs from the independently approved identity.")
    rows = {}
    for entry in release["assets"]:
        name, size, digest = entry["name"], entry["size"], entry["digest"]
        require(matches(ASSET_NAME, name) and name not in rows and name not in (".", "..")
                and type(size) is int and size > 0 and entry.get("state") == "uploaded"
                and type(digest) is str and digest.startswith("sha256:")
                and matches(DIGEST, digest.removeprefix("sha256:"))
                and type(entry["id"]) is int and entry["id"] > 0,
                "The immutable release contains an unexpected asset record.")
        rows[name] = (entry["id"], size, digest.removeprefix("sha256:"))
    require(pins.wheel in rows and MANIFEST in rows and rows[MANIFEST][2] == pins.manifest_sha256,
            "The immutable inventory does not contain the pinned manifest and expected wheel.")
    return rows


def bootstrap_manifest(path, pins, wheel_row):
    with regular(path) as stream:
        raw = stream.read(1048577)
    require(len(raw) <= 1048576 and sha256(raw).hexdigest() == pins.manifest_sha256,
            "The bootstrap manifest differs from its independent pin.")
    manifest = load_json(raw)
    require(manifest.get("schema") == "sovereign.repository-software-distribution.v1"
            and manifest.get("financial_activation") is False
            and all(manifest.get(key) == pins.identity[key] for key in ("repository", "tag", "source", "tree")),
            "The bootstrap manifest does not identify the approved software-only release.")
    wheel = manifest["files"][pins.wheel]
    require(type(wheel.get("bytes")) is int and (wheel["bytes"], wheel["sha256"]) == wheel_row[1:],
            "The approved manifest and immutable release disagree on the bootstrap wheel.")


def wheel_bytes(path, pins):
    roots = {"cryptogenesis", "qualification", "sovereign_compute",
             f"cryptogenesis_omega-{pins.version}.dist-info"}
    members = {}
    with regular(path) as source, ZipFile(source) as wheel:
        for entry in wheel.infolist():
            name = PurePosixPath(entry.filename)
            require(name.parts and str(name) == entry.filename and name.parts[0] in roots
                    and len(name.parts) > 1 and ".." not in name.parts and name not in members
                    and not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16)
                    and name.suffix not in {".pth", ".pyc"},
                    "The wheel contains an unexpected installation path.")
            members[name] = wheel.read(entry)
    return members


def unpack(path, members):
    path.mkdir(mode=0o700)
    for name, content in members.items():
        target = path / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)


def check_engine(path, members):
    private_directory(path)
    expected_dirs = {folder for name in members for folder in name.parents}
    checked = set()
    for item in path.rglob("*"):
        name = PurePosixPath(item.relative_to(path).as_posix())
        require(not item.is_symlink(), f"Unexpected engine link at {name}.")
        if item.is_dir() and name in expected_dirs:
            continue
        require(name in members and fingerprint(item) == sha256(members[name]).hexdigest(),
                f"Unexpected or altered engine file at {name}.")
        checked.add(name)
    require(checked == members.keys(), "The isolated engine directory is incomplete.")


PUBLISHER = """
import json
from pathlib import Path
import sys
sys.path.append(sys.argv[1])
from qualification import production_release as production
from qualification import repository_distribution as distribution

production._public_api = production.delivery.api
operation, tag, source, tree, manifest, release_id, directory = sys.argv[2:]
options = {}
if tag != 'sovereign-v1.0.0':
    from qualification.repository_release_identity import RepositoryReleaseIdentity
    from qualification.founding_bootstrap import require_repository_admission_profile
    identity = RepositoryReleaseIdentity(tag)
    identity.verify_wheel(Path(sys.argv[1]).parent / identity.wheel)
    if require_repository_admission_profile(identity=identity) != distribution.SCHEMA:
        raise ValueError('The engine does not admit this repository distribution profile.')
    options['identity'] = identity
verify = distribution.fetch_published if operation == 'fetch' else distribution.reverify_published
print(json.dumps(verify(source, tree, manifest, int(release_id), Path(directory), **options)))
"""


def verified_release(pins, assets, stage, environment, *, prepare):
    rows = inventory(pins, environment)
    fresh = not assets.exists() and not assets.is_symlink()
    require(prepare or not fresh, "Complete software preparation before verifying or opening Genesis Control.")
    if not fresh:
        private_directory(assets)
    # Use a staged, separately authenticated copy for bootstrapping the verifier.
    wheel = stage / pins.wheel
    if fresh:
        run_gh(environment, "release", "download", pins.tag, "--repo", REPOSITORY,
               "--pattern", pins.wheel, "--pattern", MANIFEST, "--dir", str(stage))
        manifest = stage / MANIFEST
    else:
        manifest = assets / MANIFEST
        with regular(assets / pins.wheel) as source, wheel.open("xb") as destination:
            while block := source.read(1048576):
                destination.write(block)
    bootstrap_manifest(manifest, pins, rows[pins.wheel])
    require(wheel.lstat().st_size == rows[pins.wheel][1] and fingerprint(wheel) == rows[pins.wheel][2],
            "The bootstrap wheel differs from the exact published inventory.")
    run_gh(environment, "release", "verify-asset", pins.tag, str(wheel), "--repo", REPOSITORY)
    verifier = stage / "publisher-verifier"
    members = wheel_bytes(wheel, pins)
    unpack(verifier, members)
    directory = stage / "release" if fresh else assets
    command = [sys.executable, *EXECUTE, "-c", PUBLISHER, str(verifier),
               "fetch" if fresh else "reverify", pins.tag, pins.source, pins.tree,
               pins.manifest_sha256, str(pins.release_id), str(directory)]
    result = load_json(run(command, env=environment, check=True, capture_output=True).stdout)
    require(all(result.get(key) == value for key, value in pins.identity.items())
            and result.get("scope") == "software-distribution-only" and result.get("asset_count") == len(rows)
            and result.get("attestation_verified") is True and result.get("immutable_release_verified") is True
            and result.get("financial_admission") is False and result.get("financial_activation") is False,
            "The full publisher attestation did not authenticate this exact software release.")
    require({entry.name for entry in directory.iterdir()} == rows.keys()
            and all((directory / name).lstat().st_size == size and fingerprint(directory / name) == digest
                    for name, (_, size, digest) in rows.items())
            and inventory(pins, environment) == rows,
            "The complete retained release differs from the current immutable byte inventory.")
    if fresh:
        directory.rename(assets)
    return result, members


PROBE = """
from contextlib import redirect_stdout
from ctypes import CDLL, c_char_p
from io import StringIO
import json
import os
import sys
sys.path.append(sys.argv[1])
from cryptogenesis.cli import main
from qualification.founding_web import main as launch

output = StringIO()
with redirect_stdout(output):
    if main(['doctor']) != 0:
        sys.exit('The native OpenSSL doctor failed.')
doctor = json.loads(output.getvalue())
help_output = StringIO()
with redirect_stdout(help_output):
    try:
        launch(['--help'])
    except SystemExit as error:
        if error.code != 0:
            raise
sodium = CDLL(os.environ['CRYPTOGENESIS_LIBSODIUM'])
if sodium.sodium_init() < 0:
    sys.exit('The qualified libsodium provider failed to initialize.')
sodium.sodium_version_string.restype = c_char_p
print(json.dumps({'doctor': doctor, 'libsodium': sodium.sodium_version_string().decode('ascii'),
                  'successor_console': '--release-tag' in help_output.getvalue()}))
"""


CONSOLE = """
import sys
sys.path.append(sys.argv.pop(1))
from qualification import production_release
from qualification.founding_web import main
production_release._public_api = production_release.delivery.api
main()
"""


def tooling(stage, args):
    machine, system = platform.machine(), platform.system()
    require((system == "Darwin" and machine == "arm64")
            or (system == "Linux" and machine in {"x86_64", "aarch64", "arm64"}),
            "Use native Apple Silicon Terminal or an approved Linux fallback.")
    require(sys.version_info >= (3, 12), "Use an approved Python 3.12 or later.")
    tools = stage / "tools"
    tools.mkdir(mode=0o700)
    mac = system == "Darwin"
    openssl = Path(args.openssl or ("/opt/homebrew/opt/openssl@3/bin/openssl" if mac else "/usr/bin/openssl"))
    gh = Path(args.github_cli or ("/opt/homebrew/bin/gh" if mac else "/usr/bin/gh"))
    for name, path in (("openssl", openssl), ("gh", gh)):
        require(path.is_absolute() and path.is_file() and os.access(path, os.X_OK),
                f"The enrolled operator must supply the absolute path to approved {name}.")
        (tools / name).symlink_to(path.resolve(strict=True))
    sodium = args.libsodium or ("/opt/homebrew/opt/libsodium/lib/libsodium.dylib" if mac else
                              f"/usr/lib/{'x86_64' if machine == 'x86_64' else 'aarch64'}-linux-gnu/libsodium.so.23")
    require(Path(sodium).is_absolute() and Path(sodium).is_file(),
            "The enrolled operator must supply the absolute path to approved libsodium.")
    environment = {key: item for key, item in os.environ.items()
                   if not key.startswith(("PYTHON", "DYLD_", "LD_", "CRYPTOGENESIS_"))}
    environment.update(PATH=f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin", GH_HOST="github.com",
                       GH_PROMPT_DISABLED="1", CRYPTOGENESIS_LIBSODIUM=str(Path(sodium).resolve(strict=True)))
    return environment


def crypto_readback(engine, environment):
    command = [sys.executable, *EXECUTE, "-c", PROBE, str(engine)]
    result = load_json(run(command, env=environment, check=True, capture_output=True).stdout)
    doctor = result["doctor"]
    version = re.match(r"^OpenSSL (\d+)\.(\d+)\.", doctor["openssl"])
    families = sorted(row["algorithm"] for row in doctor["algorithms"] if row.get("ok") is True)
    require(doctor.get("ok") is True and version is not None and tuple(map(int, version.groups())) >= (3, 5)
            and {"ml-dsa-65", "slh-dsa-sha2-128f"} <= set(families)
            and result.get("successor_console") is True,
            "OpenSSL 3.5 or later, the two post-quantum families and successor console must pass.")
    tools = Path(environment["PATH"].split(os.pathsep)[0])
    return {"openssl": doctor["openssl"], "algorithms_passed": families, "libsodium": result["libsodium"],
            "libsodium_initialized": True, "github_cli": run_gh(environment, "--version").decode().splitlines()[0],
            "openssl_sha256": fingerprint((tools / "openssl").resolve(strict=True)),
            "libsodium_sha256": fingerprint(Path(environment["CRYPTOGENESIS_LIBSODIUM"])),
            "github_cli_sha256": fingerprint((tools / "gh").resolve(strict=True)),
            "python_sha256": fingerprint(Path(sys.executable).resolve(strict=True))}


def case_workspace(path, home, root, pins, policy_pin, *, resume):
    ordered_path(path)
    if not path.is_relative_to(home):
        private_directory(path.parent)
    for reserved in (root.parent, home / "SOVEREIGN-Genesis-v1"):
        require(not (path.is_relative_to(reserved) or reserved.is_relative_to(path)),
                "The successor must use a separate case path outside the legacy and software folders.")
    require(path.parent.is_dir(), "The case parent folder must already exist.")
    if resume:
        private_directory(path)
        record = load_json(read_small(path / "ceremony.json"))
        expected = {"schema": "sovereign.genesis-bootstrap.v2", "source": pins.source, "tree": pins.tree,
                    "repository_release": pins.identity, "publication_policy": policy_pin}
        require(set(record) == expected.keys() | {"id"}
                and matches(re.compile(r"[a-f0-9]{32}"), record.get("id"))
                and all(record.get(key) == value for key, value in expected.items()),
                "The retained case differs from the authorized release, policy or workspace. Keep it for review.")
    else:
        legacy = home / "SOVEREIGN-Genesis-v1" / "ceremony" / "ceremony.json"
        require(not legacy.exists() and not legacy.is_symlink(),
                "An existing legacy ceremony needs protected disposition before creating a successor case.")
        if path.exists() or path.is_symlink():
            private_directory(path)
            require(all(entry.name == "control.lock" and stat.S_ISREG(entry.lstat().st_mode)
                        and entry.lstat().st_uid == os.getuid() and stat.S_IMODE(entry.lstat().st_mode) == 0o600
                        for entry in path.iterdir()),
                    "Keep the existing folder for its enrolled case. An uninitiated workspace may only retain its lock.")
    return path


def workstation(args, pins, source):
    require(pins.tag != LEGACY_TAG, "Use the published v1.0.0 procedure for the historical software.")
    helper = read_small(source)
    require(sha256(helper).hexdigest() == pins.launcher_sha256, "The bootstrap file differs from its trusted fingerprint.")
    home = Path.home().resolve(strict=True)
    root = ordered_path(home / "SOVEREIGN-Genesis-Releases" / pins.tag)
    prepare = args.command == "prepare"
    launcher = root / "bin" / LAUNCHER
    if args.command == "open":
        require(source == launcher, "Open the protected console through the verified installed launcher.")
        policy_pin = read_small(args.publication_pin_file).decode("ascii").strip()
        require(matches(POLICY, policy_pin), "Use the separately retained native admission policy commitment.")
        workspace = case_workspace(args.resume_case or args.new_case, home, root, pins, policy_pin,
                                   resume=args.resume_case is not None)
    with locked(root, prepare=prepare) as stage:
        environment = tooling(stage, args)
        software = root / "software"
        ready = software / "software-readiness.json"
        engine = software / "verified-engine"
        if not prepare:
            receipt = load_json(read_small(ready))
            check_receipt(receipt, pins)
            private_directory(launcher.parent)
            require(fingerprint(launcher) == pins.launcher_sha256, "The retained launcher differs from its trusted fingerprint.")
        readback, members = verified_release(pins, software / "verified-release", stage, environment, prepare=prepare)
        if prepare:
            private_directory(launcher.parent, create=True)
            if not launcher.exists() and not launcher.is_symlink():
                candidate = stage / LAUNCHER
                candidate.write_bytes(helper)
                os.link(candidate, launcher)
            if not engine.exists() and not engine.is_symlink():
                unpack(stage / "engine", members)
                (stage / "engine").rename(engine)
        require(fingerprint(launcher) == pins.launcher_sha256, "The retained launcher differs from its trusted fingerprint.")
        check_engine(engine, members)
        runtime = crypto_readback(engine, environment)
        if not prepare:
            require(all(receipt.get(key) == value for key, value in runtime.items()),
                    "Reprepare the software and have the operator verify the changed local runtime.")
        if args.command == "open":
            case_workspace(workspace, home, root, pins, policy_pin, resume=args.resume_case is not None)
            if args.new_case is not None:
                workspace.mkdir(mode=0o700, exist_ok=True)
            command = [sys.executable, *EXECUTE, "-c", CONSOLE, str(engine), "--workspace", str(workspace),
                       "--release-tag", pins.tag, "--source", pins.source, "--tree", pins.tree,
                       "--repository-release-id", str(pins.release_id), "--repository-manifest-sha256",
                       pins.manifest_sha256, "--publication-pin", policy_pin, "--open"]
            return run(command, env=environment, check=False).returncode
        if prepare:
            result = {"schema": RECEIPT, "scope": "software-preparation-only", **pins.readiness, **runtime,
                      "observed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "platform": platform.system(), "architecture": platform.machine(),
                      "python": platform.python_version(), "asset_count": readback["asset_count"],
                      "wheel_sha256": fingerprint(software / "verified-release" / pins.wheel),
                      "publisher_attestation_verified": True, "immutable_release_verified": True,
                      "financial_admission": False, "financial_activation": False}
            record = stage / ready.name
            record.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            record.replace(ready)
        print(f"SOFTWARE READY · Local launcher verified\n{launcher}\n{ready}")
    return 0


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pins", required=True, type=Path, help="independently retained exact software pins")
    parser.add_argument("--openssl", type=Path, help="approved absolute OpenSSL path")
    parser.add_argument("--github-cli", type=Path, help="approved absolute GitHub CLI path")
    parser.add_argument("--libsodium", type=Path, help="approved absolute libsodium path")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="authenticate and install the exact immutable software")
    commands.add_parser("verify", help="reauthenticate retained release, engine and launcher")
    compare = commands.add_parser("check-receipt", help="compare a retained receipt with pins without launching")
    compare.add_argument("receipt", type=Path)
    opening = commands.add_parser("open", help="open the approved successor case after authentication")
    opening.add_argument("--publication-pin-file", required=True, type=Path, help="independent native policy commitment")
    disposition = opening.add_mutually_exclusive_group(required=True)
    disposition.add_argument("--new-case", type=Path)
    disposition.add_argument("--resume-case", type=Path)
    args = parser.parse_args(argv)
    try:
        require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
                "Start the verified Python bootstrap with -I -S -B.")
        os.umask(0o077)
        pins = Pins.parse(load_json(read_small(args.pins)))
        if args.command == "check-receipt":
            check_receipt(load_json(read_small(args.receipt)), pins)
            print("Receipt matches the independent software pins. Run live verification for local readiness.")
            return 0
        return workstation(args, pins, Path(__file__).absolute())
    except CalledProcessError as error:
        program = Path(error.cmd[0]).name
        parser.exit(2, f"Genesis software preparation is held. {program} did not authenticate or qualify the exact inputs.\n")
    except (ValueError, OSError, TypeError, KeyError, SubprocessError, BadZipFile) as error:
        parser.exit(2, f"Genesis software preparation is held. {error}\n")


if __name__ == "__main__":
    sys.exit(main())

"""Verify the validator installation and effective launch approved for a certified cutover."""

from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from zipfile import BadZipFile, ZipFile

from cryptogenesis import financial_gate
from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.ledger import LedgerError, _identifier, _object
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import regular_fd

from .production_release import open_verified_asset


APPROVALS = financial_gate.FOUNDING_RUNTIME_FILES["continuing_runtimes"]
OPENING_APPROVALS = financial_gate.FOUNDING_RUNTIME_FILES["opening_runtimes"]
SCHEMA = "sovereign.operator-runtime-approvals.v1"
PACKAGES = ("cryptogenesis", "qualification", "sovereign_compute")
TEST_LAUNCHER = "sovereign_test_launcher.py"
_SHA256 = re.compile(r"[a-f0-9]{64}")
_WHEEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,175}\.whl")


def interpreter_digest():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise LedgerError("the installed validator must start with Python -IB")
    with open("/proc/self/exe", "rb") as interpreter:
        return file_digest(interpreter, "sha256").hexdigest()


def describe(launch, *, opening=False):
    """Read the running interpreter and hash the effective service configuration."""
    wheel = launch.deployment_wheel
    if wheel is None or not _WHEEL.fullmatch(wheel.name):
        raise LedgerError("supply the approved installed validator wheel")
    options = {key: os.fspath(value) if isinstance(value, Path) else value
               for key, value in vars(launch).items() if key != "describe_deployment_runtime"}
    environment = {key: value for key, value in os.environ.items()
                   if key == "PATH" or key.startswith(("CRYPTOGENESIS_", "OPENSSL_", "LD_", "PYTHON"))}
    invocation = [argument for argument in sys.orig_argv if argument != "--describe-deployment-runtime"]
    if opening:
        # The independently verified review pin is derived from the signed
        # founding statement, which already contains this manifest's digest.
        options.pop("pre_genesis_continuity_pin", None)
        flag = "--pre-genesis-continuity-pin"
        for index, argument in enumerate(invocation):
            if argument == flag and index + 1 < len(invocation):
                invocation[index + 1] = "<authenticated founding review pin>"
            elif argument.startswith(flag + "="):
                invocation[index] = flag + "=<authenticated founding review pin>"
    config = {"options": options, "cwd": os.getcwd(), "uid": os.geteuid(), "gid": os.getegid(),
              "environment": environment, "python_optimization": sys.flags.optimize,
              "invocation": invocation}
    configuration = json.dumps(config, sort_keys=True, separators=(",", ":")).encode("ascii")
    return {"interpreter_sha256": interpreter_digest(), "configuration_sha256": sha256(configuration).hexdigest(),
            "wheel": wheel.name}


def approvals(manifest_path, manifest, *, opening=False, founding_package=None, commitments=None):
    """Read runtime approvals from the authenticated founding review or a historical release."""
    name = OPENING_APPROVALS if opening else APPROVALS
    if commitments is not None and financial_gate.FOUNDING_RUNTIME_FILES.keys() & commitments.keys():
        if founding_package is None or not financial_gate.FOUNDING_RUNTIME_FILES.keys() <= commitments.keys():
            raise LedgerError("both runtime approvals require signed founding package commitments")
        key = "opening_runtimes" if opening else "continuing_runtimes"
        raw = read_bounded(Path(founding_package) / financial_gate.FOUNDING_RUNTIME_FILES[key], MAX_BYTES)
        if financial_gate.document_commitment(raw) != commitments[key]:
            raise LedgerError("operator runtime approvals differ from the signed founding commitments")
    else:
        with open_verified_asset(manifest, manifest_path.parent / name, product="validator") as source:
            raw = source.read(MAX_BYTES + 1)
    packet = _object(loads(raw), {"schema", "roles"}, "operator runtime approvals")
    if packet["schema"] != SCHEMA:
        raise LedgerError("unrecognized operator runtime approvals")
    roles = _object(packet["roles"], label="approved validator runtimes")
    for identity, entry in roles.items():
        _identifier(identity, "approved validator identity")
        _object(entry, {"interpreter_sha256", "configuration_sha256", "wheel"}, "approved validator runtime")
        for key in ("interpreter_sha256", "configuration_sha256"):
            if type(entry[key]) is not str or not _SHA256.fullmatch(entry[key]):
                raise LedgerError("operator runtime approvals require exact SHA-256 commitments")
        wheel = entry["wheel"]
        if (type(wheel) is not str or not _WHEEL.fullmatch(wheel)
                or manifest["files"].get(wheel, {}).get("product") != "validator"):
            raise LedgerError("operator runtime approvals require a validator wheel in the signed inventory")
    return roles


def verify_installation(wheel, root):
    """Compare installed project packages and resources to the verified wheel."""
    try:
        with ZipFile(wheel) as archive:
            members = [entry for entry in archive.infolist()
                       if not entry.is_dir() and (entry.filename.partition("/")[0] in PACKAGES
                                                  or entry.filename == TEST_LAUNCHER)]
            expected = {entry.filename for entry in members}
            # Check the TEST console bootstrap with the same regular-file,
            # length and digest rules. Older wheels do not ship a bootstrap.
            actual = set()
            launcher = root / TEST_LAUNCHER
            if launcher.is_symlink():
                raise LedgerError("linked installed TEST launcher")
            if launcher.exists():
                actual.add(TEST_LAUNCHER)
            for package in PACKAGES:
                package_root = root / package
                if package_root.is_symlink() or not package_root.is_dir():
                    raise LedgerError("missing or linked installed validator package")
                for path in package_root.rglob("*"):
                    if path.is_symlink():
                        raise LedgerError("the installed validator package contains a symbolic link")
                    if not path.is_dir():
                        actual.add(path.relative_to(root).as_posix())
            if len(expected) != len(members) or expected != actual:
                raise LedgerError("installed validator files differ from the approved wheel inventory")
            for entry in members:
                with os.fdopen(regular_fd(root / entry.filename), "rb") as installed, archive.open(entry) as approved:
                    metadata = os.fstat(installed.fileno())
                    if (not stat.S_ISREG(metadata.st_mode) or metadata.st_size != entry.file_size
                            or file_digest(installed, "sha256").digest() != file_digest(approved, "sha256").digest()):
                        raise LedgerError(f"installed validator file differs from the approved wheel: {entry.filename}")
    except BadZipFile as error:
        raise LedgerError("the approved validator asset is not an intact wheel") from error


def verify(manifest_path, manifest, identity, launch, *, opening=False, founding_package=None, commitments=None):
    if launch is None:
        raise LedgerError("validator startup requires the verified operator runtime")
    observed = describe(launch, opening=opening)
    approved = approvals(manifest_path, manifest, opening=opening, founding_package=founding_package,
                         commitments=commitments).get(identity)
    if approved is None or observed["interpreter_sha256"] != approved["interpreter_sha256"]:
        raise LedgerError("the running validator executable differs from the approved operator readback")
    if observed != approved:
        raise LedgerError("the effective validator service configuration differs from the approved operator readback")
    root = Path(__file__).resolve().parents[1]
    for name, module in tuple(sys.modules.items()):
        top = name.partition(".")[0]
        if top not in PACKAGES:
            continue
        path = getattr(module, "__file__", None)
        if path is None:
            locations = {Path(item).resolve() for item in getattr(module, "__path__", ())}
            if locations == {root.joinpath(*name.split("."))}:
                continue
        elif Path(path).resolve().is_relative_to(root / top):
            continue
        raise LedgerError("a loaded validator module is outside the approved installation")
    with open_verified_asset(manifest, launch.deployment_wheel, product="validator") as wheel:
        verify_installation(wheel, root)

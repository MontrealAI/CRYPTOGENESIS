"""Exercise the installed RC wallet with the exact source's Linux TEST cases."""

from argparse import ArgumentParser
from hashlib import file_digest
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import re
from shutil import which
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
import unittest


SUITES = ("test_sovereign_key_recovery", "test_wallet_evm_address", "test_sovereign_key_payment_integration")


def reader_identity(installed):
    """Check both installed entry points and the module imported by this interpreter."""
    import cryptogenesis
    from cryptogenesis.reader_identity import READER_VERSION

    init = Path(installed.locate_file("cryptogenesis/__init__.py")).resolve()
    if Path(cryptogenesis.__file__).resolve() != init or not init.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("reader did not load from the installed distribution")
    if not installed.version == cryptogenesis.__version__ == READER_VERSION:
        raise ValueError("installed module and reader versions must agree with the wheel")
    cli = check_output([sys.executable, "-IB", "-m", "cryptogenesis", "--version"], text=True).strip()
    console = check_output([Path(sys.executable).with_name("cryptogenesis"), "--version"],
                           env={**os.environ, "PYTHONNOUSERSITE": "1", "PYTHONPATH": ""},
                           text=True).strip()
    if not cli == console == f"cryptogenesis {installed.version}":
        raise ValueError("installed CLI version must agree with the wheel")
    return {"distribution": installed.version, "module": cryptogenesis.__version__,
            "reader": READER_VERSION, "module_cli": cli, "console": console}


def exercise(source, commit, wheel, output):
    if not sys.flags.isolated or not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("use isolated Python and a full release commit")
    git = ["git", "-c", f"safe.directory={source}", "-C", str(source)]
    if check_output([*git, "rev-parse", "HEAD"], text=True).strip() != commit:
        raise ValueError("wallet tests belong to another revision")
    with wheel.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    installed = distribution("cryptogenesis-omega")
    origin = json.loads(installed.read_text("direct_url.json"))
    if origin["archive_info"]["hashes"]["sha256"] != digest:
        raise ValueError("installed wallet differs from the selected wheel")
    identity = reader_identity(installed)
    # Resolve the absolute libcrypto loaded by the same OpenSSL used for the CLI checks.
    dependencies = check_output(["ldd", which("openssl")], text=True)
    library, = re.findall(r"^\s*libcrypto\.so\.3 => (/\S+) ", dependencies, flags=re.MULTILINE)
    if not Path(library).is_file():
        raise ValueError("selected native crypto library is missing")
    with TemporaryDirectory() as directory:
        isolated = Path(directory)
        fixtures = isolated / "tests"
        fixtures.mkdir()
        for name in ("__init__", "test_sovereign_completion", *SUITES):
            path = f"tests/{name}.py"
            (isolated / path).write_bytes(check_output([*git, "show", f"{commit}:{path}"]))
        receipt = isolated / "payment.json"
        os.environ.update(SOV_ADDRESS_BROWSER="1", SOV_ADDRESS_LIBCRYPTO=library,
                          SOV_KEY_TEST_LIBCRYPTO=library, SOV_KEY_PAYMENT_RECEIPT=str(receipt))
        sys.path.insert(0, str(isolated))
        suite = unittest.defaultTestLoader.loadTestsFromNames(["tests." + name for name in SUITES])
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.wasSuccessful() or result.skipped or not receipt.is_file():
            raise ValueError("installed wallet qualification failed or was skipped")
        details = json.loads(receipt.read_bytes())
    output.write_text(json.dumps({"source": commit, "wheel_sha256": digest, "tests_run": result.testsRun,
                                  "skipped": 0, "reader_identity": identity, "payment_and_recovery": details},
                                 indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    exercise(args.source.resolve(), args.commit, args.wheel, args.output)

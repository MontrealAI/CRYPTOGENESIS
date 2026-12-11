"""Install a release wallet and wheel off-checkout; replay an RC when invoked directly."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
from zipfile import ZipFile


def run(*command, cwd, env, capture=False):
    result = subprocess.run(command, cwd=cwd, env=env, check=True, stdout=subprocess.PIPE if capture else None)
    return result.stdout if capture else None


def install(assets, fresh, source, *, wheel_name="cryptogenesis_omega-0.1.0-py3-none-any.whl"):
    system = platform.system()
    fresh.mkdir()
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "GH_TOKEN", "GITHUB_TOKEN", "CRYPTOGENESIS_LIBCRYPTO",
                 "CRYPTOGENESIS_BUNDLED_LIBCRYPTO", "CRYPTOGENESIS_LIBSODIUM"):
        env.pop(name, None)
    def command(*args, capture=False, fixture_env=None):
        return run(*args, cwd=fresh, env=env if fixture_env is None else env | fixture_env, capture=capture)
    command(sys.executable, "-I", "-m", "venv", fresh / "client")
    py = fresh / "client" / ("Scripts/python.exe" if system == "Windows" else "bin/python")
    command(py, "-I", "-m", "pip", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
            assets / wheel_name)
    pkg = Path(command(py, "-I", "-c", "import cryptogenesis;print(cryptogenesis.__file__)", capture=True).decode().strip())
    if not pkg.resolve().is_relative_to((fresh / "client").resolve()):
        raise ValueError("the wheel was not imported from the fresh virtual environment")
    name = "SOVEREIGN-WALLET-" + source[:12]
    target = fresh / "wallet"
    target.mkdir()
    if system == "Windows":
        with ZipFile(assets / (name + "-windows-x64.zip")) as z:
            z.extractall(target)
        bundle = target / "SOVEREIGN-WALLET"
        installed = Path(command(bundle / "python/python.exe", "-IB", bundle / "install.py", "--destination",
                                 fresh / "installed", capture=True).decode().strip())
        if not installed.resolve().is_relative_to((fresh / "installed").resolve()):
            raise ValueError("unexpected Windows installation path")
        launcher, entry = installed / "python/python.exe", installed / "launch.py"
        env.update(CRYPTOGENESIS_LIBCRYPTO=str(installed / "python/libcrypto-3.dll"),
                   CRYPTOGENESIS_LIBSODIUM=str(installed / "native/libsodium.dll"))
        command(launcher, "-IB", entry, "--help")
        journey = ["--wallet-launcher", launcher, "--wallet-entry", entry, "--certificate-fixture"]
    elif system == "Darwin":
        command("ditto", "-x", "-k", assets / (name + "-macos.zip"), target)
        app = target / "SOVEREIGN Wallet.app" / "Contents"
        command("plutil", "-lint", app / "Info.plist")
        sodium = Path(command("brew", "--prefix", "libsodium", capture=True).decode().strip())
        openssl = Path(command("brew", "--prefix", "openssl@3", capture=True).decode().strip())
        env["CRYPTOGENESIS_LIBSODIUM"] = str(sodium / "lib/libsodium.dylib")
        env["PATH"] = str(openssl / "bin") + os.pathsep + env["PATH"]
        launcher = app / "MacOS/sovereign-wallet"
        command(launcher, "--help")
        journey = ["--wallet-launcher", launcher]
    else:
        with tarfile.open(assets / (name + ".tar.gz")) as tar:
            tar.extractall(target, filter="data")
        env.update(XDG_DATA_HOME=str(fresh / "data"), SOVEREIGN_INSTALL_BIN=str(fresh / "bin"),
                   SOVEREIGN_PYTHON=str(py))
        command("/bin/sh", target / "SOVEREIGN-WALLET/install-wallet")
        launcher = fresh / "bin/sovereign-wallet"
        command(launcher, "--help")
        journey = ["--wallet-launcher", launcher]
    commands = {"wheel": [py, "-I", "-m", "cryptogenesis"]}
    if system == "Linux":
        executable = fresh / "sovereign-validator"
        shutil.copyfile(assets / "sovereign-validator-linux-amd64", executable)
        executable.chmod(0o755)
        commands["linux_amd64_elf"] = [executable]
    return command, py, pkg, commands, launcher, journey


def install_chromium(command, py, chromium):
    command(py, "-I", "-m", "pip", "install", "--disable-pip-version-check", "playwright==1.62.0")
    if chromium:
        return ["--chromium", chromium]
    options = ["--with-deps"] if platform.system() == "Linux" else []
    command(py, "-I", "-m", "playwright", "install", *options, "chromium")
    return []


def desktop_journey(command, py, journey, output):
    command(py, "-I", "-m", "qualification.wallet_journey", *journey, "--output", output)
    tested = json.loads((output / "wallet-journey.json").read_bytes())
    if not all(tested.get(k) for k in ("funded", "transferred", "rotated", "recovered",
                                       "verified_activity", "qr_read_verified", "replayed_exact_retry")):
        raise ValueError("wallet did not complete the native use and recovery checks")
    return tested


def exercise(work, chromium=None):
    assets = work / "assets"
    downloads = json.loads((work / "downloads.json").read_bytes())
    source = downloads["source_commit"]
    known = json.loads((work / "historical-checkpoint.json").read_bytes())
    system = platform.system()
    expected_system = {"Linux": "Linux", "Darwin": "macOS", "Windows": "Windows"}[system]
    if downloads["runner_os"] != expected_system:
        raise ValueError("download verification belongs to another platform")
    fresh = work / "off-checkout"
    command, py, _, commands, _, journey = install(assets, fresh, source)
    checks = {}
    for label, cli in commands.items():
        doctor = json.loads(command(*cli, "doctor", capture=True))
        verified = json.loads(command(*cli, "verify", work / "ledger.jsonl", "--expected-chain-id", known["chain_id"],
                                      "--expected-tip", known["tip"], capture=True))
        if (doctor["ok"] is not True or not doctor["algorithms"] or not all(a["ok"] for a in doctor["algorithms"])
                or verified["verified"] is not True or verified["terminal_tip_checked"] is not True
                or any(verified[k] != known[k] for k in ("height", "tip", "chain_id"))):
            raise ValueError("native doctor or historical witness verification differs")
        checks[label] = {"provider": doctor["openssl"], "algorithms": [a["algorithm"] for a in doctor["algorithms"]],
                         "height": verified["height"], "tip": verified["tip"]}
    tested = desktop_journey(command, py, journey + install_chromium(command, py, chromium), fresh / "journey")
    result = {"source": source, "system": system, "machine": platform.machine(), "native_clients": checks,
              "wallet": {k: tested[k] for k in ("scope", "height", "funded", "transferred", "rotated", "recovered")}}
    (work / "wallet-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--chromium", type=Path, help="use an already installed Chromium for local rehearsal")
    args = parser.parse_args()
    exercise(args.work.resolve(), args.chromium)

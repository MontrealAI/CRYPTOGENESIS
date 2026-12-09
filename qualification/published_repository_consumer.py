"""Read-only stable software consumer; no financial admission or historical RC inputs."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
from zipfile import ZipFile

from qualification import production_release as legacy
from qualification.published_rc_wallet import run
from qualification.published_rc_download import authenticated_inventory, digest

D = legacy.delivery
MANIFEST = "repository-software-manifest.json"
RUNS = "qualified-main-runs.json"
SUMS = "SHA256SUMS"
PROOF = "SHA256SUMS.sigstore.json"
CONTROLS = {MANIFEST, RUNS, SUMS, PROOF}
SCHEMA = "sovereign.repository-software-distribution.v1"
WORKFLOW = D.REPO + "/.github/workflows/production-repository-release.yml"


def expected_identity(source, tree, pin, release_id):
    D.checked(all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{40}", x) for x in (source, tree))
              and isinstance(pin, str) and re.fullmatch(r"[0-9a-f]{64}", pin), "invalid independently retained pins")
    D.positive_id(release_id)
    return legacy._identity(source, tree)


def verify_portable(directory, source, tree, pin, release_id, rows, *, products):
    """Cross-platform check of fresh files against the same signed manifest as the Linux verifier."""
    identity = expected_identity(source, tree, pin, release_id)
    D.checked(directory.is_dir() and not directory.is_symlink(), "fresh consumer directory required")
    names = set(products) | CONTROLS
    D.checked(set(rows) == names and {p.name for p in directory.iterdir()} == names,
              "public consumer inventory differs")
    for name in sorted(names):
        path = directory / name
        D.checked(path.is_file() and not path.is_symlink() and path.stat().st_size == rows[name]["size"]
                  and "sha256:" + digest(path) == rows[name]["digest"], "public consumer asset differs: " + name)
    raw = {}
    for name in CONTROLS:
        with (directory / name).open("rb") as stream:
            raw[name] = stream.read(legacy.codec.MAX_BYTES + 1)
        D.checked(0 < len(raw[name]) <= legacy.codec.MAX_BYTES, "invalid consumer control size")
    D.checked(sha256(raw[MANIFEST]).hexdigest() == pin, "independent manifest pin differs")
    manifest = legacy.codec.loads(raw[MANIFEST])
    D.checked(type(manifest) is dict and set(manifest) == identity.keys() | {
        "schema", "financial_activation", "qualification_sha256", "files"}
        and manifest["schema"] == SCHEMA and manifest["financial_activation"] is False
        and all(manifest[k] == v for k, v in identity.items()), "wrong software-only manifest identity")
    files = manifest["files"]
    D.checked(type(files) is dict and set(files) == set(products) and all(
        type(files[n]) is dict and set(files[n]) == {"product", "bytes", "sha256"}
        and files[n]["product"] == products[n] and files[n]["bytes"] == rows[n]["size"]
        and "sha256:" + files[n]["sha256"] == rows[n]["digest"] for n in products), "wrong consumer manifest products")
    D.checked(manifest["qualification_sha256"] == sha256(raw[RUNS]).hexdigest(), "qualification digest differs")
    runs = legacy.codec.loads(raw[RUNS])
    D.checked(type(runs) is dict and runs.keys() == D.JOBS.keys(), "incomplete canonical job roster")
    legacy._check_qualification_records(runs)
    D.checked(len({row["id"] for row in runs.values()}) == len(runs), "duplicate canonical run")
    jobs = [job["id"] for row in runs.values() for job in row["jobs"]]
    D.checked(len(set(jobs)) == len(jobs), "duplicate canonical job")
    authenticated_inventory(raw[SUMS].decode("ascii"), rows)
    expected_sums = "".join(f"{rows[n]['digest'][7:]}  {n}\n" for n in sorted(names - {SUMS, PROOF})).encode("ascii")
    D.checked(raw[SUMS] == expected_sums, "checksum manifest differs")
    D.gh("attestation", "verify", str(directory / SUMS), "--bundle", str(directory / PROOF),
         "--repo", D.REPO, "--signer-workflow", WORKFLOW, "--source-digest", source,
         "--source-ref", "refs/heads/release/" + legacy.TAG, "--deny-self-hosted-runners", timeout=120)
    D.checked(all((directory / name).is_file() and not (directory / name).is_symlink()
                  and (directory / name).stat().st_size == rows[name]["size"]
                  and "sha256:" + digest(directory / name) == rows[name]["digest"] for name in names)
              and {p.name for p in directory.iterdir()} == names, "consumer bytes changed during attestation")
    return {**identity, "id": release_id, "manifest_sha256": pin, "assets": {n: rows[n]["digest"] for n in sorted(names)},
            "attestation_verified": True, "financial_activation": False, "financial_admission": False}


def fetch(work, source, tree, pin, release_id):
    from qualification import repository_distribution as profile
    expected_identity(source, tree, pin, release_id)
    D.checked(not work.exists() and not work.is_symlink(), "choose a fresh consumer workspace")
    work.mkdir(mode=0o700, parents=True)
    assets = work / "assets"
    # POSIX uses the established full repository verifier. Windows uses the same immutable
    # public metadata and attestation but a portable fresh-file reader (no POSIX file flags).
    if os.name != "nt":
        full = profile.fetch_published(source, tree, pin, release_id, assets)
        D.checked(full["immutable_release_verified"] is True and full["financial_admission"] is False,
                  "full public software readback failed")
    entry = legacy._official_release(source, legacy._public_api)
    D.checked(entry is not None and entry["id"] == release_id and entry.get("published_at"), "stable release not public")
    rows = legacy._public_inventory(release_id)
    products = profile.expected_products(source)
    D.checked(set(rows) == set(products) | CONTROLS, "wrong stable release inventory")
    if os.name == "nt":
        assets.mkdir(mode=0o700)
        for name, row in sorted(rows.items()):
            legacy._download_public_asset(assets / name, row)
    receipt = verify_portable(assets, source, tree, pin, release_id, rows, products=products)
    latest = legacy._official_release(source, legacy._public_api)
    D.checked(latest is not None and profile._release_identity(latest) == profile._release_identity(entry)
              and profile._inventory_identity(legacy._public_inventory(release_id)) == profile._inventory_identity(rows),
              "stable release changed during consumer verification")
    receipt.update(immutable_release_verified=True, published_at=entry["published_at"])
    (work / "public-software-verification.json").write_bytes(legacy.codec.canonical(receipt) + b"\n")
    return receipt


def exercise(work, source, chromium=None):
    assets = work / "assets"
    system = platform.system()
    fresh = work / "off-checkout"
    fresh.mkdir()
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "CRYPTOGENESIS_LIBCRYPTO", "CRYPTOGENESIS_LIBSODIUM"):
        env.pop(name, None)
    def command(*args, capture=False):
        return run(*args, cwd=fresh, env=env, capture=capture)
    command(sys.executable, "-I", "-m", "venv", fresh / "client")
    py = fresh / "client" / ("Scripts/python.exe" if system == "Windows" else "bin/python")
    command(py, "-I", "-m", "pip", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
            assets / "cryptogenesis_omega-0.1.0-py3-none-any.whl")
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
    checks = {}
    for label, cli in commands.items():
        doctor = json.loads(command(*cli, "doctor", capture=True))
        if doctor["ok"] is not True or not doctor["algorithms"] or not all(a["ok"] for a in doctor["algorithms"]):
            raise ValueError("native doctor qualification failed")
        checks[label] = {"provider": doctor["openssl"], "algorithms": [a["algorithm"] for a in doctor["algorithms"]]}
    command(py, "-I", "-m", "pip", "install", "--disable-pip-version-check", "playwright==1.62.0")
    if chromium:
        journey.extend(["--chromium", chromium])
    else:
        options = ["--with-deps"] if system == "Linux" else []
        command(py, "-I", "-m", "playwright", "install", *options, "chromium")
    command(py, "-I", "-m", "qualification.wallet_journey", *journey, "--output", fresh / "journey")
    tested = json.loads((fresh / "journey/wallet-journey.json").read_bytes())
    if not all(tested.get(k) for k in ("funded", "transferred", "rotated", "recovered",
                                       "verified_activity", "qr_read_verified", "replayed_exact_retry")):
        raise ValueError("wallet did not complete the native use and recovery checks")
    result = {"source": source, "system": system, "machine": platform.machine(), "native_clients": checks,
              "installed_module": str(pkg), "wallet": tested, "financial_activation": False,
              "scope": "installed hosted consumer; local valueless wallet journey, not human first launch"}
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--release-id", type=int, required=True)
    parser.add_argument("--chromium", type=Path)
    args = parser.parse_args()
    expected_identity(args.source, args.tree, args.manifest_sha256, args.release_id)
    root = Path(__file__).resolve().parents[1]
    for arg, value in (("HEAD", args.source), ("HEAD^{tree}", args.tree)):
        D.checked(subprocess.check_output(["git", "rev-parse", arg], cwd=root, text=True).strip() == value,
                  "consumer verifier checkout differs from the independently retained source")
    work = args.work.absolute()
    receipt = fetch(work, args.source, args.tree, args.manifest_sha256, args.release_id)
    result = exercise(work, args.source, args.chromium)
    result["release"] = receipt
    (work / "wallet-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

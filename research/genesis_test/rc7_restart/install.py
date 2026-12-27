"""Install only the verified RC7 TEST package in a fresh private directory."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
WHEEL = "software/cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl"
NODE = "node/SOVEREIGN-OMEGA-NODE-v3.3.3-TEST-r11-stop1-linux-x86_64.zip"
WALLET = "browser/SOVEREIGN-WALLET-browser.html"
RELAY = "browser/SOVEREIGN-WALLET-browser-relay.html"
PINS = {
    WHEEL: "7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b",
    NODE: "d6432ca8eb558ba99dd910c7dc4d3b2c037524f83926cc4781fdcc5b72bab3a1",
    WALLET: "4edcc0f121d40acd8b9cbc2f8041bcc7922c8409e98788aa695c1dd7965ee69a",
    RELAY: "67bcf9ea5996e86163b0bc45146606e5ffe0522a60e48562c17bd17519ca00a8",
}
TOOLS = ("install.py", "START-HERE.md", "check.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(root, name):
    path = root / name
    require(path.is_file() and path.resolve() == path, "missing or linked file " + name)
    return path.read_bytes()


def manifest(files):
    return "".join(f"{sha256(files[n]).hexdigest()}  {n}\n" for n in sorted(files)).encode("ascii")


def verify(files, expected):
    require(set(files) == {*PINS, *TOOLS, "SOURCE"}, "wrong inventory")
    for name, digest in PINS.items():
        require(sha256(files[name]).hexdigest() == digest, "wrong component " + name)
    require(re.fullmatch(rb"[0-9a-f]{40}\n", files["SOURCE"]), "invalid source")
    rev = files["SOURCE"][:-1].decode("ascii")
    require(expected is None or rev == expected, "source mismatch")
    return rev


def install(target, expected, wallet_only):
    require(sys.flags.isolated and sys.dont_write_bytecode, "run Python -IB")
    require(platform.python_implementation() == "CPython" and sys.version_info >= (3, 12), "CPython 3.12+")
    if os.name == "nt":
        require(sys.version_info >= (3, 13) and re.fullmatch(r"[A-Za-z]:", target.drive),
                "Windows requires Python 3.13+ and a local drive")
    else:
        require(os.geteuid() != 0, "use an unprivileged account")
        os.umask(0o077)
    if not wallet_only:
        require(sys.platform == "linux" and platform.machine() == "x86_64" and sys.version_info[:2] == (3, 12),
                "NODE needs Linux x86-64 and CPython 3.12. Otherwise use --wallet-only.")
    require(target.is_absolute() and not os.path.lexists(target), "choose a NEW absolute directory")
    target = target.parent.resolve(strict=True) / target.name
    require(not target.is_relative_to(HERE), "choose a destination outside the extracted kit")
    files = {name: read(HERE, name) for name in (*PINS, *TOOLS, "SOURCE")}
    rev = verify(files, expected)
    require(read(HERE, "SHA256SUMS") == manifest(files), "kit manifest mismatch")
    # Keep the final venv paths stable. Publish the result only after both checks.
    target.mkdir(mode=0o700)
    for name in (WHEEL, WALLET, RELAY, "check.py", "SOURCE", "START-HERE.md"):
        path = target / name
        path.parent.mkdir(mode=0o700, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(files[name])
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ("PIP_", "PYTHON", "OMEGA_", "CRYPTOGENESIS_", "BASH_ENV", "BASH_FUNC_"))}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
               OMEGA_HOME=str(target / "unused-home"))

    def run(*args, cwd=target):
        return subprocess.check_output(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, timeout=300)

    interpreter = sys.executable if wallet_only else str(Path(sys.executable).resolve(strict=True))
    run(interpreter, "-I", "-m", "venv", "wallet")
    py = target / ("wallet/Scripts/python.exe" if os.name == "nt" else "wallet/bin/python")
    run(py, "-IB", "-m", "pip", "--isolated", "install", "--no-cache-dir", "--no-index",
        "--disable-pip-version-check", "--no-deps", "--no-compile", target / WHEEL)
    wallet = json.loads(run(py, "-IB", "check.py", target / WHEEL))
    require(wallet["wheel_sha256"] == PINS[WHEEL] and wallet["local_submissions"] == 1
            and wallet["held"] == 5 and wallet["live"] is False, "wallet check")
    result = dict(source=rev, authority="NONE", live=False, wallet=wallet, node=None)
    if not wallet_only:
        observer = target / "node"
        observer.mkdir(mode=0o700)
        with ZipFile(BytesIO(files[NODE])) as archive:
            archive.extractall(observer)  # Exact archive SHA-256 was checked in memory.
        # The archived launcher calls python3. A temporary symlink leaves
        # the venv pointing at a deleted interpreter after installer cleanup.
        with TemporaryDirectory(dir=target) as tools:
            wrapper = Path(tools) / "python3"
            wrapper.write_text('#!/bin/sh\nexec ' + shlex.quote(interpreter) + ' "$@"\n')
            wrapper.chmod(0o700)
            env["PATH"] = tools + os.pathsep + os.defpath
            raw = run("/bin/bash", "node", "install", cwd=observer)
        report = json.loads(raw.partition(b"ARCHIVED TEST / ")[2].partition(b"\n")[2])
        require(report["archive"] is True and report["signing"] is False
                and report["height"] == 6 and sum(report["balances"].values()) == 10000, "NODE replay")
        env["PATH"] = os.defpath
        repeated = run("/bin/bash", "node", "verify", cwd=observer)
        replay = json.loads(repeated.partition(b"ARCHIVED TEST / ")[2].partition(b"\n")[2])
        require(replay == report, "NODE restart after installer cleanup")
        result["node"] = dict(archive_sha256=PINS[NODE], height=6, supply=10000, signing=False,
                              block=report["block"], archive=True)
    raw = json.dumps(result, sort_keys=True, indent=2) + "\n"
    with (target / ".installing").open("xb") as stream:
        stream.write(raw.encode("ascii"))
        stream.flush()
        os.fsync(stream.fileno())
    (target / ".installing").rename(target / "INSTALLED.json")
    print(raw, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--source", help="independently recorded full Git commit")
    parser.add_argument("--wallet-only", action="store_true")
    a = parser.parse_args()
    try:
        install(a.destination, a.source, a.wallet_only)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"TEST installation stopped / Installation TEST interrompue. {exc}")

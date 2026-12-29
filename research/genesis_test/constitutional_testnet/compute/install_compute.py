"""Install an optional RC9 developer environment from verified Linux wheels, without network access."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent
WHEEL = "cryptogenesis_omega_constitutional_test-8.8.8rc9-py3-none-any.whl"
PIN = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
LOCKS = {
    "prague-linux-x64.txt": "793f2fc8384d5d64dcfcec13e12dd6c097adf096a790e068cb17b2fbdbe46d68",
    "fork-linux-x64.txt": "54972dc155f56f377b4c0e6071ceb3be68d4e9f4134fc1b18d6cf6b23ee877bb",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked(path, digest):
    require(path.is_file() and not path.is_symlink(), "regular local input required")
    payload = path.read_bytes()
    require(sha256(payload).hexdigest() == digest, "unexpected input " + path.name)
    return payload


def install(wheel, cache, dest):
    require(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,
            "use python3.12 -IB")
    require(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12)
            and platform.system() == "Linux" and platform.machine() == "x86_64",
            "requires CPython 3.12 on Linux x86-64")
    require(wheel.name == WHEEL and cache.is_dir() and cache.resolve() == cache, "wrong wheel or cache")
    require(dest.resolve() == dest and not os.path.lexists(dest)
            and not any(c in str(dest) for c in "\r\n"), "use a new, unlinked path")
    os.umask(0o077)
    # Stage only hash-checked wheel files in a private cache. Never execute a source build.
    with TemporaryDirectory() as temp:
        root = Path(temp)
        local = root / "wheels"
        local.mkdir()
        payload = root / WHEEL
        payload.write_bytes(checked(wheel, PIN))
        required = set()
        for name, digest in LOCKS.items():
            raw = checked(BASE / name, digest)
            (root / name).write_bytes(raw)
            required.update(line.split(" --hash=sha256:")[1] for line in raw.decode().splitlines())
        with ZipFile(payload) as z:
            prague = (root / "prague-linux-x64.txt").read_text().splitlines()
            require([line.split(" ")[0] for line in prague]
                    == z.read("sovereign_compute/prague-requirements.txt").decode().splitlines(),
                    "wrong Prague versions")
            require(z.read("sovereign_compute/fork-requirements.txt") == (root / "fork-linux-x64.txt").read_bytes(),
                    "wrong fork input")
        # The two dependency sets can share a wheel. Ignore unrelated packages.
        for p in cache.glob("*.whl"):
            require(not p.is_symlink() and p.is_file(), "invalid cache")
            raw = p.read_bytes()
            digest = sha256(raw).hexdigest()
            if digest in required:
                (local / p.name).write_bytes(raw)
                required.remove(digest)
        require(not required, "missing pinned wheels: " + str(len(required)))
        clean = dict(os.environ, PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1")
        def run(*args):
            return subprocess.check_output(args, cwd=root, env=clean, text=True)
        dest.mkdir(mode=0o700)
        run(sys.executable, "-I", "-m", "venv", "--without-pip", dest)
        python = dest / "bin/python"
        pip = (sys.executable, "-I", "-m", "pip", "--isolated", "--python", python)
        common = (*pip, "install", "--no-index", "--no-compile", "--no-deps", "--no-cache-dir",
                  "--only-binary=:all:", "--find-links", local)
        run(*common, payload)
        site = Path(run(python, "-IB", "-c", "import sysconfig;print(sysconfig.get_path('purelib'))").strip())
        require(site.resolve().is_relative_to(dest), "unexpected installation path")
        # -I enables the Prague dependencies. The -IS fork worker sees only the
        # engine at site and its own separately hashed package directory.
        prague_dir = site / "rc9-prague-inputs"
        run(*common, "--require-hashes", "--target", prague_dir, "-r", root / "prague-linux-x64.txt")
        (site / "rc9-prague.pth").write_text("rc9-prague-inputs\n", encoding="ascii")
        run(*common, "--require-hashes", "--target", dest / "sovereign-forks-v1", "-r", root / "fork-linux-x64.txt")
        run(*pip, "check")
        result = json.loads(run(python, "-IB", BASE / "verify_profiles.py"))
        return dict(wheel=PIN, locks=LOCKS, checks=result, authority="NONE", live=False)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("wheel", "cache", "destination"):
        parser.add_argument(key, type=lambda p: Path(os.path.abspath(p)))
    args = parser.parse_args()
    print(json.dumps(install(args.wheel, args.cache, args.destination), indent=2, sort_keys=True))

"""Require a separate replay after both the installer and the Python alias are gone."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if not sys.flags.isolated or not sys.dont_write_bytecode:
    sys.exit("Run with python -IB")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rebuild import BASE, EXPECTED, SOURCE, require


def check(archive, original):
    require(sha256(archive.read_bytes()).hexdigest() == (BASE if original else EXPECTED), "ZIP digest")
    with TemporaryDirectory() as fresh:
        root = Path(fresh).resolve()
        source = root / "offline"
        with ZipFile(archive) as z:
            z.extractall(source)
        dest = root / "TEST avec espace"
        with TemporaryDirectory(dir=root) as temporary:
            py = Path(temporary) / "python3.12"
            py.symlink_to(Path(sys.executable).resolve())
            subprocess.run([py, "-IB", source / "install.py", dest, "--source", SOURCE],
                           cwd=root, check=True, timeout=420, stdout=subprocess.DEVNULL)
        report = json.loads((dest / "INSTALLED.json").read_bytes())
        require(report["source"] == SOURCE and report["live"] is False and report["authority"] == "NONE"
                and report["wallet"]["held"] == 5 and report["wallet"]["cold_restart"], "Installation result")
        env = dict(PATH=os.defpath, HOME=fresh, OMEGA_HOME=str(dest / "unused-home"), LANG="C.UTF-8")
        result = subprocess.run(["/bin/bash", dest / "node/node", "verify"], env=env, cwd=root,
                                text=True, capture_output=True, timeout=180)
        if original:
            require(result.returncode == 127 and not (dest / "node/env/bin/python").exists(),
                    "Control did not reproduce the lost NODE interpreter")
            print("CONTROL original installer exited successfully but NODE restart exited 127")
            return
        result.check_returncode()
        state = json.loads(result.stdout.partition("ARCHIVED TEST / ")[2].partition("\n")[2])
        require(state["height"] == report["node"]["height"] == 6 and state["archive"] is True
                and state["block"] == report["node"]["block"] and state["signing"] is False
                and state["checkpoint"] == "32429b4413df58f365a35901d8ade4eb6a0ed96a7f478cc0aee798e00c38ef14"
                and sum(state["balances"].values()) == 10000, "Unexpected replay")
        subprocess.run([dest / "wallet/bin/sovereign-wallet", "--help"], cwd=root, env=env,
                       check=True, timeout=40, stdout=subprocess.DEVNULL)
        print("PASS new process after cleanup, H6, 10000 TEST, wallet launcher, no signer")


if __name__ == "__main__":
    require(os.geteuid() != 0 and len(sys.argv) == 3, "python -IB check_restart.py OLD_ZIP NEW_ZIP as regular user")
    os.umask(0o077)
    check(Path(sys.argv[1]), True)
    check(Path(sys.argv[2]), False)

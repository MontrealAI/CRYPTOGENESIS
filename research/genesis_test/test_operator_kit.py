"""Linux smoke test for an extracted, offline TEST kit, including a cold restart."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile


def smoke(kit):
    with tempfile.TemporaryDirectory() as workspace:
        work = Path(workspace)
        stage = work / "kit"
        with zipfile.ZipFile(kit) as z:
            z.extractall(stage)
        cmd = ["bash", "stage-linux"]

        def run(*args, refused=False):
            result = subprocess.run([*cmd, *args], cwd=stage, capture_output=True, text=True, timeout=180)
            if refused != (result.returncode != 0):
                raise RuntimeError(result.stderr or "unexpected operator result")
            if not refused:
                print(result.stdout.strip(), flush=True)
            return result.stdout

        def start(*args):
            proc = subprocess.Popen([*cmd, *args], cwd=stage, stdout=subprocess.PIPE, text=True)
            line = proc.stdout.readline().split()
            if not line or line[0] != "READY":
                raise RuntimeError("failed to start isolated test appliance")
            return proc, line[1]

        def stop(proc):
            proc.terminate()
            if proc.wait(45):
                raise RuntimeError("unclean stop")

        run("install")
        live, backup, restored = (work / x for x in ("live", "backup", "restored"))
        proc, pin = start("init", live)
        try:
            status = run("health", live, pin)
            run("backup", live, pin, backup, refused=True)
        finally:
            stop(proc)
        receipt = run("backup", live, pin, backup).split()
        run("restore", backup, pin, restored, "0" * 64, refused=True)
        run("restore", backup, pin, restored, receipt[1])
        proc, recovered = start("resume", restored, pin)
        try:
            if recovered != pin or run("health", restored, pin, receipt[3]) != status:
                raise RuntimeError("restored state differs")
            run("health", restored, pin, "0" * 193, refused=True)
        finally:
            stop(proc)
        print("PASS install, replay, loopback health, shutdown, cold restore and three refusals")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    os.umask(0o077)
    smoke(parser.parse_args().kit)

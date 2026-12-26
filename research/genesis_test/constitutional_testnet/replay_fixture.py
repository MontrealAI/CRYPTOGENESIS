"""Offline TEST verification / Vérification TEST hors ligne. Linux amd64."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

RUNTIME = "fb8181b0597e5d4891acd91cbd1662a96e5fc1f5592be21409f1093f7a331818"
FIXTURE = "1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74"


def check(condition):
    if not condition:
        raise ValueError("TEST evidence differs / Preuves TEST différentes")


def main():
    args = argparse.ArgumentParser(description=__doc__)
    folder = Path(__file__).resolve().parent
    args.add_argument("--runtime", type=Path, default=folder/"runtime")
    args.add_argument("--proof", type=Path, default=folder/"proof")
    args.add_argument("--libcrypto", type=Path, default=Path("/lib/x86_64-linux-gnu/libcrypto.so.3"))
    args.add_argument("--restore", type=Path, help="new directory / nouveau dossier")
    a = args.parse_args()
    kit = a.runtime.absolute()
    proof = a.proof.absolute()
    check(kit.resolve() == kit and proof.resolve() == proof)
    manifest = (kit/"manifest.json").read_bytes()
    pins = (proof/"pins.json").read_bytes()
    check(sha256(manifest).hexdigest() == RUNTIME and sha256(pins).hexdigest() == FIXTURE)
    files = {}
    for path in kit.rglob("*"):
        check(not path.is_symlink() and (path.is_dir() or path.is_file()))
        if path.is_file() and path != kit/"manifest.json":
            files[path.relative_to(kit).as_posix()] = sha256(path.read_bytes()).hexdigest()
    check(files == json.loads(manifest)["files"])
    p = json.loads(pins)
    command = [sys.executable, "-ISB", "-c",
               "import sys;sys.path.insert(0,sys.argv.pop(1));from qualification.native_archive import main;main()",
               str(kit)]
    def run(directory, source, mode):
        print("TEST", mode[0], "…", file=sys.stderr, flush=True)
        proc = subprocess.run([*command, source, "--state", directory/"retained", *mode,
                               "--origin", p["origin"], "--trust", p["trust"], "--receipt", p["receipt"],
                               "--sha256", p["sha256"], "--max-bytes", str(p["bytes"]),
                               "--max-blocks", str(p["height"]), "--memory-mib", "512", "--cpu-seconds", "600"],
                              env={"CRYPTOGENESIS_BUNDLED_LIBCRYPTO": str(a.libcrypto.resolve(strict=True)),
                                   "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"},
                              stdout=subprocess.PIPE, check=True)
        result = json.loads(proc.stdout)
        check(all(p[key] == result[key] for key in ("chain", "height", "state", "tip", "bytes", "sha256")))
        check(result["receipt"]["id"] == p["receipt"] and result["receipt"]["height"] == 1
              and result["supply_atoms"] == 10**18 and result["full_rounds"]
              and result["transfers"] == 689 and result["handovers"] == 2 and result["checkpoints"] == 8)
        return result

    with tempfile.TemporaryDirectory() as temp:
        store = a.restore.absolute() if a.restore else Path(temp)/"store"
        stage = run(proof, proof/"seals.jsonl", ["--restore", store])
        restored = store/"verified"
        cold = run(restored, restored, ["--cold"])
        def claims(row):
            return {k: v for k,v in row.items() if k not in ("seconds", "cpu", "peak_rss_kib_linux")}
        check(claims(stage) == claims(cold))
        print(json.dumps(dict(manifest=RUNTIME, fixture=FIXTURE, restored=stage, cold=cold,
                              live_hours=0, authorization="NONE"), sort_keys=True))


if __name__ == "__main__":
    main()

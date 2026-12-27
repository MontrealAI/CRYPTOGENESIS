"""Exercise the user-facing archive in an empty directory outside the checkout."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
NAME = "SOVEREIGN-TEST-RC7"


def check(ok):
    if not ok:
        raise ValueError("RC7 delivery did not meet the acceptance criteria")


def exercise(archive, work):
    data = archive.read_bytes()
    digest = sha256(data).hexdigest()
    check((HERE / "RC7.sha256").read_text(encoding="ascii") == f"{digest}  {NAME}.zip\n")
    with ZipFile(io.BytesIO(data)) as z:
        check(z.namelist() == sorted(f"{NAME}/{n}" for n in ("start.py", "START.md", NAME + "-Pair.zip")))
        z.extractall(work)
    kit = work / NAME
    dest = work / "Essai privé"
    command = [sys.executable, "-IB", "start.py"]

    def invoke(*args, success=True):
        result = subprocess.run([*command, *args], cwd=kit, capture_output=True, timeout=360)
        if (result.returncode == 0) != success:
            sys.stderr.buffer.write(result.stderr)
            raise ValueError("unexpected installer result")
        return result.stdout

    check(b"Verified" in invoke() and b"Archive" in invoke("--fr"))
    pair = kit / (NAME + "-Pair.zip")
    with pair.open("r+b") as f:
        first = f.read(1)
        f.seek(0)
        f.write(bytes([first[0] ^ 1]))
    invoke("--fr", dest, success=False)
    check(not os.path.lexists(dest))
    with pair.open("r+b") as f:
        f.write(first)
    invoke("relative", success=False)
    invoke(kit / "nested", success=False)
    check(not (kit / "relative").exists() and not (kit / "nested").exists())
    check(b"Installation termin" in invoke("--fr", dest))
    if sys.platform == "linux":
        # Verify a separate launch after all installation processes exited.
        env = dict(PATH=os.defpath, HOME=str(work), OMEGA_HOME=str(dest / "sample"), LANG="C.UTF-8")
        restarted = subprocess.check_output(["/bin/bash", dest / "node/node", "verify"],
                                             cwd=work, env=env, timeout=180)
        proof = json.loads(restarted.partition(b"ARCHIVED TEST / ")[2].partition(b"\n")[2])
        check(proof["height"] == 6 and proof["archive"] is True and proof["signing"] is False
              and sum(proof["balances"].values()) == 10000)
        subprocess.run([dest / "wallet/bin/sovereign-wallet", "--help"], env=env, cwd=work,
                       check=True, timeout=30, stdout=subprocess.DEVNULL)
    raw = (dest / "installation.json").read_bytes()
    result = json.loads(raw)
    check(result["live"] is False and result["authority"] == "NONE")
    check(result["wallet"]["held"] == 5 and result["wallet"]["cold_restart"])
    check(result["wallet"]["verified_members"] == 995 and not (dest / "INCOMPLETE").exists())
    check(result.get("archived_height") == (6 if sys.platform == "linux" else None))
    # Verify the installed providers and a real restart on a temporary profile.
    python = dest / ("wallet/Scripts/python.exe" if os.name == "nt" else "wallet/bin/python")
    output = subprocess.check_output([python, "-IB", HERE / "check_start.py", "--fr"],
                                     cwd=work, timeout=180)
    check(output.decode("utf-8").strip() ==
          "TEST réussi · 3 algorithmes, 2 démarrages et 8 lectures locales. Aucun paiement.")
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    invoke(dest, success=False)
    check((dest / "installation.json").read_bytes() == raw)
    print(json.dumps(dict(archive=digest, refusals=4, languages=["en", "fr"], installation=result),
                     sort_keys=True))


if __name__ == "__main__":
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        exercise(Path(sys.argv[1]), Path(tmp).resolve())

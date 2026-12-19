"""Build from reviewed source, or stage an offline C1 replica. Never deploy."""
import hashlib
import io
import os
import pathlib
import platform
import subprocess
import sys
import tarfile
import tempfile
import zipfile

Path = pathlib.Path
B2 = "c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4"
READER = "8a0c04ce239d7e96c66ed1b90e043dfad27a233819ca3871581dc1c070253583"
BASE = {"mesh.mjs":"1ca145e96fd0b73b485f5ec3533f2d27c80f1bdb3c534e3267aa178cc7487825",
        "relay.mjs":"36558f29ae9addbd2cd96a01683baea826984539134d71f3040fa3adcb56557c"}
SOURCES = ("replica.mjs", "listener-lifecycle.mjs", "check-replica.mjs", "check-worker.mjs", "check-browser.py", "README.md")

def check(ok, why):
    if not ok:
        raise ValueError(why)

def pinned(file, digest):
    data = file.read_bytes()
    check(hashlib.sha256(data).hexdigest() == digest, "Unexpected input " + file.name)
    return data

def build(src, target):
    # Write privately on the destination filesystem. Publish only complete bytes,
    # atomically and without replacing a concurrent output or an existing symlink.
    with tempfile.TemporaryDirectory(prefix=".c1-build-", dir=target.parent) as tmp:
        candidate = Path(tmp)/"C1.pyz"
        with zipfile.ZipFile(candidate, "x", compression=zipfile.ZIP_STORED) as archive:
            def add(name, data):
                item = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100600 << 16
                archive.writestr(item, data)
            add("__main__.py", (src/"stage.py").read_bytes())
            for name, digest in BASE.items():
                add(name, pinned(src.parent/name, digest))
            for name in SOURCES:
                add(name, (src/name).read_bytes())
        digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
        os.link(candidate, target)
    print(digest, target)

def stage(b2, reader, destination):
    check(sys.platform == "linux" and platform.machine()=="x86_64" and os.getuid()!=0,
          "Require non-root Linux x86-64")
    check(sys.version_info >= (3,12), "Require Python 3.12 or newer")
    runtime = pinned(b2, B2)
    receipt = pinned(reader, READER)
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        work = Path(tmp).resolve()
        with tarfile.open(fileobj=io.BytesIO(runtime), mode="r:gz") as t:
            t.extractall(work, filter="data")
        del runtime
        base = work/"B1"
        clean = {"HOME":str(work),"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"}
        def run(args, directory=work):
            subprocess.run(args, cwd=directory, env=clean, check=True, timeout=120)
        run(["sha256sum","--quiet","-c","FILES.sha256"],base)
        with zipfile.ZipFile(io.BytesIO(receipt)) as z:
            check(len(z.infolist())==21,"Incomplete reader")
            z.extractall(work)
        app = work/"c1"
        app.mkdir()
        with zipfile.ZipFile(sys.argv[0]) as z:
            for name in (*BASE,*SOURCES):
                (app/name).write_bytes(z.read(name))
        for name in ("node_modules","gossip","node","entrance.mjs","heads.mjs","relay-window.mjs",
                     "NODE-LICENSE","GOSSIPSUB-LICENSE","DENQUE-LICENSE","licenses"):
            (base/name).rename(app/name)
        run(["./node","check-replica.mjs","../blocks","../recovered"],app)
        for flags in (["--corrupt"],[]):
            run(["./node","check-worker.mjs","../recovered","../blocks",*flags],app)
        for name in SOURCES:
            if name.startswith("check-"):
                (app/name).unlink()
        (work/"blocks").rename(app/"reader")
        inventory = sorted(p for p in app.rglob("*") if p.is_file())
        with (app/"FILES.sha256").open("x") as f:
            for p in inventory:
                f.write(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+str(p.relative_to(app))+"\n")
        run(["sha256sum","--quiet","-c","FILES.sha256"],app)
        app.rename(destination/"C1")
    print("STAGED ONLY / PRÉPARATION UNIQUEMENT. No listener, service, approval or key enrollment.")

if __name__ == "__main__":
    os.umask(0o077)
    if zipfile.is_zipfile(sys.argv[0]):
        if len(sys.argv)!=4:
            sys.exit("Use the verified installer with B2.tar.gz READER.zip NEW_DIRECTORY")
        stage(*map(Path,sys.argv[1:]))
    else:
        build(Path(__file__).resolve().parent,Path(sys.argv[1]))

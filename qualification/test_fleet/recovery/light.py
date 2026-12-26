"""One-shot Linux LIGHT rehearsal / Essai LIGHT ponctuel sous Linux."""
import argparse
import fcntl
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time
from tempfile import TemporaryDirectory, NamedTemporaryFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bundle

PROJECT = "sovereign-light-drill-" + str(os.getuid())
PREFIX = "qualification/test_fleet/recovery"
HOME = Path.home()/".local/state"/PROJECT
RECORD = HOME/"public.json"
STOP = HOME/"STOP"


def docker(*args, data=b"", capture=True):
    return subprocess.run(["docker", *args], input=data, check=True,
                          stdout=subprocess.PIPE if capture else sys.stderr).stdout


def containers():
    return docker("ps", "-aq", "--filter", "label=com.docker.compose.project="+PROJECT,
                  "--filter", "label=com.docker.compose.service=drill").split()


def stop(fd):
    # Intercept an active one-shot worker. Do not report cleanup while the
    # launcher could still create a container from an in-progress build.
    deadline = time.monotonic() + 30
    while True:
        STOP.touch(mode=0o600)
        ids = containers()
        if ids:
            docker("rm", "-f", *ids)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            bundle.require(time.monotonic() < deadline, "STOP pending / arrêt en cours")
            time.sleep(.25)
    STOP.touch(mode=0o600)
    os.fsync(fd)
    bundle.require(not containers(), "STOP unconfirmed / arrêt non confirmé")


def stage(root, source, signer):
    bundle.verify(source, signer)
    files = bundle.git("archive", "--format=tar", source, "cryptogenesis", "qualification",
                       "research/genesis_test/browser_visitor_service")
    with tarfile.open(fileobj=io.BytesIO(files)) as archive:
        for entry in archive:
            if entry.isfile() and (entry.name.endswith(".py") or entry.name in {
                    PREFIX+"/"+n for n in ("Dockerfile", "Dockerfile.dockerignore", "compose.yaml")}):
                archive.extract(entry, root, filter="data")
    return ["compose", "--env-file", "/dev/null", "-p", PROJECT, "-f", str(root/PREFIX/"compose.yaml")]


def operate(action, source, signer, directory_fd):
    if action == "launch":
        bundle.require(source and signer, "--source SHA --signer FINGERPRINT")
        prior = b""
        signer = signer.upper()
    else:
        record = json.loads(RECORD.read_bytes())
        source, signer = record["source"], record["signer"]
        prior = record["proof"].encode("ascii")
        bundle.require(sha256(prior).hexdigest() == record["sha256"], "transcript / transcription")
    with TemporaryDirectory() as tmp:
        cli = stage(Path(tmp), source, signer)
        if action == "launch":
            STOP.unlink(missing_ok=True)
            docker(*cli, "build", "drill", capture=False)
        image = docker("image", "inspect", "--format={{.Id}}", PROJECT+"-drill").decode().strip()
        if action != "launch":
            bundle.require(image == record["image"], "image changed / image modifiée")
        bundle.require(action == "status" or not STOP.exists(), "STOP")
        raw = docker(*cli, "run", "--rm", "--no-deps", "-T", "--pull", "never", "drill", action, data=prior)
        bundle.require(not containers(), "worker present / processus actif")
        if action == "status":
            bundle.require(raw.strip().decode() == record["sha256"], "transcript / transcription")
        else:
            bundle.require(not STOP.exists(), "STOP")
            proof = raw.strip()
            json.loads(proof)
            record = dict(source=source, signer=signer, image=image, proof=proof.decode("ascii"),
                          sha256=sha256(proof).hexdigest(), previous=sha256(prior).hexdigest() if prior else None)
            with NamedTemporaryFile(dir=HOME, delete=False) as stream:
                stream.write(json.dumps(record, sort_keys=True).encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(stream.name, RECORD)
            os.fsync(directory_fd)
        return {k:v for k,v in record.items() if k != "proof"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", type=str.lower, choices=["launch", "status", "recover", "stop"])
    p.add_argument("--source")
    p.add_argument("--signer")
    p.add_argument("--fr", action="store_true")
    args = p.parse_args()
    os.chdir(HERE.parents[2])
    HOME.mkdir(parents=True, mode=0o700, exist_ok=True)
    bundle.require(not HOME.is_symlink() and HOME.stat().st_uid == os.getuid()
                   and not HOME.stat().st_mode & 0o077, "private directory / dossier privé")
    endpoint = os.environ.get("DOCKER_HOST") or docker("context", "inspect",
               "--format={{.Endpoints.docker.Host}}").decode().strip()
    bundle.require(endpoint.startswith("unix://") and not os.getenv("DOCKER_CONTEXT"),
                   "local Docker only / Docker local uniquement")
    os.environ["DOCKER_HOST"] = endpoint
    directory_fd = os.open(HOME, os.O_DIRECTORY | os.O_RDONLY)
    if args.command == "stop":
        stop(directory_fd)
        print("Arrêt vérifié. Aucun conteneur d’essai." if args.fr else "STOP verified. No drill container.")
    else:
        try:
            fcntl.flock(directory_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = operate(args.command, args.source, args.signer, directory_fd)
        finally:
            os.close(directory_fd)
        print("Essai isolé vérifié. Aucun réseau actif." if args.fr else "Isolated drill verified. No live network.")
        print(json.dumps(dict(result, stopped=STOP.exists(), tests=10, live=False), sort_keys=True))

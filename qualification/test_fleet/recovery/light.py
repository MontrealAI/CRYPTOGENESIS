"""One-shot Linux LIGHT rehearsal / Essai LIGHT ponctuel sous Linux."""
import argparse
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import secrets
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


def docker(*args, data=b"", capture=True, timeout=None):
    return subprocess.run(["docker", *args], input=data, check=True, timeout=timeout,
                          stdout=subprocess.PIPE if capture else sys.stderr).stdout


def local_engine():
    endpoint = os.environ.get("DOCKER_HOST") or docker(
        "context", "inspect", "--format={{.Endpoints.docker.Host}}", timeout=10).decode().strip()
    bundle.require(endpoint.startswith("unix://") and not os.getenv("DOCKER_CONTEXT"),
                   "local Docker only / Docker local uniquement")
    os.environ["DOCKER_HOST"] = endpoint


def containers():
    return docker("ps", "-aq", "--no-trunc", "--filter", "label=com.docker.compose.project="+PROJECT,
                  "--filter", "label=com.docker.compose.service=drill", timeout=10).split()


@contextmanager
def control():
    # Independent of the long-lived worker lock. Never wait on Docker here.
    fd = os.open(HOME/"command.lock", os.O_NOFOLLOW | os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def write(path, data, directory_fd):
    with NamedTemporaryFile(dir=HOME, delete=False) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)
    os.fsync(directory_fd)


def stop_token():
    if not os.path.lexists(STOP):
        return None
    bundle.require(not STOP.is_symlink() and STOP.is_file(), "STOP")
    return STOP.read_bytes()  # Also recognize the previous empty marker.


def stop(fd):
    # Persist before even consulting Docker. A concurrent launch must not
    # mistake this STOP for an older marker it may rearm after success.
    with control():
        write(STOP, secrets.token_bytes(32), fd)
    local_engine()
    deadline = time.monotonic() + 30
    while True:
        ids = containers()
        if ids:
            try:
                docker("rm", "-f", *ids, timeout=15)
            except subprocess.CalledProcessError:
                # An auto-removed worker may have exited between ps and rm.
                if containers():
                    raise
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            bundle.require(time.monotonic() < deadline, "STOP pending / arrêt en cours")
            time.sleep(.25)
    # An explicit launch can overlap a stop still waiting for the lock.
    with control():
        write(STOP, secrets.token_bytes(32), fd)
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
    with control():
        marker = stop_token()
        bundle.require(action != "recover" or marker is None, "STOP")
    local_engine()
    bundle.require(not containers(), "worker present / processus actif")
    if action == "launch":
        bundle.require(source and signer, "--source SHA --signer FINGERPRINT")
        prior = b""
        signer = signer.upper()
        # Do not overwrite the last usable image tag during an interrupted rebuild.
        tag = PROJECT+"-drill:"+secrets.token_hex(16)
    else:
        record = json.loads(RECORD.read_bytes())
        source, signer = record["source"], record["signer"]
        prior = record["proof"].encode("ascii")
        bundle.require(sha256(prior).hexdigest() == record["sha256"], "transcript / transcription")
        tag = record.get("tag", PROJECT+"-drill")
        bundle.require(re.fullmatch(PROJECT+r"-drill(?::[a-f0-9]{32})?", tag), "image")
    with TemporaryDirectory() as tmp:
        cli = stage(Path(tmp), source, signer)
        override = Path(tmp)/"image.json"
        override.write_text(json.dumps({"services": {"drill": {"image": tag}}}))
        cli.extend(["-f", str(override)])
        if action == "launch":
            docker(*cli, "build", "drill", capture=False)
        image = docker("image", "inspect", "--format={{.Id}}", tag).decode().strip()
        if action != "launch":
            bundle.require(image == record["image"], "image changed / image modifiée")
        run = [*cli, "run", "--rm", "--no-deps", "-T", "--pull", "never", "drill"]
        bundle.require(stop_token() == marker, "STOP")
        raw = docker(*run, action, data=prior)
        bundle.require(not containers(), "worker present / processus actif")
        if action == "status":
            bundle.require(raw.strip().decode() == record["sha256"], "transcript / transcription")
        else:
            bundle.require(stop_token() == marker, "STOP")
            proof = raw.strip()
            json.loads(proof)
            # A fresh reader must authenticate the new proof before publication.
            observed = docker(*run, "status", data=proof).strip().decode()
            bundle.require(observed == sha256(proof).hexdigest(), "transcript / transcription")
            bundle.require(not containers(), "worker present / processus actif")
            record = dict(source=source, signer=signer, image=image, tag=tag, proof=proof.decode("ascii"),
                          sha256=observed, previous=sha256(prior).hexdigest() if prior else None)
            with control():
                bundle.require(stop_token() == marker, "STOP")
                write(RECORD, json.dumps(record, sort_keys=True).encode(), directory_fd)
                if marker is not None:  # Only an explicit, successful new launch can rearm.
                    STOP.unlink()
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
    directory_fd = os.open(HOME, os.O_DIRECTORY | os.O_RDONLY)
    try:
        if args.command == "stop":
            stop(directory_fd)
            print("Arrêt vérifié. Aucun conteneur d’essai." if args.fr else "STOP verified. No drill container.")
        else:
            fcntl.flock(directory_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = operate(args.command, args.source, args.signer, directory_fd)
            print("Essai isolé vérifié. Aucun réseau actif." if args.fr else "Isolated drill verified. No live network.")
            print(json.dumps(dict(result, stopped=os.path.lexists(STOP), tests=0 if args.command=="status" else 10,
                                  checked_checkpoints=2, live=False), sort_keys=True))
    finally:
        os.close(directory_fd)

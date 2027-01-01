"""Rebuild from pinned inputs, install privately and exercise a disposable TEST profile."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

EXPECTED = "561241860ae9cdd6c35a8a76d51d7af1466a9b9a56ec9703c93d6085614a63dd"
HERE = Path(__file__).resolve().parent


def require(ok, context):
    if not ok:
        raise ValueError(context)


def invoke(*command, expected=0):
    result = subprocess.run(command, capture_output=True, timeout=360)
    require(result.returncode == expected and not result.stderr, "unexpected exit or diagnostics")
    return json.loads(result.stdout)


def local_checks(app, temp):
    sys.path.insert(0, str(app / "app"))
    from service import CapacityHold, Limits, Meter, database, object_name
    from follower import Backoff

    def rejects(exc, fn):
        try:
            fn()
        except exc:
            return
        raise ValueError("expected refusal")

    path = temp / "usage.db"
    limits = Limits(in_hour=100, out_hour=200)
    with closing(database(path)) as db:
        meter = Meter(db, limits)
        hour, count = meter.reserve("rx", 120)
        require(count == 100, "body budget")
        meter.settle(hour, count, 52)
        meter.reserve("tx", 120)
    with closing(database(path)) as db:
        meter = Meter(db, limits)
        require(meter.reserve("rx", 100)[1] == 48, "budget persistence")
        rejects(CapacityHold, lambda: meter.reserve("tx", 81))
        rejects(CapacityHold, lambda: meter.reserve("rx", 1))
        with db:
            db.execute("UPDATE usage SET hour=hour+2")
        rejects(CapacityHold, lambda: meter.reserve("tx", 1))
    backoff = Backoff(30, 120)
    require(1 <= backoff.next(False, False) <= 2 and backoff.delay == 2, "first retry")
    require(2 <= backoff.next(False, False) <= 4 and backoff.delay == 4, "second retry")
    require(backoff.next(True, False) == 30 and backoff.delay == 0, "reset")
    require(backoff.next(False, True) == 1, "catch-up")
    require(object_name(b"GET /omega/head.json HTTP/1.1\r\nHost: localhost\r\n\r\n") == "head", "public head")
    for request in (b"POST /omega/head.json HTTP/1.1", b"GET /omega/health.json HTTP/1.1",
                    b"GET /omega/head.json?query HTTP/1.1"):
        rejects(ValueError, lambda: object_name(request + b"\r\n\r\n"))


def controller(app, temp):
    cli = app / "omega-follow"
    fixture = subprocess.Popen([cli, "fixture"], text=True, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        data = json.loads(fixture.stdout.readline())
        home = temp / "observer"
        common = [data["settings"], data["pin"], home, "--loopback", "--receipt", data["receipt"]]
        first = invoke(cli, "watch", *common, "--once")
        later = invoke(cli, "watch", *common, "--once")
        require(first["advanced"] == 2 and later["advanced"] == 0 and
                first["verified"] == later["verified"], "return launch")
        require(later["verified"]["receipt"]["id"] == data["receipt"], "receipt")
        require(later["verified_source_tls"] == 1 and later["reachable_catalog_tls"] == 2, "TLS counts")
        require(json.loads((home / "health.json").read_bytes()) == later, "health readback")
        invalid = invoke(cli, "watch", data["settings"], "0"*64, temp / "reject", "--once", expected=2)
        require(invalid["status"] == "hold", "settings pin refusal")
        offline = invoke(cli, "audit", *common)
        require(offline["verified"] is None and offline["requests"] == 0 and
                offline["historical"]["receipt"] == first["verified"]["receipt"], "offline audit")
        return dict(height=later["published"], return_advance=later["advanced"],
                    tls_catalogs=later["reachable_catalog_tls"], tls_seal_sources=later["verified_source_tls"],
                    audit_requests=offline["requests"], receipt_exact=True, wrong_pin_refused=True)
    finally:
        fixture.stdin.close()
        try:
            require(fixture.wait(timeout=30) == 0 and not fixture.stderr.read(), "fixture cleanup")
        finally:
            if fixture.poll() is None:
                fixture.kill()
                fixture.wait()


def verify(repo, package, validators):
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        archive = tmp / "rebuild.zip"
        info = invoke(sys.executable, "-IB", HERE / "build.py", repo, archive)
        require(info["sha256"] == EXPECTED and sha256(package.read_bytes()).hexdigest() == EXPECTED,
                "unexpected package")
        require(archive.read_bytes() == package.read_bytes(), "rebuild differs")
        source, app = tmp / "source", tmp / "observer suite"
        with ZipFile(archive) as z:
            require(len(z.namelist()) == len(set(z.namelist())) == info["files"] and z.testzip() is None,
                    "ZIP inventory")
            z.extractall(source)
        host = invoke(sys.executable, "-IB", source / "install.py", app)
        require(host["status"] == "ready", "installation")
        result = controller(app, tmp)
        local_checks(app, tmp)
        exercise = invoke(app / "omega-follow", "demo", *(["--validators"] if validators else []))
        require(exercise["status"] == "verified" and exercise["final_height"] == 4 and
                exercise["validator_processes"] == (4 if validators else 0), "native exercise")
        with (app / "app/service.py").open("ab") as f:
            f.write(b"\n")
        require(invoke(app / "omega-follow", "doctor", expected=2)["status"] == "hold", "integrity readback")
        return dict(build=info, host=host, controller=result, demo=exercise, installed_change_refused=True,
                    local_controls=["same-hour budget persistence", "clock rollback", "requested bodies only",
                                    "retry jitter bounds", "retry reset", "catch-up delay"])


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--validators", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify(args.repo.resolve(), args.package.resolve(), args.validators), sort_keys=True))

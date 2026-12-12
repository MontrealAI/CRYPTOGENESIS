"""Protected TEST path measurement and keyless receipt return for docket 184.

The existing intake authenticates physical routes, cold storage, reservations
and independent administration. No network setup, keys or enrollment here.
Only the monitoring process waits before the trigger. It never opens the
backup or launches the installed recovery reader until the trigger arrives.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns, sleep, time_ns

from cryptogenesis import codec, wallet
from qualification.validation_transcendence import require

if __package__:
    from . import federation_capacity as cap
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import federation_capacity as cap

VERSION = "test-operator-recovery-2"
FP = cap.fingerprint
LIMIT_NS = 1_000_000 * cap.LIMITS["max_cold_proof_recovery_ms"]


def now():
    return time_ns() // 1_000_000


def retained(slot):
    path = Path(__file__).with_name("receipts") / "cold-49" / f"relay-request-{slot % 2}.json"
    return wallet.read_json(path)["pin"]


def probe(source, pin):
    """Bounded read and hash, no saved copy. Run separately on each end."""
    n, digest = 0, sha256()
    started = monotonic_ns()
    require(source.is_file() and not source.is_symlink(), "missing protected probe input")
    with source.open("rb") as f:
        while chunk := f.read(1024*1024):
            n += len(chunk)
            require(n <= pin["archive_bytes"], "oversized sample")
            digest.update(chunk)
    elapsed = (monotonic_ns()-started+999)//1000
    require(n == pin["archive_bytes"] and digest.hexdigest() == pin["archive_sha256"],
            "probe must read the entire retained keyless backup")
    return dict(verified_bytes=n, archive_sha256=digest.hexdigest(), elapsed_us=elapsed,
                measured_at_ms=now(), bytes_per_second=n*1_000_000//elapsed)


def release_source(path):
    # Packing hashes this new TEST file. Request eviction of its pages only,
    # never drop the host cache. An advisory call is not cold-cache evidence.
    with path.open("rb") as stream:
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


def arm(request):
    return {k: v for k, v in request.items() if k != "unavailable_ms"}


def wait_for(path, deadline):
    while not path.is_file():
        require(now() < deadline, "recovery window expired")
        sleep(.005)
    require(now() < deadline, "late recovery receipt")
    return wallet.read_json(path)


def storage(source, destination, control):
    """Check storage after the trigger. Physical evidence also needs the witness."""
    base = destination.parent.resolve(strict=True)
    resolved = source.resolve(strict=True)
    require(not destination.exists() and not destination.is_symlink()
            and not source.is_symlink() and source.is_file()
            and not resolved.is_relative_to(control.resolve())
            and not base.is_relative_to(control.resolve())
            and os.statvfs(source).f_flag & os.ST_RDONLY
            and source.stat().st_dev != base.stat().st_dev, "need separate read-only backup and fresh store")
    # Reject volatile targets even if they report ample free space.
    dev = base.stat().st_dev
    device = f"{os.major(dev)}:{os.minor(dev)}"
    types = {row.split(" - ", 1)[1].split()[0]
             for row in Path("/proc/self/mountinfo").read_text().splitlines()
             if row.split()[2] == device}
    require(types and types.isdisjoint({"tmpfs", "ramfs", "devtmpfs"}), "volatile destination")


def receive(control, expected, source, destination, expires):
    """The independent receiver holds an externally approved pre-fault pin."""
    slot = cap._integer(expected["slot"])
    request_path = control / f"pool-{slot}" / "cold-request.json"
    response = control / "witness" / f"return-{slot}.json"
    require(not response.exists() and not destination.exists()
            and expected["operator_version"] == VERSION and "scope" not in expected
            and expected == arm(expected), "stale reply, output or wrong arm")
    request = wait_for(request_path, expires)
    require(FP(arm(request)) == FP(expected)
            and cap._integer(request["unavailable_ms"], 1) < expires, "request differs from approved arm")
    # Use the digest of the validated object, never of a second read of the drop.
    pin = sha256(codec.canonical(request)+b"\n").hexdigest()
    storage(source, destination, control)
    space = os.statvfs(destination.parent)
    needed = (request["pin"]["archive_bytes"] + request["pin"]["bytes"]
              + cap._integer(request["store_budget_bytes"], 1) + cap.LIMITS["minimum_workspace_free_bytes"])
    require(space.f_bavail * space.f_frsize >= needed, "receiver disk headroom lost")
    child = Path(__file__).with_name("cold_rehearsal.py")
    subprocess.run([sys.executable, "-I", str(child), str(request_path), pin,
                    str(source), str(destination)], check=True,
                   timeout=max(.001, (expires-now())/1000))
    result = dict(outcome=wallet.read_json(destination/"outcome.json"),
                  timing=wallet.read_json(destination/"timing.json"))
    require(result["outcome"]["request"] == request and result["timing"]["complete"] is True
            and result["outcome"]["checkpoint"] == expected["checkpoint"], "invalid durable readback")
    space = os.statvfs(destination)
    require(space.f_bavail * space.f_frsize >= cap.LIMITS["minimum_workspace_free_bytes"],
            "disk free floor lost during restore")
    wallet.write_json(response, result)


def trigger(exchange, armed):
    """Start on the source immediately on fault confirmation. Stop on the
    same monotonic clock after a durable, matching remote receipt comes back.
    Never subtract wall times on different hosts to award a timing pass.
    """
    start = monotonic_ns()
    request = dict(armed, unavailable_ms=now())
    exchange.outage_started = start
    reply = exchange.root / "witness" / f"return-{exchange.slot}.json"
    record = dict(version=VERSION, start_ms=request["unavailable_ms"], complete=False)
    try:
        require(not reply.exists(), "premature recovery reply")
        wallet.write_json(exchange.archive/"cold-request.json", request)
        sleep(exchange.margin)
        dispatched = monotonic_ns()
        wallet.write_json(exchange.own/"cold-request.json", request)
        ack = wait_for(reply, exchange.expires)
        saved = exchange.archive/"cold-return.json"
        wallet.write_json(saved, ack)
        outcome = ack["outcome"]
        require(wallet.read_json(saved) == ack and FP(outcome["request"]) == FP(request)
                and outcome["checkpoint"] == request["checkpoint"] and outcome["native_signer"] is False
                and ack["timing"]["complete"] is True and cap._integer(ack["timing"]["elapsed_ns"], 1)
                and ack["timing"]["outcome_sha256"] ==
                sha256(codec.canonical(outcome)+b"\n").hexdigest(), "unverifiable recovery receipt")
        record.update(return_sha256=FP(ack), complete=True)
    finally:
        stop = monotonic_ns()
        record.update(finished_ms=now(), elapsed_ns=stop-start)
        if record["complete"]:
            record.update(dispatch_ns=dispatched-start,
                          other_ns=stop-dispatched-ack["timing"]["elapsed_ns"])
        wallet.write_json(exchange.archive/"operator-clock.json", record)
        wallet.write_json(exchange.own/"operator-clock.json", record)
    require(record["elapsed_ns"] <= LIMIT_NS, "operator recovery exceeded 30 seconds")
    return request, record


def check_clock(request, ack, clock, plan):
    timing = ack["timing"]
    margin = plan["clock_uncertainty_ms"]
    start, finish, total, dispatch = (cap._integer(clock[k], 1)
                                     for k in ("start_ms", "finished_ms", "elapsed_ns", "dispatch_ns"))
    require(clock["version"] == VERSION and clock["complete"] is True
            and FP(ack) == clock["return_sha256"]
            and start == request["unavailable_ms"]
            and plan["valid_from_ms"] <= start < finish < plan["expires_ms"]-margin
            and timing["start_ms"] >= start + 2*margin
            and timing["finished_ms"] <= finish+2*margin
            and abs((finish-start)*1_000_000-total) <= 1_000_000
            and dispatch+timing["elapsed_ns"]+cap._integer(clock["other_ns"]) == total <= LIMIT_NS,
            "operator clock, receipt or deadline mismatch")
    return dict(elapsed_ns=total, dispatch_ns=dispatch, other_ns=clock["other_ns"],
                reader_ns=timing["elapsed_ns"], return_sha256=clock["return_sha256"])


def verify_install(path, plan):
    """Match the independent reader to the same approved installed payload."""
    import sysconfig
    from zipfile import ZipFile
    purelib = Path(sysconfig.get_path("purelib"))
    provider = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    require(sha256(path.read_bytes()).hexdigest() == plan["wheel_sha256"]
            and sha256(provider.read_bytes()).hexdigest() == plan["provider_sha256"],
            "unapproved receiver build or provider")
    with ZipFile(path) as wheel:
        for name in wheel.namelist():
            if ".dist-info/" not in name and not name.endswith("/"):
                require(Path(name).read_bytes() == wheel.read(name) == (purelib/name).read_bytes(),
                        "receiver installation differs from pinned source")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True, dest="action")
    p = actions.add_parser("probe", help="one approved local or direct intersite retained ZIP read")
    p.add_argument("slot", type=int, choices=(0, 1))
    p.add_argument("backup", type=Path)
    p = actions.add_parser("receive", help="independently administered keyless receiver")
    for name in ("admission", "control", "arm", "backup", "destination"):
        p.add_argument(name, type=Path)
    p.add_argument("--admission-pin", required=True)
    p.add_argument("--arm-pin", required=True, help="externally authenticated raw SHA-256")
    p.add_argument("--target-slot", required=True, type=int)
    p.add_argument("--wheel", type=Path, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated, "use the isolated installed interpreter")
    if args.action == "probe":
        print(json.dumps(probe(args.backup, retained(args.slot)), sort_keys=True))
        return
    if __package__:
        from . import federation_stage as stage
    else:
        import federation_stage as stage
    plan, profile, checked = stage.admit(args.admission, args.admission_pin)
    verify_install(args.wheel, plan)
    arm_data = stage.pinned(args.arm, args.arm_pin)
    route = stage.rehearsal.route(plan, arm_data["slot"])
    stage.site_preflight.fresh(plan, checked["slots"], now())
    require(profile.members == 49 and args.control.name == plan["run_id"]
            and arm_data["admission_sha256"] == args.admission_pin
            and arm_data["provider_sha256"] == plan["provider_sha256"]
            and arm_data["route_sha256"] == FP(route)
            and arm_data["target_slot"] == args.target_slot == route["to_slot"],
            "wrong receiving slot, admission or backup route")
    receive(args.control, arm_data, args.backup, args.destination, plan["expires_ms"])


if __name__ == "__main__":
    main()

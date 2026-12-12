"""Plan-bound local evidence adapters for the installed TEST runner and replay."""
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import sys
from time import monotonic, time_ns
from unittest.mock import patch

from cryptogenesis import codec
from qualification import committee_evidence as reports, validator_certificate_duties as certificates

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_ladder import geometry, require, SCHEMA
from local_scale_evidence import encode, local_records, record_bytes


class LocalSummary:
    """Permit only the two aggregate summaries. All protocol rows retain native bounds."""
    def __init__(self, stage, kind):
        self.stage, self.kind = stage, kind

    def __getattr__(self, name):
        return getattr(codec, name)

    def canonical(self, value, **kwargs):
        if kwargs or type(value) is not dict:
            return codec.canonical(value, **kwargs)
        if self.kind == "report" and value.get("blocks") == [] and value.get("duty_coverage"):
            record_bytes("duty-coverage.json", value["duty_coverage"], self.stage["operators"],
                         self.stage["epochs"], self.stage["terminal"])
            codec.canonical(dict(value,duty_coverage=None))
        elif self.kind == "certificates" and value.get("schema") == certificates.RECEIPT:
            head = value.copy()
            for key in ("certified_committee_handoffs", "changed_selection_epochs_with_certified_duty"):
                rows = head.pop(key)
                require(type(rows) is list and len(rows) <= self.stage["epochs"], "excess election summary")
                for row in rows:
                    codec.canonical(row,max_bytes=reports.MAX_ROW_BYTES)
            codec.canonical(head)
        else:
            return codec.canonical(value)
        return encode(value)


@contextmanager
def report_scope(stage):
    """Process-local to the TEST driver. Keep every per-block and on-wire check."""
    end = stage["terminal"]
    header = codec.MAX_BYTES + 5*stage["operators"]*(16+len(str(stage["operators"])))
    with (patch.object(reports, "MAX_BLOCKS", end),
          patch.object(reports, "MAX_REPORT_BYTES", header + end*(reports.MAX_ROW_BYTES+1)),
          patch.object(reports, "codec", LocalSummary(stage, "report")),
          patch.object(certificates, "codec", LocalSummary(stage, "certificates"))):
        yield


@contextmanager
def reader():
    size = os.environ.get("EXACT_N")
    with ExitStack() as stack:
        if size:
            stack.enter_context(report_scope(geometry(int(size))))
        yield


@contextmanager
def observe_finality(campaign):
    """Time submission to first observer verification after all live peers reach height."""
    collect = campaign.Peers.collect
    verify = campaign.verify_certified

    def measured(peers, item, label, *, already_submitted=None):
        start = already_submitted
        height = peers.chain.height + 1
        observed = []

        def clock():
            nonlocal start
            now = monotonic()
            if start is None:
                start = now
            return now

        def timed(parent, seal):
            result = verify(parent, seal)
            if parent is peers.chain and result.height == height and not observed:
                observed.append(dict(height=height,tip=result.tip,verified_ms=round(1000*(monotonic()-start))))
            return result

        with patch.object(campaign,"monotonic",clock), patch.object(campaign,"verify_certified",timed):
            seal = collect(peers,item,label,already_submitted=already_submitted)
        require(len(observed) == 1, "missing certified finality timestamp")
        with (peers.archive/"verified-finality.jsonl").open("ab") as out:
            out.write(codec.canonical(observed[0])+b"\n")
        return seal

    with patch.object(campaign.Peers,"collect",measured):
        yield


def finality(path, report):
    times = []
    with path.open("rb") as f:
        for line,b in zip(f,report["blocks"],strict=True):
            row = json.loads(line)
            t = row["verified_ms"]
            require(row == dict(height=b["height"], tip=b["checkpoint"]["tip"], verified_ms=t)
                    and type(t) is int and 0 <= t <= b["submission_to_retention_ms"]
                    and codec.canonical(row)+b"\n" == line, "unbound finality measurement")
            times.append(t)
    return times


@contextmanager
def pin_first_draw(native, campaign, stage):
    """The job records the real forecast before the launcher starts any operator."""
    from exact_duty import require_draw
    from ladder_index import digest
    original, launch = campaign.preflight, campaign.Peers.start
    attempted = False
    published = None

    def draw(peers, *args, **kwargs):
        nonlocal attempted, published
        require(not attempted and peers.archive == native and not peers.peers
                and peers.chain.height == 0, "late or repeated preflight")
        attempted = True
        result = original(peers, *args, **kwargs)
        path = native / "rotation-preflight.json"
        pin = digest(path)
        forecast, (_, end, roles, duties) = require_draw(native, stage, pin)
        require(not peers.peers and sorted(peers.roles) == roles and peers.chain.height == 0
                and forecast["chain_id"] == peers.chain.chain_id
                and result[0] is not None and len(result[0].tips) == end + 1
                and all(result[0].tips[row["height"]] == row["tip"] for row in forecast["rotations"]),
                "draw differs from installed proposal sequence")
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("draw=" + pin, file=output, flush=True)
        fd = int(os.environ.pop("EXACT_LOG_FD"))
        with os.fdopen(fd, "w") as log:
            print(f"Pre-worker TEST draw SHA-256 {pin} scheduled={len(duties)} duties={sum(duties.values())}",
                  file=log, flush=True)
        published = pin
        return result

    def start(peers, *args, **kwargs):
        require(published and peers.archive == native, "no pre-worker publication")
        return launch(peers, *args, **kwargs)

    with patch.object(campaign, "preflight", draw), patch.object(campaign.Peers, "start", start):
        yield
        require(published and digest(native/"rotation-preflight.json") == published, "changed TEST draw")


def before_launch(plan, now_ns):
    """Charge time spent publishing the plan before admitting the actual campaign."""
    from route_budget import producer as route_forecast
    host = plan["host"]
    expected = route_forecast(host,plan["projection"],host["route"],host["job_started_at"])
    require(not expected["route_deficits"] and all(host[k] == v for k,v in expected.items())
            and host["run"] == int(os.environ["GITHUB_RUN_ID"])
            and host["stop_at"] == int(os.environ["SCALE_STOP_AT"]), "unbound producer job or deadline")
    left = host["stop_at"] - (now_ns+999999999)//1000000000
    missing = max(0, plan["projected_seconds"] - left)
    require(now_ns >= host["sampled_at"]*1000000000 and not missing,
            f"producer window short by {missing} s after publishing host plan")


@contextmanager
def producer(native, campaign):
    import host_ladder
    from ladder_index import digest
    path = native.parent.parent / "stage-plan.json"
    require(digest(path) == os.environ["PLAN_SHA256"], "wrong exact plan")
    plan = json.loads(path.read_bytes())
    n = int(os.environ["EXACT_N"])
    host_ladder.validate(plan,n,*campaign.source_identity())
    stage = plan["stage"]
    require(plan["schema"] == SCHEMA and stage == geometry(n), "unregistered producer")
    before_launch(plan, time_ns())
    args = sys.argv
    for flag, value in (("--operators",n),("--paged-contacts",n),("--duty-epochs",stage["epochs"]),
                        ("--founding-size",stage["founding"]),("--committee-size",stage["election_sizes"][0]),
                        ("--duty-committee-size",stage["election_sizes"][-1]),
                        ("--shared-public-proof-reservation",plan["runtime"]["public_proof_reservation_bytes"])):
        require(args.count(flag) == 1 and args[args.index(flag)+1] == str(value), "bad installed option "+flag)
    require(all(k in args for k in ("--require-disjoint","--coverage-first","--incremental-payees",
             "--share-runtime-code","--bounded-follower-sync","--share-public-proofs")) and
             not {"--offline-export-fixture","--batch-pages","--paid-seven-v1"}.intersection(args),
             "wrong installed policy")
    from first_join import pool_type
    with (patch.object(campaign, "OperatorPool", pool_type(campaign)),
          report_scope(stage), observe_finality(campaign), pin_first_draw(native, campaign, stage),
          local_records(native,n=n,epochs=stage["epochs"],terminal=stage["terminal"])):
        yield


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__, "isolated installed certificate reader required")
    with reader():
        certificates.main()

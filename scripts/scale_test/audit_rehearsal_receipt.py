"""Verify the redacted offline 2 x 49 output against the reviewed harness.

This reader checks receipt integrity and arithmetic. It never establishes
operator activity, site independence or replay of the underlying raw seals.
"""
from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from qualification.federation_schedule import Profile, outputs
from qualification.validation_transcendence import require

if __package__:
    from . import rehearsal
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rehearsal


def check(raw, pin, predeclared, source, tree):
    require(sha256(raw).hexdigest() == rehearsal.DIGEST(pin), "changed signed control output")
    data = json.loads(raw)
    forecast = data["exchange"]
    profile = Profile(2, members=49)
    policy = rehearsal.contract(profile)
    spec = policy["rule"]
    n = profile.pools
    require(forecast == predeclared and forecast["forecast_source"] == source
            and forecast["forecast_tree"] == tree and forecast["contract"] == policy
            and forecast["fixture_routing"] == [outputs(i, n) for i in range(n)]
            and forecast["distinct_fixture_members"] == data["fixture_members"] == n*profile.members
            and forecast["confirmed_disjoint_handoffs"] == forecast["accepted_views"] == n
            and forecast["epochs_per_pool"] == profile.epochs and data["profile"] == asdict(profile)
            and forecast["planned_duties_per_pool"] == profile.count
            and forecast["first_duty_height"] == spec["duty_first"]
            and forecast["last_duty_height"] == spec["duty_last"]
            and data["scheduled_exit_height"] == [spec["exit"]]*n
            and len(set(forecast["refused"])) == 10, "wrong predeclared configuration")
    require(data["stage_pass"] is data["launch_authorized"] is forecast["launch_authorized"] is False
            and forecast["sites_authenticated"] == forecast["trials_credited"] == forecast["live_performers"] == 0
            and all(data[k] == 0 for k in ("operators_started", "live_scheduled", "live_performers",
                                            "live_included", "live_duties", "sites_authenticated")),
            "offline evidence cannot authorize a live result")
    require(data["schedule_sha256"] == forecast["schedule_sha256"]
            and data["fixture_scheduled"] == data["fixture_performers"] == [profile.members]*n
            and data["fixture_duties"] == [profile.count]*n and len(data["fixture_included"]) == n
            and all(0 < x <= profile.members for x in data["fixture_included"])
            and data["duplicate_refusals"] == [["domain_claim", "domain_cancel", "domain_settle", "domain_refund"]]*n,
            "incomplete duties or closures")
    supply = spec["supply_test"]
    pending = (spec["settlement_test"] + spec["refund_test"])*n
    for phase, held, count in (("isolated", pending, 0), ("terminal", 0, n)):
        expected = dict(domains=n, supply=supply, application_escrow=0, spendable=supply-held,
                        in_transit=held, entitlements=dict(claimed=0, cancelled=0, pending=2*(n-count),
                                                         settled=count, refunded=count))
        require(data[phase] == expected, "inconsistent receipt conservation")
    copies = data["backups"]
    require(len(copies) == len({b["checkpoint"]["chain_id"] for b in copies}) == n
            and all(b["native_signer"] is False and b["checkpoint"]["height"] == spec["refund"]
                    and b["bytes"] > 0 and b["restore_ms"] > 0 for b in copies), "incomplete cold recovery")
    digests = data["schedule_sha256"] + data["duty_transcript_sha256"] + [b["backup_sha256"] for b in copies]
    require(len(data["schedule_sha256"]) == len(data["duty_transcript_sha256"]) == n
            and len(set(map(rehearsal.DIGEST, digests))) == 3*n, "missing or repeated digest")
    return dict(offline_receipt_consistent=True, fixture_identities=data["fixture_members"],
                fixture_duties=sum(data["fixture_duties"]), fixture_included=sum(data["fixture_included"]),
                terminal_supply=supply, live_credit=0, launch_authorized=False)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument("--sha256", required=True)
    cli.add_argument("--predeclared", type=Path, required=True)
    cli.add_argument("--source", required=True)
    cli.add_argument("--tree", required=True)
    args = cli.parse_args()
    print(json.dumps(check(args.file.read_bytes(), args.sha256, json.loads(args.predeclared.read_bytes()),
                           args.source, args.tree), sort_keys=True))

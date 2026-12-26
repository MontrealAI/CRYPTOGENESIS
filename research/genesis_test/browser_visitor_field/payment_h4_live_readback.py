"""Private H4 read-only callbacks. No AWS writes, wallet, signing or retries."""
from copy import deepcopy
import secrets
import time

from payment_provider_stop_readback import controls, digest, need
from payment_provider_stdio import checked_scope
from payment_h4_observed_sideband import candidate_marker


def read_controls(scheduler, spec, spec_pin, clock=time.time):
    """Use the existing Mac controller's authenticated Ohio scheduler client."""
    spec = deepcopy(spec)
    need(digest(spec) == spec_pin and scheduler.meta.region_name == "us-east-2",
         "wrong provider or control pin")
    rows = [scheduler.get_schedule(GroupName=spec["group"], Name=row["name"])
            for row in [spec["stop"], *spec["cleanup"]]]
    return controls(spec, spec_pin, rows, int(clock()))


def check_closed(ec2, spec, spec_pin, baseline_pin, clock=time.time):
    """Compare full DescribeSecurityGroupRules rows with the pre-window pin.

    The baseline covers every group in the cleanup list. Schedule removal
    and proof of automatic execution are separate from actual closed state.
    """
    spec = deepcopy(spec)
    need(digest(spec) == spec_pin and ec2.meta.region_name == "us-east-2"
         and len(set(spec["hosts"])) == len(spec["hosts"]) == 5
         and spec["cleanup"] and int(clock()) >= max(
             [spec["stop"]["at"]] + [r["at"] for r in spec["cleanup"]]),
         "wrong provider, scope or cutoff")
    result = ec2.describe_instances(InstanceIds=spec["hosts"])
    hosts = [i for r in result["Reservations"] for i in r["Instances"]]
    need(not result.get("NextToken") and len(hosts) == 5
         and {i["InstanceId"] for i in hosts} == set(spec["hosts"])
         and all(i["State"]["Name"] == "stopped" for i in hosts)
         and all(r["OwnerId"] == spec["account"] for r in result["Reservations"]),
         "five-host shutdown unconfirmed")
    groups = sorted({r["group"] for r in spec["cleanup"]})
    pages = ec2.get_paginator("describe_security_group_rules").paginate(
        Filters=[{"Name": "group-id", "Values": groups}])
    rules = [row for page in pages for row in page["SecurityGroupRules"]]
    ids = {r["SecurityGroupRuleId"] for r in rules}
    need(len(ids) == len(rules) and not ids.intersection(
        r["rule"] for r in spec["cleanup"])
        and all(r["GroupOwnerId"] == spec["account"] and r["GroupId"] in groups
                for r in rules)
        and digest(sorted(rules, key=lambda r: r["SecurityGroupRuleId"])) == baseline_pin,
        "firewall restoration unconfirmed")
    return "five-stopped-and-baseline"


def receiver(funded, scope, scope_pin, origin, approved_from, confirm_window,
             read_gateway_wire, read_independent_observation, clock=time.time):
    """Build receive_edge for run_bound_payment_once.

    Both readers must use authenticated, separately trusted channels.
    First reads only the committed payment slot. Second consumes a fresh
    challenge and returns its own observation, never the first reader's wire.
    The caller supplies the persistent run claim and enforces transport timeouts.
    """
    scope = checked_scope(scope, scope_pin)
    once = iter([True])

    def receive_edge():
        need(next(once, False), "payment read already attempted")
        confirm_window()
        earliest = int(clock())
        need(approved_from <= earliest < scope["stop"], "outside payment window")
        wire = read_gateway_wire(scope["stop"])
        need(type(wire) is bytes and 0 < len(wire) <= funded["head"].round_envelope_budget,
             "invalid gateway slot")
        confirm_window()
        challenge = secrets.token_hex(32)
        earliest = int(clock())
        need(approved_from <= earliest < scope["stop"], "outside observation window")
        observed = deepcopy(read_independent_observation(challenge, scope["stop"]))
        confirm_window()
        need(observed["origin"] == origin, "wrong payment origin")
        candidate_marker(funded, scope, scope_pin, observed, wire, challenge, earliest, int(clock()))
        return dict(wire=wire, observed=observed, challenge=challenge, earliest=earliest)

    return receive_edge

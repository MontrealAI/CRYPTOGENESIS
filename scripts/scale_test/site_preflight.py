"""One authenticated admission and one immutable public draw per TEST slot.

The existing protected process independently authenticates the plan digest,
including verified.deployment_sha256 (approved deployment and exclusive stage
allocation), each host's site_acceptance_sha256 and exclusive_custody_sha256,
and the pilot and trial fingerprints. Never trust a pin supplied by a worker.
The owner-only drops carry commitments, public enrollment and schedules only.
Agreement on a digest cannot establish physical independence or authority.

Read-only pilot feasibility before booking, from the installed TEST environment:
python -I scripts/scale_test/site_preflight.py INTAKE --intake-sha256 PIN
Use the protected intake pin. This neither draws a committee nor starts a worker.
"""
from argparse import ArgumentParser
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys

from cryptogenesis import history, ledger, native_federation as fed, wallet
from qualification import federation_pool as pool, federation_schedule as schedule, rotating_pilot
from qualification.validation_transcendence import quorum_model, require
from qualification.federation_window import common_interval

if __package__:
    from . import federation_capacity as cap
else:
    if __name__ == "__main__":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    import federation_capacity as cap


def digest(value):
    require(type(value) is str and re.fullmatch("[a-f0-9]{64}", value) and value != "0"*64,
            "missing protected receipt commitment")
    return value


def _pilot_topology(plan, rosters):
    """Necessary conditions only. Actual committees may require more survivors."""
    minimum = ledger.VALIDATORS
    quorum = quorum_model(minimum)["quorum"]
    shared = False
    for slot, roster in enumerate(rosters):
        sites = [row["site"] for row in roster.values()]
        require(len(sites) >= minimum, f"domain {slot} lacks a founding committee")
        require(sum(site != plan["outage_site"] for site in sites) >= quorum,
                f"domain {slot} cannot certify during the planned site loss")
        # A disjoint handoff consumes two non-overlapping committees on one
        # chain. The two kinds of independence must hold on that same chain.
        owners = [plan["sites"][site] for site in set(sites)]
        if (len(sites) >= 2 * minimum and len({r["administrator"] for r in owners}) >= 2
                and len({r["operator_group"] for r in owners}) >= 2):
            shared = True
    require(shared, "no shared domain can span a disjoint lifecycle handoff")


def pilot_intake(directory, pin):
    """Check the original signed public intake once. Export no roster or site details."""
    try:
        plan, policies, rosters = rotating_pilot._load(
            Path(directory), digest(pin), int(rotating_pilot.time()), rotating_pilot.StandardCrypto())
    except (OSError, KeyError, TypeError, ValueError, IndexError) as error:
        # Malformed input and OS errors may contain private names or paths.
        raise ValueError("cannot authenticate the current signed TEST intake") from error
    _pilot_topology(plan, rosters)
    return {**rotating_pilot.SCOPE, "intake_sha256": pin, "source": plan["source"], "tree": plan["tree"],
            "domains": len(policies), "intake_signatures_verified": True, "minimum_topology_met": True,
            "scheduled_quorums_verified": False, "rehearsal_completed": False, "launch_authorized": False}


def sites(plan, hosts):
    """Run after cap.evaluate. Bind the assigned host and receipt to every slot."""
    verified = plan["verified"]
    require(verified.get("exclusive_stage") is True and verified.get("deployment_approved") is True,
            "missing approved path or exclusive stage allocation")
    deployment = digest(verified.get("deployment_sha256"))
    n = plan["profile"]["pools"]
    # Capacity arithmetic permits pooled inventory. A live two-site stage
    # needs a different, independently attested reservation for each slot.
    # Physical independence still requires external authentication.
    if n == 2:
        require(len(hosts) == 2 and len({h["host_id"] for h in hosts}) == 2
                and all(len(h["pool_ids"]) == 1 for h in hosts),
                "2x100 requires two distinct reserved hosts")
        require(len({digest(h.get(field)) for h in hosts
                     for field in ("site_acceptance_sha256", "exclusive_custody_sha256")}) == 4,
                "2x100 requires distinct site and custody receipts")
    slots = [None] * n
    require(type(plan["clock_uncertainty_ms"]) is int and plan["clock_uncertainty_ms"] >= 0,
            "missing clock budget")
    for host in hosts:
        site = digest(host.get("site_acceptance_sha256"))
        custody = digest(host.get("exclusive_custody_sha256"))
        reservation = cap.fingerprint(host)
        require(len({deployment, site, custody, reservation}) == 4 and reservation in verified["hosts"],
                "mixed or unverified site receipts")
        for slot in host["pool_ids"]:
            require(type(slot) is int and 0 <= slot < n and slots[slot] is None, "overlapping pool reservation")
            slots[slot] = dict(slot=slot, reservation_sha256=reservation, site_acceptance_sha256=site,
                               exclusive_custody_sha256=custody, measured_at_ms=host["measured_at_ms"],
                               measurement_valid_until_ms=host["measurement_valid_until_ms"])
    require(all(slots), "incomplete site reservations")
    return slots


def fresh(plan, slots, now):
    error = plan["clock_uncertainty_ms"]
    require(type(now) is int and plan["valid_from_ms"] <= now-error <= now+error < plan["expires_ms"]
            and all(r["measured_at_ms"] <= now-error and now+error < r["measurement_valid_until_ms"]
                    for r in slots), "stale host measurement or inactive reservation")


def check_pilot(pilot):
    """Require the rotating_pilot.verify result, even when an older receipt was pinned."""
    try:
        replay = pilot["replay"]
        domains, signed = replay["domains"], replay["signed_observations"]
        slot = pilot["same_chain_lifecycle_slot"]
        checkpoint = pilot["restored_checkpoint"]
        require(pilot["production_authorized"] is False and pilot["scale_authorized"] is False
                and pilot["operator_independence_requires_external_review"] is True
                and len({digest(pilot["intake_sha256"]), digest(pilot["evidence_sha256"]),
                         digest(signed["observations_sha256"])}) == 3
                and len(domains) >= 2 and [d["slot"] for d in domains] == list(range(len(domains)))
                and type(slot) is int and 0 <= slot < len(domains)
                and signed["signed_cuts"] == 3 * len(domains)
                and 0 < signed["common_from_unix"] < signed["common_until_unix"]
                and len({d["terminal"]["chain_id"] for d in domains}) == len(domains)
                and any(d["terminal"]["chain_id"] == checkpoint["chain_id"]
                        and 0 < checkpoint["height"] < d["terminal"]["height"] for d in domains)
                and all(d["window_funded_jobs"] > 0 and d["window_payments"] > 0 for d in domains)
                and domains[slot]["joins"] > 0 and domains[slot]["retirements"] > 0
                and domains[slot]["disjoint_handoffs_spanned_by_settlement"],
                "incomplete independent rotating pilot")
    except (KeyError, TypeError, IndexError, AttributeError):
        require(False, "missing independent rotating pilot evidence")


def schedules(plan, pin, profile, slots, groups, draws):
    """Independently reconstruct the ordered allocation, chain IDs and every duty height."""
    n = profile.pools
    require(len(groups) == len(draws) == len(slots) == n and asdict(profile) == plan["profile"],
            "incomplete group or mixed profile")
    require(all(group["profile"] == plan["profile"] and group["source"] == plan["source"]
                and group["tree"] == plan["tree"]
                and [row["role"] for row in group["members"]] == list(profile.roles(i))
                for i, group in enumerate(groups)), "mixed source or enrollment")
    require(schedule.unique_members(g["members"] for g in groups) == n * profile.members,
            "not enough unique identities")
    registry, bound = fed.partition([g["genesis"] for g in groups], rotating=True)
    opening = 2 * (profile.members - profile.founders)
    heights = [opening + 3, opening + 6, *range(opening + 11, opening + 2*profile.epochs + 7, 2)]
    rows = []
    for i, draw in enumerate(draws):
        chain = pool.c.StandardNativeLedger(bound[i])
        rotations = draw["rotations"]
        fresh(plan, slots, draw["generated_at_ms"])
        require(chain.chain_id == draw["chain_id"] and slots[i]["slot"] == i
                and schedule.check_draw(profile, i, draw) == (profile.members, True)
                and [r["height"] for r in rotations] == heights
                and 2 * sum(len(r["outgoing"]) for r in rotations[2:]) == profile.count,
                "substituted chain, shortened schedule or incomplete coverage")
        for r in rotations:
            history._commitment(r["tip"], "scheduled TEST checkpoint")
        rows.append(dict(slot=i, allocation_sha256=cap.fingerprint(slots[i]), chain_id=chain.chain_id,
                         members_sha256=cap.fingerprint(groups[i]["members"]), draw_sha256=cap.fingerprint(draw)))
    require(len({r["chain_id"] for r in rows}) == n, "duplicate domain")
    return dict(admission_sha256=digest(pin), run_id=plan["run_id"], registry=registry, pools=rows)


def agreement(manifest, confirmations):
    expected = cap.fingerprint(manifest)
    require(confirmations == [dict(slot=i, manifest_sha256=expected) for i in range(len(manifest["pools"]))],
            "missing or inconsistent all-pool schedule confirmation")


class SiteExchange(pool.Exchange):
    """Wrap the installed exchange without changing the qualifying runtime or its wheel."""

    def __init__(self, transport, plan, pin, profile, slots, slot, archive):
        fresh(plan, slots, pool.now())
        self.plan, self.pin, self.slots, self.archive = plan, digest(pin), slots, archive
        super().__init__(transport, plan["run_id"], slot, profile, plan["expires_ms"], plan["clock_uncertainty_ms"])

    def barrier(self, name, record):
        if name not in ("enroll.json", "schedule.json"):
            return super().barrier(name, record)
        def envelope(i, value):
            return dict(slot=i, admission_sha256=self.pin, allocation_sha256=cap.fingerprint(self.slots[i]),
                        value=value)
        packets = super().barrier(name, envelope(self.slot, record))
        require(len(packets) == self.profile.pools and packets[self.slot] == envelope(self.slot, record)
                and all(p == envelope(i, p["value"]) for i, p in enumerate(packets)),
                "mixed site, admission or slot")
        values = [p["value"] for p in packets]
        if name == "enroll.json":
            self.groups = values
        else:
            manifest = schedules(self.plan, self.pin, self.profile, self.slots, self.groups, values)
            current = pool.now()
            fresh(self.plan, self.slots, current)
            require(all(d["generated_at_ms"] <= current + 2*self.plan["clock_uncertainty_ms"] for d in values),
                    "forecast timestamp is in the future")
            confirmations = super().barrier("confirmed.json", dict(slot=self.slot,
                                                                   manifest_sha256=cap.fingerprint(manifest)))
            agreement(manifest, confirmations)
            instant = pool.now()
            fresh(self.plan, self.slots, instant)
            wallet.write_json(self.archive / "site-ready.json",
                              dict(manifest=manifest, confirmations=confirmations, verified_at_ms=instant))
        return values


def certified_group(path, plan, profile, slot):
    """Rebuild the preflight membership from the already authenticated opening blocks."""
    genesis = wallet.read_json(path / "genesis.json")
    genesis.pop(fed.FIELD)
    policies = dict(genesis["validators"])
    evidence = dict(genesis["validator_roster_policy"]["operator_evidence"])
    records = {name: {"operator": value}
               for name, value in genesis["validator_committee_handoff"]["founding_operators"].items()}
    for height in range(2, 2 * (profile.members - profile.founders) + 1, 2):
        directory = path / "seals" / f"{height:08d}"
        anchor = wallet.read_json(directory / "manifest.json")["anchor"]
        block = pool.c.proof_components.load(directory, "seal", anchor)["seal"]["native_block"]
        change = block["body"]["transactions"][0]["body"]["payload"]["change"]
        role = change["role"]
        require(role not in policies and change["kind"] == pool.c.registry_governance.REGISTER,
                "unexpected opening registration")
        policies[role], records[role], evidence[role] = change["signing_policy"], change, change["operator_evidence"]
    members = schedule.membership(profile.roles(slot), policies, records, evidence)
    return dict(genesis=genesis, members=members, source=plan["source"], tree=plan["tree"], profile=plan["profile"])


def capture(paths, reports, plan, pin, profile, slots):
    groups = [certified_group(p, plan, profile, i) for i, p in enumerate(paths)]
    draws = [wallet.read_json(p / "rotation-preflight.json") for p in paths]
    manifest = schedules(plan, pin, profile, slots, groups, draws)
    for i, path in enumerate(paths):
        ready = wallet.read_json(path / "site-ready.json")
        when = ready["verified_at_ms"]
        fresh(plan, slots, when)
        require(ready["manifest"] == manifest and draws[i]["generated_at_ms"] <= when <= reports[i]["link_down_ms"]
                and all(d["generated_at_ms"] <= when + 2*plan["clock_uncertainty_ms"] for d in draws),
                "captured admission differs from the certified run")
        agreement(manifest, ready["confirmations"])
    return cap.fingerprint(manifest)


def isolation(capture, reports, paths, margin):
    """Bound actual isolation by the independent witness, not just worker clocks.

    The signed capture digest covers the protected observer's loss and return
    timestamps and the separately retained link event receipt. Return only
    the common interval. A file barrier by itself is insufficient.
    """
    loss = capture.get("link_event")
    require(isinstance(loss, dict), "missing independent link event")
    digest(loss.get("receipt_sha256"))
    down, up = loss.get("lost_ms"), loss.get("restored_ms")
    require(type(margin) is int and margin >= 0 and type(down) is int and type(up) is int
            and 0 < down + margin < up - margin, "invalid witnessed outage")
    intervals = []
    for report, path in zip(reports, paths, strict=True):
        duty = wallet.read_json(path / "duty-coverage.json")
        opening, end = report["opening"]["height"], report["isolated"]["height"]
        with (path / "local-runtime-samples.jsonl").open() as stream:
            rows = [json.loads(line) for line in stream]
        # The first isolated reservation precedes the handoff. The first
        # reconnect operation must wait for the externally observed return.
        first, last, after = rows[opening], rows[end-1], rows[end]
        require(first["height"] == opening+1 and last["height"] == end and after["height"] == end+1
                and first["observed_at_ms"] - first["submission_to_retention_ms"] >= down + 2*margin
                and last["observed_at_ms"] <= up - 2*margin
                and after["observed_at_ms"] - after["submission_to_retention_ms"] >= up + 2*margin,
                "uncertain outage, early settlement or incomplete isolation")
        intervals.append(dict(link_down_ms=max(down, report["link_down_ms"]),
                              link_up_ms=min(up, report["link_up_ms"]),
                              duty_start_ms=duty["start_utc_ms"], duty_end_ms=duty["end_utc_ms"]))
        stable = rows[opening-1:end+1]
        roles = {role: r["pid"] for role, r in stable[0]["runtimes"].items()}
        require(sorted(roles) == duty["common_synchronized"]
                and all({k: v["pid"] for k, v in row["runtimes"].items()} == roles for row in stable),
                "operator wave changed before reconnection")
    return common_interval(intervals, margin)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("intake", type=Path)
    parser.add_argument("--intake-sha256", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(pilot_intake(args.intake, args.intake_sha256), sort_keys=True))
    except ValueError as error:
        parser.exit(2, f"HOLD: {error}\n")

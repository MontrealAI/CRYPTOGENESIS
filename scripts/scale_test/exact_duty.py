"""Exact-v2 TEST reader derived from the independent duty companion at
a27cf38fe84f38bd575a17265db627fbb6928597, research/duty184/duty_account.py.
Consume only freshly verified native seals, signed outbox and clean replay.
No dispatch or independent-site credit.
"""
from collections import Counter
import gzip
from hashlib import sha256
import json
from qualification.committee_evidence import DIGEST

from exact_ladder import geometry, require as need, validate
from ladder_index import digest

FAMILIES = {"ml-dsa-65", "slh-dsa-sha2-128f"}


def positive(x):
    return type(x) is int and x > 0


def unique(pairs):
    out = dict(pairs)
    need(len(out) == len(pairs), "duplicate key")
    return out


def parse(data):
    return json.loads(data, object_pairs_hook=unique, parse_constant=reject_constant)


def reject_constant(token):
    raise ValueError(f"non-finite number {token}")


def read(path):
    return parse(path.read_bytes())


def fp(obj):
    return sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()).hexdigest()


def schedule(plan, stage):
    """Only outgoing seats can earn credit. Do not count the terminal incoming set."""
    n, epochs = stage["operators"], stage["epochs"]
    need(stage == geometry(n) and plan["scope"] ==
         "disposable TEST proposal forecast only, no votes or certificates"
         and positive(plan["generated_at_ms"]), "unregistered draw")
    roles = sorted(f"seat-{i}" for i in range(n))
    start, end = stage["first"] - 1, stage["last"]
    rotations = plan["rotations"]
    need(plan["eligible"] == roles and plan["missing"] == [] and plan["last_epoch"] == epochs
         and plan["disjoint_required"] is True and plan["disjoint"] is True
         and len(rotations) == epochs, "incomplete forecast")
    old = sorted(f"seat-{i}" for i in range(stage["founding"]))
    assignments = Counter()
    roster = set(roles)
    for i, (row, seats) in enumerate(zip(rotations, stage["election_sizes"], strict=True), 1):
        new = row["incoming"]
        h = stage["handoff"] - 3 if i == 1 else stage["handoff"] if i == 2 else start + 2*(i-2)
        need(row["height"] == h and positive(row["epoch"]) and row["epoch"] == i
             and row["outgoing"] == old and len(new) == seats
             and DIGEST.fullmatch(row["tip"])
             and sorted(set(new)) == new and set(new) <= roster, f"draw {i} differs")
        if i == 2:
            need(set(new).isdisjoint(old), "not disjoint")
        if i > 2:
            assignments.update(old * 2)
        old = new
    need(sorted(assignments) == roles and sum(assignments.values()) == stage["duties"],
         "not every eligible identity scheduled")
    return start, end, roles, assignments


def require_draw(native, stage, pin):
    path = native / "rotation-preflight.json"
    need(digest(path) == pin, "wrong or absent pre-worker draw pin")
    plan = read(path)
    return plan, schedule(plan, stage)


def coherent_roles(block, before, after, transition, height, chain):
    """Votes use the parent committee even at an election boundary."""
    old, new = before["committee_roles"], after["committee_roles"]
    q = 2 * len(old) // 3 + 1
    head = after["head"]
    need(block["height"] == transition["height"] == head["height"] == height
         and block["outgoing"] == old and block["resulting"] == new
         and block["election_epoch"] == after["selection_epoch"]
         and before["quorum"] == q and head["chain_id"] == chain
         and block["checkpoint"] == dict(height=height, tip=head["block_id"],
                                         state_root=head["state_root"], chain_id=chain),
         f"reconciled checkpoint or quorum differs at {height}")
    for field in ("prevote_signers", "precommit_signers", "application_signers"):
        signers = block[field]
        need(signers == sorted(set(signers)) and len(signers) >= q
             and set(signers).issubset(old), f"{field} at {height}")
    included = transition["included_duties"]
    phases = {"prevote": "prevote_signers", "precommit": "precommit_signers",
              "application_certificate": "application_signers"}
    for phase, field in phases.items():
        need(sorted(x["validator"] for x in included if phase in x["proof_sha256"]) == block[field],
             f"{phase} receipt at {height}")
    need(len(set(x["validator"] for x in included)) == len(included)
         and all(x["proof_sha256"] and set(x["proof_sha256"]) <= phases.keys() and x["height"] == height and x["parent"] == before["head"]["block_id"]
                 and x["block_id"] == head["block_id"] and x["chain_id"] == chain
                 and x["committee_epoch"] == before["selection_epoch"]
                 and set(x["credentials"]) == FAMILIES for x in included), f"certificate at {height}")


def workers(row, b, roles, original):
    nodes = row["runtimes"]
    current = {r: x["pid"] for r, x in nodes.items()}
    need(sorted(current) == roles and len(set(current.values())) == len(roles)
         and all(positive(x) for x in current.values()) and (original is None or current == original),
         "missing, duplicated or substituted worker")
    for r, x in nodes.items():
        need(x["height"] == row["height"] and x["tip"] == row["tip"]
             and x["active"] is (r in b["resulting"]), "wrong head or committee activity")
    return current


def vote_set(votes, b, before):
    certified = set(b["application_signers"])
    outbox = votes["performed_outbox"]
    need(votes["height"] == b["height"] and votes["parent"] == before["head"]["block_id"]
         and votes["proposal"] == b["checkpoint"]["tip"] and votes["scheduled"] == b["outgoing"]
         and votes["included"] == b["application_signers"] and votes["without_matching_application_duty"] == []
         and all(set(pair) == FAMILIES for pair in outbox.values())
         and certified.union(outbox) == set(b["outgoing"]), f"duty mismatch at {b['height']}")
    return certified, set(outbox) - certified


def simultaneous(frames, pids, start, end, cost):
    initial = None
    count = 0
    first = last = largest_gap = 0
    for frame in frames:
        clock = frame["observed_at_ms"]
        if not start <= clock <= end:
            continue
        proc = {p["pid"]: p for p in frame["processes"]}
        need(len(proc) == len(frame["processes"]) and set(pids.values()) < proc.keys(),
             "incomplete simultaneous sample")
        ticks = {role: proc[pid]["start_ticks"] for role, pid in pids.items()}
        need(all(positive(t) for t in ticks.values()) and (initial is None or ticks == initial)
             and clock > last, "worker generation or clock changed")
        if not count:
            initial, first = ticks, clock
        else:
            largest_gap = max(largest_gap, clock - last)
        last = clock
        count += 1
    need(count >= 2 and count == cost["samples"] and cost["first_ms"] == first and cost["last_ms"] == last
         and cost["operators"]["processes"] == len(pids), "duty profile disagrees")
    return dict(simultaneous_samples=count, first_lag_ms=first-start, last_lag_ms=end-last,
                maximum_sample_gap_ms=largest_gap, process_map_sha256=fp([[r, pids[r], initial[r]]
                                                                       for r in sorted(pids)]))


def account(stage, host, plan_pin, draw_pin, report, receipt, replay):
    """Check the v2 host plan, then independently measure the signed work by role."""
    native = stage / "native"
    n = host["stage"]["operators"]
    source, tree = report["source"], report["tree"]
    validate(host, n, source, tree)
    need(digest(stage / "stage-plan.json") == plan_pin, "host changed")
    plan, (start, end, roles, assigned) = require_draw(native, host["stage"], draw_pin)
    chain = plan["chain_id"]
    epochs = host["stage"]["epochs"]
    audit, window = receipt["duty_audit"], receipt["duty_window"]
    binding = receipt["campaign_export"]
    need(receipt["gate_pass"] is True and all(v is True for v in receipt["checks"].values())
         and binding["diagnostic"] is False and binding["envelope"] == fp(host)
         and binding["schedule"] == fp(plan) and binding["roster"] == fp(roles)
         and binding["report_sha256"] == digest(stage / "campaign-stdout.json")
         and chain == report["checkpoint"]["chain_id"], "wrong stage or binding")
    t0, t1 = window["start_utc_ms"], window["end_utc_ms"]
    need(plan["generated_at_ms"] <= t0 < t1 and window["start_after_height"] == start and window["end_height"] == end
         and window["selection_epoch_limit"] == window["last_selection_epoch"] == epochs
         and audit["handoff"] == {"height": start - 3, "disjoint": True} and audit["queued_17_test"] == [start - 2]
         and audit["verified_elections"] == plan["rotations"] and window["common_synchronized"] == roles
         and window["without_verified_duty"] == [] and audit["observed_heights"] == list(range(start+1, end+1))
         and audit["certified_duty_heights"] == end-start and report["checkpoint"] == audit["checkpoint"]
         and len(report["blocks"]) == end+3 and report["checkpoint"] == report["blocks"][-1]["checkpoint"],
         "wrong chain, replay, or duty window")
    heights = {f"{h:08}.json" for h in range(start+1, end+1)}
    need({x.name for x in (native / "duties").iterdir()} == heights, "duty file coverage")
    performed, included, extra = Counter(), Counter(), Counter()
    before = replay["opening"]
    pids = None
    last = plan["generated_at_ms"]
    elections = []
    with (native / "local-runtime-samples.jsonl").open("rb") as stream:
        data = zip(report["blocks"], replay["transitions"], map(parse, stream), strict=True)
        for h, (b, tx, row) in enumerate(data, 1):
            after = tx["after"]
            coherent_roles(b, before, after, tx, h, chain)
            need(b["height"] == row["height"] and b["checkpoint"]["tip"] == row["tip"]
                 and b["operation"] == row["operation"] and
                 b["submission_to_retention_ms"] == row["submission_to_retention_ms"]
                 and row["observed_at_ms"] >= last, f"runtime sample {h}")
            last = row["observed_at_ms"]
            if after["selection_epoch"] != before["selection_epoch"]:
                elections.append(dict(epoch=after["selection_epoch"], height=h, tip=row["tip"],
                                      outgoing=b["outgoing"], incoming=b["resulting"]))
            if start < h <= end:
                need(t0 <= last <= t1 and b["eligible"] == n, "clock or eligible population drift")
                pids = workers(row, b, roles, pids)
                v = read(native / "duties" / f"{h:08}.json")
                signed, outside = vote_set(v, b, before)
                included.update(signed)
                extra.update(outside)
                performed.update(signed | outside)
            need(sum(after["balances"].values()) == report["test_supply"] == replay["test_supply"] == 1000
                 and after["escrow"] == 0, f"supply at {h}")
            before = after
    need(elections == plan["rotations"] and performed == assigned and performed == included + extra,
         "scheduled, certified and signed work differs")
    ids = dict(scheduled=roles, performed=sorted(performed), certificate_included=sorted(included))
    counts = dict(scheduled_duties=sum(assigned.values()), performed_duties=sum(performed.values()),
                  certificate_included_duties=sum(included.values()), without_matching_application_duty=0)
    need(ids == audit["duty_identities"] and all(window[k] == v for k, v in ids.items())
         and counts == audit["counts"], "identity summary differs")
    retired, rotated = report["permanently_exited"], report["rotated_active_role"]
    paid = report["retirement_retained_paid_reward"]
    actions = replay["transitions"]
    cold = read(native / "cold-proof-recovery.json")
    restored = read(native / "keyless-reconstruction.json")
    parked = read(native / "parked-restart.json")
    need(cold["checkpoint"] == report["blocks"][start-1]["checkpoint"] and cold["corrupt_proof_refused"] is True
         and cold["refetched_seals"] == 2 and 0 <= cold["recovery_ms"] <= 30000
         and parked["height"] == parked["indexed_verified"] == end and parked["tip"] == elections[-1]["tip"]
         and parked["role"] == retired and parked["signing_keys_loaded"] is False and parked["unchanged_journals"] > 0
         and audit["exit_events"] == [[end+1, retired]] and audit["key_events"] == [[end+2, rotated]]
         and retired not in elections[-1]["incoming"] and rotated in elections[-1]["incoming"]
         and audit["successor_signed"] == {rotated: True} and rotated in report["blocks"][-1]["application_signers"]
         and actions[start-3]["balance_changes"]["bob"] == 17 and positive(paid)
         and all(tx["after"]["balances"]["payee-"+retired] == paid for tx in actions[-4:])
         and all(b["eligible"] == n-1 for b in report["blocks"][-3:])
         and restored["checkpoint"] == report["checkpoint"] and restored["native_signer"] is False
         and before["head"] == replay["terminal"] and before["balances"]["alice"] == 633
         and before["balances"]["bob"] == 67 and before["balances"]["fees"] == 0, "terminal lifecycle")
    with gzip.open(stage / "profile-samples.jsonl.gz", "rb") as frames:
        timing = simultaneous(map(parse, frames), pids, t0, t1, receipt["metrics"]["duty_resource_cost"])
    table = [[r, assigned[r], performed[r], included[r], extra[r]] for r in roles]
    return dict(scope="single-host TEST duty accounting only", admission_authorized=False,
                stage_credit_granted=False, source=source, tree=tree, plan_sha256=plan_pin,
                draw_sha256=draw_pin, report_sha256=binding["report_sha256"],
                receipt_sha256=digest(native / "verified-local-stage.json"),
                terminal_height=end+3, checkpoint_sha256=fp(report["checkpoint"]),
                first_height=start+1, last_height=end, epochs=epochs, concurrent_workers=len(pids),
                scheduled=len(assigned), performed=len(performed), certificate_included=len(included),
                **counts, missed=sum((assigned - performed).values()), verified_outside_certificate=sum(extra.values()),
                exclusively_outside_certificate=sorted(set(performed)-set(included)),
                duty_range=[min(performed.values()), max(performed.values())], **timing,
                columns=["role","scheduled","performed","included","outbox_only"], roles=table,
                roles_sha256=fp(table))


def require_account(result, host, receipt, plan_pin, draw_pin):
    """Refuse a prior-stage substitution before its measurements size the next host."""
    stage = host["stage"]
    n, audit = stage["operators"], receipt["duty_audit"]
    ids, counts = audit["duty_identities"], audit["counts"]
    table = result["roles"]
    expected = Counter()
    for row in audit["verified_elections"][2:]:
        expected.update(row["outgoing"] * 2)
    need(result["source"] == host["source"] and result["tree"] == host["tree"]
         and result["draw_sha256"] == draw_pin and result["plan_sha256"] == plan_pin
         and result["report_sha256"] == receipt["campaign_export"]["report_sha256"]
         and result["checkpoint_sha256"] == fp(audit["checkpoint"])
         and result["terminal_height"] == stage["terminal"] and result["epochs"] == stage["epochs"]
         and result["first_height"] == stage["first"] and result["last_height"] == stage["last"]
         and result["scheduled"] == result["performed"] == result["concurrent_workers"] == n
         and result["scheduled_duties"] == result["performed_duties"] == stage["duties"]
         and result["missed"] == result["without_matching_application_duty"] == 0
         and result["certificate_included"] == len(ids["certificate_included"])
         and all(result[k] == v for k, v in counts.items())
         and result["simultaneous_samples"] == receipt["metrics"]["duty_resource_cost"]["samples"]
         and result["receipt_sha256"] and result["roles_sha256"] == fp(table)
         and [row[0] for row in table] == ids["scheduled"] == ids["performed"] == sorted(expected)
         and [row[0] for row in table if row[3]] == ids["certificate_included"]
         and sum(row[3] for row in table) == counts["certificate_included_duties"]
         and sum(row[4] for row in table) == result["verified_outside_certificate"]
         and result["admission_authorized"] is False and result["stage_credit_granted"] is False,
         "inconsistent independent account")
    for role, scheduled, performed, included, outside in table:
        need(all(type(x) is int and x >= 0 for x in (scheduled, performed, included, outside))
             and expected[role] == scheduled == performed == included + outside, "per-seat duty mismatch")

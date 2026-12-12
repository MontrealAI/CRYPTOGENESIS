"""C1 input preparation, resource diagnosis and payout readback for #184.

No operator starts here. The measurement reader, TEST storage exercise and
schedule commitments have no live, ranking or second-level authority.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from cryptogenesis import codec, linked_federation as linked, native_federation as fed, state_pages
from qualification import federation_schedule
from qualification.validation_transcendence import require
from sovereign_compute import native, native_jobs

HERE = Path(__file__).resolve().parent
C1 = HERE.parents[1] / "research" / "workload184"
INPUTS = {
    "scorecard.py": "fa0277bb0a298c868aeaf0dc7b50730c401478c72a249e92e0dba23c7bc03b1d",
    "plan.py": "01a584cd8b0018124da7d9e9b6f15295ad052b0df03a935abceffec91aefde7d",
    "evidence/scorecard.json": "74f8a7803a048ccb87b0e4fac05da1abc7f705af6cd5038a458c09c3ab996286",
}
for name, pin in INPUTS.items():
    require(sha256((C1 / name).read_bytes()).hexdigest() == pin, "changed C1 input " + name)
sys.path[:0] = [str(HERE), str(C1)]
import useful_pool_audit as historical
import scorecard
import plan

ROOT = HERE / "receipts" / "useful-work"
INVENTORY = "07724f316cc53cb49c18f5a5f8ce709477bd081201c417f2b8b2cd91f2f2a13c"
WARM = 120
COUNT = scorecard.COUNT
S = scorecard.NS
ORDERS = ((2, 3, 4), (3, 4, 2), (4, 2, 3))
PINS = json.loads((C1 / "evidence/scorecard.json").read_bytes())["schedule_pins"]


def diagnose(pools, root=ROOT):
    """Separate event CPU from wall-time queue and certification measurements."""
    raw = (root / "inventory.json").read_bytes()
    require(sha256(raw).hexdigest() == INVENTORY, "wrong historical inventory")
    inventory = json.loads(raw)
    name = f"case-{pools}"
    case = root / name
    terminal = inventory["files"][name + "/receipt.json"]
    r = historical.audit(case, terminal, inventory["wheel"])
    setup = json.loads((case / "opening.json").read_bytes())["cpu_ns"]
    windows = []
    for i, row in enumerate(r["windows"]):
        raw = (case / f"window-{i}.json").read_bytes()
        require(sha256(raw).hexdigest() == inventory["files"][name + f"/window-{i}.json"], "window mismatch")
        events = json.loads(raw)["events"]
        cpu = Counter()
        cert = Counter()
        waits = []
        for e in events:
            cpu[e["kind"]] += e["cpu_ns"]
            cert[e["kind"]] += sum(e["finality"])
            waits.append(dict(kind=e["kind"], due_ns=e["due"], queue_ns=e["begin"]-e["due"],
                              service_ns=e["end"]-e["begin"], end_ns=e["end"]))
        span = row["span_ns"]
        excess = max(0, row["cpu_ns"]-span)
        windows.append(dict(**row, cpu_excess_ns=excess, event_cpu_ns=cpu,
                            residual_cpu_ns=row["cpu_ns"]-sum(cpu.values()), block_wall_ns=cert,
                            job_only_cpu_cut_bps_if_others_fixed=(excess*10000+cpu["job"]-1)//cpu["job"],
                            max_queue_ns=max(w["queue_ns"] for w in waits),
                            last_cross=max((w for w in waits if w["kind"] == "cross"), key=lambda w: w["end_ns"]),
                            drain=[w for w in waits if w["end_ns"] > span], pending_after_drain=0))
    return dict(receipt_sha256=terminal, opening_cpu_ns=setup, service_cpu_ns=r["measured_cpu_ns"],
                remainder_cpu_ns=r["total_cpu_ns"]-setup-r["measured_cpu_ns"],
                total_cpu_ns=r["total_cpu_ns"], recovery_ns=r["recovery_ns"], windows=windows,
                on_time=sum(sum(w["on_time"].values()) for w in windows), cross_jobs=0, live_credit=0)


def offers(pools, work, level, repeat):
    """Reproduce the registered trace exactly. Warmups use a distinct ID namespace."""
    key = f"{pools}/{work}/{level}/{repeat}"
    require(key in PINS, "unregistered case")
    rows = list(scorecard.offers(pools, work, level, repeat))
    require(scorecard.checksum(rows) == PINS[key], "registered schedule differs")
    warm = [dict(e, id=scorecard.checksum(["184-C1/warmup", e["id"]])) for e in rows[:WARM]]
    require(len({e["id"] for e in warm+rows}) == WARM+COUNT, "reused work ID")
    for group in (warm, rows):
        counts = Counter((e["src"], e["route"]) for e in group)
        require(counts == {(i, route): len(group)//(2*pools) for i in range(pools)
                           for route in ("local", "cross")}, "unbalanced trace")
    return warm, rows


def delivery(offer):
    """Same W1 sort commitment on both routes. plan.deliver rechecks the actual work after funding."""
    name = offer["id"]
    require(offer["amount"] == 20, "expected a C1 Job")
    spec = codec.digest("w1-sort-ascending", [name, 20])
    ordered = sorted(int(spec[i:i+4], 16) for i in range(0, 96, 4))
    evidence = codec.digest("w1-delivery", [spec, ordered])
    return dict(id=name, spec=spec, evidence=evidence, verdict=codec.digest("w1-accepted", [name, evidence, True]))


def commission(e, peer_genesis=None, *, expires):
    """Provide unsigned terms to the sponsor. No agent or scheduling authority can commit them."""
    terms = dict(job=e["id"], spec=delivery(e)["spec"], amount=e["amount"],
                 worker="bob", reviewer="inspector", arbiter="arbiter", expires=expires)
    if e["route"] == "cross":
        require(peer_genesis is not None and peer_genesis[fed.FIELD]["member"]["leaf"]["slot"] == e["dst"],
                "missing matched destination")
        terms["route"] = dict(to=e["dst"], payee=linked.payee(peer_genesis, terms["worker"]))
    return terms


def budget(pools):
    """Fresh repeat, same 120,000 TEST partition. Reserve two extra Job slots for controls.

    Budget every worker and reviewer charge up front, even without payout reuse.
    Each workload starts with the same allocation. Do not concatenate repeats.
    """
    require(pools in scorecard.SHAPES, "unknown shape")
    count = (COUNT+WARM)//pools
    slots = count+2
    balances = dict(bob=6*slots, inspector=3*slots, arbiter=30)
    balances["alice"] = historical.run.TOTAL//pools - sum(balances.values())
    # Local payment includes fee 60. Cross reservations lock 1. Allow 4 rotation transfers
    # plus the 17+3 opening reservation independently of incoming funds or cancellations.
    opening = 4*(12+60)+20
    require(balances["alice"] >= opening + max(slots*26, count//2*(61+1)), "insufficient sponsor budget")
    compute = dict(profile=native.BATCH_PROFILE, base_fee=3, fuel_price=1,
                   batch=dict(actions=2, bytes=262144, fuel=1000, collect_ms=0),
                   storage=dict(pages=80, reserved_bytes=1280*state_pages.RECORD_RESERVES["jobs"]))
    native.validate_config(compute)
    return dict(jobs_per_pool=count, reserved_slots=slots, balances=balances, native_compute=compute)


def configure(raw, pools):
    """Prepare an unbound disposable TEST fixture with the existing four role policies."""
    allocation = budget(pools)
    require(raw.get("native_asset") == {"symbol": "TEST", "decimals": 0} and fed.FIELD not in raw
            and "financial_authority" not in raw and raw["native_fees"]["transfer"] == 60
            and raw["native_compute"] == dict(profile=native.PROFILE, base_fee=3, fuel_price=1),
            "only the unbound legacy TEST fixture is eligible")
    accounts = raw["accounts"]
    roles = allocation["balances"]
    require(roles.keys() <= accounts.keys() and sum(a["balance"] for a in accounts.values())*pools
            == historical.run.TOTAL and not any(a["balance"] for k,a in accounts.items() if k not in roles),
            "unexpected allocation or pre-existing obligations")
    updated = {**accounts, **{k: dict(accounts[k], balance=v) for k,v in roles.items()}}
    return dict(raw, accounts=updated, native_compute=allocation["native_compute"],
                **{linked.FIELD: linked.PROFILE})


def storage_check(pools):
    """Unsigned worst-case open-row storage only. No signing, delivery, or settlement credit."""
    limits = budget(pools)
    state = {"accounts": {k: dict(balance=v) for k,v in limits["balances"].items()}}
    native.initialize(state, limits["native_compute"])
    for i in range(limits["reserved_slots"]):
        row = dict(id=scorecard.checksum(["storage-only", i]), amount=20, route="local")
        native_jobs.apply(state, "alice", "job_commission", commission(row, expires=10000), i+1, None)
    native_jobs.validate_snapshot(state["compute"]["jobs"], state["accounts"])
    manifest = state_pages.index(state)
    pages = dict(zip(manifest["pages"], state_pages.contents(state), strict=True))
    require(state_pages.restore(manifest, pages.__getitem__) == state and
            native.locked_supply(state) == 20*limits["reserved_slots"] and
            sum(a["balance"] for a in state["accounts"].values()) + native.locked_supply(state)
            == historical.run.TOTAL//pools, "sizing round-trip failed")
    return dict(**limits, unsigned_root=state_pages.root(manifest), restored_open_rows=len(state["compute"]["jobs"]),
                legacy_slots=native_jobs.MAX_JOBS, legacy_review_budget=30//3, certified_outcomes=0)


def verify_payouts(chains, registry, expected):
    """After independent keyless replay, check Jobs against actual chain state, never event flags."""
    totals = fed.reconcile(chains, registry)
    require(totals["supply"] == historical.run.TOTAL == totals["spendable"]
            and not totals["in_transit"] and not totals["application_escrow"], "unclosed obligations")
    sources = {fed.slot(c): c for c in chains}
    seen = set()
    for chain in chains:
        linked.check_routes(chain, chain._state)
    for e in expected:
        name = e["id"]
        require(name not in seen, "duplicate payout")
        seen.add(name)
        origin, target = sources[e["src"]], sources[e["dst"]]
        row = origin._state["compute"]["jobs"][name]
        work = delivery(e)
        plan.deliver(work)
        require(row["sponsor"] == "alice" and row["worker"] == "bob" and row["reviewer"] == "inspector"
                and row["status"] == "settled" and row["escrow"] == 0 and row["amount"] == e["amount"]
                and all(row[k] == work[k] for k in ("spec", "evidence", "verdict")), "different funded work")
        if e["route"] == "cross":
            route = row.get("route")
            require(route and route["to"] == e["dst"] and route["payee"] == linked.payee(target._genesis, "bob"),
                    "missing remote Job obligation")
            receipt = target._state[fed.FIELD]["incoming"][route["entitlement"]]
            require(receipt["status"] == "claimed" and receipt["funding"] == route["funding"]
                    and receipt["job"] == name and receipt["recipient"] == "bob"
                    and receipt["amount"] == e["amount"], "different remote payout")
        else:
            require(origin is target and "route" not in row, "not a local Job")
    return len(seen)


def schedules():
    result = {}
    for w in scorecard.LEVELS:
        for level in scorecard.LEVELS[w]:
            for repeat, order in enumerate(ORDERS, 1):
                for pools in order:
                    warm, rows = offers(pools, w, level, repeat)
                    key = f"{pools}/{w}/{level}/{repeat}"
                    result[key] = dict(measured_sha256=PINS[key], warmup_sha256=scorecard.checksum(warm),
                                       span_ns=rows[1]["due_ns"]*COUNT, position=order.index(pools)+1,
                                       conditional=level == "double")
    require(result.keys() == PINS.keys(), "schedule coverage mismatch")
    return result


def report():
    return dict(scope="Pinned offline diagnosis, prospective inputs and unsigned storage only",
                decision="HOLD", independent_pilot="missing", live_credit=0, dispatch=False, ranking=None,
                independent=scorecard.ranking([], set()), schedule=schedules(), inputs=INPUTS,
                registered=7654119737, prior_inventory_sha256=INVENTORY, warmup_excluded=WARM, offered=COUNT,
                cases={p: dict(diagnostic=diagnose(p), sizing=storage_check(p),
                               pools_in_schedule_ladder=p in federation_schedule.LADDER)
                       for p in scorecard.SHAPES})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--trace", help="emit registered offers, e.g. 2/job/base/1")
    args = cli.parse_args()
    if args.trace:
        if args.trace not in PINS:
            cli.error("unknown C1 trace")
        n, workload, level, rep = args.trace.split("/")
        warmup, timed = offers(int(n), workload, level, int(rep))
        output = dict(warmup=warmup, measured=timed, drain_before_measurement=True, dispatch=False)
    else:
        output = report()
    print(json.dumps(output, sort_keys=True, indent=2))

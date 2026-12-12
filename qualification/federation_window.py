"""Independent keyless TEST replay. Count validated application signatures only.

The public process and clock observations require an independent capture pin.
A public transcript by itself never establishes physical site independence.
"""
import json
from math import ceil

from cryptogenesis import ledger, wallet, native_federation as fed, validator_registry_governance as registry
from cryptogenesis.genesis_ceremony import verify_native_consents
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from . import committee_rotation_campaign as c, federation_rehearsal as rehearsal
from .validator_certificate_duties import WitnessFiles, read_archive
from .federation_schedule import check_draw, outputs
from .validation_transcendence import require


def common_interval(reports, margin):
    """Exclude uncertain clock edges. Require the *entire* duty window inside the common outage."""
    require(type(margin) is int and margin >= 0 and reports, "a measured clock uncertainty is required")
    start = max(r["link_down_ms"] for r in reports) + margin
    end = min(r["link_up_ms"] for r in reports) - margin
    require(start < end and all(start <= r["duty_start_ms"] - margin < r["duty_end_ms"] + margin <= end
                                and r["duty_start_ms"] < r["duty_end_ms"] for r in reports),
            "no complete common duty window during the link outage")
    return [start, end]


def unique_rows(owners, chain, operators):
    rows = chain._state[registry.FIELD]
    require(set(rows) == set(operators), "incomplete enrollment")
    for role, row in rows.items():
        require(not row["exited"] and len(set(row["key_fingerprints"])) == 2, "invalid operator enrollment")
        for value in (operators[role], row["transport"], *row["key_fingerprints"]):
            require(value and value not in owners, "cross-pool identity or credential reuse")
            owners.add(value)


def verify_votes(parent, seal, row):
    block = seal["native_block"]
    proposal = ledger.block_id(block["body"])
    assigned = set(parent._state["validators"])
    included = set(block["certificate"])
    require(row["height"] == parent.height + 1 and row["parent"] == parent.tip and row["proposal"] == proposal
            and row["scheduled"] == sorted(assigned) and row["included"] == sorted(included)
            and not row["without_matching_application_duty"], "duty record differs from certified parent")
    performers = set(included)
    for role, signatures in row["performed_outbox"].items():
        require(role in assigned, "non-member vote")
        parent.validate_vote(block["body"], {"validator": role, "block_id": proposal, "signatures": signatures})
        performers.add(role)
    require(performers == assigned, "a scheduled duty lacks a validated vote")
    return performers, included


def clocks(path, report, roles, start, end, plan):
    window = wallet.read_json(path / "duty-coverage.json")
    require(window["start_after_height"] == start and window["end_height"] == end
            and window["common_synchronized"] == window["scheduled"] == window["performed"] == sorted(roles),
            "incomplete pool duty window")
    require(plan["generated_at_ms"] <= report["link_down_ms"], "late preflight")
    with (path / "local-runtime-samples.jsonl").open() as stream:
        rows = [json.loads(line) for line in stream]
    require([r["height"] for r in rows] == list(range(1, report["terminal"]["height"] + 1)),
            "incomplete position transcript")
    timestamps = [r["observed_at_ms"] for r in rows]
    require(all(a < b for a, b in zip(timestamps, timestamps[1:])), "nonmonotone observations")
    require(report["link_down_ms"] <= timestamps[report["opening"]["height"]]
            and timestamps[end - 1] <= report["link_up_ms"] <= timestamps[end]
            and window["start_utc_ms"] <= timestamps[start] <= timestamps[end - 1] <= window["end_utc_ms"],
            "recorded work falls outside the witnessed interval")
    pids = None
    # The opt-in fault precedes the synchronized barrier. A returning role
    # gets one identity and must retain its PID across the entire duty cut.
    first = start if "exit" in plan and len(roles) == 49 else report["opening"]["height"]
    for row in rows[first-1:end]:
        live = row["runtimes"]
        current = {name: r["pid"] for name, r in live.items()}
        require(set(current) == set(roles) and len(set(current.values())) == len(roles)
                and all(type(pid) is int and pid > 0 for pid in current.values())
                and (pids is None or pids == current)
                and all(r["height"] == row["height"] and r["tip"] == row["tip"] for r in live.values()),
                "lost member, duplicate process or wave replacement")
        pids = current
    return window, rows


def verify_pool(path, report, profile, slot, index, owners, witness_pin):
    genesis, read = read_archive(path, "component")
    chain = c.StandardNativeLedger(genesis)
    index.bind(chain)
    require(fed.slot(chain) == slot and report["registry"] == index.registry
            and report["network"] == "TEST" and report["production_authorized"] is False, "wrong allocation")
    require(chain._state[c.dynamic_roster_policy.FIELD]["active"]["eligibility_rules"] == c.election.COVERAGE_RULE,
            "standby selection was not enrolled")
    verify_native_consents(chain, wallet.read_json(path / "genesis-possession.json"))
    roles = profile.roles(slot)
    draw = wallet.read_json(path / "rotation-preflight.json")
    require(draw["chain_id"] == chain.chain_id and check_draw(profile, slot, draw) == (profile.members, True),
            "refused or substituted TEST draw")
    drill = rehearsal.rule(profile) if profile.members == 49 else None
    rotations = draw["rotations"]
    start, end = rotations[2]["height"] - 2, rotations[-1]["height"]
    opening = report["opening"]["height"]
    require(opening == 2 * (profile.members - profile.founders) and start == opening + 9
            and end - start == 2 * (profile.epochs - 2)
            and report["isolated"]["height"] == end and report["terminal"]["height"] == end + 4 + int(bool(drill)),
            "shortened or extended federation phase")
    window, samples = clocks(path, report, roles, start, end, draw)
    terminal = dict(report["terminal"])
    terminal["block_id"] = terminal.pop("tip")
    witness = WitnessFiles(path / "recovery-witness-policy.json", path / "recovery-witness-checkpoint.json",
                           witness_pin, report["witness_verified_at_ms"] // 1000)
    witness_keys = witness.authenticate(terminal, chain.crypto)
    operators = dict(genesis["validator_committee_handoff"]["founding_operators"])
    votes, included, count, rotations_seen, local = set(), set(), 0, [], 0
    for row in samples:
        h = row["height"]
        seal = read(chain, h)
        advanced = c.verify_certified(chain, seal, witness_keys=witness_keys)
        require(advanced.tip == row["tip"], "observations refer to a different certificate")
        body = seal["native_block"]["body"]
        require(len(body["transactions"]) == 1, "unexpected transaction batch")
        intent = body["transactions"][0]["body"]
        kind, payload = intent["kind"], intent["payload"]
        if drill and h == drill["exit"]:
            require(kind == ledger.SOV_DYNAMIC_ROSTER_OPERATION and payload["change"]["kind"] == registry.EXIT,
                    "missing certified retirement")
        if kind == ledger.SOV_DYNAMIC_ROSTER_OPERATION:
            change = payload["change"]
            if change["kind"] == registry.REGISTER:
                require(h <= opening and change["role"] not in operators, "membership changed within window")
                operators[change["role"]] = change["operator"]
            elif drill and change["kind"] == registry.EXIT:
                role = change["role"]
                balance = chain._state["accounts"][c.payee(role)]["balance"]
                require(h == drill["exit"] and role in votes and role not in chain._state["validators"]
                        and draw["exit"] == dict(role=role, height=h, tip=advanced.tip)
                        and rehearsal.permanently_exited(advanced, role) and balance > 0
                        and advanced._state["accounts"][c.payee(role)]["balance"] == balance,
                        "wrong retired role, reward or checkpoint")
            elif change["kind"] == c.election.ROTATE:
                if change["selection_epoch"] == 2:
                    require(chain._state[c.election.FIELD]["pending_entropy"] == draw["standby_draw"]["entropy"]
                            and [p["ordinal"] for p in change["proofs"]] == draw["standby_draw"]["ranks"]
                            and chain._state[c.dynamic_roster_policy.FIELD]["active"]["eligibility_rules"]
                            == c.election.COVERAGE_RULE, "cutover differs from the committed standby draw")
                rotations_seen.append({"epoch": change["selection_epoch"], "height": h,
                                       "outgoing": sorted(chain._state["validators"]),
                                       "incoming": sorted(advanced._state["validators"]), "tip": advanced.tip})
            else:
                require(change["kind"] == c.election.COMMIT, "unexpected committee action")
        if h == opening:
            require(set(operators) == set(roles) and c.checkpoint(advanced) == report["opening"], "wrong opening")
            unique_rows(owners, advanced, operators)
        if h == opening + 1:
            require(kind == "domain_reserve" and fed._outputs(intent) == outputs(slot, profile.pools),
                    "missing exact pre-handoff reservation")
        elif opening < h <= end:
            require(not kind.startswith("domain_"), "remote settlement during the outage")
            local += kind == "transfer"
        elif h > end + int(bool(drill)):
            step = h - end - 1 - int(bool(drill))
            if drill and step < 2:
                require(payload["output"] == step, "wrong settlement or refund output")
            require(kind == ("domain_claim", "domain_cancel", "domain_settle", "domain_refund")[step],
                    "missing reconnect decision or wrong closure")
        if start < h <= end:
            performed, certified = verify_votes(chain, seal, wallet.read_json(path / "duties" / f"{h:08d}.json"))
            require(sorted(r for r, v in row["runtimes"].items() if v["active"]) ==
                    sorted(advanced._state["validators"]), "operator assignment drift")
            count += len(performed)
            votes.update(performed)
            included.update(certified)
        if h == end:
            require(c.checkpoint(advanced) == report["isolated"] and local > 0, "no isolated local finality")
        chain = advanced
    require(rotations_seen == rotations and votes == set(roles) and count == profile.count
            and window["certificate_included"] == sorted(included), "incorrect draw, duty count or performers")
    recovered = wallet.read_json(path / "keyless-reconstruction.json")
    require(c.checkpoint(chain) == recovered["checkpoint"] == report["terminal"]
            and recovered["native_signer"] is False and report["recovered_keylessly"] is True,
            "keyless recovery failed")
    refusals = wallet.read_json(path / "observed-refusals.json")
    require(all(refusals[k]["accepted"] is False for k in
                ("domain_claim", "domain_cancel", "domain_settle", "domain_refund")), "missing duplicate refusal")
    extra = {}
    if drill:
        require(refusals["retired TLS leaf"] == dict(accepted=False, certified_height=drill["exit"])
                and all(refusals[k]["exit_code"] == 1 and "certified retirement" in refusals[k]["diagnostic"]
                        for k in ("import exit", "durable exit", "cold exit")), "unverified credential fence")
        restore = wallet.read_json(path / "backup-restore.json")
        pinned = {k: restore[k] for k in ("backup_sha256", "bytes")}
        require(restore["native_signer"] is False and restore["checkpoint"] == report["terminal"]
                and rehearsal.inventory(path) == pinned and restore["restore_ms"] > 0,
                "incomplete signer-free restore")
        rehearsal.restore(path / "public-backup", pinned, report["terminal"])
        extra = dict(scheduled=len(window["scheduled"]), live=len(window["common_synchronized"]),
                     certified_joins=len(operators)-profile.founders, retired=draw["exit"]["role"],
                     backup_sha256=restore["backup_sha256"], backup_restore_ms=restore["restore_ms"],
                     duty_blocks=end-start, duty_duration_ms=window["end_utc_ms"]-window["start_utc_ms"],
                     reservation_to_settle_ms=samples[drill["settle"]-1]["observed_at_ms"] -
                     samples[drill["reserve"]-1]["observed_at_ms"],
                     reconnect_to_settle_ms=samples[drill["settle"]-1]["observed_at_ms"]-report["link_up_ms"])
    times = sorted(r["submission_to_retention_ms"] for r in samples)
    require(all(type(t) is int and t >= 0 for t in times), "invalid finality observations")
    return {**extra, "slot": slot, "performers": len(votes), "included": len(included), "duties": count,
            "handoff": rotations[1]["height"], "isolated_transfers": local, "terminal": report["terminal"],
            "duty_start_ms": window["start_utc_ms"], "duty_end_ms": window["end_utc_ms"],
            "link_down_ms": report["link_down_ms"], "link_up_ms": report["link_up_ms"],
            "p95_offer_to_retention_ms": times[ceil(len(times)*.95)-1],
            "p99_offer_to_retention_ms": times[ceil(len(times)*.99)-1],
            "max_offer_to_retention_ms": times[-1], "keyless_recovery_ms": report["recovery_ms"]}


def reconcile_all(paths, reports, profile, clock_uncertainty_ms, pins):
    """Replay dependencies before decisions, and decisions before closure."""
    require(len(paths) == len(reports) == len(pins) == profile.pools, "missing independent pool evidence")
    geneses = [wallet.read_json(path / "genesis.json") for path in paths]
    index = RotatingFederationHistory(c.StandardNativeLedger(geneses[0]), receipt_budget=3 * profile.pools)
    require(index.registry["domains"] == profile.pools, "wrong federation cardinality")
    for genesis in geneses:
        index.add_source(genesis)
    balances = {}
    for phase in ("opening", "isolated", "decisions", "terminal"):
        for slot, path in enumerate(paths):
            checkpoint = reports[slot]["isolated" if phase == "decisions" else phase]
            height = checkpoint["height"] + (2 + int(profile.members == 49) if phase == "decisions" else 0)
            require(type(height) is int and height <= 2 * (profile.members + profile.epochs) + 10,
                    "unexpected causal cut")
            while index._sources[slot].height < height:
                parent = index._sources[slot]
                scope = c.proof_components.anchor(parent)
                seal = c.proof_components.load(path / "seals" / f"{parent.height+1:08d}", "seal", scope)
                index.append(slot, seal["seal"]["native_block"])
            require(phase == "decisions" or c.checkpoint(index._sources[slot]) == checkpoint, "cut differs")
        balances[phase] = fed.reconcile(list(index._sources.values()), index.registry)
    last = balances["terminal"]
    if profile.members == 49:
        require(last["supply"] == c.SUPPLY * profile.pools
                and balances["isolated"]["entitlements"]["pending"] == 2 * profile.pools
                and balances["decisions"]["in_transit"] == 3 * profile.pools
                and balances["decisions"]["entitlements"]["claimed"] == profile.pools
                and balances["decisions"]["entitlements"]["cancelled"] == profile.pools,
                "incorrect reservation, claim or refund amount")
    require(balances["isolated"]["in_transit"] == 20 * profile.pools
            and last["entitlements"] == {"pending": 0, "claimed": 0, "cancelled": 0,
                                         "settled": profile.pools, "refunded": profile.pools}
            and last["spendable"] == last["supply"] and last["in_transit"] == last["application_escrow"] == 0,
            "incomplete conservation, settlement or refund")
    owners = set()
    rows = [verify_pool(path, reports[i], profile, i, index, owners, pins[i]) for i, path in enumerate(paths)]
    shared = common_interval(rows, clock_uncertainty_ms)
    return {"pools": rows, "balances": balances, "common_interval_ms": shared,
            "distinct_performers": sum(r["performers"] for r in rows)}

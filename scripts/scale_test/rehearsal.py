"""Admission and independent verification for the rotating TEST rehearsal.

Use federation_stage.py check/start/verify with an externally authenticated
admission pin. Only the protected route establishes real ownership, authority,
net spare capacity, host separation and exclusivity through recovery. The
witness drop is independent of the isolated settlement path. No private keys,
provider calls, provisioning, or authority to spend are part of this module.
"""
import json
from hashlib import sha256
from math import ceil
from time import sleep

from cryptogenesis import codec, history, ledger, wallet
from qualification import federation_rehearsal as drill
from qualification.federation_schedule import Profile
from qualification.validation_transcendence import require

if __package__:
    from . import federation_capacity as cap, site_preflight as site
else:
    import federation_capacity as cap
    import site_preflight as site

# h519 adverse measurement #184, artifact 16602408920. Not a 100 or 49 pass.
GROWTH = 6_789_894_144
FLOOR = cap.LIMITS["minimum_workspace_free_bytes"]
DIGEST = site.digest
FP = cap.fingerprint


def contract(profile):
    return dict(rule=drill.rule(profile), limits=cap.LIMITS, proof_bytes=cap.PROOF_BYTES,
                workspace_floor_bytes=GROWTH + FLOOR,
                duties_total=profile.pools * profile.count, identities=profile.pools * profile.members,
                window="synchronized barrier through closed barrier in witnessed isolation",
                predecessor_pools=profile.pools//2 if profile.pools > 2 else None)


def predecessor(profile, prior, verified):
    expected = contract(profile)["predecessor_pools"]
    if expected is None:
        require(prior is None and not verified.get("previous"), "unexpected predecessor")
        return
    require(type(prior) is dict and FP(prior) == DIGEST(verified["previous"])
            and prior["stage_pass"] is True and prior["production_authorized"] is False
            and prior["val_b_credit"] is False and prior["network"] == "TEST"
            and Profile(**prior["profile"]) == Profile(expected, members=profile.members)
            and prior["contract"] == contract(Profile(expected, members=profile.members))
            and prior["distinct_performers"] == expected * profile.members
            and [p["slot"] for p in prior["pools"]] == list(range(expected))
            and all(r["scheduled"] == r["live"] == r["performers"] == profile.members
                    and r["duties"] == profile.count and 0 < r["included"] <= profile.members
                    and DIGEST(r["backup_sha256"]) for r in prior["pools"])
            and 0 < prior["common_interval_ms"][0] < prior["common_interval_ms"][1]
            and verified["independent_replay_accepted"] is True,
            "previous independently replayed TEST stage required")
    require(len({DIGEST(prior[k]) for k in ("capture_sha256", "schedule_manifest_sha256",
                                            "witness_sha256", "admission_sha256")}) == 4,
            "missing predecessor identity or witness")
    require(DIGEST(verified["previous_replay_receipt_sha256"]) == prior["witness_sha256"]
            and prior["replay"]["capture_sha256"] == prior["capture_sha256"]
            and prior["replay"]["admission_sha256"] == prior["admission_sha256"]
            and prior["replay"]["schedule_manifest_sha256"] == prior["schedule_manifest_sha256"]
            and DIGEST(prior["replay"]["result_sha256"]), "previous replay not authenticated")


def requirements(measurement, count):
    """Net slot budget, with no interpolation of WAN or CPU from loopback traffic."""
    DIGEST(measurement["sample_sha256"])
    m = {k: cap._integer(measurement[k], 1) for k in (
        "whole_cpu_millicores", "duty_cpu_millicores", "peak_pss_kib", "workspace_growth_bytes",
        "relay_peak_bps", "restore_ms", "campaign_ms", "reserve_recovery_ms")}
    require(m["reserve_recovery_ms"] >= m["restore_ms"], "recovery is not fully reserved")
    return dict(cpu_millicores=count*max(ceil(1000*cap.LIMITS["max_average_cpu_cores"]),
                                          m["whole_cpu_millicores"], m["duty_cpu_millicores"]),
                pss_kib=count*max(cap.LIMITS["peak_pss_kib"], m["peak_pss_kib"]),
                workspace_bytes=count*(max(GROWTH, m["workspace_growth_bytes"]) + FLOOR),
                free_floor_bytes=count*FLOOR, relay_bps=count*m["relay_peak_bps"],
                duration_ms=m["campaign_ms"] + m["reserve_recovery_ms"])


def admit(profile, plan, hosts, prior):
    verified = plan["verified"]
    require(FP(plan["contract"]) == FP(contract(profile)) and verified["separate_witness_accepted"] is True
            and verified["noncompeting_allocation"] is True and verified["independent_sites_accepted"] is True
            and verified["no_billable_overage"] is True and verified["protected_custody_accepted"] is True
            and all(type(plan[k]) is int and plan[k] > 0 for k in ("valid_from_ms", "expires_ms"))
            and plan["valid_from_ms"] < plan["expires_ms"], "unapproved scope, site, time, custody or cost")
    predecessor(profile, prior, verified)
    cap.reservation_window(hosts, plan)
    slots = site.sites(plan, hosts)
    witness = DIGEST(verified["witness_administrator_sha256"])
    DIGEST(verified["witness_acceptance_sha256"])
    require(type(plan["witness_policies"]) is list and len(verified["hosts"]) == len(hosts)
            and len(plan["witness_policies"]) == profile.pools,
            "unbound host or witness assignment")
    backend = ledger.OpenSSLCrypto()
    for template in plan["witness_policies"]:
        # Authenticate the authority shape now, and the actual chain and
        # schedule when the trustees sign the all-site manifest before start.
        require(isinstance(template, dict) and "chain_id" not in template, "invalid witness template")
        policy = dict(template, chain_id=codec.digest("template-only", plan["run_id"]))
        history.validate_policy(policy, history.policy_digest(policy), backend)
        history.require_dual_family_witnesses(policy)
    rows, by_site, physical, exclusive = [], {}, set(), set()
    for host in hosts:
        label, pools, available, overhead = cap._host(host, profile.pools, members=profile.members)
        site_id, admin, group = (DIGEST(host[k]) for k in (
            "site_acceptance_sha256", "administrator_sha256", "operator_group_sha256"))
        require(by_site.setdefault(site_id, (admin, group)) == (admin, group)
                and witness not in (admin, group, site_id) and label not in physical
                and host["exclusive_journals"] is True and host["exclusive_signers"] is True,
                "overlapping administration, witness, custody or host")
        physical.add(label)
        for key in ("exclusive_custody_sha256", "journal_custody_sha256", "storage_allocation_sha256"):
            digest = DIGEST(host[key])
            require(digest not in exclusive, "reused custody or storage")
            exclusive.add(digest)
        required = requirements(host["measured_per_pool"], len(pools))
        for key in cap.RESOURCES:
            required[key] += overhead[key]
            require(available[key] >= required[key], "inadequate net " + key)
        require(cap._integer(host["net_relay_bps"]) >= required["relay_bps"]
                and plan["expires_ms"]-plan["valid_from_ms"] >= required["duration_ms"]
                and host["measured_at_ms"] < host["measurement_valid_until_ms"]
                and host["measured_at_ms"] <= plan["valid_from_ms"],
                "inadequate relay or recovery reservation")
        rows.append(dict(host_id=label, pool_ids=sorted(pools), required=required))
    require(len(by_site) >= 2 and len({v[0] for v in by_site.values()}) == len(by_site)
            and len({v[1] for v in by_site.values()}) == len(by_site), "separate site administrations required")
    return dict(capacity_pass=True, slots=slots, hosts=rows, required=[r["required"] for r in rows])


def message(kind, manifest, slot, value):
    return b"sovereign/test-rehearsal/v1\0" + codec.canonical(
        dict(event=kind, manifest_sha256=FP(manifest), slot=slot, value=value))


def attest(plan, manifest, event, value, approvals, backend=None):
    """Domain policies and administrators are pinned outside the worker drop."""
    backend = backend or ledger.OpenSSLCrypto()
    require(len(approvals) == len(manifest["pools"]) == len(plan["witness_policies"]),
            "incomplete independent quorum")
    signing_keys = set()
    for i, (template, row, signatures) in enumerate(zip(
            plan["witness_policies"], manifest["pools"], approvals, strict=True)):
        require(row["slot"] == i and "chain_id" not in template, "unexpected witness domain")
        policy = dict(template, chain_id=row["chain_id"])
        keys = history.validate_policy(policy, history.policy_digest(policy), backend)
        history.require_dual_family_witnesses(policy)
        history.verify_approvals(policy, signatures, message(event, manifest, i, value), backend)
        signing_keys.update(sha256(k.encode()).hexdigest() for k in keys)
    return signing_keys


class RehearsalExchange(site.SiteExchange):
    def witness_event(self, kind):
        path = self.root / "witness" / (kind + ".json")
        while not path.is_file():
            require(site.pool.now() < self.expires, "witness deadline expired")
            sleep(.25)
        packet = wallet.read_json(path)
        stamp = cap._integer(packet["time_ms"], 1)
        require(self.plan["valid_from_ms"] <= stamp <= site.pool.now() + self.plan["clock_uncertainty_ms"]
                and stamp < self.expires, "witness event outside reservation")
        keys = attest(self.plan, self.manifest, kind, stamp, packet["approvals"])
        require(not keys.intersection(key for g in self.groups for m in g["members"] for key in m["credentials"]),
                "witness is an enrolled signer")
        wallet.write_json(self.archive / ("witness-" + kind + ".json"), packet)

    def barrier(self, name, record):
        values = super().barrier(name, record)
        if name == "schedule.json":
            # Witness signs the exact chain, allocation, enrollment and every draw.
            self.manifest = wallet.read_json(self.archive / "site-ready.json")["manifest"]
            wallet.write_json(self.own / "manifest.json", self.manifest)
            self.witness_event("accepted")
            site.fresh(self.plan, self.slots, site.pool.now())
        return values


def fault_overlap(hold, samples, draws, margin, spec):
    """A healthy transfer must finish strictly inside the below-quorum interval."""
    h = spec["pause_parent"]
    paused = samples[0]
    lost, restored = (cap._integer(hold[k], 1) for k in ("lost_ms", "restored_ms"))
    voters = set(draws[0]["rotations"][0]["incoming"])
    stopped, remaining = set(hold["stopped"]), set(hold["remaining"])
    require(len(stopped) == 2 and len(remaining) == 3 and stopped | remaining == voters
            and stopped.isdisjoint(remaining) and hold["parent"]["height"] == h
            and hold["parent"]["tip"] == paused[h-1]["tip"] and hold["pending_tip"] == paused[h]["tip"]
            and paused[h-1]["observed_at_ms"] <= lost < restored <= paused[h]["observed_at_ms"]
            and all(paused[h-1]["runtimes"][r]["pid"] != paused[h]["runtimes"][r]["pid"] for r in stopped),
            "wrong quorum, parent, pending block or restart")
    for rows in samples[1:]:
        transfer = rows[h]
        require(transfer["height"] == h+1 and transfer["observed_at_ms"] - transfer["submission_to_retention_ms"]
                >= lost+2*margin and transfer["observed_at_ms"] <= restored-2*margin,
                "no proven healthy progress during quorum loss")


def verify(stages, evidence, output, plan, pin):
    spec = plan["contract"]["rule"]
    native = [s / "native" for s in stages]
    manifest = wallet.read_json(native[0] / "site-ready.json")["manifest"]
    require(FP(manifest) == output["schedule_manifest_sha256"] and manifest["admission_sha256"] == pin,
            "wrong acknowledged schedule")
    creds = {key for slot, path in enumerate(native)
             for m in site.certified_group(path, plan, Profile(**plan["profile"]), slot)["members"]
             for key in m["credentials"]}
    margin = plan["clock_uncertainty_ms"]
    require(type(evidence["clock_uncertainty_ms"]) is int and evidence["clock_uncertainty_ms"] == margin
            and evidence["verified_backup_restore"] is True and evidence["separate_administration"] is True
            and evidence["link_event"]["settlement_path_isolated"] is True,
            "missing independent replay or isolation")
    hold = wallet.read_json(native[0] / "quorum-hold.json")
    require(DIGEST(evidence["quorum_hold_sha256"]) == FP(hold), "unwitnessed quorum loss")
    samples, draws = [], []
    for slot, path in enumerate(native):
        chains = wallet.read_json(path / "rotation-preflight.json")
        draws.append(chains)
        for kind in ("accepted", "isolated", "restored"):
            packet = wallet.read_json(path / ("witness-" + kind + ".json"))
            keys = attest(plan, manifest, kind, packet["time_ms"], packet["approvals"])
            require(not keys.intersection(creds), "witness key overlaps enrollment")
            if kind == "accepted":
                require(packet["time_ms"] + 2*margin <= evidence["link_event"]["lost_ms"],
                        "late witness approval")
            else:
                key = "lost_ms" if kind == "isolated" else "restored_ms"
                require(packet["time_ms"] == evidence["link_event"][key], "different isolation event")
        commands = wallet.read_json(path / "retirement-commands.json")
        require(len(commands) == 2 and all(cmd["exit_code"] == 1 and
                0 < cmd["elapsed_us"] <= cap.LIMITS["max_retirement_command_us"] for cmd in commands),
                "missing or late retirement refusal")
        for name in ("backup-restore.json", "retirement-commands.json", "recovery-witness-checkpoint.json"):
            require(sha256((path/name).read_bytes()).hexdigest() == evidence["pools"][slot]["sha256"]["native/"+name],
                    "unbound backup, witness or exit evidence")
        with (path / "local-runtime-samples.jsonl").open() as stream:
            samples.append([json.loads(line) for line in stream])
        # Check the exact isolated transfer from the already replayed seal.
        cut = path / "seals" / f'{spec["healthy_transfer"]:08d}'
        anchor = wallet.read_json(cut / "manifest.json")["anchor"]
        block = site.pool.c.proof_components.load(cut, "seal", anchor)["seal"]["native_block"]
        intent = block["body"]["transactions"][0]["body"]
        require(intent["kind"] == "transfer" and intent["actor"] == "alice"
                and intent["payload"] == {"to": "bob", "amount": 13}
                and ledger.block_id(block["body"]) == samples[-1][spec["healthy_transfer"]-1]["tip"],
                "missing healthy or resumed TEST payment")
        row = output["pools"][slot]
        require(row["terminal"]["height"] == spec["refund"] and row["duty_blocks"] == 316
                and row["certified_joins"] == 45 and row["scheduled"] == row["live"] == row["performers"] == 49
                and row["duties"] == spec["duties"] and row["reconnect_to_settle_ms"] > 0,
                "incorrect terminal rehearsal")
        observed = row["metrics"]["host_rx_tx_bytes_by_interface"]
        require(any(k != "lo" and min(pair) > 0 for k, pair in observed.items()), "missing link measurements")
    fault_overlap(hold, samples, draws, margin, spec)
    start = max(rows[spec["duty_first"]-2]["observed_at_ms"] for rows in samples) + margin
    end = min(row["link_up_ms"] for row in output["pools"]) - margin
    start = max(start, output["common_interval_ms"][0])
    end = min(end, output["common_interval_ms"][1])
    require(all(start <= row["duty_start_ms"] - margin < row["duty_end_ms"] + margin <= end
                for row in output["pools"]), "disjoint waves of work")
    return dict(contract=plan["contract"], admission_sha256=pin,
                wheel_sha256=plan["wheel_sha256"], provider_sha256=plan["provider_sha256"],
                common_interval_ms=[start, end], scheduled=sum(r["scheduled"] for r in output["pools"]),
                live=sum(r["live"] for r in output["pools"]),
                included=sum(r["included"] for r in output["pools"]))


def replay_commitment(output, capture_pin):
    """The independent, keyless reader emits this before any stage can pass."""
    return dict(capture_sha256=DIGEST(capture_pin), result_sha256=FP(output),
                schedule_manifest_sha256=output["schedule_manifest_sha256"],
                admission_sha256=output["admission_sha256"])


def confirm(directory, plan, output, replay):
    manifest = wallet.read_json(directory / "pool-0/native/site-ready.json")["manifest"]
    witness = wallet.read_json(directory / "independent-replay.json")
    require(witness["replay"] == replay and FP(manifest) == output["schedule_manifest_sha256"],
            "witness replay differs from reconstructed evidence")
    attest(plan, manifest, "replay", replay, witness["approvals"])
    return dict(witness_sha256=FP(witness), replay=replay)


def public_metrics(result):
    """Redacted comparison data. Input must be the protected verifier's result."""
    require(result["stage_pass"] is True and result["network"] == "TEST" and
            result["production_authorized"] is False and result["val_b_credit"] is False,
            "only completed TEST rehearsals have comparative metrics")
    pools = []
    for row in result["pools"]:
        metrics = row["metrics"]
        external = [v for k, v in metrics["host_rx_tx_bytes_by_interface"].items() if k != "lo"]
        pools.append(dict(slot=row["slot"], scheduled=row["scheduled"], live=row["live"],
                          performers=row["performers"], included=row["included"], duties=row["duties"],
                          duty_blocks_per_second=1000*row["duty_blocks"]/row["duty_duration_ms"],
                          p95_finality_ms=row["p95_offer_to_retention_ms"],
                          p99_finality_ms=row["p99_offer_to_retention_ms"],
                          reservation_to_settle_ms=row["reservation_to_settle_ms"],
                          reconnect_to_settle_ms=row["reconnect_to_settle_ms"],
                          cold_recovery_ms=row["keyless_recovery_ms"], restore_ms=row["backup_restore_ms"],
                          host_non_loopback_rx_tx_bytes=[sum(pair[k] for pair in external) for k in (0, 1)],
                          mean_cpu_cores=metrics["mean_cpu_cores"], peak_pss_kib=metrics["peak_sampled_process_pss_kib"],
                          disk_growth_bytes=metrics["peak_sampled_workspace_growth_bytes"]))
    return dict(pools=pools, witness_sha256=DIGEST(result["witness_sha256"]),
                capture_sha256=DIGEST(result["capture_sha256"]), network="TEST", val_b_credit=False)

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
from tempfile import TemporaryDirectory
from pathlib import Path

from cryptogenesis import codec, history, ledger, wallet
from qualification import federation_rehearsal as drill
from qualification.federation_schedule import Profile
from qualification.validation_transcendence import require

if __package__:
    from . import operator_recovery as op
    from . import federation_capacity as cap, site_preflight as site, cold_rehearsal as cold
else:
    import operator_recovery as op
    import federation_capacity as cap
    import site_preflight as site
    import cold_rehearsal as cold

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


def live_contract():
    return dict(version=op.VERSION, reader=cold.VERSION, checkpoint_height=420, prefix_height=415,
                start="operator trigger on confirmed provider loss, before request dispatch",
                finish="source durably re-reads remote verified checkpoint receipt",
                prepositioned_bytes=0, durable_storage=True, fault="first sorted active provider at h420",
                signatures=list(ledger.PQ_ONLY_ALGORITHMS),
                stages=list(cold.STEPS), fresh_proof_cache=True, unavailable_providers=1,
                max_elapsed_ms=cap.LIMITS["max_cold_proof_recovery_ms"])


def route(plan, slot):
    candidates = [r for r in plan["intersite"] if r["from_slot"] == slot and r["recovery_route"] is True]
    require(len(candidates) == 1, "need one admitted recovery path per domain")
    return candidates[0]


def links(plan, hosts):
    """Protected records of a measured transfer and acknowledgements in both directions.

    Probe each distinct directed intersite route of the ring. The external
    verifier authenticates the underlying measurements and reservation owners.
    Neither a loopback number nor a theoretical port speed substitutes here.
    """
    slots = {i: h for h in hosts for i in h["pool_ids"]}
    routes = set()
    for i in slots:
        j = (i+1) % len(slots)
        if slots[i]["site_acceptance_sha256"] != slots[j]["site_acceptance_sha256"]:
            routes.update(((i,j), (j,i)))
    # The assigned receiving slot must be in another administrative domain,
    # including later stages where neighbours can share a site.
    for i in slots:
        j = cap._integer(route(plan, i)["to_slot"])
        require(j in slots and slots[i]["site_acceptance_sha256"] != slots[j]["site_acceptance_sha256"],
                "same-site recovery")
        routes.add((i, j))
    rows, seen = [], set()
    workspace = {}
    for item in plan["intersite"]:
        i, j = (cap._integer(item[k]) for k in ("from_slot", "to_slot"))
        require((i,j) in routes, "missing, duplicate or wrong intersite route")
        routes.remove((i,j))
        a, b = slots[i], slots[j]
        sample = DIGEST(item["sample_sha256"])
        stamp = cap._integer(item["measured_at_ms"], 1)
        require(sample not in seen and item["run_id"] == plan["run_id"]
                and item["reservations"] == [FP(a), FP(b)] and item["physical_path_verified"] is True
                and max(a["measured_at_ms"], b["measured_at_ms"]) <= stamp <= plan["valid_from_ms"]
                and stamp < min(a["measurement_valid_until_ms"], b["measurement_valid_until_ms"]),
                "misbound or stale link sample")
        seen.add(sample)
        n, elapsed = (cap._integer(item[k], 1) for k in ("verified_bytes", "transfer_us"))
        read = cap._integer(item["source_read_us"], 1)
        fixture = op.retained(i)
        require(item["archive_sha256"] == fixture["archive_sha256"] and n == fixture["archive_bytes"]
                and item["storage"] == [a["storage_allocation_sha256"], b["storage_allocation_sha256"]]
                and item["cold_read_verified"] is True and item["intended_storage_verified"] is True,
                "need full retained ZIP reads on the admitted storage path")
        if item["recovery_route"] is True:
            require(elapsed*1000 < op.LIMIT_NS, "measured transfer alone consumes recovery budget")
            source = cap._integer(item["zip_budget_bytes"], n)
            raw = cap._integer(item["unpacked_budget_bytes"], fixture["bytes"])
            store = cap._integer(item["store_budget_bytes"], 1)
            require(raw >= a["measured_per_pool"]["backup_bytes"], "understated backup inventory")
            target = source + raw + store
            # The source also keeps the ordinary local backup. It coexists with
            # the transport ZIP and the other domain's keyless restore.
            for h, cost, kind in ((a, source+raw, "archive"), (b, target, "witness")):
                key = (h["host_id"], kind)
                workspace[key] = workspace.get(key, 0) + cost
                require(h["support_reserve"][kind]["workspace_bytes"] >= workspace[key],
                        "insufficient retained or restored backup space")
        rtts = sorted(cap._integer(t, 1) for t in item["rtt_us"])
        bps = n*8_000_000//elapsed
        require(rtts and bps >= max(h["measured_per_pool"]["relay_peak_bps"] for h in (a, b)),
                "no latency, or observed throughput below the relay budget")
        rows.append(dict(from_slot=i, to_slot=j, verified_bytes=n, transfer_us=elapsed,
                         source_read_us=read, source_read_Bps=n*1_000_000//read,
                         measured_bps=bps, samples=len(rtts), p50_rtt_us=rtts[(len(rtts)-1)//2],
                         p95_rtt_us=rtts[ceil(.95*len(rtts))-1], max_rtt_us=rtts[-1]))
    require(rows and not routes, "incomplete intersite measurements")
    return rows


def cold_evidence(packet, request, plan, manifest, credentials):
    """A worker cannot acknowledge its own provider fault or keyless restore."""
    observed = packet["observed"]
    keys = attest(plan, manifest, "cold-recovery", observed, packet["approvals"])
    require(keys.isdisjoint(credentials) and observed["provider_offline"] is True
            and observed["fresh_isolated_process"] is True and observed["remote_transfer"] is True
            and observed["backup_available_until_ms"] == plan["verification_until_ms"],
            "unwitnessed outage, cache, remote backup or custody interval")
    outcome, timing = observed["outcome"], observed["timing"]
    require(outcome["request"] == request and outcome["native_signer"] is False
            and outcome["checkpoint"] == request["checkpoint"] and request["checkpoint"]["height"] == 420
            and outcome["prefix"]["height"] == 415 and outcome["prefix"]["tip"] == request["isolated_tip"]
            and outcome["prefix"]["chain_id"] == outcome["checkpoint"]["chain_id"]
            and cap._integer(outcome["feed_records"], 1)
            and timing["outcome_sha256"] == sha256(codec.canonical(outcome)+b"\n").hexdigest()
            and timing["version"] == cold.VERSION and timing["complete"] is True
            and timing["offline_unavailable_copy"] is False and request.get("scope") is None
            and timing["reference"] is False and timing["stage_pass"] is False
            and timing["native_signer"] is False, "unbound cold outcome")
    elapsed = cap._integer(timing["elapsed_ns"], 1)
    phases = timing["phases_ns"]
    start, finish = (cap._integer(timing[k], 1) for k in ("start_ms", "finished_ms"))
    margin = plan["clock_uncertainty_ms"]
    require(set(phases) == set(cold.STEPS) and sum(cap._integer(v, 1) for v in phases.values()) == elapsed
            and all(cap._integer(timing[k], 1) <= phases["proof_verification"] for k in ("seals_ns", "feed_ns"))
            and cap._integer(timing["feed_worker_cpu_ns"], 1) and cap._integer(timing["process_cpu_ns"], 1)
            and elapsed <= 1_000_000*live_contract()["max_elapsed_ms"]
            and abs((finish-start)*1_000_000-elapsed) <= 1_000_000
            and plan["valid_from_ms"] <= request["unavailable_ms"] <= start-2*margin
            and start < finish < plan["expires_ms"]-margin, "cold timing or outage outside admitted limits")
    require(request["operator_version"] == op.VERSION and request["manifest_sha256"] == FP(manifest)
            and request["admission_sha256"] == manifest["admission_sha256"]
            and request["retain_until_ms"] == plan["verification_until_ms"]
            and observed["cold_storage_verified"] is True and observed["durable_readback_verified"] is True
            and observed["both_families_verified"] is True and observed["checkpoint_verified"] is True
            and observed["prepositioned_bytes"] == 0 and type(observed["prepositioned_bytes"]) is int
            and observed["route_sha256"] == request["route_sha256"] == FP(route(plan, request["slot"]))
            and observed["target_slot"] == request["target_slot"] == route(plan, request["slot"])["to_slot"]
            and cap._integer(observed["intersite_payload_bytes"], 1) == request["pin"]["archive_bytes"]
            and DIGEST(observed["path_observation_sha256"]), "missing witnessed cold path or readback")
    operator = op.check_clock(request, dict(outcome=outcome, timing=timing), observed["operator"], plan)
    return dict(**operator, phases_ns=phases, witness_sha256=FP(packet),
                seals_ns=timing["seals_ns"], feed_ns=timing["feed_ns"],
                archive_sha256=request["pin"]["archive_sha256"])


def cold_request(plan, manifest, slot, pin, isolated, terminal, role, when):
    DIGEST(pin["archive_sha256"])
    DIGEST(pin["backup_sha256"])
    for k in ("archive_bytes", "bytes"):
        cap._integer(pin[k], 1)
    require(terminal["chain_id"] == manifest["pools"][slot]["chain_id"] == isolated["chain_id"]
            and isolated["height"] == 415 and terminal["height"] == 420,
            "wrong certified recovery domain or heights")
    path = route(plan, slot)
    require(pin["archive_bytes"] <= path["zip_budget_bytes"]
            and pin["bytes"] <= path["unpacked_budget_bytes"],
            "actual backup exceeds admitted disk headroom")
    return dict(version=cold.VERSION, operator_version=op.VERSION, slot=slot, pin=pin, checkpoint=terminal,
                target_slot=path["to_slot"], route_sha256=FP(path), admission_sha256=manifest["admission_sha256"],
                store_budget_bytes=path["store_budget_bytes"],
                isolated_tip=isolated["tip"], manifest_sha256=FP(manifest),
                provider_sha256=plan["provider_sha256"], unavailable_role=role,
                unavailable_ms=cap._integer(when, 1), retain_until_ms=plan["verification_until_ms"])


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
            and prior.get("cold_protocol") == live_contract() and prior.get("intersite")
            and prior["distinct_performers"] == expected * profile.members
            and [p["slot"] for p in prior["pools"]] == list(range(expected))
            and all(r["scheduled"] == r["live"] == r["performers"] == profile.members
                    and r["duties"] == profile.count and 0 < r["included"] <= profile.members
                    and DIGEST(r["backup_sha256"]) and DIGEST(r["witness_cold"]["witness_sha256"])
                    and DIGEST(r["witness_cold"]["archive_sha256"])
                    and cap._integer(r["witness_cold"]["elapsed_ns"], 1) <= live_contract()["max_elapsed_ms"]*1_000_000
                    for r in prior["pools"])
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
    require(m["reserve_recovery_ms"] >= max(m["restore_ms"], live_contract()["max_elapsed_ms"]),
            "recovery is not fully reserved")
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
    require(FP(plan.get("cold_protocol")) == FP(live_contract())
            and cap._integer(plan["verification_until_ms"], 1) >= plan["expires_ms"]
            and verified["witness_backup_route_accepted"] is True
            and verified["measured_links_accepted"] is True
            and DIGEST(verified["backup_retention_sha256"]), "unapproved recovery or link evidence")
    predecessor(profile, prior, verified)
    cap.reservation_window(hosts, plan)
    slots = site.sites(plan, hosts)
    witness = DIGEST(verified["witness_administrator_sha256"])
    DIGEST(verified["witness_acceptance_sha256"])
    require(len(verified["domain_acceptances"]) == profile.pools and
            len({DIGEST(x) for x in verified["domain_acceptances"]}) == profile.pools,
            "missing domain-specific witness acceptance")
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
        for key in ("exclusive_custody_sha256", "journal_custody_sha256", "storage_allocation_sha256",
                    "operator_acceptance_sha256"):
            digest = DIGEST(host[key])
            require(digest not in exclusive, "reused custody or storage")
            exclusive.add(digest)
        required = requirements(host["measured_per_pool"], len(pools))
        reserved_copy = cap._integer(host["measured_per_pool"]["backup_bytes"], 1)
        require(host["support_reserve"]["archive"]["workspace_bytes"] >= len(pools)*reserved_copy,
                "public restore copy exceeds measured archive reserve")
        for key in cap.RESOURCES:
            required[key] += overhead[key]
            require(available[key] >= required[key], "inadequate net " + key)
        require(cap._integer(host["net_relay_bps"]) >= required["relay_bps"]
                and plan["expires_ms"]-plan["valid_from_ms"] >= required["duration_ms"]
                and host["measured_at_ms"] < host["measurement_valid_until_ms"]
                and host["measured_at_ms"] <= plan["valid_from_ms"],
                "inadequate relay or recovery reservation")
        rows.append(dict(host_id=label, pool_ids=sorted(pools), required=required,
                         headroom={k:available[k]-required[k] for k in cap.RESOURCES}))
    require(len(by_site) >= 2 and len({v[0] for v in by_site.values()}) == len(by_site)
            and len({v[1] for v in by_site.values()}) == len(by_site), "separate site administrations required")
    identities = list(map(set, by_site.values()))
    require(all(not a.intersection(b) for i, a in enumerate(identities) for b in identities[i+1:]),
            "cross-site operator or administrator overlap")
    return dict(capacity_pass=True, slots=slots, hosts=rows, required=[r["required"] for r in rows],
                intersite=links(plan, hosts))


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


def check_arm(packet, armed, plan, manifest, credentials, latest):
    value = packet["observed"]
    keys = attest(plan, manifest, "cold-armed", value, packet["approvals"])
    stamp = cap._integer(value["time_ms"], 1)
    require(keys.isdisjoint(credentials) and FP(value["target"]) == FP(armed)
            and value["receiver_ready"] is True and value["source_only"] is True
            and value["fresh_caches_verified"] is True and DIGEST(value["cache_observation_sha256"])
            and plan["valid_from_ms"] <= stamp <= latest-2*plan["clock_uncertainty_ms"],
            "unapproved, late or changed recovery target")


def check_outage(outage, request, clock, plan):
    begin, end, duration = (cap._integer(outage[k], 1) for k in ("lost_ms", "restored_ms", "elapsed_ns"))
    require(begin == request["unavailable_ms"] and clock["finished_ms"] <= end < plan["expires_ms"]
            and duration >= clock["elapsed_ns"] and abs((end-begin)*1_000_000-duration) <= 1_000_000
            and outage["role"] == request["unavailable_role"]
            and outage["checkpoint"] == request["checkpoint"] and outage["serving"] is True,
            "unverified return of the unavailable provider")
    return duration


class RehearsalExchange(site.SiteExchange):
    def signer_ids(self):
        return {key for g in self.groups for m in g["members"] for key in m["credentials"]}

    def prepare_cold(self, peer, role, isolated, terminal):
        # Only this dedicated keyless file may be exposed on the separately
        # approved read-only route. Never put the bytes in a replicated drop.
        retained = peer.archive / "retained-source"
        retained.mkdir(mode=0o700)
        source = retained/"public-backup.zip"
        pin = cold.pack(peer.archive, source)
        op.release_source(source)
        armed = op.arm(cold_request(self.plan, self.manifest, self.slot, pin, isolated, terminal, role, 1))
        wallet.write_json(self.own/"cold-arm.json", armed)
        response = self.root / "witness" / f"armed-{self.slot}.json"
        approval = op.wait_for(response, self.expires)
        wallet.write_json(self.archive/"witness-armed.json", approval)
        sleep(self.margin)
        check_arm(approval, armed, self.plan, self.manifest, self.signer_ids(), op.now())
        require(op.now()+live_contract()["max_elapsed_ms"]+self.plan["clock_uncertainty_ms"] < self.expires,
                "insufficient recovery window before provider fault")
        endpoint = peer.transport.endpoints[role]
        require(peer.observer.read(endpoint, drill.c.HEAD_PATH, 4096, drill.c.MANIFEST_TYPE)[0] is not None,
                "provider unavailable before the planned stop")
        return armed

    def cold_trial(self, peer, role, armed):
        endpoint = peer.transport.endpoints[role]

        def down():
            require(role not in peer.peers and
                    peer.observer.read(endpoint, drill.c.HEAD_PATH, 4096, drill.c.MANIFEST_TYPE)[0] is None,
                    "proof provider still available")

        down()
        request, clock = op.trigger(self, armed)
        response = self.root / "witness" / f"cold-{self.slot}.json"
        packet = op.wait_for(response, self.expires)
        wallet.write_json(self.archive / "witness-cold.json", packet)
        down()
        require(FP(packet["observed"]["operator"]) == FP(clock), "witness timed another attempt")
        cold_evidence(packet, request, self.plan, self.manifest, self.signer_ids())

    def restore_provider(self, peer, role, terminal):
        # Only after alternate-provider reconstruction. A returning process
        # retains the same identity and journal, and earns no additional duty.
        peer.start(role)
        endpoint = peer.transport.endpoints[role]

        def serving():
            status = peer.status(role)
            return (status.get("tip") == terminal["tip"] and status.get("height") == terminal["height"]
                    and peer.observer.read(endpoint, drill.c.HEAD_PATH, 4096, drill.c.MANIFEST_TYPE)[0] is not None)

        peer.wait(serving, "return of the original proof provider")
        duration = op.monotonic_ns()-self.outage_started
        end = op.now()
        request = wallet.read_json(self.archive/"cold-request.json")
        outage = dict(role=role, lost_ms=request["unavailable_ms"], restored_ms=end, elapsed_ns=duration,
                      checkpoint=terminal, serving=True)
        wallet.write_json(self.archive/"provider-outage.json", outage)
        check_outage(outage, request, wallet.read_json(self.archive/"operator-clock.json"), self.plan)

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
        for name in ("backup-restore.json", "retirement-commands.json", "recovery-witness-checkpoint.json",
                     "cold-request.json", "witness-cold.json", "witness-armed.json", "cold-return.json",
                     "operator-clock.json", "provider-outage.json"):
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
        request = wallet.read_json(path / "cold-request.json")
        packet = wallet.read_json(path / "witness-cold.json")
        report = wallet.read_json(path / "federation.json")
        recovered = wallet.read_json(path / "keyless-reconstruction.json")
        missing = request["unavailable_role"]
        backup_pin = request["pin"]
        require(request == cold_request(plan, manifest, slot, backup_pin, report["isolated"], row["terminal"],
                                        missing, request["unavailable_ms"])
                and missing == sorted(chains["rotations"][-1]["incoming"])[0]
                and recovered["manifest_providers"] and missing not in recovered["manifest_providers"]
                and backup_pin["backup_sha256"] == row["backup_sha256"]
                and packet["observed"]["outcome"]["prefix"] == report["isolated"]
                and packet["observed"]["outcome"]["feed_records"] == report["verified_feed_events"]
                and request["unavailable_ms"] >= samples[-1][-1]["observed_at_ms"]
                and packet["observed"]["timing"]["finished_ms"] <= report["witness_verified_at_ms"]+2*margin,
                "unbound provider loss or changed restored checkpoint")
        check_arm(wallet.read_json(path/"witness-armed.json"), op.arm(request), plan, manifest, creds,
                  request["unavailable_ms"])
        clock = wallet.read_json(path/"operator-clock.json")
        require(FP(clock) == FP(packet["observed"]["operator"])
                and clock["return_sha256"] == FP(wallet.read_json(path/"cold-return.json"))
                and clock["finished_ms"] <= report["witness_verified_at_ms"],
                "source clock or durable reply differs from signed receipt")
        outage = wallet.read_json(path/"provider-outage.json")
        require(report["witness_verified_at_ms"] <= outage["restored_ms"]
                <= wallet.read_json(stages[slot]/"host-observation.json")["finished_ms"],
                "provider returned outside the captured recovery interval")
        row["provider_outage_ns"] = check_outage(outage, request, clock, plan)
        row["witness_cold"] = cold_evidence(packet, request, plan, manifest, creds)
        # Re-read the actual copy received by the witness, even on later audit.
        received = stages[slot] / "received.zip"
        require(received.is_file() and not received.is_symlink()
                and received.stat().st_size == backup_pin["archive_bytes"]
                and cold.digest(received) == backup_pin["archive_sha256"]
                == evidence["pools"][slot]["sha256"]["received.zip"], "missing witnessed backup bytes")
        with TemporaryDirectory() as temporary:
            cold.unpack(received, Path(temporary)/"readback", backup_pin)
        observed = row["metrics"]["host_rx_tx_bytes_by_interface"]
        require(any(k != "lo" and min(pair) > 0 for k, pair in observed.items()), "missing link measurements")
    fault_overlap(hold, samples, draws, margin, spec)
    start = max(rows[spec["duty_first"]-2]["observed_at_ms"] for rows in samples) + margin
    end = min(row["link_up_ms"] for row in output["pools"]) - margin
    start = max(start, output["common_interval_ms"][0])
    end = min(end, output["common_interval_ms"][1])
    require(all(start <= row["duty_start_ms"] - margin < row["duty_end_ms"] + margin <= end
                for row in output["pools"]), "disjoint waves of work")
    return dict(contract=plan["contract"], cold_protocol=plan["cold_protocol"], admission_sha256=pin,
                settlement_outage_ms=evidence["link_event"]["restored_ms"]-evidence["link_event"]["lost_ms"],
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
                          witness_cold=row["witness_cold"], provider_outage_ns=row["provider_outage_ns"],
                          host_non_loopback_rx_tx_bytes=[sum(pair[k] for pair in external) for k in (0, 1)],
                          mean_cpu_cores=metrics["mean_cpu_cores"], peak_pss_kib=metrics["peak_sampled_process_pss_kib"],
                          disk_growth_bytes=metrics["peak_sampled_workspace_growth_bytes"]))
    return dict(pools=pools, settlement_outage_ms=result["settlement_outage_ms"],
                intersite=result["intersite"], witness_sha256=DIGEST(result["witness_sha256"]),
                capture_sha256=DIGEST(result["capture_sha256"]), network="TEST", val_b_credit=False)

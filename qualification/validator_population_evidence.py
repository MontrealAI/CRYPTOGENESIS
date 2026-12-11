"""Check the bindings and measured bounds of a validator population submission.

This reader consumes records selected by digest. An explicit native archive
can authenticate certificate duties. Physical deployment, live processes,
measurements, funding, and commissioning retain their independent reviews.
"""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
from time import time

from cryptogenesis import codec
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from cryptogenesis.research_storage import read_bounded

from .repository_release_identity import RepositoryReleaseIdentity


PLAN = "sovereign.validator-population-plan.v2"
RESULT = "sovereign.validator-population-observations.v2"
READBACK = "sovereign.validator-population-readback.v2"
CERTIFIED_READBACK = "sovereign.validator-population-certificate-readback.v1"
MINIMUM_ACTIVE = 10_000
OBSERVATION_BYTES = 4096
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
METRIC_LIMITS = {"p95_finality_ms", "p99_finality_ms", "recovery_ms", "p95_catch_up_ms",
                 "maximum_certificate_bytes", "maximum_node_storage_bytes",
                 "p95_peer_bandwidth_bytes_per_second", "p95_signer_cpu_millis_per_second"}
RESILIENCE_EVENTS = {"partition", "provider_loss", "resumption", "credential_rotation"}
INDEPENDENT_INPUTS = {"registry", "certificate_participation", "physical_operator_independence",
                      "witnessed_checkpoints", "keyless_history_replay", "same_chain_lifecycle",
                      "independent_lifecycle_rehearsal", "measurements", "funding", "commissioning",
                      *RESILIENCE_EVENTS}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _hex(value, length, name):
    require(type(value) is str and re.fullmatch(f"[0-9a-f]{{{length}}}", value), f"invalid {name}")
    return value


def _commitment(value, name):
    require(type(value) is str and COMMITMENT.fullmatch(value), f"invalid {name}")
    return value


def _pinned(path, pin, label):
    _hex(pin, 64, f"independently retained {label} digest")
    data = read_bounded(path, codec.MAX_BYTES)
    require(sha256(data).hexdigest() == pin, f"{label} differs from its retained digest")
    return codec.loads(data)


def _plan(plan):
    require(type(plan) is dict and plan.get("schema") == PLAN, "unsupported population plan")
    _object(plan, {"schema", "scope", "window", "limits", "funding_review_sha256", "observer_policy_sha256",
                   "lifecycle_targets"}, "population plan")
    targets = _object(plan["lifecycle_targets"], {"fault_domain", "provider_group", "validator"},
                      "predeclared lifecycle targets")
    for name, target in targets.items():
        _identifier(target, f"lifecycle {name}")
    scope = _object(plan["scope"], {"campaign", "network", "source", "tree", "chain_id", "execution_profile", "release"},
                    "plan scope")
    _identifier(scope["campaign"], "qualification campaign")
    _hex(scope["source"], 40, "source commit")
    _hex(scope["tree"], 40, "source tree")
    _commitment(scope["chain_id"], "independently identified chain")
    _commitment(scope["execution_profile"], "independently identified runtime and consensus profile")
    release = scope["release"]
    if scope["network"] in ("TEST", "SOV-REHEARSAL"):
        require(release is None, "valueless qualification cannot supply a production identity")
    else:
        require(scope["network"] == "SOV", "unsupported native network")
        _object(release, {"tag", "id", "manifest_sha256", "protected_case_sha256"}, "protected SOV identity")
        require(not RepositoryReleaseIdentity(release["tag"]).legacy,
                "production evidence requires a separately versioned successor")
        _integer(release["id"], 1, label="immutable release ID")
        _hex(release["manifest_sha256"], 64, "immutable release manifest")
        _hex(release["protected_case_sha256"], 64, "protected Genesis case")
    _hex(plan["funding_review_sha256"], 64, "reviewed funding")
    _hex(plan["observer_policy_sha256"], 64, "independently enrolled observer policy")
    window = _object(plan["window"], {"plan_at_ms", "campaign_start_ms", "active_from_ms",
                                     "active_through_ms", "campaign_end_ms", "max_gap_ms"}, "predeclared window")
    for field, amount in window.items():
        _integer(amount, 1, label=field)
    require(window["plan_at_ms"] < window["campaign_start_ms"] <= window["active_from_ms"]
            < window["active_through_ms"] <= window["campaign_end_ms"], "invalid common active interval")
    limits = _object(plan["limits"], {"active_validators", "sites", "operator_groups", "administrative_domains",
                                     "max_active_per_committee", "minimum_committee_epochs",
                                     "minimum_settlement_milli_tps", *METRIC_LIMITS},
                     "predeclared limits")
    _integer(limits["active_validators"], MINIMUM_ACTIVE, label="active validator floor")
    for field in ("sites", "operator_groups", "administrative_domains"):
        _integer(limits[field], 2, label=f"independent {field} floor")
    _integer(limits["minimum_committee_epochs"], 2, label="observed committee epoch floor")
    for field in ("max_active_per_committee", "minimum_settlement_milli_tps", *METRIC_LIMITS):
        _integer(limits[field], 1, label=f"predeclared {field}")
    require(limits["max_active_per_committee"] < limits["active_validators"],
            "committee limits must be bounded below the population floor")
    require(limits["p95_finality_ms"] <= limits["p99_finality_ms"], "invalid tail-latency limits")
    return scope, window, limits


def _checkpoint(record, chain_id):
    _object(record, {"chain_id", "height", "block_id", "state_root"}, "checkpoint")
    require(record["chain_id"] == chain_id, "checkpoint belongs to a different chain")
    _integer(record["height"], 1, label="certified checkpoint height")
    _commitment(record["block_id"], "certified block ID")
    _commitment(record["state_root"], "checkpoint state root")
    return record["height"]


def _credential_keys(record):
    credentials = _object(record, set(PQ_ONLY_ALGORITHMS), "dual-family signer fingerprints")
    keys = {_hex(value, 64, "signer credential") for value in credentials.values()}
    require(len(keys) == len(PQ_ONLY_ALGORITHMS), "dual-family signer credentials must be distinct")
    return keys


def _resilience(report, plan, window, low, high):
    observations = _object(report["lifecycle_observations"], RESILIENCE_EVENTS, "distinct lifecycle observations")
    fields = {
        "partition": {"fault_domain"},
        "provider_loss": {"provider_group"},
        "resumption": {"partition_sha256", "provider_loss_sha256"},
        "credential_rotation": {"validator", "previous_credentials", "current_credentials"},
    }
    for name, extra in fields.items():
        event = _object(observations[name], {"observed_at_ms", "height"} | extra, f"observed {name}")
        _integer(event["observed_at_ms"], window["campaign_start_ms"], window["campaign_end_ms"],
                 label=f"{name} observation time")
        _integer(event["height"], low, high, label=f"{name} observation height")
    targets = plan["lifecycle_targets"]
    for name, target in (("partition", "fault_domain"), ("provider_loss", "provider_group"),
                         ("credential_rotation", "validator")):
        require(observations[name][target] == targets[target], f"{name} differs from its predeclared target")

    digests = report["evidence"]
    separate = {digests[name] for name in RESILIENCE_EVENTS}
    require(len(separate) == len(RESILIENCE_EVENTS)
            and not separate & {digests[name] for name in INDEPENDENT_INPUTS - RESILIENCE_EVENTS},
            "partition, provider loss, resumption and credential rotation require distinct retained receipts")
    resumed = observations["resumption"]
    require(resumed["height"] == report["lifecycle"]["resumed_at"], "resumption differs from the lifecycle checkpoint")
    for name in ("partition", "provider_loss"):
        event = observations[name]
        require(resumed[name + "_sha256"] == digests[name], f"resumption differs from the retained {name} receipt")
        require(resumed["observed_at_ms"] > event["observed_at_ms"] and resumed["height"] > event["height"],
                f"resumption does not follow the observed {name}")
    rotation = observations["credential_rotation"]
    require(rotation["height"] <= report["active_roster"]["height"]
            and rotation["observed_at_ms"] <= window["active_from_ms"],
            "credential rotation did not precede the common active observation")
    retired = _credential_keys(rotation["previous_credentials"]) - _credential_keys(rotation["current_credentials"])
    require(bool(retired), "credential rotation did not retire a signer credential")
    return retired


def _result(report, plan, plan_sha256, scope, window, limits):
    require(type(report) is dict and report.get("schema") == RESULT, "unsupported population observations")
    _object(report, {"schema", "scope", "plan_sha256", "recorded_at_ms", "observations_sha256", "observer_policy_sha256",
                     "first", "current", "active_roster", "lifecycle", "lifecycle_observations", "metrics", "evidence",
                     "registered_identities", "enrolled_validators"}, "population observations")
    require(codec.canonical(report["scope"]) == codec.canonical(scope) and report["plan_sha256"] == plan_sha256,
            "observations do not match the independently selected plan, source, and chain")
    _integer(report["recorded_at_ms"], window["campaign_end_ms"], label="observation completion time")
    require(report["observer_policy_sha256"] == plan["observer_policy_sha256"],
            "observations substituted the separately enrolled observer policy")

    low = _checkpoint(report["first"], scope["chain_id"])
    high = _checkpoint(report["current"], scope["chain_id"])
    require(high > low and report["first"]["block_id"] != report["current"]["block_id"],
            "reader did not supply advancing same-chain checkpoints")
    if scope["network"] == "SOV":
        require(low == 1, "protected SOV evidence must extend the first certified native block")
    roster = _object(report["active_roster"], {"height", "epoch", "registry_root"}, "shared active roster")
    _integer(roster["height"], low, high, label="active roster height")
    _integer(roster["epoch"], label="active roster epoch")
    _commitment(roster["registry_root"], "active validator registry")
    lifecycle = _object(report["lifecycle"], {"admit", "retire", "replace", "held_at", "resumed_at"},
                        "bounded same-chain lifecycle")
    for field, height in lifecycle.items():
        _integer(height, low, high, label=f"observed lifecycle height for {field}")
    require(lifecycle["held_at"] < lifecycle["resumed_at"]
            and len({lifecycle[k] for k in ("admit", "retire", "replace")}) == 3,
            "same-chain observations lack distinct roster changes and recovery")

    evidence = _object(report["evidence"], INDEPENDENT_INPUTS, "independent evidence references")
    for name in sorted(INDEPENDENT_INPUTS - {"commissioning"}):
        _hex(evidence[name], 64, name)
    require(evidence["independent_lifecycle_rehearsal"] != evidence["same_chain_lifecycle"],
            "the separately administered lifecycle rehearsal must have its own retained record")
    require(evidence["funding"] == plan["funding_review_sha256"], "observations substituted the reviewed funding")
    if scope["network"] != "SOV":
        require(evidence["commissioning"] is None, "a valueless result cannot present a commissioning receipt")
    else:
        _hex(evidence["commissioning"], 64, "independent production commissioning receipt")
    retired = _resilience(report, plan, window, low, high)

    observed = _object(report["metrics"], {"certified_settlements", *METRIC_LIMITS}, "measured bounds")
    for field in sorted(METRIC_LIMITS):
        _integer(observed[field], 1, limits[field], label=f"observed {field}")
    require(observed["p95_finality_ms"] <= observed["p99_finality_ms"], "invalid measured latency percentiles")
    settlements = _integer(observed["certified_settlements"], 1, label="certified settlements")
    duration = window["active_through_ms"] - window["active_from_ms"]
    throughput = settlements * 1_000_000 // duration
    _integer(throughput, limits["minimum_settlement_milli_tps"], label="measured settlement throughput")
    _integer(report["enrolled_validators"], limits["active_validators"], label="enrolled validator count")
    _integer(report["registered_identities"], report["enrolled_validators"], label="registered identity count")
    return throughput, retired


def _population(path, report, scope, window, limits, retired, *, certified_targets=None):
    commit = _hex(report["observations_sha256"], 64, "active observation stream")
    digest = sha256()
    active_roster = codec.canonical(report["active_roster"])
    validators, instances, keys = set(), set(), set()
    groups = {field: set() for field in ("site", "fault_domain", "provider_group", "operator", "administrator")}
    hosts = {}
    rotation = report["lifecycle_observations"]["credential_rotation"]
    committees = Counter()
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "observations must be a regular file")
        while row := stream.readline(OBSERVATION_BYTES + 1):
            require(len(row) <= OBSERVATION_BYTES and row.endswith(b"\n"), "unbounded or incomplete observation")
            digest.update(row)
            item = _object(codec.loads(row), {"validator", "instance_sha256", "credentials", "chain_id",
                            "host_sha256", *groups, "committee", "roster", "first_ms", "last_ms",
                            "committee_epoch", "participation_height", "max_gap_ms", "participation_sha256"},
                           "active observation")
            require(item["chain_id"] == scope["chain_id"], "active observation belongs to a different chain")
            require(codec.canonical(item["roster"]) == active_roster,
                    "active observation belongs to a different roster or epoch")
            validator = _identifier(item["validator"], "validator identity")
            instance = _hex(item["instance_sha256"], 64, "validator process identity")
            host = _hex(item["host_sha256"], 64, "reported host identity")
            placement = tuple(item[field] for field in ("site", "fault_domain", "provider_group"))
            require(hosts.setdefault(host, placement) == placement,
                    "one reported host has conflicting site, fault-domain or provider placements")
            _hex(item["participation_sha256"], 64, "observed certificate participation")
            _integer(item["participation_height"], report["active_roster"]["height"], report["current"]["height"],
                     "certificate participation height")
            family_keys = _credential_keys(item["credentials"])
            require(validator not in validators and instance not in instances and not keys & family_keys,
                    "duplicate validator, live instance or signing credential")
            require(not retired & family_keys, "a retired signer credential appears in active observations")
            if validator == rotation["validator"]:
                require(item["credentials"] == rotation["current_credentials"],
                        "the active validator has a different post-rotation credential pair")
            _integer(item["first_ms"], window["campaign_start_ms"], window["active_from_ms"], "active observation start")
            _integer(item["last_ms"], window["active_through_ms"], window["campaign_end_ms"], "active observation end")
            _integer(item["max_gap_ms"], 0, window["max_gap_ms"], "active observation gap")
            for name, values in groups.items():
                values.add(_identifier(item[name], name))
            committee = (_integer(item["committee_epoch"], 1, label="committee epoch"),
                         _identifier(item["committee"], "committee"))
            committees[committee] += 1
            require(committees[committee] <= limits["max_active_per_committee"],
                    "observed committee exceeds its predeclared capacity")
            validators.add(validator)
            instances.add(instance)
            keys.update(family_keys)
            if certified_targets is not None:
                target = item["participation_height"], validator
                certified_targets[target] = {name: item[name] for name in
                                             ("credentials", "committee", "committee_epoch", "participation_sha256")}
            require(len(validators) <= report["enrolled_validators"], "observed roles exceed the declared enrollment")

    require(digest.hexdigest() == commit, "active observation stream differs from its retained digest")
    require(len(validators) >= limits["active_validators"], "insufficient simultaneous active observations")
    require(len(groups["site"]) >= limits["sites"] and len(groups["operator"]) >= limits["operator_groups"]
            and len(groups["administrator"]) >= limits["administrative_domains"],
            "observations lack the planned site, operator or administrative coverage")
    resilience = report["lifecycle_observations"]
    require(resilience["partition"]["fault_domain"] in groups["fault_domain"]
            and resilience["provider_loss"]["provider_group"] in groups["provider_group"]
            and rotation["validator"] in validators, "active observations omit a planned lifecycle target")
    epochs = {epoch for epoch, _ in committees}
    require(len(epochs) >= limits["minimum_committee_epochs"], "observations do not cover the planned rotations")
    return {"instances": len(instances), "reported_committee_count": len(committees),
            "reported_host_count": len(hosts),
            "reported_committee_epoch_count": len(epochs),
            "largest_reported_committee": max(committees.values()),
            **{f"reported_{name}_count": len(values) for name, values in groups.items()}}


def _bind_certificate_duties(receipt, authenticated, targets, report, minimum_epochs):
    require(receipt["certificate_duties_sha256"] == report["evidence"]["certificate_participation"],
            "native certificate duties differ from the independently retained transcript digest")
    require(targets.keys() == authenticated.keys(), "an observation is missing its authenticated certificate duty")
    epochs = set()
    for location, observation in targets.items():
        duty = authenticated[location]
        require(all(duty[name] == observation[name] for name in ("credentials", "committee", "committee_epoch")),
                "observed role credentials or committee differ from the authenticated parent assignment")
        require(sha256(codec.canonical(duty)).hexdigest() == observation["participation_sha256"],
                "observed role does not bind the exact native certificate duty")
        epochs.add(duty["committee_epoch"])
    reached = sorted(epochs.intersection(receipt["changed_selection_epochs_with_certified_duty"]))
    require(len(reached) >= minimum_epochs,
            "certificate duties do not include the planned genuine committee changes and successor finality")
    return reached


def verify(plan_file, plan_sha256, report_file, report_sha256, observations, *, certificates=None):
    plan = _pinned(plan_file, plan_sha256, "prequalification plan")
    report = _pinned(report_file, report_sha256, "qualification observations")
    scope, window, limits = _plan(plan)
    throughput, retired = _result(report, plan, plan_sha256, scope, window, limits)
    targets = {} if certificates is not None else None
    active = _population(observations, report, scope, window, limits, retired, certified_targets=targets)
    result = {"schema": READBACK, "scope": scope, "plan_sha256": plan_sha256,
            "report_sha256": report_sha256, "observation_counts": active, "measured_settlement_milli_tps": throughput,
            "reported_registered_identities": report["registered_identities"],
            "reported_enrolled_validators": report["enrolled_validators"], "checkpoint": report["current"],
            "reported_operating_metrics": report["metrics"],
            "reported_lifecycle_receipts": {name: report["evidence"][name] for name in sorted(RESILIENCE_EVENTS)},
            "certificate_participation_verified": False, "physical_independence_verified": False,
            "lifecycle_observations_verified": False, "independent_acceptance_verified": False,
            "production_authorized": False}
    if certificates is not None:
        from . import validator_certificate_duties as native

        archive, seal_format, policy, bundle, at_unix = certificates
        genesis, fetch = native.read_archive(archive, seal_format)
        symbol = "TEST" if scope["network"] == "TEST" else "SOV"
        require(genesis.get("native_asset", {}).get("symbol") == symbol,
                "retained certificate chain is for a different network asset")
        witness = native.WitnessFiles(policy, bundle, plan["observer_policy_sha256"], at_unix)
        receipt, duties = native.replay(genesis, fetch, report["current"], first=report["first"], witness=witness,
                                        requested=targets, active_roster=report["active_roster"],
                                        minimum_eligible=report["enrolled_validators"],
                                        credential_rotation=report["lifecycle_observations"]["credential_rotation"])
        epochs = _bind_certificate_duties(receipt, duties, targets, report, limits["minimum_committee_epochs"])
        result.update(schema=CERTIFIED_READBACK, certificate_participation_verified=True,
                      certificate_checkpoint_witness_verified=receipt["checkpoint_witness_signatures_verified"],
                      certificate_duties_sha256=receipt["certificate_duties_sha256"],
                      verified_changed_selection_epochs=epochs, live_instances_verified=False,
                      producer_source_provenance_verified=False)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--native-archive", type=Path)
    parser.add_argument("--seal-format", choices=("native", "node-store", "component"), default="native")
    parser.add_argument("--witness-policy", type=Path)
    parser.add_argument("--witness-bundle", type=Path)
    parser.add_argument("--witness-at-unix", type=int)
    args = parser.parse_args()
    parts = (args.native_archive, args.witness_policy, args.witness_bundle)
    if any(parts) and not all(parts) or args.witness_at_unix is not None and not all(parts):
        parser.error("certified readback requires a native archive, witness policy and witness bundle")
    certificates = (parts[0], args.seal_format, parts[1], parts[2],
                    int(time()) if args.witness_at_unix is None else args.witness_at_unix) if all(parts) else None
    try:
        result = verify(args.plan, args.plan_sha256, args.report, args.report_sha256, args.observations,
                        certificates=certificates)
    except (KeyError, OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(codec.canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()

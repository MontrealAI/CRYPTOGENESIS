"""Reconstruct an execution review against exact proposed operator and launch inputs."""

from argparse import ArgumentParser
from hashlib import sha384, sha3_384
from os import fdopen, fstat
from pathlib import Path
from stat import S_ISREG

from cryptogenesis import state_pages
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _integer, _object, block_id
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_storage import regular_fd
from sovereign_compute import native, omega_commerce, omega_meter, wide_economy
from sovereign_compute.proof_bundle import load_history

from .native_history import NativeHistory, seal_reader

from . import production_profile


MANIFEST = "sovereign.compute-commissioning.v1"
PERFORMANCE = "sovereign.compute-mixed-workload-result.v1"
OPERATIONS = {"invocations", "module_changes", "job_settlements"}
COMMERCE_ACTIONS = {omega_commerce.BUY: "licences", omega_meter.FUND: "usage_funding",
                    omega_meter.OPERATE: "usage_operations"}
METERED_JOB_ACTIONS = {"job_dispute": "disputes", "job_review": "reviews", "job_cancel": "refunds",
                       "job_refund": "refunds", "job_settle": "settlements"}
COMMERCE_OPERATIONS = set(COMMERCE_ACTIONS.values()) | set(METERED_JOB_ACTIONS.values())
PLATFORMS = {"linux-x86-64", "linux-arm64"}


def commerce_operations(profile):
    if wide_economy.FIELD in profile:
        return COMMERCE_OPERATIONS | {"wide_" + operation for operation in wide_economy.OPERATIONS}
    return COMMERCE_OPERATIONS


def campaign_context(ledger, manifest, *, release, operations=OPERATIONS):
    fields = {"schema", "topology", "predecessor", "workload"}
    if "financial_destination" in manifest:
        fields.add("financial_destination")
    _object(manifest, fields, "Compute commissioning manifest")
    if "financial_destination" in manifest and "valueless_profile_progression" in ledger.genesis:
        raise LedgerError("financial admission requires its separately qualified fresh-genesis reference history")
    profile = ledger.compute_config() or {}
    if manifest["schema"] != MANIFEST or profile.get("profile") != native.STRICT_PROFILE:
        raise LedgerError("review requires the strict opt-in candidate")
    native.commitment(manifest["topology"])
    if "financial_destination" in manifest:
        destination = _object(manifest["financial_destination"], {"chain", "topology_sha256"}, "financial review destination")
        native.commitment(destination["chain"])
        if type(destination["topology_sha256"]) is not str or production_profile.TOPOLOGY.fullmatch(destination["topology_sha256"]) is None:
            raise LedgerError("financial commissioning requires the exact transport topology fingerprint")
    predecessor = manifest["predecessor"]
    if predecessor is not None:
        _object(predecessor, {"chain", "height", "tip", "root"}, "governed predecessor anchor")
        for name in ("chain", "tip", "root"):
            native.commitment(predecessor[name])
        _integer(predecessor["height"], 1, label="predecessor anchor height")
    workload = _object(manifest["workload"], {"minimum_accounts", "minimum_blocks", "minimum_ops_per_minute",
                                             "maximum_p95_ms", "maximum_peak_process_bytes"}, "prospective mixed workload")
    _integer(workload["minimum_accounts"], 1, ledger.account_capacity, "launch workload accounts")
    for name in ("minimum_blocks", "maximum_p95_ms", "maximum_peak_process_bytes"):
        _integer(workload[name], 1, label=name)
    _object(workload["minimum_ops_per_minute"], operations, "minimum launch mix")
    for label, quantity in workload["minimum_ops_per_minute"].items():
        _integer(quantity, 1, label=label)
    if type(release) is not str or production_profile.REVISION.fullmatch(release) is None:
        raise LedgerError("commissioning requires the exact reviewed source revision")
    return {"chain": ledger.chain_id, "genesis_profile": profile, "release": release, **manifest}


def verify(ledger, manifest, reviewer_policy, policy_pin, packet, files, *, release, now, protected_keys=()):
    context = campaign_context(ledger, manifest, release=release)
    commitment = digest("sovereign-strict-compute-commissioning-v1", context)
    statement = _object(_object(packet, label="admission dossier").get("statement"), label="admission statement")
    if statement.get("scope") != "execution" or statement.get("component") != native.STRICT_PROFILE:
        raise LedgerError("dossier reviews another execution scope or profile")
    dossier = production_profile.verify(ledger, reviewer_policy, policy_pin, packet, files,
                                         release=release, deployment=commitment, now=now, protected_keys=protected_keys)
    reviewed_performance(ledger, context, commitment, files["performance"], statement["evidence"]["performance"], OPERATIONS)
    return {"context": commitment, "dossier": dossier, "decision": "review-evidence-verified",
            "financial_activation": "held"}


def signed_artifact(path, fingerprint):
    with fdopen(regular_fd(Path(path)), "rb") as report:
        if not S_ISREG(fstat(report.fileno()).st_mode):
            raise LedgerError("signed evidence requires a regular file")
        raw = report.read(MAX_BYTES + 1)
    if sha384(raw).hexdigest() + ":" + sha3_384(raw).hexdigest() != fingerprint:
        raise LedgerError("evidence bytes differ from the signed review")
    return loads(raw)


def reviewed_performance(ledger, context, commitment, path, fingerprint, operations):
    result = signed_artifact(path, fingerprint)
    _object(result, {"schema", "context", "platforms"}, "signed mixed workload result")
    if result["schema"] != PERFORMANCE or result["context"] != commitment:
        raise LedgerError("performance result differs from the frozen commissioning context")
    results = _object(result["platforms"], PLATFORMS, "qualification platforms")
    requirements = context["workload"]
    certified_accounts = len(ledger.state["accounts"])
    pins = set()
    for value in results.values():
        _object(value, {"accounts", "blocks", "operations", "elapsed_ms", "p95_ms", "peak_process_bytes",
                        "state_root", "tip", "restart_recovered"}, "measured result")
        _integer(value["accounts"], requirements["minimum_accounts"], certified_accounts, "observed accounts")
        _integer(value["blocks"], requirements["minimum_blocks"], label="observed blocks")
        elapsed = _integer(value["elapsed_ms"], 1, label="measured duration")
        _integer(value["p95_ms"], 1, min(elapsed, requirements["maximum_p95_ms"]), "observed finality p95")
        _integer(value["peak_process_bytes"], 1, requirements["maximum_peak_process_bytes"], "observed memory peak")
        volumes = _object(value["operations"], operations, "observed operations")
        for name, required in requirements["minimum_ops_per_minute"].items():
            if 60_000 * _integer(volumes[name], 1, label=name) < required * elapsed:
                raise LedgerError("the measured workload falls below its frozen requirement")
        if value["restart_recovered"] is not True:
            raise LedgerError("review requires checkpoint and restart recovery")
        pins.add((native.commitment(value["state_root"]), native.commitment(value["tip"]), value["blocks"]))
    if len(pins) != 1:
        raise LedgerError("supported architectures did not reproduce the same certified history")
    if pins != {(ledger.state_commitment(), ledger.tip, ledger.height)}:
        raise LedgerError("reviewed results differ from the exact replayed history")
    return result


def resource_audit(source, pins, *, commerce=False):
    """Reconstruct signed resource ceilings and observed checkpoint costs without operator claims."""
    _object(pins, {"chain_id", "height", "tip", "root"}, "independent certified pins")
    height = _integer(pins["height"], 1, label="qualification history height")
    history = NativeHistory(read_json(source / "genesis.json"), pins["chain_id"], seal_reader(source / "seals"),
                            retain_blocks=False)
    config = history.ledger.genesis.get("native_compute", {})
    if config.get("profile") != native.STRICT_PROFILE:
        raise LedgerError("audited resource schedule requires the strict Compute profile")
    if commerce and not (omega_commerce.enabled(config) and omega_meter.enabled(config)):
        raise LedgerError("commerce audit requires the sealed licensing and metered escrow policies")
    actions, committed = {}, {}
    commerce_counts = dict.fromkeys(commerce_operations(config), 0)
    peak = dict.fromkeys(("block_bytes", "application_bytes", "application_pages", "declared_fuel",
                         "reserved_storage_bytes"), 0)
    totals = dict.fromkeys(("actions", "fees", "declared_fuel", "receipts_observed",
                           "receipts_missing", "known_fuel_used", "reverted_observed"), 0)
    for index in range(1, height + 1):
        seal = history.read_seal(index)
        candidate = block_id(seal["native_block"]["body"])
        chain, _ = history.advance(index, candidate)
        state = chain.state
        manifest = state_pages.index(state)
        rows = [row for row in seal["native_block"]["body"]["transactions"] if row["body"]["kind"] == "compute"]
        payloads = [row["body"]["payload"] for row in rows]
        receipts = [row for row in state["compute"]["receipts"].values() if row["height"] == index]
        reserved_fuel = sum(native.declared_fuel(payload) for payload in payloads)
        totals["actions"] += len(rows)
        totals["fees"] += sum(native.required_fee(config, payload) for payload in payloads)
        totals["declared_fuel"] += reserved_fuel
        totals["receipts_observed"] += len(receipts)
        totals["receipts_missing"] += len(rows) - len(receipts)
        totals["known_fuel_used"] += sum(row["fuel_used"] or 0 for row in receipts)
        totals["reverted_observed"] += sum(row["status"] == "reverted" for row in receipts)
        for item in receipts:
            if item["status"] == "committed":
                name = item["action"]
                committed[name] = committed.get(name, 0) + 1
        if commerce:
            _count_commerce(state["compute"], rows, index, commerce_counts)
        for payload in payloads:
            name = payload["action"]
            actions[name] = actions.get(name, 0) + 1
        app_layout = [row for row in state_pages.layout(manifest) if row[0] in state_pages.RECORD_RESERVES]
        reserved_bytes = sum(count * state_pages.RECORD_RESERVES[name] for name, _, count in app_layout)
        app_pages = sum((count + size - 1) // size for _, size, count in app_layout)
        if wide_economy.FIELD in config:
            count = len(state["compute"][wide_economy.FIELD])
            width = state_pages.WIDE_SECTION[1]
            app_pages += (count + width - 1) // width
            reserved_bytes += count * state_pages.WIDE_RECORD_RESERVE
        observed = {"block_bytes": len(canonical(seal)), "application_bytes": len(canonical(state["compute"])),
                    "application_pages": app_pages, "declared_fuel": reserved_fuel, "reserved_storage_bytes": reserved_bytes}
        for label, value in observed.items():
            peak[label] = max(peak[label], value)
    if chain.tip != native.commitment(pins["tip"]) or chain.state_commitment() != native.commitment(pins["root"]):
        raise LedgerError("resource measurements do not reproduce the independently supplied history pins")
    result = {"schema": "sovereign.compute-resource-audit.v1", "history": pins, "profile": config, "action_counts": actions,
            "committed_actions_observed": committed, "totals": totals, "peaks": peak, "financial_activation": "held"}
    if commerce:
        result["commerce_operations"] = commerce_counts
        if wide_economy.FIELD in config:
            result["wide_accounting"] = wide_economy.reconcile(chain)
    return result


def _count_commerce(compute, rows, height, counts):
    for row in rows:
        receipt = compute["receipts"].get(transaction_id(row))
        if receipt is None or receipt["height"] != height or receipt["status"] != "committed":
            continue
        payload = row["body"]["payload"]
        action = payload["action"]
        if action in COMMERCE_ACTIONS:
            counts[COMMERCE_ACTIONS[action]] += 1
        elif action == wide_economy.ACTION:
            counts["wide_" + receipt[wide_economy.FIELD]["operation"]] += 1
        elif action in METERED_JOB_ACTIONS and compute["jobs"][payload["input"]["job"]].get("meter") is not None:
            counts[METERED_JOB_ACTIONS[action]] += 1


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("commitment", "verify", "resource-audit"))
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--commerce", action="store_true", help="prepare the separate Ω Assets application evidence")
    args = parser.parse_args(argv)
    if args.commerce and args.action == "verify":
        parser.error("use qualification.commerce_admission to verify the application and core dossiers")
    request = read_json(args.request)
    if args.action == "resource-audit":
        result = resource_audit(Path(request["history"]), request["pins"], commerce=args.commerce)
        print(canonical(result).decode("ascii"))
        return
    ledger = load_history(Path(request["history"]), request["pins"])
    manifest, release = request["manifest"], request["release"]
    if args.action == "commitment":
        if args.commerce:
            from .commerce_admission import context_commitment

            _, commitment = context_commitment(ledger, manifest, release)
        else:
            context = campaign_context(ledger, manifest, release=release)
            commitment = digest("sovereign-strict-compute-commissioning-v1", context)
        result = {"context": commitment}
    else:
        result = verify(ledger, manifest, request["reviewers"], request["reviewers_pin"], request["dossier"],
                        request["files"], release=release, now=request["review_time"],
                        protected_keys=request.get("protected_keys", ()))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()

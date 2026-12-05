"""Record read-only trust inventories from independently pinned native checkpoints."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import _integer, _object
from cryptogenesis.research_storage import read_bounded, retain, retained
from cryptogenesis.source_monitor import MonitorBusy, lock, private_state, save_cursor
from cryptogenesis.wallet import read_json
from .checkpoint_sync import HEAD_FIELDS, state_head
from .native_history import NativeHistory, seal_reader


CURSOR_SCHEMA = "sovereign.native-trust-watch-cursor.v1"
RECEIPT_SCHEMA = "sovereign.native-trust-watch.v1"
DEFAULT_REPLAY_BUDGET = 128
EXECUTABLE_BYTES = 16 * 1024 * 1024


def checked_pin(pin):
    _object(pin, HEAD_FIELDS, "independent native checkpoint")
    _integer(pin["height"], label="independent native height")
    for field in ("chain_id", "block_id", "state_root"):
        _commitment(pin[field], field)
    return pin


def policy_groups(accounts, field):
    groups = Counter((tuple(sorted(entry[field]["keys"])), entry[field]["threshold"])
                     for entry in accounts.values() if field in entry)
    return [{"algorithms": list(algorithms), "threshold": threshold, "accounts": count}
            for (algorithms, threshold), count in sorted(groups.items())]


def named_policies(policies):
    return {role: {"algorithms": sorted(policy["keys"]), "threshold": policy["threshold"],
                   "version": policy["version"], "policy_sha256": sha256(canonical(policy)).hexdigest()}
            for role, policy in sorted(policies.items())}


def inventory(ledger):
    # The replay alone owns this state. Only public, bounded summaries are retained.
    state = ledger._state
    genesis = ledger._genesis
    governors = state.get("governors", state["validators"])
    accounts = state["accounts"]
    recovery = policy_groups(accounts, "recovery")
    config = ledger.compute_config() or {}
    return {
        "authorization": {"launch_profile": genesis.get("launch_profile"),
                          "round_profile": genesis.get("round_protocol"),
                          "algorithms": sorted(ledger.active_algorithms),
                          "retired_families": sorted(state["retired_families"])},
        "validator_roles": {"quorum": ledger.quorum, "policies": named_policies(state["validators"])},
        "governance_roles": {"source": "separate" if "governors" in state else "validator-roles",
                             "quorum": (2 * len(governors)) // 3 + 1, "policies": named_policies(governors)},
        "wallet_roles": {"accounts": len(accounts), "spend": policy_groups(accounts, "policy"),
                         "recovery": recovery,
                         "without_prepared_recovery": len(accounts) - sum(group["accounts"] for group in recovery)},
        "runtime_profiles": {"compute": config.get("profile"), "evm": config.get("evm")},
    }


def local_verifier(backend):
    binary = getattr(backend, "binary", None)
    sha = sha256(read_bounded(Path(binary), EXECUTABLE_BYTES)).hexdigest() if binary else None
    return {"kind": type(backend).__name__, "reported_version": backend.version, "openssl_cli_sha256": sha,
            "boundary": "The executable digest does not cover linked libraries, modules, or operating-system trust."}


def read_receipt(root, identity):
    record = retained(root / "receipts", identity)
    if (type(record) is not dict or record.get("schema") != RECEIPT_SCHEMA
            or record.get("approval_authority") is not False):
        raise ValueError("expected a retained native trust receipt")
    checked_pin(record.get("checkpoint"))
    view = _object(record.get("inventory"), label="retained role inventory")
    if sha256(canonical(view)).hexdigest() != record.get("inventory_sha256"):
        raise ValueError("retained trust inventory commitment differs")
    return record


def current(root):
    try:
        cursor = loads(read_bounded(root / "cursor.json", 4096))
    except FileNotFoundError:
        return None, None
    _object(cursor, {"schema", "receipt"}, "native trust watch cursor")
    if cursor["schema"] != CURSOR_SCHEMA:
        raise ValueError("unexpected native trust watch cursor")
    identity = cursor["receipt"]
    result = read_receipt(root, identity)
    if result.get("previous_receipt") is not None:
        prior = read_receipt(root, result["previous_receipt"])["checkpoint"]
        head = result["checkpoint"]
        if prior["chain_id"] != head["chain_id"] or prior["height"] >= head["height"]:
            raise ValueError("retained native trust receipt lineage differs")
    return identity, result


def verify_inventory(genesis, seals, pin, previous):
    history = NativeHistory(read_json(genesis), pin["chain_id"], seal_reader(seals), retain_blocks=False)
    try:
        if previous is not None:
            ancestor = previous["checkpoint"]
            state, _ = history.advance(ancestor["height"], ancestor["block_id"])
            if state_head(state) != ancestor or inventory(state) != previous["inventory"]:
                raise ValueError("native evidence differs from the previously observed inventory")
        state, _ = history.advance(pin["height"], pin["block_id"])
        if state_head(state) != pin:
            raise ValueError("native state does not match the independently retained checkpoint")
        return inventory(state), local_verifier(state.crypto)
    finally:
        history.close()


def observe(state, genesis, seals, pin, *, replay_budget=DEFAULT_REPLAY_BUDGET, expected_latest=None):
    pin = checked_pin(pin)
    if pin["height"] > _integer(replay_budget, 1, label="authorized replay budget"):
        raise ValueError("native checkpoint exceeds the per-run replay budget")
    root = private_state(state)
    with lock(root):
        prior_id, previous = current(root)
        if expected_latest is not None and expected_latest != prior_id:
            raise ValueError("native trust cursor differs from the independently retained receipt")
        if previous is not None:
            last = previous["checkpoint"]
            if pin == last:
                return {"status": "already-observed", "receipt": prior_id, "checkpoint": pin}
            if pin["chain_id"] != last["chain_id"] or pin["height"] <= last["height"]:
                raise ValueError("a later checkpoint on the enrolled native chain is required")
        view, verifier = verify_inventory(genesis, seals, pin, previous)
        changed = [] if previous is None else sorted(section for section in view
                                                     if view[section] != previous["inventory"][section])
        receipt = {
            "schema": RECEIPT_SCHEMA, "approval_authority": False, "checkpoint": pin, "previous_receipt": prior_id,
            "inventory": view, "inventory_sha256": sha256(canonical(view)).hexdigest(), "local_verifier": verifier,
            "sections_for_review": changed,
            "unobserved": ["external witness administrations", "physical key custody", "peer transport",
                           "external signing devices", "interoperability", "release signing"],
        }
        identity = retain(root / "receipts", receipt)
        save_cursor(root, {"schema": CURSOR_SCHEMA, "receipt": identity})
        return {"status": "observed", "receipt": identity, "checkpoint": pin, "sections_for_review": changed}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    advance = commands.add_parser("observe")
    for name in ("state", "genesis", "seals", "pin"):
        advance.add_argument("--" + name, type=Path, required=True)
    advance.add_argument("--replay-budget", type=int, default=DEFAULT_REPLAY_BUDGET)
    advance.add_argument("--expected-latest", metavar="RECEIPT_SHA256")
    show = commands.add_parser("show")
    show.add_argument("--state", type=Path, required=True)
    show.add_argument("--receipt", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "observe":
            result = observe(args.state, args.genesis, args.seals, read_json(args.pin),
                             replay_budget=args.replay_budget, expected_latest=args.expected_latest)
        else:
            result = read_receipt(private_state(args.state), args.receipt)
    except MonitorBusy:
        result = {"status": "already-running"}
    except (OSError, ValueError) as error:
        parser.exit(1, f"native trust watch: {error}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Verify a certified SOV roster cutover and its exact old and new peer topologies."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
from time import time

from cryptogenesis import dynamic_roster_policy, history, native_committee_handoff, validator_registry_governance
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import LedgerError, SOV_DYNAMIC_ROSTER_OPERATION
from cryptogenesis.peer_tls import read_topology
from cryptogenesis.wallet import read_json

from .native_history import NativeHistory, seal_reader
from .unified_network import StandardCrypto, verify_certified


CUTOVER_ACTIONS = {"add", "retire", "replace", "rotate", "set_payee", native_committee_handoff.ROTATE}


def _check_committee_leaves(topology, state):
    evidence = state[dynamic_roster_policy.FIELD][dynamic_roster_policy.OPERATORS]
    for role, endpoint in topology.endpoints.items():
        if evidence[role]["transport"] != digest("native-committee-transport-leaf-v1", endpoint.pin):
            raise LedgerError("committee topology leaf differs from the certified operator transport commitment")
    reservations = state.get(validator_registry_governance.FIELD, {})
    if reservations:
        usable = {digest("native-committee-transport-leaf-v1", pin) for pin in topology.allowed_clients()}
        if any(row["exited"] and row["transport"] in usable for row in reservations.values()):
            raise LedgerError("committee topology reuses a permanently exited transport credential")


def verify(genesis, read_seal, witness_policy, witness_pin, bundle, predecessor, predecessor_pin, successor,
           *, at_unix, retained=None, backend=None):
    """Verify the cutover with a separate witness and externally retained predecessor pin."""
    backend = StandardCrypto() if backend is None else backend
    anchor, keys = history.authenticate(witness_policy, witness_pin, bundle, at_unix=at_unix,
                                        minimum_height=2, previous=retained, backend=backend)
    history.require_dual_family_witnesses(witness_policy)
    chain_id, height = anchor["chain_id"], anchor["height"]
    with closing(NativeHistory(genesis, chain_id, read_seal, retain_blocks=False,
                               backend=backend, witness_keys=keys)) as replay:
        if not replay.ledger.dynamic_sov_roster:
            raise LedgerError("certified handoff requires the dynamic SOV roster profile")
        if retained is not None and retained["height"] < height:
            replay.advance(retained["height"], retained["block_id"])
            if replay.ledger.state_commitment() != retained["state_root"]:
                raise LedgerError("topology handoff does not extend the retained witnessed state")
        seal = read_seal(height)
        body = seal["native_block"]["body"]
        replay.advance(height - 1, body["parent_hash"])
        parent = replay.ledger
        advanced = verify_certified(parent, seal, witness_keys=keys)
        if (advanced.height, advanced.tip, advanced.state_commitment()) != (
                height, anchor["block_id"], anchor["state_root"]):
            raise LedgerError("certified cutover differs from the independent witness")

    transactions = body["transactions"]
    if len(transactions) != 1 or transactions[0]["body"]["kind"] != SOV_DYNAMIC_ROSTER_OPERATION:
        raise LedgerError("the witnessed block must be the certified roster cutover")
    change = transactions[0]["body"]["payload"]["change"]["kind"]
    if change not in CUTOVER_ACTIONS:
        raise LedgerError("the witnessed operation did not change the roster or its approved assignments")
    old, new = parent.state, advanced.state
    scope = new["validator_roster_scope"]
    previous_scope = old.get("validator_roster_scope")
    if previous_scope is not None and previous_scope["topology_sha256"] != predecessor_pin:
        raise LedgerError("predecessor topology pin differs from the certified parent")
    prior = read_topology(predecessor, predecessor_pin, chain_id)
    current = read_topology(successor, scope["topology_sha256"], chain_id)
    old_roles, new_roles = old["validators"], new["validators"]
    if (prior.endpoints.keys() != old_roles.keys() or current.endpoints.keys() != new_roles.keys()
            or not prior.observer_pins or not current.observer_pins):
        raise LedgerError("the pinned peer and observer topologies must match the certified rosters")

    rotation = change == native_committee_handoff.ROTATE
    if rotation:
        _check_committee_leaves(prior, old)
        _check_committee_leaves(current, new)
    departed = old_roles.keys() - new_roles.keys()
    rotated = {role for role in old_roles.keys() & new_roles.keys() if old_roles[role] != new_roles[role]}
    allowlist = set(current.allowed_clients())
    if set(prior.observer_pins) & (allowlist - set(current.observer_pins)):
        raise LedgerError("a predecessor observer certificate was reassigned to a validator")
    for role, endpoint in prior.endpoints.items():
        retained_leaves = (
            set(current.endpoints[role].pins()) if role in new_roles and role not in rotated else set()
        )
        if (set(endpoint.pins()) - retained_leaves) & allowlist:
            raise LedgerError("active transport reuses a retired or rotated certificate leaf")
    report = {
        "schema": "sovereign.dynamic-roster-handoff.v1",
        "checkpoint": anchor,
        "parent": parent.tip,
        "previous_topology_sha256": predecessor_pin,
        "topology_sha256": scope["topology_sha256"],
        "epoch": scope["epoch"],
        "change": change,
        "old_quorum": parent.quorum,
        "new_quorum": advanced.quorum,
        "roles": sorted(new_roles),
        "joined": sorted(new_roles.keys() - old_roles.keys()),
        "retired": [] if rotation else sorted(departed),
        "rotated": sorted(rotated),
        "voting_authorized": False,
    }
    if rotation:
        report["departed_committee"] = sorted(departed)
        report["selection_epoch"] = new[native_committee_handoff.FIELD]["selection_epoch"]
    return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("seals", type=Path)
    parser.add_argument("--witness-policy", type=Path, required=True)
    parser.add_argument("--witness-pin", required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--previous-anchor", type=Path)
    parser.add_argument("--previous-topology", type=Path, required=True)
    parser.add_argument("--previous-topology-pin", required=True)
    parser.add_argument("--topology", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = verify(read_json(args.genesis), seal_reader(args.seals), read_json(args.witness_policy),
                        args.witness_pin, read_json(args.checkpoint), args.previous_topology,
                        args.previous_topology_pin, args.topology, at_unix=int(time()),
                        retained=read_json(args.previous_anchor) if args.previous_anchor else None)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(report).decode("ascii"))


if __name__ == "__main__":
    main()

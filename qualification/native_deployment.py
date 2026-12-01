"""Verify public native deployment inputs and model declared outages."""

from argparse import ArgumentParser
from contextlib import ExitStack
from ipaddress import ip_address
import json
from pathlib import Path
import re
import subprocess

from cryptogenesis import archive, codec, deployment_preflight as legacy, history, pin_floor, wallet
from cryptogenesis.peer_tls import certificate_pin, read_topology

from .faest_bridge import open_bridge as open_faest
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_network import CachedCrypto
from .unified_rules import UnifiedLedger


PLAN = "cryptogenesis.native-deployment-plan.v1"
REPORT = "cryptogenesis.native-deployment-preflight.v1"
GROUPS = (*legacy.GROUPS, "custodians")
FIELDS = (*legacy.DOMAINS, "control_plane", "time", "storage", "transport_maintenance")


def digest(plan):
    return codec.digest("sovereign-native-deployment-plan", plan)


def _parse_links(links, validators, dependencies):
    history._fields(links, validators, "declared native validator paths")
    for source, peers in links.items():
        if type(peers) is not dict or not peers.keys() <= validators - {source}:
            raise ValueError("a declared native path must lead to a different active validator")
        for domains in peers.values():
            if type(domains) is not list or not 1 <= len(domains) <= 4:
                raise ValueError("native validator path requires one to four dependency labels")
            for label in domains:
                legacy._label(label)
            if len(set(domains)) != len(domains):
                raise ValueError("duplicate native validator path dependency")
            dependencies.update(domains)


def _component(survivors, links, removed):
    """Largest directly and mutually connected voter group, without relay assumptions."""
    working = {source: {target for target, conditions in links[source].items()
                        if target in survivors and removed.isdisjoint(conditions)} for source in survivors}
    choices = sorted(survivors)
    best = []
    # At most seven validators. Exact clique search avoids assuming that a
    # transitive path relays every protocol message or proposal.
    for mask in range(1, 1 << len(choices)):
        group = [name for index, name in enumerate(choices) if mask & (1 << index)]
        if len(group) > len(best) and all(set(group) - {name} <= working[name] for name in group):
            best = group
    return best


def simulate(plan, validator_quorum, witness_quorum, custodian_quorum):
    """Measure required quorums under each declared loss and supplied joint losses."""
    roles = {group: plan[group] for group in GROUPS}
    required = {"validators": validator_quorum, "witnesses": witness_quorum,
                "custodians": custodian_quorum, "pin_distributors": 1}
    indexes = legacy._failure_domain_memberships(roles)
    dependencies = set(indexes)
    path_dependencies = set()
    links = plan["validator_paths"]
    _parse_links(links, roles["validators"].keys(), path_dependencies)
    if len(path_dependencies) > 16:
        raise ValueError("declare at most 16 distinct native path dependencies")
    dependencies.update(path_dependencies)

    def outage(lost):
        removed = set(lost)
        affected = set().union(*(indexes.get(label, set()) for label in removed))
        remaining_validators = {role for role in roles["validators"] if ("validators", role) not in affected}
        reachable = _component(remaining_validators, links, removed)
        counts = {group: len(members) - sum(failed_group == group for failed_group, _ in affected)
                  for group, members in roles.items()}
        counts["validators"] = len(reachable)
        deficit = sorted(group for group in GROUPS if counts[group] < required[group])
        return {"lost": list(lost), "remaining_counts": counts, "validator_hosts_remaining": len(remaining_validators),
                "direct_validator_group": reachable, "deficits": deficit}

    joint_losses = plan["joint_losses"]
    if type(joint_losses) is not list or len(joint_losses) > 32:
        raise ValueError("declare at most 32 compound outages")
    checked = set()
    for joint in joint_losses:
        if type(joint) is not list or not 2 <= len(joint) <= 8:
            raise ValueError("each compound outage must name two to eight distinct declared dependencies")
        for label in joint:
            legacy._label(label)
        case = tuple(sorted(set(joint)))
        if len(case) != len(joint) or not set(case) <= dependencies or case in checked:
            raise ValueError("invalid or duplicate compound outage")
        checked.add(case)
    cases = [outage(case) for case in ((), *((label,) for label in sorted(dependencies)), *sorted(checked))]
    return {"required": required, "nominal": cases[0], "single": cases[1:1 + len(dependencies)],
            "joint": cases[1 + len(dependencies):], "blocking_outages": [case["lost"] for case in cases if case["deficits"]]}


def _roles(plan, group, identities=None):
    members = plan[group]
    if identities is not None:
        history._fields(members, identities, f"planned native {group}")
    elif type(members) is not dict or not 1 <= len(members) <= 8:
        raise ValueError("declare one to eight independent pin distribution roles")
    for name, domains in members.items():
        legacy._label(name)
        history._fields(domains, FIELDS, "native deployment dependencies")
        for label in domains.values():
            legacy._label(label)


def _check_leaf(path, ca, name):
    alt_names = subprocess.run(["openssl", "x509", "-in", str(path), "-noout", "-ext", "subjectAltName"],
                               capture_output=True, text=True, timeout=4, check=True).stdout
    if name not in re.findall(r"(?:^\s*|,\s*)DNS:([a-zA-Z0-9.-]+)(?=\s*,|\s*$)", alt_names, re.MULTILINE):
        raise ValueError("native peer certificate needs the exact DNS subject alternative name")
    for purpose, hostname in (("sslserver", ("-verify_hostname", name)), ("sslclient", ())):
        command = ["openssl", "verify", "-no-CApath", "-no-CAstore", "-CAfile", str(ca),
                   "-x509_strict", "-purpose", purpose, *hostname, "--", str(path)]
        if subprocess.run(command, capture_output=True, timeout=4).returncode:
            raise ValueError("native peer leaf does not verify for its CA, TLS purpose, and topology name")


def verify(plan, topology_path, certificates, ca, genesis, possession, archive_path, witness_policy, pin_policy,
           crypto, *, expected_plan, expected_chain, expected_release, expected_topology, expected_node_ca,
           expected_witness_policy, expected_pin_policy, expected_tip=None):
    """Bind public certificates and role inventory to a valueless genesis and trusted release."""
    history._fields(plan, ("schema", "chain_id", "release_commit", "topology_sha256", "node_ca_sha256",
                           "witness_policy_digest", "pin_policy_digest", "validator_paths", "joint_losses", *GROUPS),
                    "native deployment plan")
    history._commitment(expected_plan, "independently retained deployment plan digest")
    if (type(expected_release) is not str or not legacy.COMMIT.fullmatch(expected_release)
            or digest(plan) != expected_plan
            or (plan["schema"], plan["chain_id"], plan["release_commit"], plan["topology_sha256"], plan["node_ca_sha256"],
                plan["witness_policy_digest"], plan["pin_policy_digest"]) !=
               (PLAN, expected_chain, expected_release, expected_topology, expected_node_ca,
                expected_witness_policy, expected_pin_policy)):
        raise ValueError("native deployment plan differs from the independently retained pins")
    if certificate_pin(ca) != expected_node_ca:
        raise ValueError("peer CA certificate differs from its independent commitment")

    topology = read_topology(topology_path, expected_topology, expected_chain)
    history._fields(certificates, topology.endpoints, "native peer public certificate files")
    for role, endpoint in topology.endpoints.items():
        if certificate_pin(certificates[role]) != endpoint.pin:
            raise ValueError("native peer leaf certificate differs from its topology commitment")
        _check_leaf(certificates[role], ca, endpoint.name)

    initial = UnifiedLedger(genesis, crypto)
    if initial.chain_id != expected_chain or initial.validator_count not in (4, 7):
        raise ValueError("native valueless genesis differs from its trusted commitment or roster size")
    initial.verify_genesis_possession(possession)
    witness_keys = history.validate_policy(witness_policy, expected_witness_policy, crypto.standard)
    custodian_keys = pin_floor._policy(pin_policy, expected_pin_policy, expected_witness_policy, crypto.standard)
    if witness_policy["chain_id"] != expected_chain or pin_policy["chain_id"] != expected_chain:
        raise ValueError("witness and custodian policies must name the same valueless chain")
    if not witness_keys.isdisjoint(custodian_keys):
        raise ValueError("witness and custodian credentials must be separate")
    separate_keys = witness_keys | custodian_keys
    history._check_no_role_overlap(initial.state, separate_keys)

    ledger = initial
    if archive_path is not None:
        history._commitment(expected_tip, "independently retained native archive tip")
        ledger = archive.verify_archive(archive_path, expected_chain_id=expected_chain, expected_tip=expected_tip,
                                        crypto=crypto, ledger_type=UnifiedLedger,
                                        observe_state=history._observes_history(separate_keys))
    elif expected_tip is not None:
        raise ValueError("a native archive is required to check a supplied tip")
    validators = ledger.state["validators"].keys()
    _roles(plan, "validators", validators)
    _roles(plan, "witnesses", witness_policy["witnesses"].keys())
    _roles(plan, "custodians", pin_policy["witnesses"].keys())
    _roles(plan, "pin_distributors")
    names = [role for group in GROUPS for role in plan[group]]
    if len(set(names)) != len(names):
        raise ValueError("validator, witness, custodian and pin distribution role identities must be separate")
    if not validators <= topology.endpoints.keys():
        raise ValueError("each active native validator requires a pinned peer endpoint")
    retired = sorted(set(ledger.state["retired_validators"]) & topology.endpoints.keys())
    launch_missing = sorted(initial.state["validators"].keys() - topology.endpoints.keys())
    model = simulate(plan, ledger.quorum, witness_policy["witness_threshold"], pin_policy["witness_threshold"])
    nonroutable = sorted(role for role in validators if not _planned_endpoint(topology.endpoints[role].address))
    # The current independent peer starts from a topology containing every
    # genesis validator. After an authenticated native seat replacement, an
    # active-only topology is useful for planning but cannot satisfy that gate.
    blocked = any((model["blocking_outages"], nonroutable, retired, launch_missing))
    return {"schema": REPORT, "verdict": "BLOCKED" if blocked else "PARTIALLY VERIFIED",
            "transcript": {"release_commit": expected_release, "topology_sha256": expected_topology,
                           "node_ca_sha256": expected_node_ca,
                           "plan_digest": expected_plan, "chain_id": expected_chain, "active_height": ledger.height,
                           "active_tip": ledger.tip, "native_archive_replayed": archive_path is not None,
                           "genesis_possession_verified": True, "peer_leaf_pins_verified": len(certificates),
                           "single_peer_ca": True,
                           "separate_witness_and_custody_policies_verified": True},
            "declared_availability": model, "nonroutable_active_peers": nonroutable,
            "retired_transport_roles_still_pinned": retired, "genesis_roles_missing_for_current_peer_start": launch_missing,
            "permanent_operation": "NOT VERIFIED", "native_witnessed_checkpoint": "NOT VERIFIED",
            "scope": "public ceremony evidence and declared loss model"}


def _planned_endpoint(value):
    address = ip_address(value)
    address = getattr(address, "ipv4_mapped", None) or address
    return not any((address.is_loopback, address.is_unspecified, address.is_multicast,
                    address.is_link_local, address.is_reserved))


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("digest").add_argument("plan", type=Path)
    check = commands.add_parser("verify")
    for field in ("plan", "topology", "ca", "genesis", "genesis-possession", "witness-policy", "pin-policy",
                  "sqisign-archive", "faest-archive", "cmake-root", "archive", "output"):
        check.add_argument(f"--{field}", type=Path, required=field not in ("cmake-root", "archive", "output"))
    check.add_argument("--peer-leaf", nargs=2, metavar=("ROLE", "CERTIFICATE"), action="append", required=True)
    for field in ("plan", "chain", "release", "topology", "node-ca", "witness-policy", "pin-policy", "tip"):
        check.add_argument(f"--expected-{field}", required=field != "tip")
    args = parser.parse_args(argv)
    try:
        plan = wallet.read_json(args.plan)
        if args.command == "digest":
            print(digest(plan))
            return 0
        certificates = {role: Path(path) for role, path in args.peer_leaf}
        if len(certificates) != len(args.peer_leaf):
            raise ValueError("a peer public certificate was supplied twice")
        with ExitStack() as stack:
            sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            faest = stack.enter_context(open_faest(args.faest_archive))
            result = verify(plan, args.topology, certificates, args.ca, wallet.read_json(args.genesis),
                            wallet.read_json(args.genesis_possession), args.archive, wallet.read_json(args.witness_policy),
                            wallet.read_json(args.pin_policy), CachedCrypto(sqisign, faest),
                            expected_plan=args.expected_plan, expected_chain=args.expected_chain,
                            expected_release=args.expected_release, expected_topology=args.expected_topology,
                            expected_node_ca=args.expected_node_ca,
                            expected_witness_policy=args.expected_witness_policy, expected_pin_policy=args.expected_pin_policy,
                            expected_tip=args.expected_tip)
        if args.output:
            wallet.write_json(args.output, result)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 2 if result["verdict"] == "BLOCKED" else 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"native deployment preflight refused: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())

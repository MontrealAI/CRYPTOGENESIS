"""Exercise public preflight against certified valueless archives and isolated TLS fixtures."""

from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cryptogenesis import history, wallet
from cryptogenesis.archive import verify_archive
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from cryptogenesis.peer_tls import certificate_pin

from .faest_bridge import open_bridge as open_faest
from .native_deployment import FIELDS, GROUPS, PLAN, digest, verify
from .peer_tls_fixture import lab_transport
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_network import CachedCrypto
from .unified_rules import UnifiedLedger


def _policy(chain, names, quorum, backend):
    return {"schema": history.POLICY, "chain_id": chain, "version": 1, "witness_threshold": quorum,
            "minimum_height": 1, "maximum_age_seconds": 120,
            "witnesses": {name: {"threshold": 2, "keys": {suite: backend.generate(suite).public_key
                                                         for suite in PQ_ONLY_ALGORITHMS}}
                          for name in names}}


def _plan(roles, chain, release, topology_digest, ca_digest, witness_digest, pin_digest):
    plan = {"schema": PLAN, "chain_id": chain, "release_commit": release, "topology_sha256": topology_digest,
            "node_ca_sha256": ca_digest, "witness_policy_digest": witness_digest, "pin_policy_digest": pin_digest,
            "joint_losses": []}
    for group in GROUPS:
        plan[group] = {name: {field: f"{field}-{index}" for field in FIELDS}
                       for index, name in enumerate(roles[group], start=1)}
    validators = roles["validators"]
    plan["validator_paths"] = {
        source: {target: [f"network-{index}"] for index, target in enumerate(validators, start=1) if target != source}
        for source in validators
    }
    return plan


def exercise(directory, output, backend, release):
    genesis = wallet.read_json(directory / "genesis.json")
    possession = wallet.read_json(directory / "genesis-possession.json")
    report = wallet.read_json(directory / "report.json")
    pin = report["tip"]
    initial = UnifiedLedger(genesis, backend)
    chain = initial.chain_id
    size = initial.validator_count
    # The terminal roster has a new seat in the migration fixture. Discover it
    # from the certified archive before constructing the separate declaration.
    archived = directory / "ledger.jsonl"
    terminal = verify_archive(archived, expected_chain_id=chain, expected_tip=pin, crypto=backend, ledger_type=UnifiedLedger)
    roles = {"validators": sorted(terminal.state["validators"]),
             "witnesses": [f"witness-{number}" for number in range(1, 5)],
             "custodians": [f"custodian-{number}" for number in range(1, 5)],
             "pin_distributors": ["pin-1", "pin-2"]}
    witness = _policy(chain, roles["witnesses"], 3, backend.standard)
    custodian = _policy(chain, roles["custodians"], 3, backend.standard)
    witness_digest, pin_digest = history.policy_digest(witness), history.policy_digest(custodian)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    cls = {"genesis": directory / "genesis.json", "genesis_possession": directory / "genesis-possession.json"}
    for label, path in cls.items():
        wallet.write_json(output / f"{label}.json", wallet.read_json(path))
    wallet.write_json(output / "witness-policy.json", witness)
    wallet.write_json(output / "pin-policy.json", custodian)
    with TemporaryDirectory(prefix="native-deployment-leaf-") as folder:
        # RFC 5737 documentation addresses are labels for a prospective plan.
        # No outbound connection or listener is created by this rehearsal.
        all_validators = sorted(set(roles["validators"]) | initial.state["validators"].keys())
        addressing = {name: (f"192.0.2.{index}", 7443) for index, name in enumerate(all_validators, start=1)}
        transport = lab_transport(Path(folder) / "tls", addressing)
        all_certificates = {name: output / f"{name}.pem" for name in all_validators}
        certificates = {name: all_certificates[name] for name in roles["validators"]}
        for name, target in all_certificates.items():
            target.write_bytes(transport.credentials[name].certificate.read_bytes())
        ca = output / "ca.pem"
        ca.write_bytes(transport.credentials[roles["validators"][0]].ca.read_bytes())
        full_topology = {"format": "cryptogenesis.peer-topology.v1", "chain_id": chain,
                         "peers": {name: {field: getattr(endpoint, field)
                                          for field in ("address", "port", "name", "pin")}
                                   for name, endpoint in transport.endpoints.items()},
                         "observer_pins": []}
        topology = {**full_topology, "peers": {name: full_topology["peers"][name] for name in roles["validators"]}}
        topology_path = output / "topology.json"
        wallet.write_json(topology_path, topology)
        topo_digest, ca_digest = sha256(topology_path.read_bytes()).hexdigest(), certificate_pin(ca)

    base = _plan(roles, chain, release, topo_digest, ca_digest, witness_digest, pin_digest)
    scenarios = {"distinct": base, "shared-provider": deepcopy(base), "shared-control-plane": deepcopy(base),
                 "partition-paths": deepcopy(base), "joint-provider": deepcopy(base), "loopback": deepcopy(base)}
    scenarios["joint-provider"]["joint_losses"] = [["hosting-1", "hosting-2"], ["hosting-1", "hosting-2", "hosting-3"]]
    for group in GROUPS:
        for name in roles[group]:
            scenarios["shared-provider"][group][name]["hosting"] = "shared-provider"
            scenarios["shared-control-plane"][group][name]["control_plane"] = "shared-control-plane"
    sides = roles["validators"][:size // 2], roles["validators"][size // 2:]
    for source, peers in scenarios["partition-paths"]["validator_paths"].items():
        for target in peers.keys() - set(sides[1] if source in sides[1] else sides[0]):
            peers[target] = ["shared-route"]
    loopback_topology = deepcopy(topology)
    for index, entry in enumerate(loopback_topology["peers"].values(), start=1):
        entry["address"] = f"127.0.0.{index}"
    local_path = output / "loopback.topology.json"
    wallet.write_json(local_path, loopback_topology)
    scenarios["loopback"]["topology_sha256"] = sha256(local_path.read_bytes()).hexdigest()
    full_path = output / "genesis-and-active.topology.json"
    wallet.write_json(full_path, full_topology)
    scenarios["retired-leaf"] = {**deepcopy(base), "topology_sha256": sha256(full_path.read_bytes()).hexdigest()}

    results = {}
    for label, plan in scenarios.items():
        source = {"loopback": local_path, "retired-leaf": full_path}.get(label, topology_path)
        leaves = all_certificates if label == "retired-leaf" else certificates
        result = verify(plan, source, leaves, ca, genesis, possession, archived, witness, custodian,
                        backend, expected_plan=digest(plan), expected_chain=chain, expected_release=release,
                        expected_topology=plan["topology_sha256"], expected_node_ca=ca_digest,
                        expected_witness_policy=witness_digest, expected_pin_policy=pin_digest, expected_tip=pin)
        wallet.write_json(output / f"{label}.plan.json", plan)
        wallet.write_json(output / f"{label}.report.json", result)
        model = result["declared_availability"]
        results[label] = {"verdict": result["verdict"], "tested_single_outages": len(model["single"]),
                          "tested_joint_outages": len(model["joint"]), "blocking_outages": model["blocking_outages"],
                          "nonroutable_active_peers": result["nonroutable_active_peers"],
                          "retired_transport_roles_still_pinned": result["retired_transport_roles_still_pinned"],
                          "genesis_roles_missing_for_current_peer_start": result["genesis_roles_missing_for_current_peer_start"],
                          "native_archive_tip_verified": result["transcript"]["active_tip"] == pin}
    expected = {"distinct": set(), "shared-provider": {("shared-provider",)},
                "shared-control-plane": {("shared-control-plane",)}, "partition-paths": {("shared-route",)},
                "joint-provider": {("hosting-1", "hosting-2"), ("hosting-1", "hosting-2", "hosting-3")},
                "loopback": set(), "retired-leaf": set()}
    retired = sorted(set(initial.state["validators"]) - set(roles["validators"]))
    for label, result in results.items():
        expected_nonroutable = roles["validators"] if label == "loopback" else []
        if (not result["native_archive_tip_verified"] or result["verdict"] != "BLOCKED"
                or result["nonroutable_active_peers"] != expected_nonroutable
                or result["retired_transport_roles_still_pinned"] != (retired if label == "retired-leaf" else [])
                or result["genesis_roles_missing_for_current_peer_start"] != ([] if label == "retired-leaf" else retired)
                or {tuple(case) for case in result["blocking_outages"]} != expected[label]):
            raise ValueError(f"unexpected declaration or terminal result in {label}")
    genesis_roles = {**roles, "validators": sorted(initial.state["validators"])}
    genesis_plan = _plan(genesis_roles, chain, release, scenarios["retired-leaf"]["topology_sha256"], ca_digest,
                         witness_digest, pin_digest)
    prospective = verify(genesis_plan, full_path, all_certificates, ca, genesis, possession, None, witness, custodian,
                         backend, expected_plan=digest(genesis_plan), expected_chain=chain, expected_release=release,
                         expected_topology=genesis_plan["topology_sha256"], expected_node_ca=ca_digest,
                         expected_witness_policy=witness_digest, expected_pin_policy=pin_digest)
    if prospective["verdict"] != "PARTIALLY VERIFIED" or prospective["declared_availability"]["blocking_outages"]:
        raise ValueError("a prospective genesis with separate declared dependencies must pass the modeled gate")
    wallet.write_json(output / "genesis.plan.json", genesis_plan)
    wallet.write_json(output / "genesis.report.json", prospective)
    results["prospective-genesis"] = {"verdict": prospective["verdict"],
                                       "tested_single_outages": len(prospective["declared_availability"]["single"]),
                                       "native_archive_replayed": False}
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("four", "seven", "sqisign-archive", "faest-archive", "output", "cmake-root"):
        parser.add_argument(f"--{name}", type=Path, required=name != "cmake-root")
    args = parser.parse_args()
    release = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, check=True, text=True, timeout=5).stdout.strip()
    with ExitStack() as stack:
        sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
        faest = stack.enter_context(open_faest(args.faest_archive))
        backend = CachedCrypto(sqisign, faest)
        results = {label: exercise(directory, args.output / label, backend, release)
                   for label, directory in (("four", args.four), ("seven", args.seven))}
    wallet.write_json(args.output / "summary.json", {"release_commit": release, "cases": results,
                                                     "scope": "single-workspace signed inputs and declared loss only"})


if __name__ == "__main__":
    main()

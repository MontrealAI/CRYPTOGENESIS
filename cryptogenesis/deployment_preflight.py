"""Verify public ceremony inputs and declared sovereign testnet failure domains."""

from __future__ import annotations

import argparse
import hmac
import json
from pathlib import Path
import re
import sys
import time

from . import codec, crypto, history, multihost, wallet


PLAN = "cryptogenesis.sovereign-deployment-plan.v1"
REPORT = "cryptogenesis.sovereign-deployment-preflight.v1"
DOMAINS = ("operator", "machine", "hosting", "network", "custody")
GROUPS = ("validators", "witnesses", "pin_distributors")
LABEL = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")


def plan_digest(plan):
    return codec.digest("sovereign-deployment-plan", plan)


def peers_digest(peers):
    return codec.digest("sovereign-ssh-peers", peers)


def _label(value):
    if type(value) is not str or LABEL.fullmatch(value) is None:
        raise ValueError("use stable lowercase identifiers for declared failure domains and pin distributors")


def _validate_plan(plan, expected_plan, expected_chain_id, expected_policy, expected_release):
    history._fields(plan, ("schema", "chain_id", "witness_policy_digest", "release_commit",
                           "ssh_peers_digest", *GROUPS), "sovereign deployment plan")
    if plan["schema"] != PLAN:
        raise ValueError("unsupported sovereign deployment plan schema")
    history._commitment(expected_plan, "independently retained deployment plan digest")
    if not hmac.compare_digest(plan_digest(plan), expected_plan):
        raise ValueError("deployment plan differs from the independently retained digest")
    history._commitment(expected_chain_id, "independently retained chain ID")
    history._commitment(expected_policy, "independently retained witness policy digest")
    history._commitment(plan["ssh_peers_digest"], "SSH peer manifest digest")
    if type(expected_release) is not str or COMMIT.fullmatch(expected_release) is None:
        raise ValueError("provide the full reviewed Git release commit")
    if (plan["chain_id"], plan["witness_policy_digest"], plan["release_commit"]) != (
        expected_chain_id, expected_policy, expected_release
    ):
        raise ValueError("deployment plan disagrees with the independently retained chain, witness, or release pin")

    bounds = {"validators": (4, 7), "witnesses": range(2, 9), "pin_distributors": range(1, 9)}
    for group, counts in bounds.items():
        entries = plan[group]
        if type(entries) is not dict or len(entries) not in counts:
            raise ValueError(f"invalid number of {group} in the deployment plan")
        for name, domains in entries.items():
            if group == "pin_distributors":
                _label(name)
            history._fields(domains, DOMAINS, f"{group} failure domains")
            for label in domains.values():
                _label(label)


def _failure_domain_results(plan, validator_quorum, witness_quorum):
    memberships = _failure_domain_memberships({group: plan[group] for group in GROUPS})
    required = {"validators": validator_quorum, "witnesses": witness_quorum, "pin_distributors": 1}
    total = {group: len(plan[group]) for group in GROUPS}
    outages = []
    for domain, affected in sorted(memberships.items()):
        remaining = {
            group: total[group] - sum(member_group == group for member_group, _ in affected)
            for group in GROUPS
        }
        deficits = sorted(group for group in GROUPS if remaining[group] < required[group])
        outages.append({"domain": domain, "remaining": remaining, "deficits": deficits})
    return {"minimum_available": required, "declared_roles": total, "outages": outages,
            "blocking_domains": [outage["domain"] for outage in outages if outage["deficits"]]}


def _failure_domain_memberships(plan):
    """Index shared loss labels across roles without double-counting each role."""
    memberships = {}
    for group, roles in plan.items():
        for role, domains in roles.items():
            for label in set(domains.values()):
                memberships.setdefault(label, set()).add((group, role))
    return memberships


def verify(plan, peers, registrations, archive, policy, checkpoint, *, expected_plan,
           expected_chain_id, expected_policy, expected_release, at_unix, minimum_height=1,
           previous=None):
    """Replay a witnessed archive and check the external plan against its active roles."""
    _validate_plan(plan, expected_plan, expected_chain_id, expected_policy, expected_release)
    if not hmac.compare_digest(peers_digest(peers), plan["ssh_peers_digest"]):
        raise ValueError("SSH peer manifest differs from the pinned deployment plan")
    if len(registrations) != len(plan["validators"]):
        raise ValueError("provide a public registration for each planned validator")
    backend = crypto.OpenSSLCrypto()
    signed = {}
    for path in registrations:
        registration = multihost._registration(path, backend)
        role = registration["validator"]
        if role in signed:
            raise ValueError("duplicate signed validator registration")
        signed[role] = registration
    history._fields(signed, plan["validators"], "signed validator registrations")
    ports = {role: item["port"] for role, item in signed.items()}
    if len(set(ports.values())) != len(ports):
        raise ValueError("signed registrations require the unique ceremony RPC ports")
    checked_peers = multihost._peers(peers, {"chain_id": expected_chain_id, "ports": ports})
    endpoints = {(multihost._host(peer["host"]).lower().rstrip("."), peer["ssh_port"])
                 for peer in checked_peers.values()}
    if len(endpoints) != len(checked_peers):
        raise ValueError("each validator requires a distinct SSH endpoint")

    ledger, anchor = history.verify_history(archive, policy, expected_policy, checkpoint, at_unix=at_unix,
                                             minimum_height=minimum_height, previous=previous, backend=backend)
    if ledger.chain_id != expected_chain_id:
        raise ValueError("witnessed archive belongs to another chain")
    history._fields(plan["witnesses"], policy["witnesses"], "planned checkpoint witness roles")
    policies = {role: item["policy"] for role, item in signed.items()}
    if ledger.state["validators"] != policies:
        raise ValueError("signed registrations differ from the active certified validator policies")
    domains = _failure_domain_results(plan, ledger.quorum, policy["witness_threshold"])
    return {
        "schema": REPORT,
        "verdict": "BLOCKED" if domains["blocking_domains"] else "PARTIALLY VERIFIED",
        "release_commit": expected_release,
        "plan_digest": expected_plan,
        "ssh_peers_digest": plan["ssh_peers_digest"],
        "chain_id": ledger.chain_id,
        "witnessed_checkpoint": anchor,
        "verified_at_unix": at_unix,
        "validator_registrations_verified": len(signed),
        "checkpoint_witness_signatures_verified": len(checkpoint["approvals"]),
        "archive_replayed": True,
        "declared_single_domain_availability": domains,
        "permanent_operation": "NOT VERIFIED",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    digest = subcommands.add_parser("digest", help="derive an out-of-band commitment after reviewing a document")
    digest.add_argument("kind", choices=("plan", "peers"))
    digest.add_argument("document", type=Path)
    gate = subcommands.add_parser("verify", help="run the public-only preflight against separately retained pins")
    for artifact in ("plan", "peers", "archive", "policy", "checkpoint", "previous-anchor", "output"):
        gate.add_argument("--" + artifact, type=Path, required=artifact not in ("previous-anchor", "output"))
    gate.add_argument("--registration", type=Path, action="append", required=True)
    for pin in ("plan", "chain-id", "policy", "release"):
        gate.add_argument("--expected-" + pin, required=True)
    gate.add_argument("--minimum-height", type=int, default=1)
    gate.add_argument("--at-unix", type=int, help="verify historical evidence at this explicit time")
    args = parser.parse_args(argv)
    try:
        if args.action == "digest":
            commit = {"plan": plan_digest, "peers": peers_digest}[args.kind]
            print(commit(wallet.read_json(args.document)))
            return 0
        now = int(time.time()) if args.at_unix is None else args.at_unix
        result = verify(
            wallet.read_json(args.plan), wallet.read_json(args.peers), args.registration,
            args.archive, wallet.read_json(args.policy), wallet.read_json(args.checkpoint),
            expected_plan=args.expected_plan, expected_chain_id=args.expected_chain_id,
            expected_policy=args.expected_policy, expected_release=args.expected_release, at_unix=now,
            minimum_height=args.minimum_height,
            previous=wallet.read_json(args.previous_anchor) if args.previous_anchor else None,
        )
        result["verification_time_source"] = "system-clock" if args.at_unix is None else "explicit"
        if args.output is not None:
            wallet.write_json(args.output, result)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["verdict"] == "PARTIALLY VERIFIED" else 2
    except (OSError, ValueError) as exc:
        print(f"Deployment preflight stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

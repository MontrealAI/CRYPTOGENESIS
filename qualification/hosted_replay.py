"""Verify a downloaded public four- or seven-validator hosted ceremony offline."""

import argparse
import json
from pathlib import Path
import re
import time

from cryptogenesis import archive, codec, history, wallet
from .runner_ceremony import Ceremony, ROUNDS, WITNESSES


def replay(directory, chain_id, policy_digest, *, at_unix=None):
    private_label = Path(directory) / "runner-private"  # Label in the upstream artifact's public layout.
    exchange = Path(directory) / "exchange"
    summary = wallet.read_json(private_label / "summary.json")
    validator_count, session = summary["validator_count"], summary["session"]
    if (type(validator_count) is not int or validator_count not in (4, 7) or type(session) is not str
            or not re.fullmatch(r"[1-9][0-9]*-[1-9][0-9]*-" + str(validator_count), session)):
        raise ValueError("unexpected hosted session identifier or validator count")
    ceremony = Ceremony("v0", private_label, exchange, session, validator_count, hosted_architectures=True)
    # This path uses only public records. Participant configuration still checks its actual local credentials.
    registrations = ceremony.public_registrations()
    original, derived_policy = ceremony.public_configuration(registrations)
    if original.chain_id != chain_id:
        raise ValueError("registered genesis differs from externally supplied chain ID")
    file_policy = wallet.read_json(private_label / "policy.json")
    if history.policy_digest(derived_policy) != policy_digest or codec.canonical(file_policy) != codec.canonical(derived_policy):
        raise ValueError("registered or supplied witness policy differs from the trusted pin")
    fragments = [ceremony.receive("witness", role) for role in WITNESSES]
    if any(fragment["witness"] != role for role, fragment in zip(WITNESSES, fragments)):
        raise ValueError("witness fragment is assigned to another identity")
    packet = history.assemble(fragments)
    when = int(time.time()) if at_unix is None else at_unix
    archive_path = private_label / "ledger.jsonl"
    checked, anchor = history.verify_history(archive_path, file_policy, policy_digest, packet, at_unix=when,
                                             minimum_height=len(ROUNDS), backend=ceremony.backend)
    endpoint, blocks = ceremony.replay_relay(original, len(ROUNDS))
    if checked.height != len(ROUNDS) or checked.state != endpoint.state or checked.tip != endpoint.tip:
        raise ValueError("witnessed archive differs from the reconstructed ceremony")
    def exact_block(chain, certified):
        if certified is not None and codec.canonical(certified) != codec.canonical(blocks[chain.height - 1]):
            raise ValueError("archive body or certificate differs from relay data")
    archive.verify_archive(archive_path, expected_chain_id=chain_id, expected_tip=checked.tip,
                           observe_state=exact_block, crypto=ceremony.backend)
    approved = blocks[1]["body"]["transactions"][0]
    for role in ceremony.voters:
        fragment = ceremony.receive("governance", role)
        if codec.canonical(fragment) != codec.canonical({"body": approved["body"], "signatures": approved["approvals"][role]}):
            raise ValueError("detached governance approval differs from the certified retirement")
    receipts = ceremony.public_summary()
    derived = {"session": session, "chain_id": checked.chain_id, "height": checked.height, "tip": checked.tip,
               "state_root": anchor["state_root"], "validator_count": checked.validator_count, "quorum": checked.quorum,
               "voters": list(ceremony.voters), "witnesses": list(WITNESSES), "witness_policy_digest": policy_digest,
               "retired_families": checked.state["retired_families"],
               "balances": {name: entry["balance"] for name, entry in checked.state["accounts"].items()},
               "transport": "GitHub Actions CI artifact relay"}
    metadata = {"participants", "returning_validator", "reported_architectures", "scope"}
    if (codec.canonical(derived) != codec.canonical({k: v for k, v in receipts.items() if k not in metadata})
            or codec.canonical(receipts) != codec.canonical(summary)):
        raise ValueError("participant summary differs from the signed receipts or independently replayed state")
    return {"verified": True, "freshness_mode": "current-clock" if at_unix is None else "explicit-audit-time",
            "verified_at_unix": when, "valid_until_unix": packet["statement"]["valid_until"],
            "signed_role_receipts": len(receipts["participants"]), "reported_architectures": receipts["reported_architectures"],
            **derived}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path, help="extracted public ceremony artifact")
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--policy-digest", required=True)
    parser.add_argument("--at-unix", type=int, help="trusted historical time for retrospective audit")
    args = parser.parse_args()
    try:
        checked = replay(args.artifact, args.chain_id, args.policy_digest, at_unix=args.at_unix)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"Hosted ceremony verification failed: {error}\n")
    print(json.dumps(checked, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

"""Retain a local signing hold and verify its certified recovery context."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import sqlite3
from time import time

from cryptogenesis import codec, history, wallet
from cryptogenesis.ledger import LedgerError, _integer

from .device_broker import HOLD_REASONS, SignerJournal
from .native_history import NativeHistory, seal_reader
from .unified_network import StandardCrypto


READBACK = "sovereign.device-signing-hold-readback.v1"


def verify_context(guard, genesis, seals, policy, pin, checkpoint, *, minimum_height, at_unix):
    """Verify a current external witness and the native parent retained at the hold."""
    retained = guard.hold_record()
    if retained is None:
        raise LedgerError("there is no retained device hold to verify")
    backend = StandardCrypto()
    anchor, witness_keys = history.authenticate(
        policy, pin, checkpoint, at_unix=at_unix, minimum_height=minimum_height, backend=backend,
    )
    if anchor["chain_id"] != guard.chain:
        raise LedgerError("the independently witnessed checkpoint belongs to another device chain")
    if genesis.get("native_asset", {}).get("symbol") == "SOV":
        history.require_dual_family_witnesses(policy)
    with closing(NativeHistory(genesis, guard.chain, seal_reader(seals), retain_blocks=False,
                               backend=backend, witness_keys=witness_keys)) as native:
        ledger, _ = native.advance(anchor["height"], anchor["block_id"])
        if ledger.state_commitment() != anchor["state_root"]:
            raise LedgerError("replayed state differs from the independently witnessed root")
        vote = retained["last_vote"]
        if vote is not None:
            parent_height = vote["height"] - 1
            if parent_height > ledger.height or native.tip_at(parent_height) != vote["parent"]:
                raise LedgerError("the witnessed native history does not cover the held device vote parent")
        validator_policy = ledger.state["validators"].get(guard.validator, {})
        enrolled_at_checkpoint = validator_policy.get("keys", {}).get(guard.algorithm) == guard.public
    return {"schema": READBACK, "hold": retained, "witnessed_checkpoint": anchor,
            "native_history_verified": True, "held_key_enrolled_at_checkpoint": enrolled_at_checkpoint,
            "local_signing_held": True, "resumption_authorized": False}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--validator", required=True)
    parser.add_argument("--algorithm", required=True)
    parser.add_argument("--public-key", required=True, type=Path, help="enrolled public key JSON")
    commands = parser.add_subparsers(dest="action", required=True)
    local = commands.add_parser("hold", help="latch a local operator decision without opening signing hardware")
    local.add_argument("--reason", required=True, choices=HOLD_REASONS)
    report = commands.add_parser("verify", help="read the hold and verify its separate fresh witness evidence")
    for name in ("genesis", "seals", "witness-policy", "checkpoint"):
        report.add_argument("--" + name, required=True, type=Path)
    report.add_argument("--witness-policy-pin", required=True, help="independently retained witness policy digest")
    report.add_argument("--minimum-height", required=True, type=int, help="independently retained checkpoint floor")
    args = parser.parse_args(argv)
    try:
        public = wallet.read_json(args.public_key)
        with SignerJournal(args.journal, args.chain_id, args.validator, args.algorithm, public,
                           read_only=args.action == "verify") as guard:
            if args.action == "hold":
                result = guard.hold(args.reason)
            else:
                result = verify_context(
                    guard, wallet.read_json(args.genesis), args.seals, wallet.read_json(args.witness_policy),
                    args.witness_policy_pin, wallet.read_json(args.checkpoint),
                    minimum_height=_integer(args.minimum_height, 1, label="independent witness floor"),
                    at_unix=int(time()),
                )
        print(codec.canonical(result).decode("ascii"))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()

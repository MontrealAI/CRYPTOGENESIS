"""Cold relocation of a signer-free chartered TEST observer.

Keep the recovery pin separately from the private backup. The pin commits to
the complete pending queue as well as the witnessed head. It is NOT a block
certificate. Require an independently retained wallet anchor and a current
witness decision on that exact head. A newer known head, conflicting evidence
or an uncertain queue requires reconciliation before using this procedure.
This does not recover validators, votes, custody or deployment authority.
"""
from argparse import ArgumentParser
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import archive, history
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import MAX_TRANSACTIONS, _object
from cryptogenesis.wallet import read_json, write_json
from cryptogenesis.wallet_storage import private_directory, sync_directory
from .chartered_controller import Controller, _require, anchor
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger


FORMAT = "chartered-observer-recovery-v1"


def _inventory(controller):
    chain = controller.ledger
    return dict(**anchor(chain), state_root=chain.state_commitment(),
                payments=[digest("unified-live-transfer-v1", item) for item in controller.pending()])


def export(controller, destination):
    """Take a quiescent cut while the controller holds its single-writer lock."""
    inventory = _inventory(controller)
    _require(inventory["height"] > 0, "certified TEST history required")
    root = Path(destination)
    root.mkdir(mode=0o700)
    chain = controller.ledger
    blocks = [controller._store.block(i) for i in range(1, chain.height + 1)]
    archive.write_archive(root / "history.jsonl", chain.genesis, blocks,
                          crypto=StandardCrypto(), ledger_type=StandardNativeLedger)
    for index, item in enumerate(controller.pending()):
        write_json(root / f"payment-{index}.json", item)
    _require(_inventory(controller) == inventory, "controller changed during export")
    write_json(root / "inventory.json", inventory)
    sync_directory(root.parent)
    return digest(FORMAT, inventory)


def restore(source, destination, recovery_pin, policy, policy_pin, bundle, *, retained, clock=time):
    """Rebuild a new installation. Never copy a database or accept a balance snapshot."""
    source = private_directory(source, "private recovery input required", create=False)
    target = Path(destination)
    _require(not target.exists() and not target.is_symlink(), "fresh recovery destination required")
    inventory = read_json(source / "inventory.json")
    _require(digest(FORMAT, inventory) == recovery_pin, "wrong recovery inventory")
    _object(inventory, {"chain_id", "height", "block_id", "state_root", "payments"}, "recovery inventory")
    ids = inventory["payments"]
    _require(type(ids) is list and len(ids) <= MAX_TRANSACTIONS and all(type(i) is str for i in ids)
             and ids == sorted(set(ids)), "invalid payment inventory")
    _require(retained is not None, "retained wallet anchor required")
    end, keys = history.authenticate(policy, policy_pin, bundle, at_unix=int(clock()), previous=retained)
    history.require_dual_family_witnesses(policy)
    _require(all(end[k] == inventory[k] for k in ("chain_id", "height", "block_id", "state_root")),
             "backup differs from witnessed head")
    expected = {"history.jsonl", "inventory.json"} | {f"payment-{i}.json" for i in range(len(ids))}
    _require({p.name for p in source.iterdir()} == expected, "incomplete or unexpected recovery files")
    payments = [read_json(source / f"payment-{i}.json") for i in range(len(ids))]
    _require([digest("unified-live-transfer-v1", item) for item in payments] == ids,
             "retained payment differs from inventory")
    check = history._observes_history(keys, retained, end)
    # The archive reader verifies the full sequence including both anchors.
    # Independently apply each certificate through normal controller intake.
    with TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp) / "observer"
        with ExitStack() as stack:
            observer = None

            def apply(chain, block):
                nonlocal observer
                check(chain, block)
                if block is None:
                    observer = stack.enter_context(closing(Controller.create(stage, chain.genesis)))
                else:
                    observer.record(block)
                    observer.apply()

            replay = archive.verify_archive(source / "history.jsonl", expected_chain_id=end["chain_id"],
                                            expected_tip=end["block_id"], observe_state=apply,
                                            ledger_type=StandardNativeLedger, crypto=StandardCrypto())
            _require(replay.height == end["height"], "wrong witnessed height")
            for item in payments:
                ticket = observer.submit(item)
                _require(ticket["status"] == "pending" and not ticket["duplicate"], "payment already accounted")
            minimum = anchor(replay)
        # A cold reopen must reconstruct the same receipts and pending set
        # before the directory is visible at the requested destination.
        with closing(Controller(stage, replay.genesis, minimum)) as reopened:
            _require(digest(FORMAT, _inventory(reopened)) == recovery_pin, "restored observer differs")
        write_json(stage / "origin.json", replay.genesis)
        write_json(stage / "checkpoint.json", minimum)
        write_json(stage / "wallet-anchor.json", end)
        # Verification may outlast the validity window. Fail closed even
        # after a successful replay if the checkpoint is no longer current.
        history.validate_statement(bundle["statement"], policy, policy_pin,
                                   at_unix=int(clock()), minimum_height=end["height"])
        _require(not target.exists() and not target.is_symlink(), "fresh recovery destination required")
        stage.rename(target)
        sync_directory(target.parent)
    return dict(**minimum, state_root=end["state_root"], pending=len(ids))


def main(*, clock=time):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    save = commands.add_parser("export", help="retain the printed pin separately from the backup")
    for name in ("directory", "origin", "checkpoint", "destination"):
        save.add_argument(name, type=Path)
    load = commands.add_parser("restore", help="restore to a fresh path with independently retained inputs")
    for name in ("source", "destination", "policy", "bundle", "wallet_anchor"):
        load.add_argument(name, type=Path)
    load.add_argument("--policy-pin", required=True)
    load.add_argument("--recovery-pin", required=True)
    args = parser.parse_args()
    if args.action == "export":
        with closing(Controller(args.directory, read_json(args.origin), read_json(args.checkpoint))) as ctl:
            result = dict(recovery_pin=export(ctl, args.destination))
    else:
        result = restore(args.source, args.destination, args.recovery_pin, read_json(args.policy),
                         args.policy_pin, read_json(args.bundle), retained=read_json(args.wallet_anchor), clock=clock)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()

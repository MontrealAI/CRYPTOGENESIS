"""Operate disposable wallets on a local, valueless GENESIS testnet."""

import argparse
import os
from pathlib import Path
import tempfile

from . import client, codec, crypto, ledger, testnet


def save_new(path, data):
    """Persist a private file without replacing an existing destination."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(codec.canonical(data) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _source(network, account, selected):
    if selected is not None:
        private = testnet.read(selected)
    elif account in ("alice", "bob", "faucet"):
        private = network.keys(account)
    else:
        raise ValueError("supply --keys with the private file for this account")
    if type(private) is not dict:
        raise ValueError("wallet file must contain an algorithm-to-private-key map")
    return private


def _signers(state, private):
    available = [algorithm for algorithm in state["active"] if algorithm in private]
    if len(available) < 2:
        raise ValueError("wallet lacks two active signing families")
    return available[:2]


def _construct(parser):
    modes = parser.add_subparsers(dest="mode", required=True)
    changes = argparse.ArgumentParser(add_help=False)
    changes.add_argument("--save-envelope", type=Path, help="save exact signed transaction for retry")
    spending = argparse.ArgumentParser(add_help=False, parents=[changes])
    spending.add_argument("--keys", type=Path, help="private wallet file for the signing role")
    modes.add_parser("status")
    submit = modes.add_parser("submit")
    submit.add_argument("envelope", type=Path)
    create = modes.add_parser("create", parents=[changes])
    create.add_argument("destination", type=Path)
    faucet = modes.add_parser("faucet", parents=[changes])
    faucet.add_argument("to")
    transfer = modes.add_parser("transfer", parents=[spending])
    transfer.add_argument("account")
    transfer.add_argument("to")
    transfer.add_argument("amount", type=int)
    retire = modes.add_parser("retire", parents=[changes])
    retire.add_argument("algorithm", choices=crypto.ALGORITHMS)
    old_rotate = modes.add_parser("rotate-alice", parents=[spending])
    old_rotate.add_argument("destination", type=Path)
    clear = modes.add_parser("clear-recovery", parents=[spending])
    clear.add_argument("account")
    for mode in ("rotate", "prepare-recovery", "recover"):
        credentials = modes.add_parser(mode, parents=[spending])
        credentials.add_argument("account")
        credentials.add_argument("destination", type=Path)


def _create(state):
    public, private = crypto.generate(tuple(state["active"]))
    body = client.action_body(state, "create", account=ledger.account_id(public), keys=public)
    return client.envelope(body, private, state["active"]), private


def _retire(network, state, algorithm):
    if algorithm not in state["active"] or len(state["active"]) <= 2:
        raise ValueError("retirement requires two remaining active signature families")
    survivors = [name for name in state["active"] if name != algorithm]
    body = client.action_body(state, "retire", nonce=state["policy_nonce"], algorithm=algorithm)
    return client.envelope(body, network.keys("council"), survivors)


def _account_transaction(network, state, args):
    account = "alice" if args.mode == "rotate-alice" else args.account
    if account not in state["accounts"]:
        raise ValueError("unknown account")
    if args.mode == "recover" and args.keys is None:
        raise ValueError("recovery requires --keys pointing to the prepared recovery wallet")
    old = _source(network, account, args.keys)
    signers = _signers(state, old)
    common = {"account": account, "nonce": state["accounts"][account]["nonce"]}
    if args.mode == "transfer":
        body = client.action_body(state, "transfer", **common, to=args.to, amount=args.amount)
        return client.envelope(body, old, signers), None
    if args.mode == "clear-recovery":
        body = client.action_body(state, "clear_recovery", **common)
        return client.envelope(body, old, signers), None

    public, private = crypto.generate(tuple(state["active"]))
    kind = {"rotate": "rotate", "rotate-alice": "rotate", "prepare-recovery": "set_recovery",
            "recover": "recover"}[args.mode]
    body = client.action_body(state, kind, **common, keys=public)
    return client.envelope(body, old, signers, private, state["active"]), private


def operate(network, args):
    if args.mode == "submit":
        return network.submit(testnet.read(args.envelope))
    before = network.status()
    if args.mode == "status":
        return before
    state = before["state"]
    private = None
    if args.mode == "retire":
        tx = _retire(network, state, args.algorithm)
    elif args.mode == "faucet":
        tx = client.transfer(state, network.keys("faucet"), "faucet", args.to, 100)
    elif args.mode == "create":
        tx, private = _create(state)
    else:
        tx, private = _account_transaction(network, state, args)

    # Check the intended transition against the current local view before writing any keys.
    ledger.transition(state, tx)
    if private is not None:
        if args.save_envelope is not None and args.save_envelope.resolve() == args.destination.resolve():
            raise ValueError("wallet and transaction envelopes require different output paths")
        save_new(args.destination, private)
    if args.save_envelope is not None:
        save_new(args.save_envelope, tx)
    finalized = network.submit(tx)
    if args.mode == "create":
        return {**finalized, "account": tx["body"]["account"]}
    return finalized


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=Path(".genesis/testnet"))
    _construct(parser)
    args = parser.parse_args(argv)
    try:
        result = operate(testnet.Testnet(args.dir), args)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    print(codec.canonical(result).decode("utf-8"))


if __name__ == "__main__":
    main()

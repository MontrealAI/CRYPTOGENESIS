"""Carry authenticated, time-bounded native payment intents across disconnected links."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path

from . import wallet
from .certified_time import preview_at_head
from .codec import canonical, loads
from .ledger import LedgerError, _object, block_id
from .research_storage import read_bounded
from .submission import transaction_id

SCHEMA = "sov.offline-native-payment.v1"
MAX_BUNDLE_BYTES = 192 * 1024


def pins(chain):
    return {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip, "root": chain.state_commitment()}


def _content(origin, packet):
    if "financial_authority" in origin.genesis:
        raise LedgerError("disconnected payment qualification requires valueless units")
    body = packet["body"]
    if body["kind"] != "transfer" or "fee_sponsor" in body["payload"]:
        raise LedgerError("portable payment requires a direct native transfer signed by its owner")
    preview_at_head(origin, [packet])
    return {"schema": SCHEMA, "origin": pins(origin), "payment": transaction_id(packet)}


def _message(summary):
    return b"SOV/disconnected-payment/v1\0" + canonical(summary)


def pack(origin, packet, actor_keys):
    summary = _content(origin, packet)
    bundle = {"summary": summary, "packet": deepcopy(packet),
              "provenance": wallet.sign_message(origin.crypto, actor_keys, _message(summary))}
    inspect(origin, bundle)
    return bundle


def inspect(origin, bundle):
    if len(canonical(bundle)) > MAX_BUNDLE_BYTES:
        raise LedgerError("portable payment exceeds the transfer envelope budget")
    _object(bundle, {"summary", "packet", "provenance"}, "disconnected payment")
    summary = _content(origin, bundle["packet"])
    if bundle["summary"] != summary:
        raise LedgerError("payment or observed origin differs from the signed bundle")
    body = bundle["packet"]["body"]
    state = origin.state
    origin._authorize(state["accounts"][body["actor"]]["policy"], bundle["provenance"],
                      _message(summary), state["retired_families"])
    return {"payment": summary["payment"], "actor": body["actor"], "nonce": body["nonce"],
            "expires": body["valid_until"], "origin_height": origin.height}


def reconcile(origin, current, bundle, *, ancestor_tip, inclusion=None):
    """Use authenticated ledgers and their verified ancestor tip. Inclusion carries a certified ledger, block and independently verified tip at that height."""
    view = inspect(origin, bundle)
    if origin.chain_id != current.chain_id or current.height < origin.height or ancestor_tip != origin.tip:
        raise LedgerError("portable payment origin is outside the verified canonical history")
    if inclusion is not None:
        at, block, canonical_tip = inclusion
        if (at.chain_id != current.chain_id or canonical_tip != at.tip or not origin.height < at.height <= current.height
                or block_id(block["body"]) != at.tip or block["body"]["height"] != at.height
                or not any(transaction_id(item) == view["payment"] for item in block["body"]["transactions"])):
            raise LedgerError("no matching transaction in the certified inclusion block")
        return {**view, "status": "certified", "height": at.height, "block": at.tip}
    if current.height >= view["expires"]:
        return {**view, "status": "expired"}
    if current.state["accounts"][view["actor"]]["nonce"] != view["nonce"]:
        return {**view, "status": "nonce-consumed"}
    try:
        preview_at_head(current, [bundle["packet"]])
    except ValueError:
        return {**view, "status": "invalid-at-current-head"}
    return {**view, "status": "eligible-to-forward"}


def recover(directory, trusted, bundle):
    """Stream verified seals. Only origin, current and one matching inclusion state are needed."""
    from qualification.unified_network import verify_certified, StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.native_history import seal_reader
    from .ledger import _integer

    _object(trusted, {"chain_id","tip","height","root"}, "terminal pins")
    _integer(trusted["height"], label="pinned height")
    anchor = bundle["summary"]["origin"]
    if trusted["chain_id"] != anchor["chain_id"] or not 0 <= anchor["height"] <= trusted["height"]:
        raise LedgerError("wrong source or unavailable origin")
    read = seal_reader(directory / "seals")
    chain = StandardNativeLedger(wallet.read_json(directory / "genesis.json"), StandardCrypto())
    source, seen = None, None
    for height in range(trusted["height"] + 1):
        if height:
            seal = read(height)
            chain = verify_certified(chain, seal)
            block = seal["native_block"]
            if height > anchor["height"] and any(transaction_id(packet) == bundle["summary"]["payment"]
                                                  for packet in block["body"]["transactions"]):
                seen = chain, block, chain.tip
        if height == anchor["height"]:
            source = chain
            inspect(source, bundle)
    if pins(chain) != trusted or source is None:
        raise LedgerError("history did not reach the independent terminal pins")
    return reconcile(source, chain, bundle, ancestor_tip=source.tip, inclusion=seen)


def main():
    from qualification.native_history import NativeHistory, seal_reader
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("pack")
    make.add_argument("--packet", type=Path, required=True)
    make.add_argument("--wallet", type=Path, required=True)
    make.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("reconcile")
    check.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    trusted = wallet.read_json(args.pins)
    if args.action == "pack":
        history = NativeHistory(wallet.read_json(args.history / "genesis.json"),
                                trusted["chain_id"], seal_reader(args.history / "seals"), retain_blocks=False)
        chain, _ = history.advance(trusted["height"], trusted["tip"])
        if pins(chain) != trusted:
            raise LedgerError("supplied history differs from the independently retained checkpoint")
        body = loads(read_bounded(args.packet, MAX_BUNDLE_BYTES))
        wallet.write_json(args.output, pack(chain, body, wallet.load_wallet(args.wallet, chain.crypto)))
    else:
        bundle = loads(read_bounded(args.bundle, MAX_BUNDLE_BYTES))
        print(canonical(recover(args.history, trusted, bundle)).decode())


if __name__ == "__main__":
    main()

"""Export a read-only account snapshot after replay of independently pinned native history."""

from argparse import ArgumentParser
from hashlib import sha384
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import _identifier, _integer, _object
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_sdk import address
from sovereign_compute.proof_bundle import load_history

SCHEMA = "sovereign.watch.account.v1"


def export(source, pins, account, destination):
    _object(pins, {"chain_id", "height", "tip", "root"}, "trusted terminal pins")
    _integer(pins["height"], 1, label="certified height")
    current = load_history(source, pins)
    identity = _identifier(account, "watched account")
    record = current.state["accounts"].get(identity)
    if record is None:
        raise ValueError("selected account is absent from the pinned native history")
    unit = current.genesis.get("native_asset")
    fields = (SCHEMA, current.chain_id, str(current.height), current.tip, current.state_commitment(),
              identity, str(record["balance"]), str(record["nonce"]), str(record["policy"]["version"]),
              unit["symbol"] if unit else "-", str(unit["decimals"]) if unit else "-",
              str(current.genesis.get("native_fees", {}).get("transfer", 0)))
    raw = "\n".join(fields).encode("ascii")
    with destination.open("xb") as output:
        output.write(raw)
    return {"account": identity, "height": str(current.height), "watch_file_sha384": sha384(raw).hexdigest(),
            "receive_address": address(current.chain_id, identity), "scope": "public account snapshot at pinned height"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(canonical(export(args.history, read_json(args.pins), args.account, args.output)).decode("ascii"))


if __name__ == "__main__":
    main()

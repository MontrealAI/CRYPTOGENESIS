"""Verify exported public network identities offline against declared profiles."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from . import codec

GENESIS = {
    "bitcoin-mainnet": "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f",
    "ethereum-mainnet": "0xd4e56740f876aef8c010b86a40d5f56745a118d0906a34e69aec8c0db1cb8fa3",
    "solana-mainnet": "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d",
}
MAX_EXPORT_BYTES = 8192
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def fields(value, names):
    if type(value) is not dict or set(value) != set(names):
        raise ValueError("export fields differ from the documented schema")


def public_genesis(network, export):
    if (
        type(network) is not str
        or network not in GENESIS
        or type(export) is not dict
        or export.get("network") != network
    ):
        raise ValueError("the export does not match the selected network profile")
    if network == "bitcoin-mainnet":
        fields(export, ("network", "height", "header"))
        raw = export["header"]
        if (
            type(export["height"]) is not int
            or export["height"] != 0
            or type(raw) is not str
            or re.fullmatch(r"[0-9a-fA-F]{160}", raw) is None
        ):
            raise ValueError("expected a height-zero 80-byte Bitcoin block header")
        return (
            hashlib.sha256(hashlib.sha256(bytes.fromhex(raw)).digest())
            .digest()[::-1]
            .hex()
        )
    if network == "ethereum-mainnet":
        fields(export, ("network", "chain_id", "block"))
        block = export["block"]
        fields(block, ("number", "hash", "parentHash"))
        if (
            export["chain_id"] != "0x1"
            or block["number"] != "0x0"
            or block["parentHash"] != "0x" + "00" * 32
        ):
            raise ValueError(
                "expected Ethereum chain ID 1 and a height-zero block with a zero parent"
            )
        if (
            type(block["hash"]) is not str
            or re.fullmatch(r"0x[0-9a-fA-F]{64}", block["hash"]) is None
        ):
            raise ValueError("expected the 32-byte Ethereum block hash")
        return block["hash"].lower()
    fields(export, ("network", "genesis_hash"))
    value = export["genesis_hash"]
    if (
        type(value) is not str
        or not 32 <= len(value) <= 44
        or any(ch not in BASE58 for ch in value)
    ):
        raise ValueError("expected a full Base58 Solana genesis hash")
    decoded = 0
    for ch in value:
        decoded = 58 * decoded + BASE58.index(ch)
    leading_zeroes = len(value) - len(value.lstrip("1"))
    if (decoded.bit_length() + 7) // 8 + leading_zeroes != 32:
        raise ValueError("the Solana genesis hash must decode to exactly 32 bytes")
    return value


def observe(network, raw):
    if type(raw) is not bytes or len(raw) > MAX_EXPORT_BYTES:
        raise ValueError("a public identity export must fit in 8192 bytes")
    genesis = public_genesis(network, codec.loads(raw))
    if genesis != GENESIS[network]:
        raise ValueError("the observed genesis differs from the selected public anchor")
    return {
        "network": network,
        "genesis": genesis,
        "export_sha256": hashlib.sha256(raw).hexdigest(),
    }


def receipt(network, before, restored=None):
    result = {
        "schema": "cryptogenesis.public-chain-identity.v1",
        "scope": "offline public genesis identity",
        "observations": [observe(network, before)],
    }
    if restored is not None:
        result["observations"].append(observe(network, restored))
    result["matched_exports"] = len(result["observations"])
    return result


def read_export(path):
    def open_local(name, flags):
        return os.open(name, flags | getattr(os, "O_NONBLOCK", 0))

    with open(path, "rb", opener=open_local) as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("a public identity export must be a regular file")
        return stream.read(MAX_EXPORT_BYTES + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("network", choices=sorted(GENESIS))
    parser.add_argument("before", type=Path)
    parser.add_argument(
        "--restored", type=Path, help="second export against the same public anchor"
    )
    args = parser.parse_args(argv)
    try:
        result = receipt(
            args.network,
            read_export(args.before),
            read_export(args.restored) if args.restored else None,
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"Public observation rejected: {error}\n")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()

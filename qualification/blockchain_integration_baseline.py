"""Reconstruct the three reference exports from pinned public upstream files offline."""

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

from cryptogenesis.blockchain_integration import observe, read_export

INPUTS = {
    "bitcoin-chainparams.cpp": "e646ed7e7e8d829851c723d72f10be63ed88d42b978cfe14598c7e25173df79f",
    "geth-config.go": "063732301b371a1d4a1af6fa7ad0da78c0a1747f642e510a2b07ca59aa3a47b9",
    "solana-network.mdx": "805ca822db6153700eef61726299b0acacea5fd56919a9beb1ef332925674edf",
    "solana-x402.mdx": "496a977bf94596e3249c599715360c3fbbbd4cdd362f6a3741e522a407fc8cf0",
    "solana-sdk-cluster-type.rs": "3335c69416249afe62a50514e93fce68d65e7dbda598c0b50079ebf133e1b535",
}


def upstream(directory, name):
    with (directory / name).open("rb") as stream:
        raw = stream.read(1_048_577)
    if len(raw) > 1_048_576 or hashlib.sha256(raw).hexdigest() != INPUTS[name]:
        raise ValueError("unexpected upstream source bytes: " + name)
    return raw.decode("utf-8")


def match(pattern, document):
    found = re.search(pattern, document)
    if found is None:
        raise ValueError("a pinned source did not contain the expected record")
    return found.groups()


def reconstruct(directory, samples):
    bitcoin = upstream(directory, "bitcoin-chainparams.cpp")
    stamp, nonce, bits, version = match(
        r"genesis = CreateGenesisBlock\((\d+), (\d+), (0x[0-9a-f]+), (\d+),", bitcoin
    )
    (expected,) = match(
        r'assert\(consensus\.hashGenesisBlock == uint256\{"([0-9a-f]{64})"\}', bitcoin
    )
    (merkle,) = match(
        r'assert\(genesis\.hashMerkleRoot == uint256\{"([0-9a-f]{64})"\}', bitcoin
    )
    header = (
        struct.pack("<I", int(version))
        + bytes(32)
        + bytes.fromhex(merkle)[::-1]
        + struct.pack("<III", int(stamp), int(bits, 16), int(nonce))
    )
    geth = upstream(directory, "geth-config.go")
    (block_hash,) = match(
        r'MainnetGenesisHash = common.HexToHash\("(0x[0-9a-f]{64})"\)', geth
    )
    (chain_id,) = match(
        r"MainnetChainConfig = &ChainConfig\{\s+ChainID:\s*big.NewInt\((\d+)\)", geth
    )
    solana = upstream(directory, "solana-network.mdx")
    x402 = upstream(directory, "solana-x402.mdx")
    solana_sdk = upstream(directory, "solana-sdk-cluster-type.rs")
    (section,) = match(r"(?ms)^## getGenesisHash[^\n]*\n(.*?)(?=^## |\Z)", solana)
    (sample_hash,) = match(r'"result": "([1-9A-HJ-NP-Za-km-z]{43,44})"', section)
    (anchored_hash,) = match(r"A mainnet RPC returns\s+`([^`]+)`", x402)
    (sdk_hash,) = match(
        r'Self::MainnetBeta => \{\s+Some\(Hash::from_str\("([1-9A-HJ-NP-Za-km-z]{43,44})"\)',
        solana_sdk,
    )
    if anchored_hash != sdk_hash:
        raise ValueError(
            "the Solana SDK and the documented full-length mainnet hash differ"
        )
    values = {
        "bitcoin-mainnet": ({"height": 0, "header": header.hex()}, expected),
        "ethereum-mainnet": (
            {
                "chain_id": hex(int(chain_id)),
                "block": {
                    "number": "0x0",
                    "hash": block_hash,
                    "parentHash": "0x" + "00" * 32,
                },
            },
            block_hash,
        ),
        "solana-mainnet": ({"genesis_hash": sample_hash}, anchored_hash),
    }
    result = {}
    for network, (template, genesis) in values.items():
        public_fields = {"network": network, **template}
        raw = read_export(samples / (network + ".json"))
        if (
            json.loads(raw) != public_fields
            or observe(network, raw)["genesis"] != genesis
        ):
            raise ValueError("upstream reconstruction differs for " + network)
        result[network] = {
            "normalized_fields_match": True,
            "genesis": genesis,
            "sample_sha256": hashlib.sha256(raw).hexdigest(),
        }
    return {
        "schema": "cryptogenesis.public-chain-reference-replay.v1",
        "upstream_sha256": INPUTS,
        "matches": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("samples", type=Path)
    args = parser.parse_args()
    try:
        result = reconstruct(args.sources, args.samples)
    except (OSError, ValueError) as e:
        parser.exit(1, f"Reference replay failed: {e}\n")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()

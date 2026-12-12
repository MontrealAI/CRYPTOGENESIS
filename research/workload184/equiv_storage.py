"""Storage proofs for Escrow184.sol against a previously captured account proof."""
import hashlib

from eth_utils import keccak, to_checksum_address
import rlp
from trie import HexaryTrie

if __package__:
    from .equiv import artifact, job_id, words
    from .equiv_proofs import data, number, require, verify
else:
    from equiv import artifact, job_id, words
    from equiv_proofs import data, number, require, verify


def word(value):
    return value.to_bytes(32, "big")


def expected_slots(roles, jobs):
    """Layout of the pinned contract. Slots 0..3 hold the four fixed roles.

    jobs is mapping(bytes32 => Job) at slot 4. Each Job starts with packed
    amount, escrow, expiry and phase, then three 96-byte commitments.
    """
    require(len(roles) == 4 and len(set(roles)) == 4 and jobs, "missing roles or Jobs")
    slots = {i: int(address, 16) for i, address in enumerate(roles)}
    for row in jobs:
        require(row["kind"] in ("paid", "refund") and type(row["amount"]) is int
                and 0 < row["amount"] < 2**63, "invalid Job")
        base = int.from_bytes(keccak(job_id(row["id"]) + word(4)), "big")
        paid = row["kind"] == "paid"
        require(base not in slots, "duplicate Job")
        slots[base] = row["amount"] | (10000 << 128) | ((5 if paid else 6) << 192)
        pins = words(row["spec"])
        pins += words(row["evidence"]) + words(row["verdict"]) if paid else [bytes(32)] * 6
        for offset, chunk in enumerate(pins, 1):
            slots[base + offset] = int.from_bytes(chunk, "big")
    return slots


def storage_value(root, row, index):
    require(data(row["key"]) == word(index), "unexpected slot")
    key = keccak(word(index))
    nodes = [data(n) for n in row["proof"]]
    require(1 <= len(nodes) <= 65, "invalid path length")
    tree = HexaryTrie({keccak(n): n for n in nodes}, root_hash=root)
    value = tree.get(key)
    path = [rlp.encode(node) for node in tree.get_proof(key)]
    require([n for i, n in enumerate(path) if i == 0 or len(n) >= 32] == nodes,
            "extraneous storage proof node")
    claimed = number(row["value"])
    require((not value and claimed == 0) or (claimed > 0 and rlp.encode(claimed) == value),
            "storage leaf mismatch")
    return claimed


def verify_jobs(proof, jobs_proof, contract_address, jobs):
    addresses = list(verify(proof))
    address = to_checksum_address(contract_address)
    require(address in addresses[4:] and jobs_proof["contract"] == address
            and jobs_proof["block_hash"] == proof["block_hash"], "unexpected contract or header")
    account = proof["accounts"][addresses.index(address)]
    code = data(jobs_proof["runtime"])
    require(keccak(code) == data(account["codeHash"])
            and hashlib.sha256(code).hexdigest() == artifact()["runtime"], "wrong escrow runtime")
    root = data(account["storageHash"])
    expected = expected_slots(addresses[:4], jobs)
    for row, (slot, wanted) in zip(jobs_proof["storage"], expected.items(), strict=True):
        try:
            value = storage_value(root, row, slot)
        except Exception as exc:
            raise ValueError("invalid storage proof") from exc
        require(value == wanted, "role, terms, phase, escrow or pin mismatch")
    return {row["id"]: "settled" if row["kind"] == "paid" else "refunded" for row in jobs}


def capture_jobs(w3, proof, contract_address, jobs):
    require(w3.eth.chain_id == 184184, "private TEST only")
    addresses = list(verify(proof))
    address, height = to_checksum_address(contract_address), proof["height"]
    keys = ["0x" + word(slot).hex() for slot in expected_slots(addresses[:4], jobs)]
    response = w3.provider.make_request("eth_getProof", [address, keys, hex(height)])
    require("result" in response and "error" not in response, "storage proof unavailable")
    result = {"contract": address, "block_hash": proof["block_hash"],
              "runtime": "0x" + w3.eth.get_code(address, height).hex(),
              "storage": response["result"]["storageProof"]}
    verify_jobs(proof, result, address, jobs)
    return result

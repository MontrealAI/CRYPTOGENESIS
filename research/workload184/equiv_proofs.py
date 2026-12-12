"""Capture and verify EIP-1186 account proofs from the private Osaka fixture.

Verification binds a balance to a header. The consensus reader supplies the
independent finalized hash or an authenticated ancestor. A self-consistent
proof on its own does not prove consensus, inclusion timing, or job semantics.
"""
import re

from eth_utils import keccak, to_checksum_address
import rlp
from trie import HexaryTrie


# Prague/Osaka header order. Integer fields are minimal RLP scalars.
FIELDS = ("parentHash sha3Uncles miner stateRoot transactionsRoot receiptsRoot logsBloom "
          "difficulty number gasLimit gasUsed timestamp extraData mixHash nonce baseFeePerGas "
          "withdrawalsRoot blobGasUsed excessBlobGas parentBeaconBlockRoot requestsHash").split()
SIZES = [32, 32, 20, 32, 32, 32, 256, None, None, None, None, None, -1, 32, 8, None,
         32, None, None, 32, 32]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def data(x):
    require(isinstance(x, str) and re.fullmatch("0x([0-9a-fA-F]{2})*", x), "invalid hex bytes")
    return bytes.fromhex(x[2:])


def number(s):
    require(isinstance(s, str) and re.fullmatch(r"0x(0|[1-9a-fA-F][0-9a-fA-F]*)", s), "invalid quantity")
    return int(s, 16)


def encode_header(block):
    return rlp.encode([number(block[k]) if size is None else data(block[k])
                       for k, size in zip(FIELDS, SIZES, strict=True)])


def account_at(root, proof):
    """Every node must belong to the exact account path. No absence proofs."""
    addr = data(proof["address"])
    require(len(addr) == 20, "invalid address")
    key = keccak(addr)
    nodes = [data(n) for n in proof["accountProof"]]
    require(1 <= len(nodes) <= 65, "invalid path length")
    tree = HexaryTrie({keccak(n): n for n in nodes}, root_hash=root)
    account = tree.get(key)
    require(account and [rlp.encode(node) for node in tree.get_proof(key)] == nodes,
            "missing account or extraneous proof node")
    balance = number(proof["balance"])
    storage, code = data(proof["storageHash"]), data(proof["codeHash"])
    require(len(storage) == len(code) == 32 and proof["storageProof"] == [], "wrong account proof scope")
    require(account == rlp.encode([number(proof["nonce"]), balance, storage, code]), "account mismatch")
    return to_checksum_address(addr), balance


def verify(proof, expected_hash=None):
    """Return checksummed address to integer balance. Require caller's expected roster separately."""
    raw = data(proof["header_rlp"])
    fields = rlp.decode(raw)
    require(isinstance(fields, list) and len(fields) == len(FIELDS), "not an Osaka header")
    for f, size in zip(fields, SIZES, strict=True):
        require(isinstance(f, bytes), "nested header field")
        if size is None:
            require(len(f) <= 32 and not f.startswith(b"\0"), "noncanonical integer")
        elif size == -1:
            require(len(f) <= 32, "oversize extra data")
        else:
            require(len(f) == size, "wrong field width")
    require(type(proof["height"]) is int and int.from_bytes(fields[8], "big") == proof["height"],
            "wrong height")
    require(not fields[7] and not any(fields[14]), "not a PoS header")
    digest = keccak(raw)
    require(data(proof["block_hash"]) == digest and data(proof["state_root"]) == fields[3], "wrong header")
    if expected_hash is not None:
        pinned = bytes.fromhex(expected_hash.removeprefix("0x")) if isinstance(expected_hash, str) else expected_hash
        require(pinned == digest, "unexpected observed block")
    balances = {}
    for row in proof["accounts"]:
        try:
            address, value = account_at(fields[3], row)
        except Exception as exc:
            raise ValueError("account proof failed") from exc
        require(address not in balances, "duplicate address")
        balances[address] = value
    require(balances, "empty roster")
    return balances


def capture(w3, addresses, height):
    """Capture an existing block. Require finality separately before credit."""
    require(w3.eth.chain_id == 184184 and type(height) is int and height >= 0, "private TEST only")

    def rpc(method, *args):
        reply = w3.provider.make_request(method, list(args))
        require("error" not in reply and reply.get("result") is not None, "failed " + method)
        return reply["result"]

    block = rpc("eth_getBlockByNumber", hex(height), False)
    roster = [to_checksum_address(a) for a in addresses]
    accounts = [rpc("eth_getProof", a, [], hex(height)) for a in roster]
    proof = {"height": height, "block_hash": block["hash"], "state_root": block["stateRoot"],
             "header_rlp": "0x" + encode_header(block).hex(), "accounts": accounts}
    balances = verify(proof, w3.eth.get_block(height).hash)
    require(list(balances) == roster, "roster mismatch")
    return proof

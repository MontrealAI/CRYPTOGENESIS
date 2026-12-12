"""Offline Merkle-Patricia account proof controls. No live RPC or finality here."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

from eth_utils import keccak, to_checksum_address
import rlp
from trie import HexaryTrie
from research.workload184.equiv_proofs import FIELDS, SIZES, capture, encode_header, verify


def encoded(payload):
    return "0x" + payload.hex()


def fixture():
    addresses = [to_checksum_address(bytes([n])*20) for n in range(1, 13)]
    tree = HexaryTrie({})
    empty = keccak(rlp.encode(b""))
    code = keccak(b"\x60")
    for i, address in enumerate(addresses):
        tree[keccak(hexstr=address)] = rlp.encode([1, 100*i, empty, code])
    block = {k: "0x0" if n is None else encoded(bytes(max(n, 0))) for k, n in zip(FIELDS, SIZES)}
    block.update(stateRoot=encoded(tree.root_hash), number="0x7")
    block["hash"] = encoded(keccak(encode_header(block)))
    accounts = {a: dict(address=a, balance=hex(100*i), nonce="0x1", storageHash=encoded(empty),
                        codeHash=encoded(code), storageProof=[],
                        accountProof=[encoded(rlp.encode(n)) for n in tree.get_proof(keccak(hexstr=a))])
                for i, a in enumerate(addresses)}

    def request(method, params):
        if method == "eth_getBlockByNumber" and params == ["0x7", False]:
            return {"result": block}
        if method == "eth_getProof" and params[1:] == [[], "0x7"]:
            return {"result": accounts[params[0]]}
        raise ValueError(method)
    w3 = SimpleNamespace(eth=SimpleNamespace(chain_id=184184,
                         get_block=lambda h: SimpleNamespace(hash=bytes.fromhex(block["hash"][2:]))),
                         provider=SimpleNamespace(make_request=request))
    return capture(w3, addresses, 7), block["hash"], {a: 100*i for i, a in enumerate(addresses)}


class Proofs(unittest.TestCase):
    def test_balances_including_zero(self):
        proof, expected, balances = fixture()
        self.assertEqual(verify(proof, expected), balances)

    def test_tamper(self):
        proof, expected, _ = fixture()
        with self.assertRaises(ValueError):
            verify(proof, bytes(32))
        for key, replacement in (("height", 6), ("state_root", encoded(bytes(32))),
                                 ("accounts", []), ("accounts", proof["accounts"]*2),
                                 ("block_hash", encoded(bytes(32)))):
            with self.assertRaises(ValueError):
                verify({**proof, key: replacement})
        for key in ("address", "balance", "nonce", "codeHash", "storageHash", "accountProof"):
            sample = deepcopy(proof)
            sample["accounts"][0][key] = sample["accounts"][1][key] if key in (
                "address", "accountProof") else ("0x2" if key in ("balance", "nonce") else encoded(bytes(32)))
            with self.assertRaises(ValueError):
                verify(sample)
        path = proof["accounts"][0]["accountProof"]
        for nodes in (path[:-1], path + path[:1], path[::-1]):
            sample = deepcopy(proof)
            sample["accounts"][0]["accountProof"] = nodes
            with self.assertRaises(ValueError):
                verify(sample)


if __name__ == "__main__":
    unittest.main()

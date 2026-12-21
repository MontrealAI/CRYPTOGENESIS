"""Read only: verify the retained Community TEST 00001 historical floor.
Pass authenticated public proofs only. This is not a renewal or activation.
"""
import argparse
import json
import zipfile
from hashlib import sha256
from pathlib import Path

from cryptogenesis import history
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto

GENESIS_PIN = "91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
H2_SEAL_PIN = "8825ef4705f0522c4ebd19ca8e70efcc5b73017214ad611b5a37d2ceede95d81"
H2_WITNESSED_PIN = "0058d10ae1ec9b078eb8d60f3a8ec46b48d194d8454944d7e52e028782218ba2"

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def read_public(path):
    data = path.read_bytes()
    require(len(data) < 4 * 1024 * 1024, "expected a bounded public certificate or checkpoint")
    return data

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("genesis_review", "seal_h1", "witnessed_h1", "seal_h2", "witnessed_h2"):
        cli.add_argument(name, type=Path)
    a = cli.parse_args()
    with zipfile.ZipFile(a.genesis_review) as z:
        for name in ("candidate-genesis.json", "history-witness-policy.json"):
            require(z.getinfo(name).file_size < 4 * 1024 * 1024, "unexpected public review file size")
        raw = z.read("candidate-genesis.json").removesuffix(b"\n")
        require(sha256(raw).hexdigest() == GENESIS_PIN, "approved native Genesis digest differs")
        genesis = json.loads(raw)
        policy = json.loads(z.read("history-witness-policy.json"))
    seal1, seal2 = read_public(a.seal_h1), read_public(a.seal_h2)
    witness1, witness2 = read_public(a.witnessed_h1), read_public(a.witnessed_h2)
    require(sha256(seal2).hexdigest() == H2_SEAL_PIN, "retained H2 seal digest differs")
    require(sha256(witness2).hexdigest() == H2_WITNESSED_PIN, "retained H2 witness bundle differs")
    cp1, cp2 = [json.loads(x)["checkpoint"] for x in (witness1, witness2)]
    crypto = StandardCrypto()
    pin = cp2["statement"]["policy_digest"]
    require(history.policy_digest(policy) == pin, "Genesis review witness policy differs")
    a1, keys1 = history.authenticate(policy, pin, cp1, at_unix=cp1["statement"]["issued_at"], backend=crypto)
    a2, keys2 = history.authenticate(policy, pin, cp2, at_unix=cp2["statement"]["issued_at"],
                                      previous=a1, backend=crypto)
    require(a1["height"] == 1 and a2["height"] == 2 and keys1 == keys2, "unexpected verified floor")
    seals = {1: json.loads(seal1), 2: json.loads(seal2)}
    native = NativeHistory(genesis, a2["chain_id"], seals.__getitem__, backend=crypto, witness_keys=keys2)
    for anchor in (a1, a2):
        ledger, _ = native.advance(anchor["height"], anchor["block_id"], checkpoint=anchor)
        require(ledger.state_commitment() == anchor["state_root"], "replayed state commitment differs")
    accounts = native.ledger.state["accounts"]
    supply = sum(account["balance"] for account in accounts.values())
    require(supply == 10000 and accounts["sponsor"]["balance"] == 9799
            and accounts["sponsor"]["nonce"] == 0, "unexpected retained funding state")
    require(tuple(accounts[n]["balance"] for n in ("alice", "bob", "fees")) == (89, 93, 18),
            "unexpected retained payment state")
    print(json.dumps({"status": "historical-replay-verified", "height": 2, "supply": supply,
                      "funded_sponsor_nonce": 0, "fresh_witness_renewal": False,
                      "activation": False}, sort_keys=True))

if __name__ == "__main__":
    main()

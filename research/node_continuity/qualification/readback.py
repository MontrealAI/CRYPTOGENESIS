"""Independent RC9 verification of the closed historical TEST-Y H15 archive.

Run via qualify.py, with the separately pinned TEST distribution installed.
This verifies signatures, commitments and receipts. It does not execute contracts.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

from cryptogenesis import codec, ledger, wallet_sdk
from cryptogenesis.crypto import OpenSSLCrypto

GENESIS = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8"
ARCHIVE = "c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d"
RECEIPTS = {
    13: ("352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0", 250),
    14: ("58ddcb6fb51760d8479ff2a3f1d4da4a0ea10f622fa74e0c48306a6727c360ed", 700),
    15: ("d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a", 888),
}
SUITES = {"ml-dsa-65", "slh-dsa-sha2-128f"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_archive(source):
    raw = BytesIO()
    names = ["genesis.json"] + [f"{k}-{h}" for h in range(1, 16) for k in ("block", "witness")]
    require(set(p.name for p in source.iterdir()) == set(names), "historical inventory")
    values = {}
    with ZipFile(raw, "w") as output:
        for name in names:
            path = source / name
            require(path.is_file() and not path.is_symlink(), "regular files only")
            with path.open("rb") as stream:
                data = stream.read(codec.MAX_BYTES + 1)
            require(0 < len(data) <= codec.MAX_BYTES, "record size")
            entry = ZipInfo(name)
            entry.create_system = 3
            output.writestr(entry, data)
            if name == "genesis.json":
                require(sha256(data).hexdigest() == GENESIS, "origin")
            values[name] = codec.loads(data)
            require(codec.canonical(values[name]) == data, "wire encoding")
    require(sha256(raw.getvalue()).hexdigest() == ARCHIVE, "wrong archive")
    return values


def verify(records):
    crypto = OpenSSLCrypto()
    count = 0

    def dual(policy, signatures, transcript):
        nonlocal count
        require(policy["version"] == 1 and policy["threshold"] == 2
                and set(policy["keys"]) == set(signatures) == SUITES, "policy")
        for suite in sorted(SUITES):
            require(crypto.verify(suite, policy["keys"][suite], signatures[suite], transcript),
                    "invalid signature")
            count += 1

    def quorum(policies, votes, threshold, transcript):
        require(len(votes) == threshold and set(votes) <= set(policies), "quorum")
        for seat, pair in votes.items():
            dual(policies[seat], pair, transcript)

    g = records["genesis.json"]
    origin = tip = codec.digest("genesis", g)
    opening = {role: account["balance"] for role, account in g["accounts"].items()}
    amounts = {"frontier-reserve": 500000000, "network-security": 200000000,
               "ecosystem": 150000000, "treasury": 97800000, "founder": 52200000}
    require(g["native_asset"] == dict(symbol="TEST", decimals=9)
            and {k: n for k, n in opening.items() if n} == {k: n*10**9 for k, n in amounts.items()}
            and sum(opening.values()) == 10**18, "five allocations")
    roster, observers = g["validators"], g["constitutional_test"]["witnesses"]
    require(len(roster) == 4 and len(observers) == 3, "roster")
    owners = {"builder": 0, "visitor": 0, "founder": 0}
    blocks, ids = [], set()
    for h in range(1, 16):
        block, witness = records[f"block-{h}"], records[f"witness-{h}"]
        b, claim = block["body"], witness["claim"]
        require((b["height"], b["chain_id"], b["parent_hash"], b["epoch"]) ==
                (h, origin, tip, 0), "history")
        quorum(roster, block["certificate"], 3, ledger.block_message(b))
        tip = ledger.block_id(b)
        require(claim == dict(chain=origin, tip=tip, height=h, state_root=b["state_root"]), "checkpoint")
        quorum(observers, witness["proof"], 2,
               b"SOVEREIGN/v888/isolated-test-checkpoint/1\0" + codec.canonical(claim))
        tx, = b["transactions"]
        body = tx["body"]
        require(body["valid_until"] == h and body["chain_id"] == origin, "authorization context")
        message = ledger.tx_message(body)
        if h == 1:
            require(body["kind"] == "test_mandate_action" and body["actor"] == "governance"
                    and body["payload"]["parent"] == origin, "mandate")
            role = codec.canonical(["holder", g["founder_authority"]["identity"]])
            dual(g["founder_authority"]["policy"], tx["signatures"],
                 b"SOVEREIGN/v888/isolated-test-mandate/1\0" + role + b"\0" + message)
        else:
            actor = "founder" if h == 2 else "builder" if h <= 12 else "visitor"
            require(body["actor"] == actor and body["nonce"] == owners[actor]
                    and body["policy_version"] == 1, "owner or nonce")
            dual(g["accounts"][actor]["policy"], tx["signatures"], message)
            owners[actor] += 1
        txid = wallet_sdk.transaction_id(tx)
        require(txid not in ids, "duplicate envelope")
        ids.add(txid)
        blocks.append(block)
        if h in RECEIPTS:
            expected_id, amount = RECEIPTS[h]
            require(txid == expected_id and body["kind"] == "transfer"
                    and body["payload"] == dict(amount=amount, to="builder", fee=9), "receipt")
    receipt_rows = {}
    for h, (identity, amount) in RECEIPTS.items():
        row = wallet_sdk.certify(blocks, identity)
        require(row == dict(id=identity, height=h, chain_id=origin, state="verified",
                            block_id=records[f"witness-{h}"]["claim"]["tip"]), "lookup")
        receipt_rows[h] = dict(id=identity, amount_atoms=amount, fee_atoms=9)
    require(count == 180 and wallet_sdk.certify(blocks, "0"*64) is None, "scope")
    return dict(signatures=count, algorithms=sorted(SUITES), openssl=crypto.version,
                height=15, tip=tip, archive_sha256=ARCHIVE, genesis_sha256=GENESIS,
                unique_envelopes=len(ids), original_transfers=receipt_rows,
                genesis_supply_atoms=str(sum(opening.values())), allocations_checked=len(amounts),
                validator_votes=45, witness_votes=30, owner_or_holder_authorizations=15,
                state_root=claim["state_root"], execution_replayed=False, freshness="UNKNOWN")


def run(source):
    require(sys.prefix != sys.base_prefix and sys.flags.isolated and
            Path(ledger.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), "installed RC9")
    records = check_archive(source)
    report = verify(records)
    # Fixed offline refusal exercises operate on decoded copies after archive authentication.
    for target, key, reason in (("block-1", "certificate", "quorum"), ("witness-1", "proof", "quorum")):
        votes = records[target][key]
        seat, pair = votes.popitem()
        try:
            verify(records)
        except ValueError as err:
            require(str(err) == reason, "unexpected refusal")
        else:
            raise ValueError("insufficient quorum accepted")
        votes[seat] = pair
    report["insufficient_quorums_refused"] = ["validator", "witness"]
    return report


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True))

"""Read-only reconciliation of a retained TEST transfer. No signing or gateway."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import time

from cryptogenesis import history, sdk, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import block_id
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto


def require(value, why):
    if not value:
        raise ValueError(why)


def digest(value):
    return sha256(canonical(value)).hexdigest()


def amount(value, low=0):
    require(type(value) is int and low <= value < 2**63, "expected integer units")
    return value


def reviewed(path, fingerprint):
    """The caller obtains this commitment independently of the history provider."""
    row = wallet.read_json(path)
    require(digest(row) == fingerprint, "review commitment differs")
    require(set(row) == set("chain_id genesis policy height tip root payment".split()), "review fields")
    amount(row["height"], 1)
    item = row["payment"]
    require(set(item) == set("id height block_id sender recipient amount fee nonce".split()), "payment fields")
    require(amount(item["height"], 1) <= row["height"], "outside retained history")
    amount(item["amount"], 1)
    amount(item["fee"])
    amount(item["nonce"])
    require(re.fullmatch("[0-9a-f]{64}", item["id"]), "original transaction ID")
    return row


def movements(body, accounts, after, collector):
    """Account for the whole inclusion block, including concurrent plain transfers."""
    delta = Counter()
    nonces = Counter()
    for envelope in body["transactions"]:
        tx = envelope["body"]
        p = tx["payload"]
        require(tx["kind"] == "transfer" and set(p) == {"to", "amount", "fee"},
                "mixed or sponsored inclusion needs separate accounting")
        delta[tx["actor"]] -= p["amount"] + p["fee"]
        delta[p["to"]] += p["amount"]
        delta[collector] += p["fee"]
        nonces[tx["actor"]] += 1
    require(set(accounts) == set(after), "account membership changed")
    for who, old in accounts.items():
        new = after[who]
        require(old["balance"] + delta[who] == new["balance"]
                and old["nonce"] + nonces[who] == new["nonce"], "balance or nonce mismatch")


def reconcile(folder, review_path, fingerprint, *, historical=False):
    row = reviewed(review_path, fingerprint)
    target = row["payment"]
    genesis = wallet.read_json(folder/"genesis.json")
    require("financial_authority" not in genesis and digest(genesis) == row["genesis"], "TEST origin differs")
    policy = wallet.read_json(folder/"witness-policy.json")
    bundle = wallet.read_json(folder/"checkpoint.json")
    clock = bundle["statement"]["issued_at"] if historical else int(time())
    anchor, keys = history.authenticate(policy, row["policy"], bundle, at_unix=clock,
                                        minimum_height=1 if historical else row["height"], backend=StandardCrypto())
    history.require_dual_family_witnesses(policy)
    require(anchor["chain_id"] == row["chain_id"] and anchor["height"] <= row["height"], "checkpoint scope")
    history._check_capability_review_roles(genesis, keys)
    seals = seal_reader(folder/"seals")
    reader = NativeHistory(genesis, row["chain_id"], seals, retain_blocks=False, witness_keys=keys)
    try:
        supply = sdk.native_supply(reader.ledger)["total"]
        receipt = None
        names = (target["sender"], target["recipient"], genesis["native_fees"]["collector"])
        require(len(set(names)) == 3, "separate payer, recipient and fee collector required")
        for height in range(1, row["height"] + 1):
            prior = reader.ledger
            tip = block_id(seals(height)["native_block"]["body"])
            chain, blocks = reader.advance(height, tip)
            block = blocks[height-1]
            body = block["body"]
            if height == anchor["height"]:
                require(tip == anchor["block_id"] and chain.state_commitment() == anchor["state_root"],
                        "witnessed head differs")
            for envelope in body["transactions"]:
                if submission.transaction_id(envelope) != target["id"]:
                    continue
                require(receipt is None, "duplicate transaction")
                tx = envelope["body"]
                require(height == target["height"] and tip == target["block_id"]
                        and tx["actor"] == names[0] and tx["nonce"] == target["nonce"]
                        and tx["kind"] == "transfer" and tx["chain_id"] == row["chain_id"]
                        and tx["payload"] == {"to": names[1], "amount": target["amount"], "fee": target["fee"]},
                        "certified transfer differs from review")
                before = prior.state["accounts"]
                after = chain.state["accounts"]
                movements(body, before, after, names[2])
                receipt = wallet_sdk.certify([block], target["id"])
                require(receipt and receipt["block_id"] == tip, "wallet receipt differs")
                balances = {name: {"before": str(before[name]["balance"]), "after": str(after[name]["balance"])}
                            for name in names}
                policy_at_payment = digest(before[names[0]]["policy"])
        require(receipt is not None, "original transfer absent in this prefix, keep pending")
        require(chain.tip == row["tip"] and chain.state_commitment() == row["root"], "terminal head differs")
        require(sdk.native_supply(chain)["total"] == supply, "supply changed")
        if not historical:
            history.validate_statement(bundle["statement"], policy, row["policy"],
                                       at_unix=int(time()), minimum_height=row["height"])
        for name, entry in balances.items():
            entry["terminal"] = str(chain.state["accounts"][name]["balance"])
        return dict(mode="historical-at-issuance" if historical else "current-witnessed-prefix",
                    review=fingerprint, witness_height=anchor["height"], height=chain.height,
                    block_id=chain.tip, root=chain.state_commitment(), receipt=receipt, occurrences=1,
                    amount=str(target["amount"]), fee=str(target["fee"]), debit=str(target["amount"]+target["fee"]),
                    block_balances=balances, sender_policy_before=policy_at_payment,
                    sender_policy_terminal=digest(chain.state["accounts"][names[0]]["policy"]),
                    native_supply=str(supply), authority="NONE", field_acceptance=False)
    finally:
        reader.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("review", type=Path)
    parser.add_argument("pin")
    parser.add_argument("--historical", action="store_true", help="archive only, no claim of current freshness")
    args = parser.parse_args()
    try:
        result = reconcile(args.folder, args.review, args.pin, historical=args.historical)
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError):
        sys.exit("HOLD | Unverified transfer. Preserve the original reference. Do not resubmit.")
    print(json.dumps(result, sort_keys=True, indent=2))

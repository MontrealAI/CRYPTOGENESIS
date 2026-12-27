"""Private H3 -> H4 registration -> H5 payment. No signer or submission.

Use certified_funded_floor as input. Caller authenticates current witnesses,
live state, custody, exact approval and independent physical Safari IDs.
The older payment-only H4 authorization is deliberately incompatible.
"""
from hashlib import sha256
from cryptogenesis import ledger
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.unified_network import verify_certified
from payment_provider_gate import H3


def need(ok):
    if not ok:
        raise ValueError("fresh wallet scope or native evidence differs")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def check_floor(funded):
    head = funded["head"]
    accounts = head.state["accounts"]
    old = funded["grant_account"]
    need(head.height == 3 and head.tip == H3 and head.chain_id == funded["profile"]["chain"])
    need(head.genesis["native_asset"] == {"symbol":"TEST","decimals":0}
         and head.genesis["native_fees"] == {"collector":"fees","transfer":9,"registration":14})
    need(old.startswith("wallet-") and accounts[old]["balance"] == 100
         and accounts[old]["nonce"] == 0 and accounts["sponsor"]["nonce"] == 1
         and accounts["sponsor"]["balance"] == 9685
         and sum(a["balance"] for a in accounts.values()) == 10000)
    return head


def scope(funded, ttl):
    head = check_floor(funded)
    need(type(ttl) is int and ttl > 0)
    return dict(chain=head.chain_id, floor_height=3, floor_tip=H3, sponsor="sponsor",
                sponsor_policy_sha256=digest(head.state["accounts"]["sponsor"]["policy"]),
                first_nonce=1, amount=100, registration_fee=14, grants=1, ttl_blocks=ttl)


def check_intent(funded, request, owner_grant_id, ttl):
    head = check_floor(funded)
    need(set(request) == {"body","proof"} and digest(request) == owner_grant_id)
    body = request["body"]
    payload = body["payload"]
    account, policy = payload["account"], payload["policy"]
    state = head.state
    need(account == "wallet-" + digest(policy)[:40] and account not in state["accounts"])
    need(policy["threshold"] == 2 and policy["version"] == 1
         and set(policy["keys"]) == {"ml-dsa-65","slh-dsa-sha2-128f"})
    need(type(ttl) is int and ttl > 0)
    expected = head.transaction("sponsor_account","sponsor",
        dict(account=account, policy=policy, amount=100),valid_for=ttl)
    need(canonical(expected) == canonical(body) and expected["nonce"] == 1)
    head._payment(state,"sponsor_account","sponsor",payload)
    head._authorize(policy,request["proof"],ledger.proof_message(expected),
                    state["retired_families"],all_keys=True)
    return account


def single(seal, independently_pinned_id):
    block = seal["native_block"]
    txs = block["body"]["transactions"]
    need(len(txs) == 1 and len(block["certificate"]) == 3
         and transaction_id(txs[0]) == independently_pinned_id)
    return txs[0]


def check_accounts(parent, child, changes, new=None):
    before, after = parent.state["accounts"], child.state["accounts"]
    need(child.height == parent.height + 1 and child.chain_id == parent.chain_id)
    need(set(after) == set(before) | ({new} if new else set()))
    for name, previous in before.items():
        amount, nonce = changes.get(name,(0,0))
        expected = dict(previous, balance=previous["balance"]+amount,
                        nonce=previous["nonce"]+nonce)
        need(after[name] == expected)
    need(sum(a["balance"] for a in after.values()) == 10000)


def registration(funded, seal4, sponsor_txid, owner_grant_id, ttl):
    parent = check_floor(funded)
    tx = single(seal4,sponsor_txid)
    new = check_intent(funded,dict(body=tx["body"],proof=tx["proof"]),owner_grant_id,ttl)
    child = verify_certified(parent,seal4)
    check_accounts(parent,child,{"sponsor":(-114,1),"fees":(14,0)},new)
    row = child.state["accounts"][new]
    need(row["balance"] == 100 and row["nonce"] == 0
         and row["policy"] == tx["body"]["payload"]["policy"])
    return child, new


def settlement(funded, seal4, sponsor_txid, owner_grant_id, ttl, seal5, safari_payment_id):
    parent, new = registration(funded,seal4,sponsor_txid,owner_grant_id,ttl)
    tx = single(seal5,safari_payment_id)
    expected = parent.transaction("transfer",new,dict(to="alice",amount=7),valid_for=100)
    need(canonical(tx["body"]) == canonical(expected) and expected["nonce"] == 0)
    child = verify_certified(parent,seal5)
    check_accounts(parent,child,{new:(-16,1),"alice":(7,0),"fees":(9,0)})
    return child

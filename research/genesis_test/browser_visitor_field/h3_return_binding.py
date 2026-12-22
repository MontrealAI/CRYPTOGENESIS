"""Bind a returning wallet's original browser request to the certified native grant.

The browser request ID hashes {body,proof}; the native transaction ID hashes the
whole independently certified envelope. Never substitute one for the other.
The authenticated controller must supply the retained gateway request bytes.
No gateway routes, signers, grants or operation status writes are provided here.
"""
from hashlib import sha256

from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id


def verified_return_binding(funded, retained_request_raw):
    head = funded["head"]
    block = funded["seal"]["native_block"]
    txs = block["body"]["transactions"]
    if head.height != 3 or len(txs) != 1:
        raise ValueError("the certified H3 grant is required")
    tx = txs[0]
    body = tx["body"]
    account = funded["grant_account"]
    if (body["kind"] != "sponsor_account" or body["actor"] != "sponsor"
        or body["payload"]["account"] != account
        or body["payload"]["amount"] != 100 or body["payload"]["fee"] != 14
        or head.state["accounts"][account]["balance"] != 100
        or head.state["accounts"][account]["nonce"] != 0):
        raise ValueError("returning wallet is not the original funded wallet")
    core = {"body": body, "proof": tx["proof"]}
    request_id = sha256(canonical(core)).hexdigest()
    if type(retained_request_raw) is not bytes or not 0 < len(retained_request_raw) <= 131072:
        raise ValueError("original retained request bytes must be provided")
    original = loads(retained_request_raw, max_bytes=131072)
    expected = dict(core, id=request_id)
    if (original != expected
        or retained_request_raw not in
          (canonical(expected, max_bytes=131072), canonical(expected, max_bytes=131072) + b"\n")):
        raise ValueError("the preserved browser request does not match the certified native grant")
    return {"visitor_return":{"id":request_id,"account":account},
            "native_grant_txid":transaction_id(tx)}

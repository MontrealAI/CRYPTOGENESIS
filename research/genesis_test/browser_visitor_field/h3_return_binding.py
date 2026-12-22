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


def verified_courier_return_projection(funded, request_raw, marker_raw, *, expected_run):
    """Read the earlier authenticated owner handoff without replaying a submission.

    This is not the original gateway mailbox format. After checking the byte
    pins of the preserved archive and the independently recorded earlier run,
    the caller may project this and native H3 finality into a new run's
    read/status inputs. Do not write into or represent it as the old mailbox.
    """
    from re import fullmatch
    if type(expected_run) is not str or not fullmatch(r"[a-f0-9]{64}",expected_run):
        raise ValueError("the earlier authenticated courier run must be independently pinned")

    def read(raw, cap):
        if type(raw) is not bytes or not 0 < len(raw) <= cap:
            raise ValueError("courier evidence is missing")
        item = loads(raw,max_bytes=cap)
        wire = canonical(item,max_bytes=cap)
        if raw not in (wire,wire+b"\n"):
            raise ValueError("courier evidence must retain exact canonical bytes")
        return item

    request = read(request_raw,131072)
    marker = read(marker_raw,4096)
    if (set(request)!={"body","chain","floor","kind","proof","request_id"}
        or set(marker)!={"request_id","run_id"} or marker["run_id"]!=expected_run
        or request["kind"]!="community-test-grant-request-v1"
        or request["chain"]!=funded["head"].chain_id
        or request["floor"]!={"height":2,"tip":funded["seal"]["native_block"]["body"]["parent_hash"]}):
        raise ValueError("earlier courier scope differs from the certified H3 parent")
    original_id = sha256(canonical({k:v for k,v in request.items() if k!="request_id"})).hexdigest()
    if original_id!=request["request_id"] or original_id!=marker["request_id"]:
        raise ValueError("earlier courier request or marker changed")

    browser = {"body":request["body"],"proof":request["proof"]}
    browser["id"] = sha256(canonical(browser)).hexdigest()
    wire = canonical(browser)
    binding = verified_return_binding(funded,wire)
    if len({browser["id"],original_id,binding["native_grant_txid"]})!=3:
        raise ValueError("browser, owner courier and native IDs must be distinct")
    return binding, wire, {"id":browser["id"],"status":"Finalized"}

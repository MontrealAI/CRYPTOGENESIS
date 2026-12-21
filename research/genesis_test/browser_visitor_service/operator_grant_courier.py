"""Inactive, operator-local grant courier over a pre-authenticated staged-file path.

No sockets, credentials, route discovery, retries, or live configuration.
"""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import os
import re
import stat

from cryptogenesis import submission, wallet
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_storage import private_directory, regular_fd

REQUEST="community-test-grant-request-v1"
SIGNED="community-test-grant-signed-v1"
CLAIM="community-test-grant-claim-v1"
LIMIT=submission.MAX_ENVELOPE+4096
HEX=re.compile(r"[0-9a-f]{64}")


def _digest(doc):
    return sha256(canonical(doc,max_bytes=LIMIT)).hexdigest()


def make_request(scope, body, proof):
    request={"kind":REQUEST,"chain":scope["chain"],
             "floor":{"height":scope["floor_height"],"tip":scope["floor_tip"]},
             "body":body,"proof":proof}
    return {**request,"request_id":_digest(request)}


def _read(path):
    path=Path(path)
    private_directory(path.parent,"staged file must be in a private controlled directory",create=False)
    with os.fdopen(regular_fd(path,private=True),"rb") as handle:
        mode=os.fstat(handle.fileno())
        if not stat.S_ISREG(mode.st_mode) or mode.st_uid!=os.geteuid() or mode.st_mode & 0o077:
            raise ValueError("staged object must be a private regular local file")
        raw=handle.read(LIMIT+2)
    if len(raw)>LIMIT+1 or not raw.endswith(b"\n"):
        raise ValueError("staged object violates the canonical atomic-file format")
    doc=loads(raw[:-1],max_bytes=LIMIT)
    if canonical(doc,max_bytes=LIMIT)+b"\n"!=raw:
        raise ValueError("staged object is not the exact canonical JSON")
    return doc


def _read_request(path, scope, expected_id):
    r=_read(path)
    if (type(r) is not dict or set(r)!={"kind","chain","floor","request_id","body","proof"}
            or type(expected_id) is not str or not HEX.fullmatch(expected_id)
            or r["request_id"]!=expected_id or type(r["body"]) is not dict or type(r["proof"]) is not dict
            or r!=make_request(scope,r["body"],r["proof"])
            or r["body"].get("chain_id")!=scope["chain"]
            or r["body"].get("kind")!="sponsor_account"):
        raise ValueError("staged grant differs from its independently bound request")
    return r


def hold_locally(_signed):
    """Operator callback: durable Journal is the final local stage, never native intake."""
    return None


def operator_package(handoff, incoming, expected_request_id, outgoing):
    """Stage a private envelope once. Handoff enqueue callback MUST be local/no-op.

    This does not offer a transaction to native intake. A retained signed body
    can be returned on repeated delivery without signing again.
    """
    if handoff.journal.submit is not hold_locally:
        raise ValueError("operator courier requires the local-only journal stage")
    r=_read_request(incoming,handoff.scope,expected_request_id)
    result=handoff.grant({"body":r["body"],"proof":r["proof"]})
    txid=result["id"]
    with closing(handoff.journal._connect()) as db:
        row=db.execute("SELECT signed FROM journal WHERE chain=? AND txid=?",
                       (r["chain"],txid)).fetchone()
    if row is None:
        raise ValueError("signed transaction was not durably retained")
    envelope=loads(row[0],max_bytes=submission.MAX_ENVELOPE)
    response={"kind":SIGNED,"chain":r["chain"],"floor":r["floor"],"request_id":r["request_id"],
              "txid":txid,"envelope":envelope}
    _agree(r,response)
    outgoing=Path(outgoing)
    private_directory(outgoing.parent,"outgoing signed envelope requires a private directory",create=False)
    try:
        wallet.write_json(outgoing,response,max_bytes=LIMIT)
    except FileExistsError:
        if _read(outgoing)!=response:
            raise ValueError("a different signed output is already staged")
    return {"id":txid,"status":result["status"]}


def _agree(request, response):
    if (type(response) is not dict or set(response)!={"kind","chain","floor","request_id","txid","envelope"}
            or response["kind"]!=SIGNED
            or any(response[k]!=request[k] for k in ("chain","floor","request_id"))):
        raise ValueError("signed response does not match its original grant request")
    envelope=response["envelope"]
    if (type(envelope) is not dict or set(envelope)!={"body","proof","signatures","approvals"}
            or envelope["body"]!=request["body"] or envelope["proof"]!=request["proof"]
            or envelope["approvals"]!={} or type(envelope["signatures"]) is not dict
            or len(canonical(envelope))>submission.MAX_ENVELOPE
            or submission.transaction_id(envelope)!=response["txid"]):
        raise ValueError("signed response does not match the exact native envelope")
    return envelope


def coordinator_offer(scope, incoming, expected_request_id, response_path, claim_directory,
                      verified_view, verified_tip_at, enqueue_once, reconcile):
    """Claim before the sole native offer. Repeated/missing ACKs use readback only."""
    r=_read_request(incoming,scope,expected_request_id)
    response=_read(response_path)
    item=_agree(r,response)
    txid=response["txid"]
    root=private_directory(claim_directory,"native dispatch claim directory must be private")
    claim_path=root/(expected_request_id+".json")
    claim={"kind":CLAIM,"request_id":expected_request_id,"txid":txid,"response_sha256":_digest(response)}

    def observe():
        value=reconcile(txid)
        status=("Finalized" if type(value) is dict and value.get("id")==txid
                and value.get("status")=="Finalized" else "Unknown")
        return {"id":txid,"status":status}

    if claim_path.exists() or claim_path.is_symlink():
        if _read(claim_path)!=claim:
            raise ValueError("the original dispatch claim pins a different response")
        return observe()
    view=verified_view()
    if (view.chain_id!=r["chain"] or view.height<r["floor"]["height"]
            or verified_tip_at(r["floor"]["height"])!=r["floor"]["tip"]):
        raise ValueError("dispatch source does not extend the independently retained floor")
    # Validate native sponsor and possession signatures before claiming a nonce.
    preview_at_head(view,[item])
    try:
        wallet.write_json(claim_path,claim,max_bytes=LIMIT)
    except FileExistsError:
        if _read(claim_path)!=claim:
            raise ValueError("a competing response already claimed this request")
        return observe()
    try:
        enqueue_once(canonical(item,max_bytes=submission.MAX_ENVELOPE))
    except (ConnectionError,TimeoutError):
        pass
    return observe()


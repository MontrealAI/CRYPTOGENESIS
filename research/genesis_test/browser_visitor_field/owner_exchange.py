"""Bounded public proof/courier framing for the exact file-only owner session."""
import hashlib, re

HEX=re.compile(r"[a-f0-9]{64}")
TIP=re.compile(r"[a-f0-9]{96}:[a-f0-9]{96}")
CAP=3<<20
BUNDLE="cryptogenesis.checkpoint-bundle.v1"
W_FIELDS={"schema","run_id","height","tip","txid","request_id","checkpoint","witness_fragments"}
Q_FIELDS={"run_id","height","before_tip","seal_sha256","txid","request_id"}
def sha(raw): return hashlib.sha256(raw).hexdigest()
def require(ok):
    if not ok: raise ValueError("owner exchange pin, canonical bytes, or operation mismatch")
def hex64(x): return type(x) is str and HEX.fullmatch(x) is not None
def tip_shape(x): return type(x) is str and TIP.fullmatch(x) is not None

def parse(raw, loads, canonical, *, cap=CAP):
    require(type(raw) is bytes and 0<len(raw)<=cap)
    obj=loads(raw,max_bytes=cap)
    data=canonical(obj,max_bytes=cap)
    require(type(obj) is dict and raw in (data,data+b"\n"))
    return obj

def witness_request(run_id,height,before_tip,txid,seal_raw,loads,canonical):
    require(hex64(run_id) and type(height) is int and height in (3,4) and tip_shape(before_tip) and hex64(txid))
    seal=parse(seal_raw,loads,canonical)
    block=seal["native_block"]
    require(block["body"]["height"]==height and block["body"]["parent_hash"]==before_tip
            and len(block["body"]["transactions"])==1 and len(block["certificate"])==3)
    request=dict(run_id=run_id,height=height,before_tip=before_tip,seal_sha256=sha(seal_raw),txid=txid)
    request["request_id"]=sha(canonical(request))
    return request

def owner_witness(raw,run_id,height,tip,loads,canonical, *, request=None,seal_raw=None):
    from cryptogenesis import history
    response=parse(raw,loads,canonical)
    require(set(response)==W_FIELDS and response["schema"]=="community-00001-owner-proof/1"
        and hex64(run_id) and response["run_id"]==run_id and type(height) is int and response["height"]==height
        and tip_shape(tip) and response["tip"]==tip and type(response["witness_fragments"]) is list
        and len(response["witness_fragments"])==2 and type(response["checkpoint"]) is dict
        and set(response["checkpoint"])=={"schema","statement","approvals"}
        and response["checkpoint"]["schema"]==BUNDLE
        and response["checkpoint"]["statement"]["height"]==height
        and response["checkpoint"]["statement"]["block_id"]==tip
        and history.assemble(response["witness_fragments"])==response["checkpoint"])
    if height==2:
        require(request is seal_raw is response["txid"] is response["request_id"] is None)
        # The stage independently authenticates the bare bytes and historical lineage.
        return response["checkpoint"]
    require(type(request) is dict and set(request)==Q_FIELDS and request["height"]==height
            and request["run_id"]==run_id and request["txid"]==response["txid"]
            and request["request_id"]==response["request_id"]
            and request==witness_request(run_id,height,request["before_tip"],
                                          request["txid"],seal_raw,loads,canonical))
    seal=parse(seal_raw,loads,canonical)
    return dict(schema="community-00001-next-checkpoint/1",txid=request["txid"],
        seal_digest=sha(canonical(seal,max_bytes=CAP)),checkpoint=response["checkpoint"],
        witness_fragments=response["witness_fragments"])

def grant_request_id(run_id, request_id, request_raw, loads, canonical):
    request=parse(request_raw,loads,canonical,cap=262144)
    require(set(request)=={"kind","chain","floor","request_id","body","proof"}
            and request["kind"]=="community-test-grant-request-v1"
            and hex64(run_id) and hex64(request_id) and request["request_id"]==request_id
            and sha(canonical({k:v for k,v in request.items() if k!="request_id"}))==request_id)
    return {"run_id":run_id,"request_id":request_id}

def grant_response(raw, request_id, request_raw, loads, canonical):
    result=parse(raw,loads,canonical,cap=262144)
    request=parse(request_raw,loads,canonical,cap=262144)
    require(set(result)=={"kind","chain","floor","request_id","txid","envelope"}
            and result["kind"]=="community-test-grant-signed-v1" and hex64(request_id)
            and result["request_id"]==request["request_id"]==request_id
            and result["chain"]==request["chain"] and result["floor"]==request["floor"]
            and hex64(result["txid"]))
    # The existing courier validates exact scope, tip, consent, envelope and native ID.
    return result

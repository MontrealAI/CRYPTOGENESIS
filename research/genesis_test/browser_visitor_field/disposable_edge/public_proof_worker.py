"""Disposable subprocess serving a public proof store over private inherited pipes."""
from base64 import b64encode
import json
import os
import sqlite3
import sys

from public_visitor_admission import digest
from public_visitor_proof_store import PublicVisitorProofStore
from public_visitor_snapshot import PublicVisitorSnapshot

assert os.environ.get("DISPOSABLE_VISITOR_DURABLE_PROOFS") == "1"
scope = json.loads(sys.stdin.readline())
capture = None
producer = PublicVisitorSnapshot(scope=scope, expected_scope_sha256=digest(scope),
                                 stock_reader=sys.argv[1], read_certified=lambda: capture, enabled=True)
store = PublicVisitorProofStore(sys.argv[2], producer=producer, expected_scope_sha256=digest(scope), enabled=True)
print(json.dumps({"pid":os.getpid()}), flush=True)

def encode(raw):
    return b64encode(raw).decode()

for line in sys.stdin:
    op, inp = json.loads(line)
    try:
        if op == "publish":
            capture = {k: v.encode() if k == "profile" else tuple(x.encode() for x in v)
                       for k,v in inp.items()}
            store.publish_current()
            feed, objects = store()
            value = [encode(feed), {k: encode(v) for k,v in objects.items()}]
        elif op == "resolve":
            value = encode(store.resolve_verified_cid(inp))
        else:
            raise ValueError("unknown proof operation")
        result = {"result":value}
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
        result = {"error":True}
    print(json.dumps(result, separators=(",",":")), flush=True)

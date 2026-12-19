"""A sidecar is a transport hint. Original raw CID remains authoritative."""
from base64 import b32encode
from hashlib import sha256
import json

UNIT=1<<20
def cid(b):
    return 'b'+b32encode(b'\x01\x55\x12\x20'+sha256(b).digest()).decode().lower().rstrip('=')
def publish(data,put):
    if not isinstance(data,bytes) or not 0<len(data)<=3*UNIT:
        raise ValueError('v2 seal size')
    original=cid(data)
    if len(data)<=UNIT:
        put(original,data)
        return original, None
    parts=[]
    for i in range(0,len(data),UNIT):
        part=data[i:i+UNIT]
        parts.append(cid(part))
        put(parts[-1],part)
    body=json.dumps(dict(schema='test-seal-parts-1',original=original,size=len(data),parts=parts),
                    sort_keys=True,separators=(',',':')).encode()
    put(cid(body),body)
    return original,cid(body)

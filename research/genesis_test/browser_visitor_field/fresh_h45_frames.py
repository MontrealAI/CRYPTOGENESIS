"""Only the locked pre-renewal envelope may span frames. Keep the signing cap."""
from fresh_h45_link import need,fingerprint,MAX
from fresh_h45_relay import encode,parse

LIMIT=32<<20
CHUNK=1<<20


def send(stream,raw):
    need(type(raw) is bytes and 0<len(raw)<=LIMIT)
    if len(raw)<=MAX:
        stream.write(raw)
        return
    stream.write(encode(dict(kind='locked-assets/1',size=len(raw),sha256=fingerprint(raw))))
    for offset in range(0,len(raw),CHUNK):
        stream.write(raw[offset:offset+CHUNK])


def read(stream):
    raw=stream.read()
    if not raw.startswith(b'{"kind":"locked-assets/1"'):return raw
    header=parse(raw)
    if header.get('kind')!='locked-assets/1':
        return raw
    need(set(header)=={'kind','size','sha256'})
    size=header['size']
    need(type(size) is int and MAX<size<=LIMIT)
    body=bytearray()
    while len(body)<size:
        count=min(CHUNK,size-len(body))
        part=stream.read(count)
        need(len(part)==count)
        body.extend(part)
    need(fingerprint(body)==header['sha256'])
    return bytes(body)

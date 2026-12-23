"""Read-only historical receipt cross-check. Never extract, mount or activate.
Pass digests of the two original files from independently verified owner proof.
This proves consistency with that proof, not current host or custody status.
"""
import hashlib,io,json,os,re,stat,sys,tarfile
from pathlib import Path
SEATS=('seat-a','seat-b','seat-c','seat-d')


def need(value):
    if not value:raise ValueError('historical receipt hold')


def raw_sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(value):
    return json.dumps(value,allow_nan=False,sort_keys=True,separators=(',',':')).encode()


def digest(value):
    return raw_sha(pack(value))


def check(path,seal_pin,witness_pin):
    names={'seal-3.json','witnessed-3.json','verified-witnessed-candidate.json',
           'h3-four-receipt-manifest.json'}|{seat+'-durable-h3.json' for seat in SEATS}
    need(path.resolve(strict=True)==path and all(re.fullmatch('[a-f0-9]{64}',p)
                                              for p in (seal_pin,witness_pin)))
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        s=os.fstat(f.fileno())
        need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and 0<s.st_size<=4<<20)
        raw=f.read((4<<20)+1)
        need(len(raw)==s.st_size)
    import gzip
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as zipped:
        plain=zipped.read((8<<20)+1)
    need(len(plain)<=8<<20)
    entries={}
    with tarfile.open(fileobj=io.BytesIO(plain),mode='r:') as archive:
        for m in archive:
            name=Path(m.name).name
            need(name in names and name not in entries and m.isfile() and not m.sparse
                 and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
                 and 0<m.size<=2<<20)
            entries[name]=archive.extractfile(m).read()
    need(set(entries)==names)
    need(raw_sha(entries['seal-3.json'])==seal_pin and raw_sha(entries['witnessed-3.json'])==witness_pin)
    docs={n:json.loads(b) for n,b in entries.items()}
    need(all(entries[n] in (pack(v),pack(v)+b'\n') for n,v in docs.items()))
    w=docs['witnessed-3.json']
    cp=w['checkpoint']
    stmt=cp['statement']
    need(w['height']==stmt['height']==3 and w['tip']==stmt['block_id'])
    need(pack(docs['verified-witnessed-candidate.json'])==pack(dict(seal=docs['seal-3.json'],checkpoint=cp)))
    pins={}
    receipts=set()
    for seat in SEATS:
        r=docs[seat+'-durable-h3.json']
        need(re.fullmatch('[a-f0-9]{64}',r['native_receipt']))
        need(pack(r)==pack(dict(seat=seat,id=w['txid'],height=3,tip=w['tip'],state=stmt['state_root'],
                               checkpoint=digest(cp),native_receipt=r['native_receipt'],pending=[])))
        receipts.add(r['native_receipt'])
        pins[seat]=digest(r)
    need(len(receipts)==1 and pack(docs['h3-four-receipt-manifest.json'])==pack(
         dict(id=w['txid'],tip=w['tip'],height=3,checkpoint=digest(cp),verified_seats=pins)))
    return dict(height=3,archived_seats=len(pins),historical_only=True,activation=False)


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]),*sys.argv[2:])))

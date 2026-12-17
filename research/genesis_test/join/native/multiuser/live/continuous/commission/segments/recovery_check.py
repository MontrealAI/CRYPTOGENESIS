"""Offline transport contract. No listener, live state or new ledger."""
import base64
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from proof_mirror import local
from segments import opened, raw, require, PAGE, SCHEMA
from recovery import discover, download, descriptor, sha, receipt, reader

node = Path(sys.argv[1])
config=json.loads((node/'h13.json').read_bytes())
root=config['root']
m=json.loads(local(node/'h13',root))
issuer=Ed25519PrivateKey.generate()
key=base64.b64encode(issuer.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()
session=descriptor(config['pins'],'https://app.invalid')
trust=raw(dict(schema='join-trust-1',key=key,session=json.loads(session),
               bootstrap=['https://gone.invalid','https://next.invalid'],minimum=2))
def issued(version, height, head):
    d=dict(schema='join-routes-1',room=sha(session),chain=config['pins']['chain'],
           issued=100,expires=10000,version=version,height=height,root=head,
           proofs=['https://missing.invalid','https://second.invalid'],gateways=[],signals=[])
    return raw(dict(body=d,signature=base64.b64encode(issuer.sign(raw(d))).decode()))

table={'https://next.invalid/routes.json':issued(3,13,root)}
calls=[]
def read(url, bound):
    calls.append(url)
    if url in table:
        data=table[url]
    elif url.startswith('https://second.invalid/ipfs/'):
        data=local(node/'h13',url.split('/')[-1])
    elif url=='https://second.invalid/join-pages/1/1/13':
        data=raw(dict(first=1,profile=m['profile'],schema=SCHEMA,
                      triples=list(zip(m['seals'],m['receipts'],m['checkpoints'],strict=True))))
    else:
        raise OSError('Missing')
    require(len(data)<=bound,'Bound exceeded')
    return data

pins,d,anchors=discover(trust,sha(trust),read,110)
with TemporaryDirectory() as tmp:
    with opened(Path(tmp),pins,16<<20) as store:
        report=download(store,d,anchors,read,lambda:110)
        require(store.verified==13,'Incomplete')
        app=reader(store)
        item=receipt(store,'dc6c7993583d1dfe33d484015819ac5535bc0a2ccdadaf3628a4914e1e5736a1')
        require(item['height']==12,'Wrong payment')
        require(sum('missing.invalid' in u for u in calls)==1,'Source did not rotate')
        report.update(early=item,attempts=len(calls),payloads=store.fetched,transport='offline, no physical path')
table['https://gone.invalid/routes.json']=issued(3,13,pins['cid'])
for pin,at in [(sha(trust),110),('0'*64,110),(sha(trust),10000)]:
    try: discover(trust,pin,read,at)
    except ValueError: pass
    else: raise ValueError('Invalid directory accepted')
print(json.dumps(report,sort_keys=True,indent=2))

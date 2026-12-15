"""Offline commissioning helper. Only read approved origins, verify every raw block."""
import json, re, sys
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request, ProxyHandler
from commission import check, encode, prepare, rawid, read, sha, bind

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def fetch(origin):
    client=build_opener(ProxyHandler({}),NoRedirect)
    def get(cid):
        check(re.fullmatch('bafkrei[a-z2-7]{52}',cid))
        request=Request(origin+'/ipfs/'+cid+'?format=raw',headers={'Cache-Control':'no-cache'})
        with client.open(request,timeout=12) as r:
            check(r.status==200)
            data=r.read(1048577)
        check(len(data)<=1048576 and rawid(data)==cid)
        return data
    return get

def retrieve(get, idx, pins):
    manifest=json.loads(get(idx['root']))
    check(manifest==dict(schema='join-native-app-1',files=idx['files']))
    for item in manifest['files'].values():
        payload=b''.join(get(cid) for cid in item['chunks'])
        check(len(payload)==item['bytes'] and sha(payload)==item['sha256'])
    root=json.loads(get(pins['cid']))
    check(root['schema']=='join-native-history-1' and 1<=pins['height']<=16)
    data=json.loads(get(root['profile']))
    check(set(data)=={'genesis','chain','policy','pin'})
    for field in ('seals','checkpoints','receipts'):
        check(len(root[field])==pins['height'])
        data[field]=[json.loads(get(cid)) for cid in root[field]]
    return data

def main(folder):
    check(not any(folder.is_relative_to(Path(n).resolve()) for n in ['web','launch']))
    config,profile=prepare(folder,read(folder/'routes.json'))
    check((folder/'commission.json').read_bytes()==encode(config))
    pins=read(folder/'pins.json')
    idx=read('app.json')
    first=None
    for index,origin in enumerate(config['providers']):
        history=retrieve(fetch(origin),idx,pins)
        bind(config,profile,pins,history)
        check(first is None or history==first)
        first=history
        print('Verified copy',index+1,sha(encode(history)))
    with (folder/'public-history.json').open('xb') as out:
        out.write(encode(first))

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())

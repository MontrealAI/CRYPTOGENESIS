"""Offline public-material checks only. Does not deploy, sign, invite or accept a booking."""
import argparse, hashlib, json
from pathlib import Path
from urllib.parse import urlsplit
from base64 import b32encode
import port

SOURCE='e555d866a85fbebf918fcf0761ec62bbf0dba388'
CORE='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd'
def check(test):
    if not test:
        raise ValueError('Commission mismatch')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def rawid(data):
    return 'b'+b32encode(bytes.fromhex('01551220')+hashlib.sha256(data).digest()).decode().lower().rstrip('=')

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()

def read(name):
    return json.loads(Path(name).read_bytes())

def app():
    idx=read('app.json')
    files=idx['files']
    check(files['core.zip']['sha256']==CORE)
    manifest=json.dumps(dict(schema='join-native-app-1',files=files),separators=(',',':')).encode()
    check(rawid(manifest)==idx['root'])
    for name,record in files.items():
        path=Path('web')/name
        check(path.resolve().is_relative_to(Path('web').resolve()))
        data=path.read_bytes()
        check(len(data)==record['bytes'] and sha(data)==record['sha256'])
        check(record['chunks']==[rawid(data[n:n+524288]) for n in range(0,len(data),524288)])
    return dict(app=idx['root'],source=SOURCE,launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2',
                primitive=files['pq.js']['sha256'],dependencies=sha(Path('package-lock.json').read_bytes()),
                bootstrap={f.name:sha(f.read_bytes()) for f in sorted(Path('launch').iterdir()) if f.is_file()})

def prepare(directory,routes):
    # Execute the reviewed, digest-checked browser role adapter against the offline reference.
    build=app()
    ns=vars(port).copy()
    exec(Path('web/field.py').read_text(),ns)
    roster={}
    for name in [*port.SEATS,*ns['WITNESSES'],'sponsor']:
        enrollment=read(Path(directory)/(name+'.json'))
        check(set(enrollment)=={'name','publicPolicy'} and enrollment['name']==name)
        roster[name]=enrollment['publicPolicy']
    profile=ns['commission'](roster)
    check(set(routes)=={'providers','relays','approvers','direct','ice'})
    for group in ('providers','relays'):
        check(len(set(routes[group]))>=2)
        for origin in routes[group]:
            u=urlsplit(origin)
            check(u.scheme=='https' and bool(u.hostname) and not u.username and not u.password
                  and not u.path and not u.query and not u.fragment)
    check(len(routes['approvers'])==2 and len(set(routes['approvers']))==2 and
          set(routes['approvers']).issubset(ns['WITNESSES']))
    check(type(routes['direct']) is bool and len(routes['ice'])<=3)
    check(all(i.startswith('stun:') and '@' not in i and '?' not in i for i in routes['ice']))
    return dict(**build,**routes,roster=roster,profileDigest=port.digest(profile)),profile

def bind(config,profile,pins,record):
    check(set(pins)=={'chain','pin','head','tip','height','copies','ids','requests','cid'})
    check(pins['copies']>=2 and pins['height']==len(record['seals'])>=1)
    check(all(profile[name]==record[name] for name in profile))
    reader=port.Reader(record,pins)
    reader._fresh()
    check(reader.rows[-1]['ids']==pins['ids'])
    manifest=dict(schema='join-native-history-1',profile=rawid(encode(profile)))
    for key in ['seals','checkpoints','receipts']:
        manifest[key]=[rawid(encode(item)) for item in record[key]]
    check(rawid(encode(manifest))==pins['cid'])
    return dict(format='field-1',pins=pins,commission=sha(encode(config)),
                **{key:value for key,value in config.items() if key not in ('approvers','roster')})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--checkpoint',action='store_true')
    d=parser.parse_args()
    folder=d.directory.resolve()
    check(not any(folder.is_relative_to(Path(n).resolve()) for n in ['web','launch']))
    cfg,profile=prepare(folder,read(folder/'routes.json'))
    if d.checkpoint:
        check((folder/'commission.json').read_bytes()==encode(cfg))
        value=bind(cfg,profile,read(folder/'pins.json'),read(folder/'public-history.json'))
        path=folder/'session.json'
    else:
        value=cfg
        path=folder/'commission.json'
    with path.open('xb') as out:
        out.write(encode(value))
    print(path.name,sha(encode(value)))

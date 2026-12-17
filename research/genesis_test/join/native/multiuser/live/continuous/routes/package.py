"""Reproducible private packages, explicit inputs. Never archive a working service tree."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from build import hashes
import json

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
LIVE=BASE.parent


def pack(client, history, out):
    out.mkdir(exist_ok=False)
    evidence=HERE/'evidence'
    if hashes(client)!=json.loads((evidence/'client.json').read_bytes()):
        raise ValueError('Unexpected client')
    if sha256(history.read_bytes()).hexdigest()!='d9702688f872720c384622dfe90e693cb571f016dadf7eaf34b3cc3158587929':
        raise ValueError('Wrong 96-block TEST fixture')

    def files(root,names):
        return {name:(root/name).read_bytes() for name in names.split()}

    # Ship only the three canonical encoding helpers from the lab driver.
    src=(LIVE/'exercise.py').read_text()
    codec='import json, hashlib, base64\n'+src[src.index('def raw('):src.index('PILOT=')]
    common=files(BASE,'archive_replay.py proof_mirror.py gateway.py')
    common['exercise.py']=codec.encode()
    node=common|files(HERE,'node.py directory.py')
    proofs={'evidence/'+k:v for k,v in files(evidence,'room7.json room7.json.xz').items()}
    mirror=common|proofs|files(HERE,'accounting.py')|files(client,'core.zip')|files(HERE.parents[3]/'web','port.py')
    mirror['JOIN-1-96-TEST.tar.xz']=history.read_bytes()
    mirror['pin_history.mjs']=(BASE/'pin_history.mjs').read_bytes()
    site=node|proofs|files(HERE,'preview.py')
    for name in hashes(client):
        site['client/'+name]=(client/name).read_bytes()

    def sums(table):
        return ''.join(sha256(table[k]).hexdigest()+'  '+k+'\n' for k in sorted(table)).encode()

    for role,table in [('Website',site),('Gateway-Node',node),('Proof-Mirror',mirror)]:
        table['START-HERE.md']=(HERE/'README.md').read_bytes()
        table['SHA256SUMS']=sums(table)
        with ZipFile(out/('SOVEREIGN-TEST-'+role+'-r1.zip'),'x') as z:
            for name,body in sorted(table.items()):
                z.writestr(ZipInfo(name,date_time=(2026,12,16,0,0,0)),body,compress_type=ZIP_DEFLATED,compresslevel=6)
    (out/'SHA256SUMS.txt').write_bytes(sums({f.name:f.read_bytes() for f in out.glob('*.zip')}))


if __name__=='__main__':
    pack(*map(Path,sys.argv[1:]))

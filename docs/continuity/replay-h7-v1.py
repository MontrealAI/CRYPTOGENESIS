"""Pinned historical TEST replay. Run under the separately checked, installed NODE r2."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
import sys


def checked(path, size, digest):
    with path.open('rb') as stream:
        data = stream.read(size+1)
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise SystemExit('Could not verify / Vérification impossible · ' + path.name)
    return data


def replay(node, proof, anchor):
    first = checked(anchor, 55537, '89ef04df7478db6be467184225c595a666880a8887a625aa695e1a0cd3630066')
    data = checked(proof, 4813899, '464c929f59d206f8088e0bb8ecc79d603b9618734180b1e9d860c4bbc5775e14')
    manifest = checked(node/'KIT.sha256', 3567, 'acff88bc8d2c8e76eafe4e4be6c94b25fbe22938cf365c6d5c78d57ca23c4160')
    for row in manifest.decode().splitlines():
        pin, name = row.split('  ', 1)
        if sha256((node/name).read_bytes()).hexdigest() != pin:
            raise SystemExit('NODE r2 mismatch / Empreinte incorrecte')
    with TemporaryDirectory() as directory, ZipFile(BytesIO(data)) as archive:
        root = Path(directory)
        for name in archive.namelist():
            if Path(name).name != name or not name.endswith(('.json', '.jsonl')) or name == '1.json':
                raise SystemExit('Unexpected member / Fichier inattendu')
            (root/name).write_bytes(archive.read(name))
        (root/'1.json').write_bytes(first+b'\n')
        run_archive(node, root)


def run_archive(node, root):
    from contextlib import closing
    import os
    sys.path.insert(0,str(node))
    from engine import Node, connect, data, read, keyless, sha, require, codec
    from cryptogenesis import archive
    from qualification.unified_network import StandardCrypto
    os.umask(0o077)
    keyless()
    pins=read(root/'pins.json')
    identity=dict(profile=read(root/'profile.json'),pin=pins['profile'],first=pins['first'],origin=pins['head'],archive=True)
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'observer.sqlite'
        with closing(connect(path,True)) as db:
            n=Node(db,identity,pins['before'])
            n.sync(root,expected=pins['head'])
            floor=n.floor()
        with closing(connect(path)) as db:
            n=Node.load(db)
            require(n.floor()==floor and n.chain.height==7 and n.chain.chain_id==pins['chain'],'cold checkpoint')
            require(sha(data(root/'history.jsonl',64*1024**2))==pins['history'],'ledger bytes')
            replay=archive.verify_archive(root/'history.jsonl',expected_chain_id=pins['chain'],
                                          expected_tip=n.chain.tip,crypto=StandardCrypto())
            require(replay.state_commitment()==n.chain.state_commitment(),'archive and round replay')
            votes={}
            bodies={}
            for h in range(1,8):
                seal=read(root/f'seal-{h}.json')
                block=seal['native_block']
                pre,cert=set(seal['precommits']['signatures']),set(block['certificate'])
                votes[h]=pre & cert
                if h>5:
                    require('seat-d' not in pre|cert,'retired vote')
                tx,=block['body']['transactions']
                bodies[h]=tx['body']
            for label,h in zip(('before','change','after'),(4,5,6)):
                tx=pins[label]
                require(n.seen[tx]==h and n.receipt(tx)==data(root/(label+'.json')),'receipt')
                print('h',h,label,tx,sha(n.receipt(tx)))
            require(len(n.seen)==7 and 'seat-d' in votes[4] & votes[5] and 'seat-e' in votes[6],'seat duties')
            require(pins['returning'] in votes[1] & votes[7] and pins['returning'] not in votes[2] | votes[3],'return')
            require(n.report()['retired']==['seat-d'] and n.report()['eligible']==['seat-a','seat-b','seat-c','seat-e'],'roster')
            for h in (2,3):
                body=bodies[h]
                require(body['kind']=='sponsor_account' and body['actor']=='sponsor'
                        and body['payload']['amount']==100 and body['payload']['fee']==14,'grant')
            a,b=[bodies[h]['payload']['account'] for h in (2,3)]
            require(a!=b and bodies[4]['actor']==a and bodies[4]['payload']==dict(to=b,amount=7,fee=9)
                    and bodies[6]['actor']==b and bodies[6]['payload']==dict(to=a,amount=3,fee=9),'round trip')
            require(bodies[5]['kind']=='replace_validator' and bodies[5]['payload']['incoming']=='seat-e'
                    and bodies[5]['payload']['outgoing']=='seat-d','change')
            balances={k:v['balance'] for k,v in n.chain.state['accounts'].items()}
            require(balances=={a:87,b:95,'fees':64,'sponsor':9752,'recipient':2},'settlement')
            print('Chain / Chaîne',n.chain.chain_id)
            print('Checkpoint / Point de contrôle',n.report()['checkpoint'])
            print('Block / Bloc',n.chain.tip)
            print('Root / Racine',n.chain.state_commitment())
            print('Local only. No evidence of separate operators. / Essai local, sans preuve d’exploitation indépendante.')
            print('VERIFIED ARCHIVE / ARCHIVE VÉRIFIÉE · 7 blocks · 87 + 95 + 64 + 9752 + 2 = 10000 TEST')


if __name__ == '__main__':
    replay(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))

"""Verify a pinned TEST-only hybrid exercise. Use the separately obtained NODE r3 and trusted pins."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import argparse
import os
import sys

KIT = 'ccdf5278f5883630066cd78f77df48b84c8240d9caea5fe4c573baab74607c10'
FILES = {'after.json','before.json','change.json','events.json','pins.json','profile.json',
         'head.json','history.jsonl','payment-h4.jsonl','payment-h7.jsonl',
         *(f'{i}.json' for i in range(1,8)),*(f'seal-{i}.json' for i in range(1,8))}


def pinned(path,expected):
    with path.open('rb') as stream:
        raw=stream.read(16*1024**2+1)
    if len(raw)>16*1024**2 or sha256(raw).hexdigest()!=expected:
        raise ValueError('unexpected length or digest')
    return raw


def verify(node,root,first):
    for line in pinned(node/'KIT.sha256',KIT).decode().splitlines():
        digest,name=line.split('  ')
        pinned(node/name,digest)
    sys.path.insert(0,str(node))
    from engine import Node, connect, data, read, keyless, sha, require, codec
    from cryptogenesis import archive
    from qualification.unified_network import StandardCrypto
    keyless()
    pins=read(root/'pins.json')
    require(pins['first']==sha(codec.canonical(read(root/'1.json')))==first,'wrong first checkpoint')
    identity=dict(profile=read(root/'profile.json'),pin=pins['profile'],first=first,origin=pins['head'],archive=True)
    for h in (4,7):
        raw=(root/f'payment-h{h}.jsonl').read_bytes()
        body=b'\n'.join([data(root/'before.json'),codec.canonical(read(root/f'{h}.json')),
                          *data(root/'history.jsonl',64*1024**2).splitlines()[1:h+1]])+b'\n'
        header=dict(anchor=first,chain=pins['chain'],format='sovereign.test.payment.v1',
                    verifier='payment-v1',height=4,id=pins['before'],receipt=sha(data(root/'before.json')),
                    sha256=sha(body),through=h)
        require(raw==codec.canonical(header)+b'\n'+body,'wallet copy differs from ledger')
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


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('node',type=Path)
    parser.add_argument('bundle',type=Path)
    parser.add_argument('sha256')
    parser.add_argument('first')
    args=parser.parse_args()
    raw=pinned(args.bundle,args.sha256)
    with TemporaryDirectory() as tmp, ZipFile(BytesIO(raw)) as z:
        if (len(z.namelist())!=len(FILES) or set(z.namelist())!=FILES or
                sum(member.file_size for member in z.infolist())>16*1024**2):
            raise ValueError('unexpected proof contents')
        for name in FILES:
            (Path(tmp)/name).write_bytes(z.read(name))
        verify(args.node.resolve(strict=True),Path(tmp),args.first)


if __name__=='__main__':
    main()

"""Verify a pinned TEST-only hybrid exercise. Use the separately obtained NODE r6 (r7 for --guided) and trusted pins."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import argparse
import json
import os
import sys

KIT = '0d260de1bf24a5f5ee51cf21980ea3f982fc389abe33560bcdd6005ddf0f23c4'
GUIDED_KIT = '04d19a7509f64e3b74ae2b9837205ee0d3d3afabd4363c6611e22ad1c6b5a7d5'
FILES = {'after.json','before.json','change.json','events.json','pins.json','profile.json',
         'head.json','history.jsonl','payment-h4.jsonl','payment-h7.jsonl',
         *(f'{i}.json' for i in range(1,8)),*(f'seal-{i}.json' for i in range(1,8))}


def pinned(path,expected):
    with path.open('rb') as stream:
        raw=stream.read(16*1024**2+1)
    if len(raw)>16*1024**2 or sha256(raw).hexdigest()!=expected:
        raise ValueError('unexpected length or digest')
    return raw


def verify(node,root,first,*,guided=False):
    kit=GUIDED_KIT if guided else KIT
    for line in pinned(node/'KIT.sha256',kit).decode().splitlines():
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
                if 4<=h<=6:
                    require(pins['returning'] not in pre|cert,'absent seat voted')
                tx,=block['body']['transactions']
                bodies[h]=tx['body']
            receipts={}
            for label,h in zip(('before','change','after'),(4,5,6)):
                tx=pins[label]
                require(n.seen[tx]==h and n.receipt(tx)==data(root/(label+'.json')),'receipt')
                receipts[label]=dict(height=h,transaction=tx,receipt_sha256=sha(n.receipt(tx)))
            require(len(n.seen)==7 and 'seat-d' in votes[4] & votes[5] and 'seat-e' in votes[6],'seat duties')
            require(pins['returning'] in votes[1] & votes[7] and pins['returning'] not in votes[4] | votes[5] | votes[6] and pins['duty_heights']==[1,4,7],'return')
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
            for h,nonce in ((1,0),(7,3)):
                require(bodies[h]['actor']=='sponsor' and bodies[h]['kind']=='transfer'
                        and bodies[h]['nonce']==nonce and bodies[h]['payload']==dict(to='recipient',amount=1,fee=9),'bookends')
            balances={k:v['balance'] for k,v in n.chain.state['accounts'].items()}
            require(balances=={a:87,b:95,'fees':64,'sponsor':9752,'recipient':2},'settlement')
            require(pins['outgoing']=='seat-d' and pins['incoming']=='seat-e','roster labels')
            nonces={k:v['nonce'] for k,v in n.chain.state['accounts'].items()}
            require(nonces=={a:1,b:1,'fees':0,'sponsor':4,'recipient':0},'nonce')
            points={str(h):sha(codec.canonical(read(root/f'{h}.json'))) for h in range(1,8)}
            require(points['7']==n.report()['checkpoint']==pins['head'],'terminal checkpoint')
            seats=['seat-'+c for c in 'abcde']
            duties={seat:[h for h in votes if seat in votes[h]] for seat in seats}
            events=read(root/'events.json')
            require(events['scope']=='one-host TEST','scope')
            notes=events['events']
            for h,signers in votes.items():
                row,=[x for x in notes if x['action']=='certified' and x['height']==h]
                require(row['duties']==sorted(signers) and signers<=set(row['online']),'reported duties')
            for lang in ('en-CA','fr-CA'):
                row,=[x for x in notes if x['action']=='clean join via alternate '+lang]
                require(row['height']==3 and row['checkpoint']==points['3'],'reported join checkpoint')
            ends=[x for x in notes if x['action']=='observer h7, 3 exact inclusions, no signer']
            require(len(ends)==2 and all(x['height']==7 and x['checkpoint']==points['7'] for x in ends),
                    'reported observer endpoint')
            extra={}
            if guided:
                move,=n.report()['handover']
                require(move['authorized']==5 and move['first_vote']==6 and move['transaction']==pins['change']
                        and move['outgoing']=='seat-d' and move['incoming']=='seat-e'
                        and move['policy']==sha(codec.canonical(bodies[5]['payload']['policy'])),
                        'different certified move or policy')
                for label,h in [('fresh standby and guided proof confirmed',4),
                                ('dashboard verified incoming duty after restart',6)]:
                    require([x['height'] for x in notes if x['action']==label]==[h],'missing guided observation')
                extra['handover']=move
            return dict(scope='archived one-host TEST',independent_operation_proven=False,
                        chain=n.chain.chain_id,profile=pins['profile'],checkpoints=points,
                        history_sha256=pins['history'],block=n.chain.tip,state_root=n.chain.state_commitment(),
                        receipts=receipts,precommit_and_certificate=duties,returning=pins['returning'],
                        balances=dict(wallet_a=87,wallet_b=95,fees=64,sponsor=9752,recipient=2),
                        nonces=dict(wallet_a=1,wallet_b=1,fees=0,sponsor=4,recipient=0),
                        events_sha256=sha(data(root/'events.json')),kit_manifest_sha256=kit,**extra)


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guided',action='store_true')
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
        result=verify(args.node.resolve(strict=True),Path(tmp),args.first,guided=args.guided)
        result['bundle_sha256']=args.sha256
        print(json.dumps(result,indent=2,sort_keys=True))


if __name__=='__main__':
    main()

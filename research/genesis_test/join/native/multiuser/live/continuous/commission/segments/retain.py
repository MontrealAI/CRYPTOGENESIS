"""Private signer-free historical archive commands, no sockets or mutable chain state."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from proof_mirror import local
from segments import opened, pages, key, require


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('store',type=Path,help='Absolute private directory')
    parser.add_argument('budget',type=int,help='Maximum SQLite main file bytes')
    parser.add_argument('anchor',type=Path,help='Trusted JSON with pins and target root')
    parser.add_argument('digest',help='Independent SHA-256 for anchor')
    parser.add_argument('--floor',nargs=2,metavar=('HEIGHT','CID'),help='Last external checkpoint')
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--import-flat',type=Path,help='Read existing public block directory')
    action.add_argument('--audit',action='store_true')
    action.add_argument('--transaction',help='Find a historical receipt by transaction ID')
    action.add_argument('--object',help='Retrieve a verified raw object to stdout')
    action.add_argument('--manifest',nargs=2,metavar=('HEIGHT','CID'),help='Retrieve historical root to stdout')
    a = parser.parse_args()
    with a.anchor.open('rb') as f:
        b = f.read(65537)
    require(len(b)<=65536 and hashlib.sha256(b).hexdigest()==a.digest,'Anchor pin')
    anchor = json.loads(b)
    target = key(anchor['root'])
    floor = (int(a.floor[0]),key(a.floor[1])) if a.floor else None
    require(floor or a.import_flat, 'External floor required on re-open')
    with opened(a.store,anchor['pins'],a.budget,floor) as s:
        if a.import_flat:
            read = lambda k: local(a.import_flat,k)
            block = read(target)
            m = json.loads(block)
            n = len(m['seals'])
            require(n >= s.verified, 'Target predates current archive')
            if s.verified:
                from proof_mirror import prefix, cid
                s.confirm(s.verified,cid(prefix(m,s.verified)))
            if n > s.verified:
                for page in pages(block,target,s.verified):
                    last = s.verified + len(json.loads(page)['triples'])
                    s.append(page,read,(n,target) if last==n else None)
        s.confirm(s.verified,target)
        if a.transaction:
            from receipt import receipt
            print(json.dumps(receipt(s,a.transaction)))
            return
        if a.object:
            sys.stdout.buffer.write(s.get(a.object))
        elif a.manifest:
            for chunk in s.historical(int(a.manifest[0]),a.manifest[1]):
                sys.stdout.buffer.write(chunk)
        else:
            print(json.dumps(dict(scope='Historical TEST only',height=s.verified,root=target,
                    tip=s.node.chain.tip,objects_fetched=s.fetched,moves=s.node.moves)))


if __name__ == '__main__':
    main()

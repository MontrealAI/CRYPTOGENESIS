"""Offline review of two externally authorized TEST packages. Never runs either."""
import json,sys,time
from pathlib import Path
from operator_service import LIGHT, CONSTITUTIONAL, check, verify, sha, digest

def identities(raw, expected):
    check(sha(raw)==expected)
    obj=json.loads(raw)
    check(set(obj)=={'validator','witness','sponsor','governor'})
    seen=set()
    for group in obj.values():
        check(isinstance(group,list) and group)
        for key in group:
            check(digest(key) and key not in seen)
            seen.add(key)
    return seen

def review(root,pins):
    manifests=[]
    sets=[]
    for network,pin in zip((LIGHT,CONSTITUTIONAL),pins,strict=True):
        r=root/network/'release'
        m=verify((r/'manifest.json').read_bytes(),pin,network,r/'runner',time.time())
        manifests.append(m)
        sets.append(identities((r/'identities.json').read_bytes(),m['authority']))
    a,b=manifests
    check(a['peer_authority']==b['authority'] and b['peer_authority']==a['authority'])
    check(sets[0].isdisjoint(sets[1]))

if __name__=='__main__':
    review(Path('runtime'),sys.argv[1:])
    print('TEST | package hashes and declared signer separation only')

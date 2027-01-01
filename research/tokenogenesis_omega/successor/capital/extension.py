"""New, explicitly favorable collection and price stress with no policy changes."""
from market import seed,markets,physical,RULES,HERE
import hashlib,json

def profiles():
    s=hashlib.sha256(seed().encode()+(HERE/'extension.md').read_bytes()).hexdigest()
    for path in markets(s):
        for r in path['tape']:
            r['lag']=1
            r['customer']+=r['price']
            r['price']*=2
            r['royalty']=r['price']//10
        yield path

def run():
    out=[]
    for path in profiles():
        plans={p:physical(path,p,True) for p in RULES}
        cap,mask=max((physical(path,m)['net'],-m) for m in range(256))
        plans['oracle']=physical(path,-mask,True)
        assert cap>=max(r['net'] for r in plans.values())
        out.append({**path,'bestMask':-mask,'outcomes':plans})
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError("enable assertions")
    print(json.dumps(run(),separators=(',',':')))

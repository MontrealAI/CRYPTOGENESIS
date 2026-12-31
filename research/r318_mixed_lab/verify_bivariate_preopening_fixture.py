"""Detached independent OpenSSL CLI attestation and row commitment check."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,itertools,sys
from verify_native_round import verify_bundle,need,wire
P=2**521-1
DOMAIN=b'R318/research/bivariate-consistency/1\0'
def digest(k,ctx,parts):return hashlib.sha256(DOMAIN+k+b'\0'+wire([ctx,parts])).hexdigest()
def h(x):return f'{x:0132x}'
def main(path):
    raw=path.read_bytes();data=json.loads(raw);need(raw==wire(data),'exact canonical fixture')
    need(data['schema']=='bivariate-preopening-disposable-fixture/1' and len(data['cases'])==16,'fixture scope')
    public=data['public'];count=0;pairs=0
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        for case in data['cases']:
            f=case['frozen'];ctx=f['ctx'];names=f['qualified'];packets=f['packets'];rows={}
            need(len(names)==3 and len(set(names))==3 and set(names)==set(packets)==set(case['openings']),'exact clique')
            for n in names:
                p=packets[n];b=p['body'];need(b['holder']==n and b['ctx']==ctx,'context signature')
                count+=verify_bundle({'keys':public[n],'threshold':2},p['signatures'],DOMAIN+b'attestation\0'+wire(b),d)
                rr=case['openings'][n];r=tuple(int(x,16)for x in rr);need(len(r)==2 and all(0<=x<P for x in r) and list(map(h,r))==rr,'row range')
                need(digest(b'row',ctx,[n,rr])==b['row_sha256'],'row commitment')
                for m in set(names)-{n}:
                    x=(r[0]+r[1]*int(m[-1]))%P
                    need(digest(b'edge',ctx,[*sorted((n,m)),h(x)])==b['edges'][m] and b['edges'][m]==packets[m]['body']['edges'][n],'mutual preopening edge')
                rows[n]=r
            for n,m in itertools.combinations(names,2):
                i,j=int(n[-1]),int(m[-1]);u,v=rows[n];w,z=rows[m]
                a=(w-u)*pow(j-i,-1,P)%P;b=(z-v)*pow(j-i,-1,P)%P
                secret=(u-a*i)%P
                need(v==(a+b*i)%P and z==(a+b*j)%P,'symmetry')
                need(digest(b'contribution',ctx,h(secret))==case['expected'],'exact contribution')
                pairs+=1
    print(json.dumps(dict(scope='independent retained synthetic dual-PQ signed attestation fixture; no private transport, secure dealer protocol or certified agreement',fixture_sha256=hashlib.sha256(raw).hexdigest(),qualified_sets=16,valid_native_signature_components=count,altered_signature_components_refused=count,independent_pair_reconstructions=pairs,private_keys_present=False),indent=2))
if __name__=='__main__':main(Path(sys.argv[1]))

"""Consume a separately pinned, signed archive with a clean reader. No wallet key or provider."""
from pathlib import Path
import sys,hashlib,shutil,tempfile,subprocess,json
def require(ok,why):
    if not ok:raise ValueError(why)
def read(app,records,expected):
    # app is a trusted local rebuild, never load executable code from purchased records.
    sys.path.insert(0,str(app))
    from engine import ID,read,Chain,crypto,digest,canonical
    from capability import execute,validate,offer
    names=['opening','states','intent','negative','contention']+['%02d'%n for n in range(1,31)]
    raw={k+'.json':hashlib.sha256((records/(k+'.json')).read_bytes()).hexdigest() for k in names}
    require(hashlib.sha256(canonical(raw)).hexdigest()==expected,'independent evidence pin required')
    opening=read(records/'opening.json')
    states=read(records/'states.json')
    l=Chain(opening,crypto());grants={};packages={}
    for i in range(1,31):
        frame=read(records/('%02d.json'%i));l.commit(frame)
        require(states[i]==dict(origin=l.chain_id,height=i,candidate=ID,root=l.state_commitment(),tip=l.tip),'head')
        body=frame['body']['transactions'][0]['body'];p=body['payload']
        a=body.get('action');ref=p.get('ref')
        if a=='reserve':
            require(p['grant']==offer(ref),'not the signed offer')
            grants[ref]=p
        if a=='earn':
            validate(grants[ref]['grant'],p['recovery'],p['source'],p['prefix'])
            packages[ref]=p['recovery']
    claims=l.state['potential']['claims']
    def use(r,holder,materials,holder_proven,through):
        require(through==l.tip and holder_proven and holder=='Buyer','holder or current checkpoint')
        c=claims[r]
        require(c['status']=='paid' and c['terms']==digest('order',grants[r]) and not c['blocked'],'claim')
        grant=grants[r]['grant']
        require(grant['holder']==holder and grant['ref']==r and r in materials,'receipt alone')
        pack=materials[r]
        require(hashlib.sha256(canonical(pack)).hexdigest()==grant['material'],'wrong release')
        return pack
    require(set(grants)==set(packages)==set(claims)=={'SEC','ECO','RISK','TR','AB'},'portfolio')
    denied=0
    for r in packages:
        for who,p,ok,tip in [('Buyer',{},True,l.tip),('Supplier',packages,True,l.tip),('Buyer',packages,False,l.tip),
          ('Buyer',packages,True,states[4]['tip']),('Buyer',{r:dict(packages[r],licence='withdrawn')},True,l.tip)]:
            try:use(r,who,p,ok,tip)
            except ValueError:denied+=1
            else:raise ValueError('unverified grant')
        pack=use(r,'Buyer',packages,True,l.tip)
        for n in range(41):
            xs=[(j*j-3*n)%19-9 for j in range(n)]
            out,back=execute(pack,xs)
            require(out==[sum(xs[:j+1]) for j in range(n)] and back==xs,'reexecution')
    require(denied==25 and l.state['accounts']['Owner']['balance']==52200000*10**9,'controls')
    print('5 paid TEST grants / 205 fresh inputs / 25 refusals / simulated same holder only')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    read(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3])

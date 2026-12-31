"""Research-only pre-opening consistency component, NOT VSS/PVSS or a beacon.
Classical symmetric bivariate degree-1 algebra, native dual-PQ attestations.
Private row delivery and reliable certified agreement on the frozen set are
assumptions, not implemented by this component. No production policy change.
"""
import itertools,json,hashlib,secrets
from collections import Counter,defaultdict
from copy import deepcopy
from cryptogenesis import codec,crypto,wallet,ledger as L
from encrypted_escrow_transport import flip

P=(1<<521)-1
ROLES=('holder1','holder2','holder3','holder4')
INDEX={r:i for i,r in enumerate(ROLES,1)}
DOMAIN=b'R318/research/bivariate-consistency/1\0'
def need(v,msg):
    if not v:raise ValueError(msg)
def val(row,x,p):return (row[0]+row[1]*x)%p
def coeff_rows(s,a,b,p):
    return {i:((s+a*i)%p,(a+b*i)%p) for i in range(1,5)}
def recover_plain(ia,ra,ib,rb,p):
    need(ia!=ib,'distinct rows')
    need(val(ra,ib,p)==val(rb,ia,p),'inconsistent pair')
    return ((ib*ra[0]-ia*rb[0])*pow(ib-ia,-1,p))%p
def compatible(rows,clique,p):
    return all(val(rows[i],j,p)==val(rows[j],i,p) for i,j in itertools.combinations(clique,2))
def exhaustive():
    p=5;possible=tuple(itertools.product(range(p),repeat=2));cliques=list(itertools.combinations(range(1,5),3))
    count=Counter();secret_cases=0
    for t in itertools.product(possible,repeat=4):
        rows=dict(enumerate(t,1));valid=[]
        for clique in cliques:
            if compatible(rows,clique,p):
                secrets_set={recover_plain(i,rows[i],j,rows[j],p)for i,j in itertools.combinations(clique,2)}
                need(len(secrets_set)==1,'clique secret divergence')
                valid.append(next(iter(secrets_set)));secret_cases+=3
        need(len(set(valid))<=1,'overlapping clique ambiguity')
        count[len(valid)]+=1
    privacy={}
    for i in range(1,5):
        hist=defaultdict(Counter)
        for s,a,b in itertools.product(range(p),repeat=3):
            hist[coeff_rows(s,a,b,p)[i]][s]+=1
        need(len(hist)==25 and all(x==Counter({s:1 for s in range(p)})for x in hist.values()),'ideal one-row privacy')
        privacy[str(i)]=len(hist)
    return dict(field=p,all_assignments=sum(count.values()),cliques_checked=sum(count.values())*len(cliques),qualified_clique_count_histogram=dict(sorted(count.items())),pair_reconstructions_checked=secret_cases,one_row_observations_each=privacy,ideal_algebra_only=True)

def hexval(x):
    need(type(x)is int and 0<=x<P,'field element')
    return f'{x:0132x}'
def fromhex(s):
    need(type(s)is str and len(s)==132 and all(x in '0123456789abcdef' for x in s),'field encoding')
    x=int(s,16);need(x<P,'field range');return x
def digest(kind,ctx,parts):
    return hashlib.sha256(DOMAIN+kind+b'\0'+codec.canonical([ctx,parts])).hexdigest()
def rowpin(ctx,holder,row):return digest(b'row',ctx,[holder,[hexval(x) for x in row]])
def edgepin(ctx,a,b,x):return digest(b'edge',ctx,[*sorted((a,b)),hexval(x)])
def msg(body):return DOMAIN+b'attestation\0'+codec.canonical(body)
def statement(c,keys,ctx,holder,row,qualified):
    body=dict(ctx=ctx,holder=holder,row_sha256=rowpin(ctx,holder,row),edges={n:edgepin(ctx,holder,n,val(row,INDEX[n],P))for n in qualified if n!=holder})
    return dict(body=body,signatures=wallet.sign_message(c,keys,msg(body)))
def check_sig(c,pol,packet):
    need(set(packet)=={'body','signatures'} and set(pol)==set(packet['signatures'])==set(L.PQ_ONLY_ALGORITHMS),'signature suites')
    need(all(c.verify(a,pol[a],packet['signatures'][a],msg(packet['body'])) for a in pol),'bad attestation signature')
def freeze(c,public,ctx,qualified,packets):
    need(type(qualified)is list and qualified==sorted(set(qualified)) and len(qualified)==3 and set(qualified)<=set(ROLES),'qualified clique')
    need(set(packets)==set(qualified),'missing holder')
    for holder in qualified:
        b=packets[holder]['body'];check_sig(c,public[holder],packets[holder])
        need(set(b)=={'ctx','holder','row_sha256','edges'} and b['ctx']==ctx and b['holder']==holder and set(b['edges'])==set(qualified)-{holder},'bound clique/context')
        for v in [b['row_sha256'],*b['edges'].values()]:
            need(type(v)is str and len(v)==64 and all(x in '0123456789abcdef' for x in v),'commitment shape')
    for a,b in itertools.combinations(qualified,2):
        need(packets[a]['body']['edges'][b]==packets[b]['body']['edges'][a],'unconfirmed mutual edge')
    return dict(ctx=ctx,qualified=qualified,packets=packets)
def recover(c,public,frozen,openings):
    f=freeze(c,public,frozen['ctx'],frozen['qualified'],frozen['packets']);ctx=f['ctx']
    need(type(openings)is dict and 2<=len(openings)<=3 and set(openings)<=set(f['qualified']),'two frozen distinct holders')
    parsed={}
    for n,r in openings.items():
        need(type(r)is list and len(r)==2,'row shape')
        row=tuple(fromhex(x)for x in r);b=f['packets'][n]['body']
        need(rowpin(ctx,n,row)==b['row_sha256'],'row changed')
        for peer in f['qualified']:
            if peer!=n:need(edgepin(ctx,n,peer,val(row,INDEX[peer],P))==b['edges'][peer],'opened row violates confirmed edge')
        parsed[n]=row
    s={recover_plain(INDEX[a],parsed[a],INDEX[b],parsed[b],P) for a,b in itertools.combinations(sorted(parsed),2)}
    need(len(s)==1,'incompatible recovered secrets')
    return digest(b'contribution',ctx,hexval(next(iter(s))))
def main():
    algebra=exhaustive()
    c=crypto.OpenSSLCrypto();keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS)for n in ROLES}
    public={n:{a:k.public_key for a,k in ks.items()}for n,ks in keys.items()}
    refusals=[];verified=0;recovered=0;trials=[]
    def reject(label,fn):
        try:fn()
        except ValueError:refusals.append(label)
        else:raise AssertionError(label)
    for ep in range(1,5):
        ctx=dict(chain=secrets.token_hex(32),parent=secrets.token_hex(32),epoch=ep,dealer='synthetic-contributor')
        s,a,b=[secrets.randbelow(P)for _ in range(3)]
        rr=coeff_rows(s,a,b,P);rows={n:rr[INDEX[n]]for n in ROLES}
        for omit in ROLES:
            qualified=sorted(set(ROLES)-{omit});p={n:statement(c,keys[n],ctx,n,rows[n],qualified)for n in qualified}
            f=freeze(c,public,ctx,qualified,p);verified+=6
            for n,packet in p.items():
                for alg in packet['signatures']:
                    q=deepcopy(p);q[n]['signatures'][alg]=flip(q[n]['signatures'][alg])
                    reject('one-bit attestation signature',lambda:freeze(c,public,ctx,qualified,q))
            for pair in itertools.combinations(qualified,2):
                opened={n:[hexval(x)for x in rows[n]]for n in pair}
                need(recover(c,public,f,opened)==digest(b'contribution',ctx,hexval(s)),'correct original contribution');recovered+=1
            n=qualified[0];j=qualified[1];opened={h:[hexval(x)for x in rows[h]]for h in (n,j)}
            bad=deepcopy(opened);bad[n][0]=hexval((rows[n][0]+1)%P)
            reject('altered committed row',lambda:recover(c,public,f,bad))
            reject('one opening',lambda:recover(c,public,f,{n:opened[n]}))
            reject('stale certified context',lambda:freeze(c,public,dict(ctx,epoch=ep+1),qualified,p))
            bad=deepcopy(p);bad[n]['body']['edges'][j]='0'*64;bad[n]['signatures']=wallet.sign_message(c,keys[n],msg(bad[n]['body']))
            reject('validly signed false mutual edge',lambda:freeze(c,public,ctx,qualified,bad))
            # Faulty dealer gave one holder a different row. Honest statements
            # use only own actual evaluation, hence a contradictory edge refuses.
            badrow=((rows[n][0]+1)%P,rows[n][1]);bad=deepcopy(p);bad[n]=statement(c,keys[n],ctx,n,badrow,qualified)
            reject('dealer inconsistent row before freeze',lambda:freeze(c,public,ctx,qualified,bad))
        trials.append(dict(epoch=ep,qualified_sets=4,pair_openings=12))
    print(json.dumps(dict(scope='finite small-field exhaustive algebra and local dual-PQ attestation component; no private transport or reliable agreement/PVSS/field qualification',algebra=algebra,field_bits=P.bit_length(),actual_full_field_epochs=4,qualified_set_trials=len(trials)*4,original_attestation_components=verified,one_bit_mutations_refused=Counter(refusals)['one-bit attestation signature'],exact_contribution_recoveries=recovered,refusal_count=len(refusals),refusal_classes=dict(Counter(refusals)),no_private_keys_retained=True),indent=2))
if __name__=='__main__':main()

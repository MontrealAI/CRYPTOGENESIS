"""Finite, reproducible experiment. No governing decision or legal effect."""
from binding import BASE, MODULES, L, ROOT, MAIN, canonical, digest, sha, loads, patch

from basis import MODES,screening,authenticate
ATOM=10**9
OPEN=52_200_000*ATOM
CAP={n:v*ATOM for n,v in zip(['FRONTIER','SECURITY','ECOSYSTEM','TREASURY'],[500000000,200000000,150000000,97800000])}
VS=['V1','V2','V3','V4']
RS=['R1','R2','R3','R4']
WS=['W1','W2','W3']
GS=['G1','G2','G3','G4']
OWNERS=['Owner','Supplier','Buyer','Saver','Carrier']
ALTERNATES=['Alternate'+owner for owner in OWNERS]
ROLES=ALTERNATES+['F','B','Operator']+RS+WS+GS
SEAL=ALTERNATES+['F','B','Operator']+RS+WS+VS+OWNERS
KIND='potential-test'
LIMIT=12 # B lapses after block 12 if not retired earlier. Specific scenario, not constitutional timing.
def require(ok, why):
    if not ok: raise L.LedgerError(why)

def front_menu():
    # Independently reconstruct the entire bounded economic universe of fixture.py.
    opts=[dict(id='decline',atoms=0,lower=0,upper=0)]
    for name,gross in [('A',110),('B',120),('AB',325)]:
        for parts in (['cash','bridge','jit'] if len(name)==1 else ['cash_bridge','cash_jit','bridge_jit','jit_jit']):
            funds=parts.split('_'); k=funds.count('jit')
            net=gross-10*funds.count('cash')-137*funds.count('bridge')-[0,114,208][k]
            opts.append(dict(id=name+'_'+parts,atoms=10_000_000*k,lower=net-5,upper=net+5))
    require(canonical(opts)==canonical(loads((ROOT.parent/'base/economics/menu.json').read_bytes())), 'economics fixture mismatch')
    return opts

def menu(ref):
    if ref=='AB': return front_menu()
    # Separate procurement regression cases. These invented scenarios do not supply
    # evidence for real issuance. Fees 0. All-in abstract utility after financing.
    amt={'SEC':4000,'ECO':3000,'TR':2000,'ZERO':100}[ref]
    return [dict(id='decline',atoms=0,lower=0,upper=0),
            dict(id='outside',atoms=0,lower=50,upper=55 if ref!='ZERO' else 66),
            dict(id='verified',atoms=amt,lower=66,upper=72),
            dict(id='larger',atoms=2*amt,lower=66,upper=72)]

PURPOSE={'RISK':'FRONTIER','AB':'FRONTIER','SEC':'SECURITY','ECO':'ECOSYSTEM','TR':'TREASURY','ZERO':'FRONTIER'}
def choose(rows):
    require(rows and len({r['id'] for r in rows})==len(rows),'duplicate or empty menu')
    for r in rows:
        L._object(r,{'id','atoms','lower','upper'})
        L._integer(r['atoms'])
        L._identifier(r['id'])
        require(type(r['lower']) is type(r['upper']) is int and r['lower']<=r['upper'],'bad evidence interval')
    free=[r['upper'] for r in rows if not r['atoms']]
    require(free,'no zero-issuance comparison')
    top=min(rows,key=lambda r:(-r['lower'],r['atoms'],r['id']))
    return top if top['atoms'] and top['lower']>max(free) else None

def terms(ref,mode='common'):
    if ref=='RISK':
        data=screening(mode)
        proof=data['certificate']
        winner=next(x for x in proof['portfolios'] if x['id']==proof['candidate']) if proof['new'] else None
        return dict(ref=ref,purpose='FRONTIER',payee='Supplier',fee=0,priority='exclusive-first',winner=winner,
          publication=data,escrow=1000,payer='Buyer',effect=digest('potential-effect',[ref,'FRONTIER','Supplier']),
          cofunding='external-TEST-points-only-not-native',fulfilment='exact-prefix-and-inverse-with-independent-review',
          timing='reserve-5-to-10-then-earned-under-original-terms-and-current-permission',
          risk='fixed-atoms-only-no-exchange-value',remedy='preserve-all-claims-until-cleared-article10',
          consents='personal-costs-separate-no-related-benefit-no-subdivision',review='rebuild-all-offers')
    rows=menu(ref)
    return dict(ref=ref,purpose=PURPOSE[ref],payee='Supplier',fee=0,priority='fully-covered',
                winner=choose(rows),menu=rows,cofunding='external-fixture-'+ref,
                escrow={'ECO':50,'TR':1000}.get(ref,0),payer='Buyer',
                fulfilment='exact-prefix-and-inverse-with-independent-review',
                timing='after-certified-earn-and-current-permission',
                risk='fixed-atoms-only-no-price-guarantee-fixture-external-costs-funded',
                remedy='preserve-priority-article10-review-no-unilateral-repricing',
                effect=digest('potential-effect',[ref,PURPOSE[ref],'Supplier']),
                consents='no-related-benefit-no-subdivision',review='independent-fixture')
def delivery(ref):
    # Proof of a specified small computation only. No inference about market value.
    n={'RISK':40,'AB':64,'SEC':32,'ECO':24,'TR':16}[ref]
    seq=[(i*i+7*i+ord(ref[0]))%101 for i in range(1,n+1)]
    values=[]; s=0
    for x in seq:
        s+=x; values.append(s)
    require(values==[sum(seq[:i]) for i in range(1,n+1)],'incorrect output')
    dif=[a-b for a,b in zip(values,[0]+values)]
    require(dif==seq,'component B mismatch')
    return dict(ref=ref,source=seq,prefix=values,differences=dif,external='receipt-fixture-'+ref)
def measure(ref):
    require(ref=='AB','unapproved progress index')
    n=len(delivery(ref)['source'])
    # Every sum starts at zero. Both compute the same prefix vector. Only addition
    # count of component A is scored, no proxy for wall-clock cost or social progress.
    before=sum(range(1,n+1)); after=n
    p=0
    while after*(2**(p+1))<=before:p+=1
    return dict(ref=ref,base=before,new=after,doublings=p,proof=digest('benchmark',delivery(ref)))
def profile(mode='common'):
    proposal=sha((ROOT.parent/'base/constitution/changes.json').read_bytes())
    require(proposal=='d14aac0d63b1e433f9ec092c896ceff8cc8c532ef7ede26dac8b35bb29b004e9','wrong proposal')
    return dict(proposal=proposal,main=MAIN, runtime=sha(patch),source={f:sha((ROOT/f).read_bytes()) for f in ['binding.py','terms.py','potential.py','basis.py','book.json']},
      files={f.name:sha(f.read_bytes()) for f in [BASE/(n+".py") for n in MODULES]},
      constitution='90d89e80ad491b6187f3673e13294197a3da658ffddf02b3bf635e1c24bdecaa',
      name='POTENTIAL-UNADOPTED-TEST-ONLY-v2',market=mode,units='TEST',places=9,opening=OPEN,caps=CAP,
      recovery={n:'Alternate'+n for n in OWNERS},activatedGovernors=[],candidates=GS,reviewers=RS,witnesses=WS,Bthrough=LIMIT,
      rule='Exact advance order. Three of four reviewers. All co-funding simulated. No new authority.',
      eligible={ref:terms(ref,mode) for ref in PURPOSE})
def genesis(public):
    return L.make_genesis({r:dict(balance=OPEN if r=='Owner' else 0,policy=public[r]) for r in OWNERS},
      {r:public[r] for r in VS},'POTENTIAL / isolated valueless TEST',survivor_only_retirement=True,
      pq_only=True,native_fees=dict(collector='Carrier',transfer=1,registration=0),native_asset=dict(symbol='TEST',decimals=9))
def instrument(public,mode='common'):
    return dict(terms=profile(mode),genesis=genesis(public),roles={r:public[r] for r in ROLES})
def message(domain,body):
    return b'POTENTIAL/isolated-test/v2/'+domain.encode('ascii')+b'\0'+canonical(body)

"""Read-only check for F0/F2 and H5/H6. Python 3.10+, standard library.
python3 -IB five.py [framing-directory] [living-directory]
No network, signing, consensus or untrusted code execution.
"""
import csv, gzip, hashlib, io, json, sys
from pathlib import Path
here=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
living=Path(sys.argv[2]) if len(sys.argv)>2 else here.parent/'living'
paths={
 'F0':(living,'v1','b1f752df542aeb00679ae378be7cb8937a6ed25ad8568948095bebd8ccf61ba4'),
 'F2':(living,'measured','db83dc2cd1aab8878bf39cc748967a785e6cf6552e97a1704f90390834ec7723'),
 'H5':(here,'framed','40a5619c92f72d8e3f0957f3b840bf56e6d631d3ac9ec0c1b551e8330045a258'),
 'H6':(here,'single','1f114ab06df31e6b154d934beb71eb82e80637d50406e1eb6eb22a12dfe48044')}
def require(test,label):
    if not test:raise ValueError(label)
def sha(data):return hashlib.sha256(data).hexdigest()
def path(folder,file):
    return folder/'data'/file if (folder/'data'/file).exists() else folder/file
def run(tag):
    folder,variant,pin=paths[tag]
    name='fast-'+variant
    stream=gzip.decompress(path(folder,name+'.csv.gz').read_bytes())
    require(sha(stream)==pin,tag+' pinned trace')
    lines=stream.splitlines(keepends=True)
    require(len(lines)==12001 and len(lines[0].split(b','))==146,tag+' dimensions')
    report={'fullSHA256':pin,'centurySHA256':sha(b''.join(lines[:1201]))}
    totals=dict.fromkeys('verified accepted instructions blocks securityUSD capex opex collections net alphaNet stored verifications traffic rejected'.split(),0)
    cash,buyers,escrow,store=10**9,6*10**15,0,0
    active=deployed=idle=0
    last=None
    for t,row in enumerate(csv.DictReader(io.StringIO(stream.decode('utf-8')))):
        def n(k):return int(row[k])
        date=f'{2027+t//12:04d}-{1+t%12:02d}'
        require(row['date']==date and n('t')==t,tag+' clock')
        seats,q=n('n'),n('q')
        special=tag in ('H5','H6') and (seats,q)==(115,77)
        blocked=q>=77 and tag!='F0' and not special
        need=2600*seats+5700+2*n('owners')+14000*n('lanes')+3*((store+10**9-1)//10**9)
        ok=bool(n('safe')) and not blocked and cash>=need and t!=480
        require(n('frameBlocked')==blocked and n('verified')==ok and n('securityNeed')==need
            and n('securityUSD')==need*ok,tag+' coverage '+date)
        size=1 if special and tag=='H6' else 64
        orders=n('onchain')
        tx=(orders+size-1)//size
        blocks=(tx+size-1)//size
        seal=4*2097152+66308 if special else 81724+27239*max(0,q-3)
        checks=4*154+2 if special else 2*(q+2)
        added=128*orders+480*tx+seal*blocks
        store+=added
        require((n('instructions'),n('transactions'),n('blocks'),n('stored'),n('stores'),n('traffic'),n('verifications'))==
            (orders,tx,blocks,added,store,added*(seats+3),orders*2+checks*blocks),tag+' footprint '+date)
        require(n('opening')==cash and n('refund')==escrow,tag+' carry '+date)
        buyers+=escrow-n('attempts')*n('price')
        escrow=(n('attempts')-n('accepted'))*n('price')
        cost=n('attempts')*n('cost')+n('securityUSD')+n('restoreUSD')+n('evidenceUSD')
        net=n('accepted')*n('price')-cost-n('capex')
        keep=net-n('participants')-n('ecosystem')
        cash+=keep
        require((buyers,escrow,cost,net,keep,cash)==tuple(n(k) for k in ('buyers','escrow','opex','net','alphaNet','cash'))
                and min(cash,escrow,buyers)>=0 and n('collections')==n('accepted')*n('price'),tag+' accounts '+date)
        if n('accepted'):
            last=date;active+=1;idle=0
        else:idle+=n('securityUSD')
        deployed+=int(special and ok)
        for k in totals:totals[k]+=n(k)
        if t in (1199,11999):
            key='century' if t==1199 else 'millennium'
            report[key]={**totals,'monthsWithSales':active,'framedServiceMonths':deployed,
                         'lastAcceptance':last,'securityAfterLastSaleUSD':idle,'cash':cash,'refund':escrow}
    if tag in ('H5','H6'):
        meta=json.loads(path(folder,name+'.json').read_bytes())
        require(meta['short']==report['centurySHA256'] and meta['full']==pin,tag+' identities')
        for k in ('century','millennium'):
            for col in ['securityUSD','blocks','instructions','accepted','alphaNet','verifications','stored','traffic','net','cash']:
                require(int(meta[k][col])==report[k][col],tag+' summary '+col)
    return report,lines[:109]
results={};common=None
for tag in paths:
    results[tag],rows=run(tag)
    if common is None:common=rows
    else:require(rows[:108]==common[:108] and rows[108]!=common[108],tag+' first change')
    if tag=='F2':control=rows
    if tag.startswith('H'):require(control[108]!=rows[108],tag+' differs from F2')
comparisons={}
for a,b in [('H5','F2'),('H6','F2'),('H6','H5'),('H5','F0')]:
    comparisons[a+'Minus'+b]={h:{k:v-results[b][h][k] for k,v in results[a][h].items() if type(v)==int}
                           for h in ('century','millennium')}
print(json.dumps({'status':'PASS','source':'a3dbeb06eaab929cb002daea456b0a0f30c2cf45',
   'commonMonths':107,'commonSHA256':sha(b''.join(common[:108])),'firstChange':'2035-12',
   'results':results,'changes':comparisons},indent=2))

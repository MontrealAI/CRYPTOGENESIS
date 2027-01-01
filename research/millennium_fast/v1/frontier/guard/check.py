"""Offline admission boundary. No network, watch, wallet, credential or publishing code."""
import argparse,datetime,hashlib,json,os,re,subprocess,sys,tempfile
from pathlib import Path
from urllib.parse import urlparse

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ENGINE=ROOT/'engine'
ZERO='0'*64
# Only these end-to-end comparisons have an implemented bridge in this release.
UNITS={'computeBps':'compute_per_accepted_service','energyBps':'energy_per_accepted_service',
       'manufacturingBps':'plant_time_per_accepted_service','costBps':'all_variable_USD_per_attempt',
       'demandBps':'funded_orders_per_month','opportunityBps':'eligible_orders_per_month'}
def need(ok,why):
    if not ok:raise ValueError(why)
def pairs(xs):
    need(len(dict(xs))==len(xs),'duplicate field')
    return dict(xs)
def loads(x):
    return json.loads(x,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'nonfinite number'))
def read(p):return loads(Path(p).read_bytes())
def raw(x):return hashlib.sha256(x).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(x):return raw(canonical(x))
def text(s):return isinstance(s,str) and bool(s.strip()) and s==s.strip()
def hex64(s):return isinstance(s,str) and bool(re.fullmatch('[a-f0-9]{64}',s))
def iso(s):
    need(isinstance(s,str) and datetime.date.fromisoformat(s).isoformat()==s,'ISO date required')
    return s
def exact(x,s):need(type(x) is dict and set(x)==set(s.split()),'fields mismatch')
def linked(rows,head):
    need(type(rows) is list and len(rows)>0,'empty history')
    prior=ZERO
    for row in rows:
        need(type(row) is dict and row.get('previous')==prior,'predecessor mismatch')
        prior=digest({k:v for k,v in row.items() if k!='digest'})
        need(prior==row.get('digest'),'record digest mismatch')
    need(prior==head,'wrong anchored head')
def validate_study(c,s,reviewed,record):
    exact(c,'id effective until parameter value evidence')
    exact(s,'source url published observed evidenceDigest parameter unit baseline candidate workload comparator alternative conditions author reproducer reviewer lowerBps upperBps coverageBps quality matched completeCosts independent effective until')
    parameter=c['parameter']
    need(parameter in UNITS and parameter==s['parameter'] and s['unit']==UNITS[parameter],'wrong direct measurement')
    ids={x for stream in record['streams'].values() for x in stream}
    need(c['evidence']==[s['source']] and s['source'] in ids and s['source'] in record['decisions'],'unregistered source')
    url=urlparse(s['url'])
    need(url.scheme=='https' and url.hostname and not url.username and not url.password and not url.query and hex64(s['evidenceDigest']) and s['evidenceDigest']!=ZERO,'missing provenance')
    need(iso(s['published'])<=iso(s['observed'])<=iso(reviewed),'hindsight')
    need(all(text(s[k]) for k in ('workload','conditions','comparator','alternative','author','reproducer','reviewer')),'unnamed comparison')
    need(s['comparator'].casefold()!=s['alternative'].casefold(),'same comparator')
    need(len({s[k].casefold() for k in ('author','reproducer','reviewer')})==3 and s['independent'] is True,'control conflict')
    need(s['matched'] is True and s['completeCosts'] is True,'unmatched conditions or incomplete costs')
    q=s['quality'];exact(q,'metric direction baseline candidate')
    need(text(q['metric']) and q['direction'] in ('higher','lower') and all(type(q[k]) is int for k in ('baseline','candidate')),'quality comparator')
    need(q['candidate']>=q['baseline'] if q['direction']=='higher' else q['candidate']<=q['baseline'],'quality regressed')
    for k in ('effective','until'):
        need(c[k]==s[k] and re.fullmatch('[0-9]{4}-[0-9]{2}',c[k]),'unbounded applicability')
        iso(c[k]+'-01')
    need('2027-01'<=c['effective']<c['until']<='3027-01' and reviewed<=c['effective']+'-01','outside date scope')
    a,b,w,lo,hi=(s[k] for k in ('baseline','candidate','coverageBps','lowerBps','upperBps'))
    need(all(type(n) is int and n>0 for n in (a,b,w,lo,hi)) and w<=10000,'quantity or coverage')
    need(lo*a<=10000*b<=hi*a and (hi<10000 or lo>10000),'direction unresolved')
    # Apply the uncertainty endpoint nearest neutrality, then round toward neutrality.
    bound=hi if hi<10000 else lo
    amount=abs(bound-10000)*w//10000
    need(amount>0 and type(c['value']) is int and c['value']==10000+(amount if bound>10000 else -amount) and 1000<=c['value']<=30000,'unsupported coefficient')
def derive(rows,history,cutoff):
    byhash={r['digest']:r for r in history}
    orders={}; decisions=[]
    for seq,r in enumerate(rows):
        exact(r,'seq version reviewed previous historyHead action note change study digest')
        need(type(r['seq']) is int and r['seq']==seq and text(r['version']) and text(r['note']),'decision order or reason')
        need(seq==0 or r['reviewed']>=rows[seq-1]['reviewed'],'backdated revision')
        need(r['historyHead'] in byhash and iso(r['reviewed'])<=cutoff,'missing recorded review')
        source=byhash[r['historyHead']]
        need(source['observed'][:10]<=r['reviewed'],'future observation')
        if r['action']=='hold':
            need(r['change'] is None and r['study'] is None,'hold modified a coefficient')
            continue
        need(r['action']=='admit','unknown action')
        c=r['change'];validate_study(c,r['study'],r['reviewed'],source)
        need(text(c['id']) and c['id'] not in orders,'reused change ID')
        for old in orders.values():
            need(old['parameter']!=c['parameter'] or c['effective']>=old['until'] or old['effective']>=c['until'],'overlapping decisions')
        orders[c['id']]=c
        decisions.append(dict(change=c,scope=c['parameter'],reviewed=r['reviewed'],direct=True,measured=True,independent=True,authorized=True))
    version=rows[-1]['version']
    need(rows[-1]['historyHead']==history[-1]['digest'],'admission ledger behind history')
    return dict(version=version,asOf=cutoff,mode='live',changes=list(orders.values())),dict(version=version,approved=decisions)
def verify_release(pin,manifest,history,rows,live,approvals):
    need(hex64(pin) and digest(manifest)==pin,'release pin mismatch')
    exact(manifest,'version asOf historyHead ledgerHead engine policy')
    linked(history,manifest['historyHead']);linked(rows,manifest['ledgerHead'])
    x,a=derive(rows,history,iso(manifest['asOf']))
    need(manifest['version']==x['version'] and canonical(x)==canonical(live) and canonical(a)==canonical(approvals),'edited or unauthorized input')
    return x,a
def files():
    return {p.relative_to(ENGINE).as_posix():raw(p.read_bytes()) for p in sorted(ENGINE.rglob('*')) if p.is_file() and p.suffix in ('.js','.json') and p.name not in ('replay.json',)}
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--pin',help='independently obtained SHA-256 of guard/release.json')
    p.add_argument('--input',type=Path,default=ENGINE/'live.json')
    p.add_argument('--approvals',type=Path,default=ENGINE/'approvals.json')
    p.add_argument('--replay',action='store_true')
    args=p.parse_args()
    pin=args.pin if args.pin is not None else (HERE/'PIN.sha256').read_text().strip().split()[0]
    manifest=read(HERE/'release.json')
    need(raw((HERE/'release.json').read_bytes())==pin,'release bytes differ')
    need(raw(Path(__file__).read_bytes())==manifest['policy'],'policy bytes differ')
    for key,v in manifest['engine'].items():
        file=ENGINE/key
        need(file.resolve().is_relative_to(ENGINE.resolve()) and not file.is_symlink() and raw(file.read_bytes())==v,'engine mismatch '+key)
    history=read(ROOT/'history.json')
    rows=[loads(x) for x in (HERE/'admissions.ndjson').read_bytes().splitlines()]
    x,a=verify_release(pin,manifest,history,rows,read(args.input),read(args.approvals))
    for decision in rows:
        if decision['action']=='admit':
            study=decision['study']
            artifact=HERE/'evidence'/(study['evidenceDigest']+'.json')
            need(artifact.is_file() and not artifact.is_symlink() and raw(artifact.read_bytes())==study['evidenceDigest'],'missing public measurement record')
            need(read(artifact)['study']=={k:v for k,v in study.items() if k!='evidenceDigest'},'disconnected measurement')

    if args.replay:
        # Use only the verified snapshots. V1, NODE_OPTIONS and other external overrides are not inherited.
        with tempfile.TemporaryDirectory(dir=HERE) as work:
            work=Path(work)
            for n,d in [('input',x),('approvals',a)]:
                (work/n).write_bytes(canonical(d))
            subprocess.run(['node','--max-old-space-size=512',str(ENGINE/'run.js'),'--input',str(work/'input'),
             '--approvals',str(work/'approvals'),'--output',str(work/'results.json')],check=True,env={'PATH':os.environ['PATH']})
            need((work/'results.json').read_bytes()==(ENGINE/'results.json').read_bytes(),'trajectory or report mismatch')
    print(json.dumps(dict(version=x['version'],asOf=x['asOf'],admitted=len(x['changes']),historyHead=manifest['historyHead'],release=pin,replayed=args.replay)))
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('REFUSED · '+str(e))

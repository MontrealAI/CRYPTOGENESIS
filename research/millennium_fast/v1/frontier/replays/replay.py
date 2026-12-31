"""Recheck two bounded delivery experiments from immutable public source files.
Python 3.12 and local Git. No network calls, controller, signatures or payments.
"""
import argparse,hashlib,json,lzma,gzip,sqlite3,subprocess,sys,tempfile,zlib
from pathlib import Path
from collections import Counter
from contextlib import closing
HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/'pins.json').read_bytes())
def check(ok,why):
    if not ok: raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
def digest(domain,x):
    m=b'CRYPTOGENESIS/digest/v1\0'+domain.encode()+b'\0'+wire(x)
    return hashlib.sha384(m).hexdigest()+':'+hashlib.sha3_384(m).hexdigest()
def inputs(args,root):
    def materialize(name,proj,key,rev,file,expected):
        data=(args.staged/name).read_bytes() if args.staged else subprocess.check_output(['git','-C',str(proj),'show',rev+':'+file])
        check(sha(data)==expected,'source differs '+name)
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    for k,x in PINS.items():
        for n,h in x['files'].items():
            materialize(k+'/'+n,args.alpha,k,x['ref'],x['path']+'/'+n,h)
    w=json.loads((root/'repair/work.json').read_bytes())
    for n,meta in w['files'].items():
        check(Path(n).name==n,'basename')
        materialize('repair/public/'+n,args.crypto,'ledger',w['commit'],'docs/test-y/ledger/'+n,meta['sha256'])

def proof_case(root):
    # A narrow independent reader only for the exact fixed-root, flat, pooled Jobs fixture.
    doc=lambda n:json.loads((root/n).read_bytes())
    m=doc('source-measurement.json');ref=doc('transfer-result.json');plan=doc('transfer-protocol.json')
    check(sha((root/'source-measurement.json').read_bytes())==plan['source_measurement_sha256'],'measurement')
    check(sha((root/'transfer-protocol.json').read_bytes())==ref['protocol_sha256'],'registration')
    raw=lzma.decompress((root/'proofs.sqlite.xz').read_bytes())
    check(sha(raw)==m['sha256']['capacity-final-proofs.sqlite'],'original index')
    with closing(sqlite3.connect(':memory:')) as conn:
        conn.deserialize(raw)
        check(conn.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'database')
        rows=conn.execute('select job,bundle from proof order by job').fetchall()
    check(len(rows)==plan['cohort']==257,'cohort')
    terminal=m['head']['state_root']
    def verify(key,obj,trusted):
        check(set(obj)=={'manifest','section','key','position','page','schema'} and obj['schema']=='sovereign.native-compute-record.v1'
              and obj['section']=='jobs' and obj['key']==key,'job')
        mf=obj['manifest']
        check(digest('ledger-paged-state',mf)==trusted and mf['schema']=='cryptogenesis.paged-state.v3','root')
        check(mf['count']==14 and mf['compute_counts']==dict(contracts=0,jobs=257,grants=0,receipts=32) and len(mf['pages'])==26,'layout')
        i=obj['position'];pg=obj['page']
        check(type(i) is int and 1<=i<=17 and len(pg)==(1 if i==17 else 16),'section')
        check(digest('ledger-account-page',pg)==mf['pages'][i],'page')
        ids=[k for k,_ in pg]
        check(ids==sorted(set(ids)) and key in ids,'identity')
    def packet(payload,keys,trusted=terminal):
        lines=payload.splitlines()
        check(len(lines)==len(keys),'missing')
        for k,line in zip(keys,lines,strict=True):
            observed,obj=json.loads(line)
            check(observed==k,'order')
            verify(k,obj,trusted)
    keys=[x[0] for x in rows]
    frames=[b'['+wire(k)+b','+b+b']\n' for k,b in rows]
    blob=b''.join(frames)
    check(sha(blob)==ref['native_frame_sha256'],'corpus')
    packet(blob,keys)
    first=json.loads(rows[0][1])
    controls=[lambda:packet(frames[0],keys[:2]),lambda:packet(frames[1]+frames[0],keys[:2]),
              lambda:packet(frames[0],keys[:1],m['archived_head']['state_root']),lambda:verify(keys[1],first,terminal)]
    for f in controls:
        try:f()
        except ValueError:continue
        raise ValueError('negative control passed')
    methods={'gzip-6':(lambda b:gzip.compress(b,compresslevel=6,mtime=0),gzip.decompress),
             'xz-6':(lambda b:lzma.compress(b,preset=6),lzma.decompress)}
    received={str(n):{} for n in plan['prefix_lengths']};whole={}
    for label,(enc,dec) in methods.items():
        indexed=enc(raw);check(dec(indexed)==raw,'index');whole[label]=len(indexed)
        individuals=list(map(enc,frames))
        for n in plan['prefix_lengths']:
            batch=b''.join(frames[:n])
            for name,z in [('separate',b''.join(individuals[:n])),('batch',enc(batch))]:
                check(dec(z)==batch,'lossless')
                received[str(n)][name+'-'+label]=len(z)
    check(received==ref['selective_transfer_bytes'] and whole==ref['complete_index_transfer_bytes'],'different transfer sizes')
    # An exploratory comparison. Store one copy of the authenticated manifest and each needed page.
    # Requests carry the actual ordered Job IDs, including in this alternative.
    alt=[]
    for cohort,order in [('published',list(range(257))),('spread',[(17+73*i)%257 for i in range(257)])]:
        for n in plan['prefix_lengths']:
            sequence=order[:n];requested=[keys[i] for i in sequence];target=b''.join(frames[i] for i in sequence)
            batch=lzma.compress(target,preset=6)
            check(lzma.decompress(batch)==target,'batch')
            one=first['manifest'];pages={};pairs=[]
            for i in sequence:
                o=json.loads(rows[i][1]);pos=o['position'];pages[str(pos)]=o['page'];pairs.append([keys[i],pos])
            compact=lzma.compress(wire([one,pages,pairs]),preset=6)
            common,pg,req=json.loads(lzma.decompress(compact))
            restored=b''.join(wire([key,dict(manifest=common,page=pg[str(pos)],position=pos,key=key,section='jobs',
                                              schema='sovereign.native-compute-record.v1')])+b'\n' for key,pos in req)
            check(restored==target,'repeated-page reconstruction')
            alt.append(dict(order=cohort,requests=n,unique_pages=len(pg),xz_batch=len(batch),xz_shared_pages=len(compact),
                            xz_index=whole['xz-6'],saving_vs_best_batched_or_index=min(len(batch),whole['xz-6'])-len(compact)))
    return dict(status='PASS',scope='Pinned fixed-root Jobs. Independent proof checks once per distinct record, followed by byte-identical round trips. Original native wheel not run.',
                raw_index=len(raw),independent_proofs=len(rows),refused_controls=len(controls),matched_lossless_arms=18,
                individual_and_batch=received,index=whole,exploratory=alt)

def repair_case(root):
    # Imports restricted to prechecked blobs from the pinned public order.
    sys.path.insert(0,str(root))
    import pack,review,repair_review
    rows=[];assurance=[]
    for b in ('H05','H10','H15'):
        plan=pack.produce(b,root/'public',root/b)
        delivery=review.review(b,root/b/('records.'+plan['method']))
        result=repair_review.review(b,root/b/'repair.xor')
        check(delivery['status']==result['status']=='PASS','review')
        rows.append({**delivery,'chosen':plan['method']});assurance.append(result)
    totals={key:sum(d[key] for d in rows) for key in ['raw_bytes','bytes','gzip_bytes','zip_bytes','files']}
    totalchecks={key:sum(d[key] for d in assurance) for key in ['bytes','recovered','corrupt_recovered','truncated_recovered','two_loss_refused','other_refused']}
    best=sum(min(d['gzip_bytes'],d['zip_bytes']) for d in rows)
    totals['saved_vs_best_standard']=best-totals['bytes']
    totals['with_repair']=totals['bytes']+totalchecks['bytes']
    return dict(status='PASS',scope='Exact pack, independent review and repair scripts on 31 public TEST-Y records. No network deployment.',
                batches=rows,archives=totals,repairs=assurance,checks=totalchecks)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--alpha',type=Path);p.add_argument('--crypto',type=Path);p.add_argument('--staged',type=Path)
    args=p.parse_args()
    if not args.staged and not(args.alpha and args.crypto):p.error('supply both local Git repositories')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);inputs(args,root)
        report={'repair':repair_case(root/'repair'),'proof':proof_case(root/'proof')}
    print(json.dumps(report,sort_keys=True,indent=2))

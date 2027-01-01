"""Separate price sensitivity. No changes to primary fixture."""
from study import BASE,POLICIES,ENV,market,summarize,run,packed,sha256,gzip,json,sys

def main():
    src=sha256((BASE/'sensitivity.md').read_bytes()).hexdigest()
    assert src=='7bbf356d1a9bece3220bdd4c0394c203610d4e904cfdca55fc1658ddc20e32c7'
    block=b'';results={}
    for delta in [-100,0,200,400]:
        paths=[]
        for phase,env,n in [('new-fit',ENV[:8],1),('new-test',ENV,4)]:
            for e in env:
                for i in range(n):
                    x=market(phase,e,i)
                    for m in x['rounds']:
                        for j in m['jobs']:
                            for k in ['value','outside_ceiling','price']:j[k]+=delta
                    x['shift']=delta
                    x['results']={p:run(x,p) for p in POLICIES}
                    paths.append(x)
        results[str(delta)]=summarize(paths)
        block+=b''.join(map(packed,paths))
        print(delta,results[str(delta)]['selected'],{k:(d['profit'],d['reinvested']) for k,d in results[str(delta)]['test'].items()})
    doc=json.dumps(dict(design=src,paths_sha256=sha256(block).hexdigest(),cases=results),sort_keys=True,indent=2)+'\n'
    if '--write' in sys.argv:
        (BASE/'sensitivity.json').write_text(doc)
        (BASE/'sensitivity.ndjson.gz').write_bytes(gzip.compress(block,mtime=0))
    else:
        assert (BASE/'sensitivity.json').read_text()==doc
        assert gzip.decompress((BASE/'sensitivity.ndjson.gz').read_bytes())==block

if __name__=='__main__': main()

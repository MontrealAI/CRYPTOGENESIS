"""Hold everything except the strict worker constant at the 19-block build."""
from adapter import adapt,here
import sys,asyncio,json,tempfile,hashlib,os
from pathlib import Path
from importlib.metadata import version
sys.path.insert(0,str(here.parent/'survive'))
from compare import laboratory,migration,program,cases,differential,digest,launch,serve,http,async_playwright


async def run(root,source,dest):
    assert version('wasmtime')=='51.0.0'
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    assert sha=='6115a8561e66c17d5b7ca1b108e8a5ca359c2b667cd9044898517288b5723b10'
    doc=json.loads(source.read_bytes())['history']
    queries=cases(True)+[['deploy',dict(contract=2,module=program('200279'))]]
    queries += [migration('2002%02x'%op) for op in range(0x79,0x7c)]
    queries += [migration('20022003%02x'%op) for op in range(0x7c,0x8b)]
    queries += [migration('20022003%02x'%op,(9,0,0)) for op in range(0x7f,0x83)]
    queries += [migration('200279',(0,0,0),fuel) for fuel in [1,2,3,250000]]
    queries += [migration('2002200386',(1,65,0)),migration('200279',(-1,0,0))]
    queries += [migration('2002%02x'%op) for op in range(0xc2,0xc5)]
    queries += [migration('200279',(9007199254740993,0,0))]
    predicate='200250047e42010542000b'
    for args in [(8,9,0),(0,9,0)]:
        queries += [migration(predicate,args,f) for f in [1,2,4,5,6,250000]]
        for branches in ('200220037c05200379','2002200480054207','200350047e42010542020b054203'):
            queries.append(migration('200250047e'+branches+'0b',args,30))
        queries += [migration('200250047e20020520030b42017c',args,30),migration('200201',args)]
    gap=migration('027e20020b') # block (result i64), local.get 2, end
    laboratory(root)
    manifest=adapt(root)
    print('native',len(queries),flush=True)
    reference=await asyncio.to_thread(differential,doc,queries+[gap])
    extra=reference['results'].pop()
    assert extra['execution']['status']=='committed'
    assert reference['results'][20]['execution']['result']==60
    app=http.Application()
    app.router.add_static('/',root)
    runner,url=await serve(app)
    async with async_playwright() as p:
        for name in ['chromium','webkit']:
            browser=await launch(p,name)
            page=await browser.new_page()
            await page.goto(url+'/lab.html')
            print('browser',name,flush=True)
            await page.evaluate('''async doc=>{
              const w=role()
              const first={...doc}
              for(const k of ['seals','checkpoints','receipts'])first[k]=doc[k].slice(0,1)
              await w('replay',first,false)
              w('differential',JSON.stringify([doc,[]])).catch(()=>{})
              await delay(40)
              w.close()
            }''',doc)
            value=await page.evaluate("""async ([batch,gap])=>{
             const w=role()
             try{
              const actual=await w('differential',batch)
              try{await w('differential',gap);return {actual}}
              catch(e){return {actual,abstained:String(e).includes('WorkerUnavailable')}}
             }finally{w.close()}
            }""",[json.dumps([doc,queries]),json.dumps([doc,[gap]])])
            actual=json.loads(value['actual'])
            mismatches=[dict(index=i,native=a,browser=b) for i,(a,b) in enumerate(zip(reference['results'],actual['results'],strict=True)) if a!=b]
            evidence=dict(interruptedWorker=True,history=sha,wasmtime=version('wasmtime'),engine=name,version=browser.version,
                      bundle=digest(manifest),core=manifest['core.zip'],strict=manifest['strict.py'],
                      worker=manifest['worker.js'],nativeDigest=digest(reference),browserDigest=digest(actual),
                      state=actual['state'],tip=actual['tip'],rows=actual['rows'],receipts=actual['receipts'],
                      queries=queries,results=reference['results'],differences=mismatches,
                      limit=dict(query=gap,native=extra,abstained=value.get('abstained',False)))
            (dest/(name+'-comparison.json')).write_text(json.dumps(evidence,indent=2)+'\n')
            print(name,'matched',reference==actual,'differences',mismatches[:2],flush=True)
            await browser.close()
            assert reference==actual and value.get('abstained')
    await runner.cleanup()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(Path(tmp),Path(sys.argv[1]),Path(sys.argv[2])))

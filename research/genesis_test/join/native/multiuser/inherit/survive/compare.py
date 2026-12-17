"""Hold everything except the strict worker constant at the 19-block build."""
from history_test import launch,serve,http,async_playwright
from kit import here,parent,edit
import sys,asyncio,json,tempfile,hashlib,os
from pathlib import Path
from importlib.metadata import version
sys.path.insert(0,str(parent))
from audit import preview,replay,digest,build,ledger,native,command
from vectors import program,invocation,cases
dispatch=command
exec((here/'effects.py').read_text())


def laboratory(root):
    build(root)
    strict=root/'strict.py'
    edit(strict,'elif op in (0x7c,0x7d,0x7e,0x83,0x84,0x85) and depth >= 2:',
         '''elif (0x79 <= op <= 0x7b or 0xc2 <= op <= 0xc4) and depth >= 1:
            pass
        elif 0x7c <= op <= 0x8a and depth >= 2:''')
    edit(strict,'result = int(runStrict(contract["module"], r["readonly"], json.dumps(list(map(str,args)))))',
         '''value = runStrict(contract["module"], r["readonly"], json.dumps(list(map(str,args))))
    if value == "arithmetic-trap":
        return {"status":"reverted"}
    result = int(value)''')
    edit(root/'worker.js'," return instance.exports[readOnly?'query':'execute'](...JSON.parse(args).map(BigInt)).toString()",
         """ try{return instance.exports[readOnly?'query':'execute'](...JSON.parse(args).map(BigInt)).toString()}
 catch(e){if(e instanceof WebAssembly.RuntimeError)return 'arithmetic-trap';throw e}""")
    with (root/'field.py').open('ab') as f:
        f.write(b'\n'+(here/'effects.py').read_bytes())
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def migration(ops,args=(8,9,0),fuel=5):
    return ['upgrade',dict(contract=1,epoch=1,code=invocation(program('200220037c'),4)['code'],
                     module=program(ops),dependencies={},migration=dict(operation=0,args=list(args),fuel=fuel))]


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
    gap=migration('200250047e42010542000b') # local.get 2, i64.eqz, if (result i64) 1 else 0
    manifest=laboratory(root)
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
            evidence=dict(history=sha,wasmtime=version('wasmtime'),engine=name,version=browser.version,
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

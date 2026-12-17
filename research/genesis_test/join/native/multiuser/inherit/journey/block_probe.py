"""Separate research decoder, never applied to the wallet, live kit or proof reader."""
from pathlib import Path
import asyncio
import hashlib
import json
import sys
import tempfile

from differential import adapt, laboratory, migration, program, differential, digest, launch, serve, http, async_playwright, version


def candidate(root):
    laboratory(root)
    adapt(root)
    path=root/'strict.py'
    code=path.read_text()
    token='            elif op == 0x42:'
    assert code.count(token)==1
    path.write_text(code.replace(token,'''            elif op == 0x02:
                # Exactly one self-contained i64 result. No jumps, loops or calls.
                require_code(i<n and ops[i]==0x7e)
                i, body = segment(i+1,0x0b,level+1)
                fuel += body
                depth += 1
                continue
''' + token))
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def vectors():
    expressions=['027e20020b','027e027e20020b20037c0b','027e200220037c0b42027e',
        '027e200250047e42010542000b0b','200250047e027e42070b0520030b',
        '027e20022003800b','027e200220037f0b']
    cases=[]
    for expr in expressions:
        cases.append(['deploy',dict(contract=2,module=program(expr))])
        for args in [(8,9,0),(0,0,1)]:
            for fuel in (1,2,5,250000):
                cases.append(migration(expr,args,fuel))
    return cases


async def compare(source,out,root):
    assert version('wasmtime')=='51.0.0'
    h=hashlib.sha256(source.read_bytes()).hexdigest()
    assert h=='6115a8561e66c17d5b7ca1b108e8a5ca359c2b667cd9044898517288b5723b10'
    doc=json.loads(source.read_bytes())['history']
    cases=vectors()
    gap=migration('037e20020b')  # loop with a result and no back edge
    original=json.loads((Path(__file__).parent/'evidence/chromium-comparison.json').read_text())
    cases=original['queries']+[original['limit']['query']]+cases
    build=candidate(root)
    native=await asyncio.to_thread(differential,doc,cases+[gap])
    limit=native['results'].pop()
    assert native['results'][:74]==original['results'] and native['results'][74]==original['limit']['native']
    assert limit['execution']['status']=='committed'
    info=dict(history=h,wasmtime=version('wasmtime'),strict=build['strict.py'],bundle=digest(build),
              queries=len(cases),native=digest(native),limit=dict(query=gap,native=limit),browsers=[])
    app=http.Application()
    app.router.add_static('/',root)
    runner,url=await serve(app)
    try:
        async with async_playwright() as p:
            for engine in ('chromium','webkit'):
                b=await launch(p,engine)
                page=await b.new_page()
                await page.goto(url+'/lab.html')
                sample=await page.evaluate("""async ([all,last])=>{
                  const w=role()
                  try{
                   const text=await w('differential',all)
                   try{await w('differential',last);return {text,refused:false}}
                   catch(e){return {text,refused:String(e).includes('WorkerUnavailable')}}
                  }finally{w.close()}
                }""",[json.dumps([doc,cases]),json.dumps([doc,[gap]])])
                result=json.loads(sample['text'])
                differences=[dict(index=i,query=cases[i],reference=x,observed=y) for i,(x,y) in
                             enumerate(zip(native['results'],result['results'],strict=True)) if x!=y]
                info['browsers'].append(dict(name=engine,version=b.version,digest=digest(result),
                     matched=result==native,differences=differences,abstained=sample['refused']))
                out.write_text(json.dumps(info,indent=2)+'\n')
                print(engine,len(cases),len(differences),sample['refused'],flush=True)
                await b.close()
    finally:
        await runner.cleanup()
    assert all(r['matched'] and r['abstained'] for r in info['browsers'])


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(compare(Path(sys.argv[1]),Path(sys.argv[2]),Path(tmp)))

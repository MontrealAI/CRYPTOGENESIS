"""Compare historical replay in a clean worker and the offline OpenSSL reference."""
import json,sys,hashlib,time
from pathlib import Path
from client import browser
from verify import read
from port import replay

def compare(name):
    data,sha = read(name)
    native = replay(data)
    start=time.monotonic()
    with browser() as (page,version):
        other=page.evaluate("""async input=>{
            const client=role()
            try{return await client('replay',input)}
            finally{client.close()}
        }""",data)
    if native!=other:
        Path('disagreement.json').write_text(json.dumps(dict(native=native,browser=other)))
        raise ValueError('Runtime disagreement')
    print(name,len(native['rows']),len(native['refusals']),native['rows'][-1]['accounts'],flush=True)
    return dict(input_sha256=sha,chromium=version,match=True,result=native,
        elapsed_ms=round((time.monotonic()-start)*1000))

if __name__=='__main__':
    result={Path(p).name:compare(p) for p in sys.argv[1:]}
    Path('parity.json').write_text(json.dumps(result,indent=2,sort_keys=True))

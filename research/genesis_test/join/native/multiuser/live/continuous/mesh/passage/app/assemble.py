"""Create exact test variants and the client submitted for review, without starting anything."""
from pathlib import Path
import sys
import json
import shutil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import build,rolling,compat
sys.path.insert(0,str(HERE.parents[1]/'receipt'))
if build.digest(HERE.parents[1]/'receipt/prepare.py')!='d39a7b43f3a76df064cc7fb2c2af3bea4e6fbfe47d3ee2ab76d99fe93c72f0c5':
    raise ValueError('Unexpected renewal code')
from prepare import corrected

def assemble(fronts,out):
    out.mkdir(mode=0o700)
    build.build(fronts,out/'payment')
    rolling.roll(out/'payment',out/'following')
    web=out/'candidate/web'
    shutil.copytree(out/'following/web',web)
    compat.patch(web)
    # Carry the original renewal callback and receipt selection exactly from #200.
    checked=corrected((fronts/'web/phone.js').read_bytes())
    if build.sha256(checked).hexdigest()!='812689a0bd6ad115ea45512d50a8ce456dda17e95884dc6f4de4ec246e15aa72':
        raise ValueError('Different receipt input')
    checked=checked.decode()
    p=web/'phone.js'
    js=p.read_text()
    def copy(a,b,prior=None):
        nonlocal js
        if js.count(prior or a)!=1 or checked.count(a)!=1:
            raise ValueError('Unexpected renewal context')
        start=js.index(prior or a)
        index=checked.index(a)
        js=js[:start]+checked[index:checked.index(b,index)]+js[js.index(b,start):]
    copy(" $('check').disabled="," $('home').hidden=")
    copy(" $('verify').disabled=", " for(const p of")
    copy('let renewing=false,waitingProof=null','  const cid=p.cid||root','async function verify(p){')
    copy(' async function renew(){'," setTimeout(renew,15000)")
    js=js.replace('finishProgress();reader.close();busy=false;draw()', 'finishProgress();reader?.close();busy=false;draw()')
    p.write_text(js)
    previous=out/'following/PASSAGE.json'
    info=json.loads(previous.read_bytes())
    info.update(previous=build.digest(previous),receipt=build.sha256(checked.encode()).hexdigest(),
                files=build.inventory(web))
    inv=web.parent/'PASSAGE.json'
    inv.write_text(json.dumps(info,sort_keys=True,indent=2)+'\n')
    print(build.digest(inv))

if __name__=='__main__':assemble(*map(Path,sys.argv[1:]))

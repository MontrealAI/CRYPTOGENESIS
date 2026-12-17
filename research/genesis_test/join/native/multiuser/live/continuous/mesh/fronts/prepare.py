"""Reproduce a two-front, one-admission private TEST bundle with signed gateway selection."""
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
source, out = map(Path, sys.argv[1:])
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
if sha(source) != '3a618b69d71a677beb22e320bd69a44b27da514b7aa0bac596c53fcab9d3f9d9':
    raise ValueError('Require exact private integration1 ZIP')
out.mkdir(mode=0o700)
with ZipFile(source) as z:
    z.extractall(out)
manifest = json.loads((out/'BUILD.json').read_bytes())
for name, pin in manifest['files'].items():
    if sha(out/name) != pin:
        raise ValueError('Unrecognized input '+name)


def replace(name, old, new):
    f = out/name
    code = f.read_text()
    if code.count(old) != 1:
        raise ValueError('Unexpected integration script '+name+' '+old[:50])
    f.write_text(code.replace(old, new))


for name in ('front.py', 'runner.sh', 'audit.py'):
    copyfile(here/name, out/name)
# Keep the room descriptor and identity formula. Only the authenticated transport list changes.
replace('anchor.py', "bootstrap=['https://localhost:8766',origin]",
        "bootstrap=['https://localhost:8871','https://localhost:8872']")
replace('anchor.py', "gateways=[origin], proofs=[origin]",
        "gateways=['https://localhost:8871','https://localhost:8872'], "
        "proofs=['https://localhost:8871','https://localhost:8872']")
# The original room descriptor remains immutable. Current transport authority derives
# from the authenticated, non-rolled-back directory, never a gateway assertion.
replace('web/discovery.js', ' return {init,routeFetch,proof,verified,checkRoot,',
        """ async function authorizeFront(cfg){
  const d=await current()
  const {expiry,...session}=cfg
  ok(canon(session)===canon(trust.session))
  ok(cfg.providers.length===1&&cfg.relays.length===1&&endpoint(cfg.providers[0])===cfg.relays[0])
  ok(d.gateways.includes(location.origin)&&d.proofs.includes(location.origin))
 }
 return {init,routeFetch,proof,verified,checkRoot,authorizeFront,""")
replace('web/watch.js', "requireStream(cfg.providers.length===1&&cfg.providers[0]===location.origin,'Wrong provider')",
        "await routes.authorizeFront(cfg)")
replace('web/phone.js', '&&cfg.providers[0]===location.origin&&cfg.relays[0]===location.origin)',
        ')\n await routes.authorizeFront(cfg)')
replace('web/phone.js', "  const r=await fetch(location.origin+'/turn/'+scope,{method:'POST',redirect:'error',",
        "  await routes.authorizeFront(cfg)\n  const r=await fetch(location.origin+'/turn/'+scope,{method:'POST',redirect:'error',")
name = 'exercise_wallets.py'
replace(name, "await p.goto(BASE+", "await p.goto('https://localhost:'+str(8871+i%2)+")
replace(name, "    submitted={}", '''    submitted={}
    started=__import__('time').monotonic()
    def ms(): return round((__import__('time').monotonic()-started)*1000)
    events=[]
    def observe_post(r,i):
        if r.method!='POST':return
        authority,operation=r.url.split('/')[2:4]
        assert authority=='localhost:'+str(8871+i%2)
        events.append((ms(),i,operation))
    def observe_turn(r,i):
        if '/turn/' in r.url and r.status!=204:
            events.append((ms(),i,'lease'+str(r.status)))''')
replace(name, "        p.on('response',observe)", """        p.on('response',observe)
        p.on('request',lambda req:observe_post(req,i))
        p.on('response',lambda r:observe_turn(r,i))""")
replace(name, '    await candidate(wallets,visit,submitted,results)',
        '''    await candidate(wallets,visit,submitted,results,events)
    print('POST-EVENTS',json.dumps(events))''')
replace(name, 'async def candidate(wallets,visit,submitted,results):',
        'async def candidate(wallets,visit,submitted,results,events):')
# Exact same UI sequence and submitted IDs, no fourth concurrent viewer in this trial.
f = out/name
body = f.read_text()
body = body.replace("        await p.wait_for_selector('#join[href]')", '''        try:
            await p.wait_for_selector('#join[href]', timeout=45000)
        except Exception:
            print('NO-JOIN', await p.text_content('#status'), await p.text_content('#info'))
            raise''')
body = body[:body.index('    viewer=await visit(-1)')]+'''    def overlap(events, phase):
        first_submit=next(i for i,x in enumerate(events) if x[2]=='submit')
        assert {i for _,i,k in events[:first_submit] if k=='turn'}=={0,1,2}
        assert len([x for x in events if x[2]=='lease200'])==3
        assert len([x for x in events if x[2]=='submit'])==3
        assert any(x[2]=='lease429' for x in events)
        print('OVERLAP', phase, json.dumps(events))
    overlap(events,'claim')
    start=len(events)
'''+body[body.index("    await asyncio.gather(*(p.click('#send')"):]
body = body[:body.index("    assert await viewer.text_content('#height')")]+'''    overlap(events[start:],'payment')
    print('LAST-ROOT',final[-1]['cid'])
'''+body[body.index('    for i,p in enumerate(wallets):\n        await p.click(\'#verify\')'):]
f.write_text(body)
files = {str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
(out/'FRONTS.json').write_text(json.dumps(dict(schema='test-dual-front-v1',
    integration1=sha(source), release=manifest['release'], wallet=manifest['wallet'],
    files=files, status='private-unsigned'),sort_keys=True,indent=2)+'\n')
print(sha(out/'FRONTS.json'))

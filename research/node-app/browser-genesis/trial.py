"""Offline browser payment first, then optional isolated TEST3 Helia copy."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import hashlib,json,os,sys,subprocess,tempfile,time,shutil
src=Path(__file__).resolve().parent
assert __debug__ and os.getuid()!=0 and sys.flags.isolated
os.umask(0o077)
with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
    root=Path(d)
    page=root/'browser.html'
    subprocess.run([sys.executable,'-I','-B',src/'build.py',page],check=True)
    requests=[]
    def launch(locale):
        browser=pw.chromium.launch(executable_path=sys.argv[1])
        tab=browser.new_page(offline=True,locale=locale)
        tab.on('request',lambda r:requests.append(r.url.split(':')[0]))
        tab.goto(page.as_uri())
        tab.locator('#send:enabled').wait_for()
        return browser,tab
    browser,tab=launch('en-CA')
    pin=tab.inner_text('#pin')
    times=[]
    for height in (1,2,3):
        start=time.monotonic()
        tab.click('#send')
        tab.wait_for_function('n=>document.querySelectorAll("li").length===n',arg=height)
        times.append(round(time.monotonic()-start,3))
    assert tab.inner_text('#balances')=='Alice 97 TEST · Bob 3 TEST'
    tip=tab.evaluate('head.tip')
    evidence=root/'proof.json'
    with tab.expect_download() as dl:
        tab.click('#save')
    dl.value.save_as(evidence)
    refused=tab.evaluate("""async()=>{
      let count=0
      async function reject(task){
        try{await task()}catch{count++;return}
        throw Error('unexpected acceptance')
      }
      const copy=()=>structuredClone(proof)
      const check=x=>L.replay(x,pin)
      let a=copy();a[1][0][1].length=2;await reject(()=>check(a))
      a=copy();a[1][0][1]=Array(3).fill(a[1][0][1][0]);await reject(()=>check(a))
      a=copy();a[1][0][0][0][5]=5;await reject(()=>check(a))
      a=copy();a[1].push(a[1][0]);await reject(()=>check(a))
      await reject(()=>L.replay(proof,'0'.repeat(64)))
      for(const n of [0,-1,4,0.5])await reject(()=>peers[1].call('pay',proof,n))
      const x=await peers[1].call('pay',proof,1)
      const y=await peers[1].call('pay',proof,2)
      await peers[2].call('vote',proof,x)
      await reject(()=>peers[2].call('vote',proof,y))
      return count
    }""")
    assert refused==10
    tab.click('#close')
    browser.close()
    digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
    result=dict(payments=3,times=times,refusals=refused,proof=digest(evidence),html=digest(page))
    print(json.dumps(result),flush=True)
    if len(sys.argv)==3:
        app=Path(sys.argv[2]).resolve()
        (root/'node_modules').symlink_to(app/'app/engine/node_modules')
        (root/'ledger.mjs').write_text((src/'ledger.js').read_text()+'\nexport {ledger}\n')
        shutil.copyfile(src/'mirror.mjs',root/'mirror.mjs')
        def mirror(action,*more):
            return subprocess.check_output([app/'bin/node',root/'mirror.mjs',action,
                root/'browser-test-store',evidence,pin,tip,*more],cwd=root,
                env=dict(HOME=d,TMPDIR=d),text=True,timeout=60).strip()
        result['cid']=mirror('retain')
        evidence.unlink()
        mirror('recover',result['cid'])
        assert digest(evidence)==result['proof']
    browser,tab=launch('fr-CA')
    assert tab.inner_text('#pin')!=pin
    tab.click('summary')
    tab.fill('#expected',pin)
    tab.set_input_files('#file',evidence)
    tab.wait_for_function("document.querySelector('#checked').textContent.includes('Bloc 3')")
    result['receiver']=tab.inner_text('#checked')
    assert 'Alice 97 TEST' in result['receiver'] and 'Bob 3 TEST' in result['receiver']
    assert not set(requests)-{'file','blob'}
    browser.close()
    print(json.dumps(result,ensure_ascii=False),flush=True)

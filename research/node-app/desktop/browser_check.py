"""Historical browser import of source-off HTTP bytes. Empty reader from #216."""
import sys, os, tempfile, json, shutil, time
from pathlib import Path
desktop=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(desktop),str(desktop.parent)]
from qualify import opened,send,TX,HASH,SIZE,forward,replay,elapsed,closed,contextlib
from build import assemble
from playwright.sync_api import sync_playwright
run=Path(sys.argv[2]).resolve()
assert sys.flags.isolated and __debug__ and os.getuid()!=0
def finish(api,action,**kw):
    t=time.monotonic()
    v=api(action,**kw)
    while v['state']=='checking':
        assert elapsed(t)<130
        time.sleep(.1)
        v=api()
    assert v['verified'] and v['port'],v
    return v
with tempfile.TemporaryDirectory() as folder,sync_playwright() as pw:
    root=Path(folder).resolve()
    reader=root/'empty.html'
    reader.write_bytes(assemble(False))
    assert reader.stat().st_size<100000
    state=root/'sender'
    with opened(run,state) as (_,api):
        v=finish(api,'preserve',limitMiB=64,consent=True,local=True)
        assert v['sourceReads']==46
        api('pause')
    shutil.copytree(run.parent,root/'sender-code',ignore=shutil.ignore_patterns('staging'))
    software=root/'sender-code/run'
    with opened(software,state) as (_,api):
        v=finish(api,'resume')
        assert v['sourceReads']==0
        port=v['port']
        for i,name in enumerate(['direct','relay-a','relay-b']):
            browser=pw.chromium.launch(executable_path=sys.argv[3],headless=True)
            ctx=browser.new_context(offline=True,locale='fr-CA' if i else 'en-CA')
            tab=ctx.new_page()
            seen=[]
            tab.on('request',lambda req:seen.append(req.url))
            tab.goto(reader.as_uri())
            tab.locator('#verify').press('Enter')
            tab.locator('#error:not(:empty)').wait_for()
            assert tab.locator('#result').is_hidden()
            tab.locator('#advanced summary').click()
            with (forward(port) if i else contextlib.nullcontext(port)) as endpoint:
                status,challenge,data=send(endpoint,'/proof/'+TX)
                assert status==200 and len(data)==SIZE and replay.sha(data)==HASH
                assert send(endpoint,'/received',replay.sha(challenge.encode()+data).encode())[0]==204
            t=time.monotonic()
            tab.locator('#file').set_input_files(dict(name='history.json',mimeType='application/json',buffer=data))
            tab.locator('#outcome').wait_for()
            duration=elapsed(t)
            assert tab.locator('#block').text_content()=='7' and tab.locator('#tx').text_content()==TX
            assert tab.locator('#cid').text_content()=='bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue'
            assert all(x.startswith('file:') for x in seen)
            print(json.dumps(dict(scope='offline browser file import via local test harness, content checks only',
                path=name,language=tab.locator('html').get_attribute('lang'),sha256=HASH,block=7,
                empty_reader_sha256=replay.sha(reader.read_bytes()),browser_import_s=duration)),flush=True)
            browser.close()
        assert api()['deliveries']==3
        api('stop')
        closed(port)

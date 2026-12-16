import json, os, subprocess, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
info=json.loads(Path('evidence/room7.json').read_bytes())
proc=subprocess.Popen([sys.executable,'-u','preview.py','--no-open'],stdout=subprocess.PIPE,text=True)
try:
    assert 'TEST' in proc.stdout.readline()
    urls=[proc.stdout.readline().split()[1] for _ in info['payments']]
    with sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-gpu'])
        for i,lang,title in [(0,'fr','Reçu vérifié'),(2,'en','Receipt verified')]:
            event=info['payments'][i]
            page=browser.new_page()
            page.route('http://127.0.0.1:8861/**',lambda route:route.abort())
            page.goto(urls[i].replace('?net=','?'+lang+'&net='))
            page.locator('#proof h2').wait_for(timeout=150000)
            proof=page.locator('#proof').text_content()
            print(browser.version,lang,proof[:22],event['id'],event['root'],event['settlement'],flush=True)
            assert title in proof and all(event[k] in proof for k in ('root','id','settlement')),proof[:250]
            page.close()
        browser.close()
finally:
    proc.terminate()
    proc.wait()

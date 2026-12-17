"""Check both ends of the six-block closed-room history with networking off."""
import sys,json,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
chrome,app,report=map(Path,sys.argv[1:])
events=json.loads(report.read_bytes())['events']
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=chrome)
 p=b.new_page(offline=True,locale='fr',viewport={'width':390,'height':850})
 requests=[]
 p.on('request',lambda r:requests.append(r.url.split(':')[0]) if not r.url.startswith(('file:','blob:')) else None)
 p.goto(app.resolve().as_uri())
 p.click('#go')
 p.wait_for_selector('#result:visible',timeout=240000)
 assert len(events)==p.locator('#pick option').count()==6
 assert p.locator('#tx').text_content()==events[-1]['tx']
 checked=[]
 for i,event in enumerate(events):
  p.select_option('#pick',str(i))
  tx=p.locator('#tx').text_content()
  assert tx==event['tx'] and p.locator('#digest').text_content()
  if i>=4:
   assert 'transf' in p.locator('#detail').text_content()
   assert ('7 TEST' if i==4 else '11 TEST') in p.locator('#detail').text_content()
   checked.append(tx)
  p.click('#language')
 assert not requests
 print(json.dumps(dict(sha256=hashlib.sha256(app.read_bytes()).hexdigest(),browser=b.version,blocks=len(events),payments=checked,external=0)))
 b.close()

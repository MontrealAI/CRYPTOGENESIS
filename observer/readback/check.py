from pathlib import Path
import json,hashlib,sys,threading,functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve()
chrome=Path(sys.argv[2]).resolve()
out=Path(__file__).resolve().parent
pinned='2b2f579ffc6d332a65945ef887510abf4ba7f35223f6400bf20e9e617e5598b4'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(root/'node/SHA256SUMS')==pinned
for row in (root/'node/SHA256SUMS').read_text().splitlines():
 h,n=row.split()
 assert digest(root/'node'/n)==h
assert digest(out/'portable/NODE.html')==digest(root/'node/Node-Offline.html')
httpd=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=httpd.serve_forever,daemon=True).start()
base='http://127.0.0.1:%d/node/'%httpd.server_port
reports=[]
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=str(chrome),args=['--disable-gpu'])
 print('browser',b.version,flush=True)
 for name,url,width,offline in [('portable',(out/'portable/NODE.html').as_uri(),390,True),('english',base+'index.html',1360,False),('quebec',base+'fr.html',375,False),('standalone',(root/'node/Node-Offline.html').as_uri(),1280,True)]:
  c=b.new_context(offline=offline,viewport={'width':width,'height':900},is_mobile=width<600,accept_downloads=True)
  p=c.new_page()
  errors=[];requests=[]
  p.on('pageerror',lambda e:errors.append(str(e)[:100]))
  p.on('request',lambda r:requests.append(r.url.split(':')[0]))
  p.set_default_timeout(80000)
  p.goto(url)
  p.screenshot(path=out/(name+'.png'))
  p.wait_for_selector("#example:enabled, #health.warn")
  print(name,p.locator('#health').inner_text(),errors,flush=True)
  assert p.is_enabled('#example')
  assert '180 / 180' in p.inner_text('#metrics')
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
  p.click('#example')
  assert '352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0' in p.inner_text('#receipt')
  p.screenshot(path=out/(name+'-receipt.png'))
  with p.expect_download() as d: p.click('#archive')
  assert digest(d.value.path())=='c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d'
  names=[]
  if not offline:
   for a in p.locator('a[download]').all():
    n=a.get_attribute('href')
    with p.expect_download() as d:a.click()
    assert digest(d.value.path())==digest(root/'node'/n)
    names.append(n)
   assert len(names)==10 and set(names)=={'Sovereign-Node-H15.zip','Node-Headless-H15.zip','Node-Offline.html','Node-EN.pdf','Node-FR.pdf','Node-Founder.pdf','acceptance.json','SHA256SUMS','provenance.json','sbom.json'}
   p.set_input_files('#auth',root/'node/Sovereign-Node-H15.zip')
   p.locator("#digest").filter(has_text="01d47ad1dd8b58ef0cf178c2ba5882cb35ac9d2eafd2eb6c63747b457b4f4e4e").wait_for()
  p.click('#lang')
  assert '250' in p.inner_text('#receipt') and '13' in p.inner_text('#receipt')
  p.fill('#search','TEST')
  assert p.locator('details.chapter:visible').count()>=1
  p.fill('#search','')
  if offline:
   assert not set(requests).intersection(['http','https'])
   p.reload()
   p.wait_for_selector('#example:enabled')
   p.click('#example')
   assert '250' in p.inner_text('#receipt')
  assert not errors,errors
  for width2 in (320,375,390,768,1024,1360):
   p.set_viewport_size({'width':width2,'height':900})
   print(name,width2,p.evaluate('[innerWidth,document.documentElement.scrollWidth]'),flush=True)
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
  reports.append(dict(view=name,scheme=url.split(':')[0],offline=offline,requests=sorted(set(requests)),width=width,overflow_checked=[320,375,390,768,1024,1360],signatures=180,lookup=13,language_switch=True,chapter_search=True,archive_export=True,download_checks=names,offline_reload=offline,errors=errors))
  (out/'observations.json').write_text(json.dumps(dict(chromium=b.version,manifest_sha256=pinned,views=reports),indent=2)+'\n')
  c.close()
 b.close()
httpd.shutdown()

"""Pinned archive and corrupted public certificate trials. Never use real wallet data."""
import sys,json,tempfile,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
engine,html,decoder=map(Path,sys.argv[1:])
raw=html.read_bytes()
sample=json.JSONDecoder().raw_decode(raw.split(b'const sample=',1)[1].decode())[0]
sig=sample['rows'][0]['seals']['prevotes']['signatures']['seat-a']['ml-dsa-65'].encode()
assert raw.count(sig)==1
offset=raw.index(sig)
changed=raw[:offset]+(b'A' if raw[offset]!=65 else b'B')+raw[offset+1:]
assert len(raw)==len(changed) and raw!=changed
results=[]
with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
 bad=Path(d)/'bad.html'
 bad.write_bytes(changed)
 for path,lang in [(bad,'en'),(html,'fr'),(html,'en')]:
  b=pw.chromium.launch(executable_path=engine)
  p=b.new_page(locale=lang,viewport=dict(width=390 if lang=='fr' else 1152,height=820),offline=True)
  external=[];errors=[]
  p.on('request',lambda r:external.append(r.url.split(':')[0]) if not r.url.startswith(('file:','blob:')) else None)
  p.on('pageerror',lambda e:errors.append(str(e)[:100]))
  p.on('console',lambda m:print(m.text[:500]) if m.type=='error' else None)
  p.goto(path.resolve().as_uri())
  p.click('#go')
  p.wait_for_function("!document.querySelector('#go').disabled",timeout=300000)
  assert not external and not errors,(external,errors)
  ok=p.locator('#result').is_visible()
  assert ok==(path==html)
  if ok:
   assert p.locator('#pick option').count()==11 and '6585849f8ef5a277' in p.locator('#tx').text_content()
   assert p.locator('#bar').get_attribute('value')=='11'
   p.add_script_tag(content=decoder.read_text())
   assert p.evaluate("""()=>{const q=document.querySelector('#qr'),c=q.getContext('2d');return jsQR(c.getImageData(0,0,q.width,q.height).data,q.width,q.height).data==='SOV-TEST/1 '+document.querySelector('#anchor').textContent}""")
   p.select_option('#pick','9')
   assert 'replace_validator' in p.locator('#detail').text_content()
   p.click('#language')
   assert p.locator('html').get_attribute('lang')!=lang
   assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
  results.append(dict(browser=b.version,locale=lang,altered=path==bad,verified=ok,external=len(external),status=p.locator('#state').text_content()))
  print(results[-1],flush=True)
  b.close()
print(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(),checks=results)))

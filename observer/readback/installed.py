"""Exercise the installed HTML through the same file path a desktop launcher opens."""
from pathlib import Path
from hashlib import sha256
from playwright.sync_api import sync_playwright
import json,sys
base,chrome,native=map(lambda x: Path(x).resolve(),sys.argv[1:])
app=base/'usr/share/omega-test-y-h15/NODE.html'
desktop=(base/'usr/share/applications/omega-test-y-h15.desktop').read_text()
assert 'Exec=/usr/bin/xdg-open /usr/share/omega-test-y-h15/NODE.html\n' in desktop
assert sha256(app.read_bytes()).hexdigest()=='71eee9b1d449562e65563673aa4fdabda60508a7751210e14ca0ad956290b45f'
report=json.loads(native.read_bytes())
assert report['verified_blocks']==15
requests=[]
errors=[]
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=str(chrome),args=['--disable-gpu'])
 c=b.new_context(offline=True,viewport={'width':1280,'height':900},accept_downloads=True)
 p=c.new_page()
 p.on('pageerror',lambda e:errors.append(str(e)[:120]))
 p.on('request',lambda r:requests.append(r.url.split(':')[0]))
 p.set_default_timeout(75000)
 p.goto(app.as_uri())
 p.wait_for_selector('#example:enabled')
 with p.expect_download() as d:p.click('#json')
 v=json.loads(d.value.path().read_bytes())
 assert v['height']==15 and v['signatures']==180
 for k,j in [('tip','tip'),('chain','chain'),('stateRoot','state_root')]:
  assert v[k]==report['head'][j]
 got={r['id']:r for r in v['receipts']}
 expected={r['id']:r for r in report['receipts'] if r['kind']=='transfer'}
 assert len(got)==len(expected)==5 and set(got)==set(expected)
 for ident,r in expected.items():
  for k in ('height','actor','to','amount','fee'):
   assert got[ident][k]==r[k]
 with p.expect_download() as d:p.click('#archive')
 archive=d.value.path().read_bytes()
 assert sha256(archive).hexdigest()=='c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d'
 p.click('#example')
 assert '250' in p.inner_text('#receipt')
 p.set_input_files('#import',{'name':'TEST-Y-H15.zip','mimeType':'application/zip','buffer':archive[:-1]+bytes([archive[-1]^1])})
 p.wait_for_selector('#health.warn')
 assert p.locator('#example').is_disabled() and p.locator('#archive').is_disabled() and not p.inner_text('#receipt')
 p.set_input_files('#import',{'name':'TEST-Y-H15.zip','mimeType':'application/zip','buffer':archive})
 p.wait_for_selector('#example:enabled')
 p.click('#lang')
 p.fill('#tx','0'*64)
 p.press('#tx','Enter')
 assert 'Ne renvoyez rien' in p.inner_text('#receipt')
 p.click('#example')
 assert '250' in p.inner_text('#receipt')
 p.reload()
 p.wait_for_selector('#example:enabled')
 assert not p.inner_text('#receipt')
 p.click('#example')
 assert '250' in p.inner_text('#receipt')
 assert not errors and not set(requests).intersection(['http','https'])
 print(json.dumps(dict(platform='Debian 13 amd64',browser=b.version,app_sha256=sha256(app.read_bytes()).hexdigest(),matching_native_fields=['chain','tip','state_root'],native_transfers_matched=5,changed_archive_refused=True,original_restored=True,unknown_id_fr_ca_no_resend=True,offline_reload_h13=True,observed_schemes=sorted(set(requests)),desktop_shell_exercised=False,network_disabled=True),indent=2))
 b.close()

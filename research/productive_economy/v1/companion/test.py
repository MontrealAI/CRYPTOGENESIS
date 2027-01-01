"""python3 test.py .. /path/to/chromium (requires Python Playwright)."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,json
home=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve()
w=json.loads((src/'work.json').read_bytes())
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=sys.argv[2] if len(sys.argv)>2 else None,headless=True)
 ctx=b.new_context(offline=True,accept_downloads=True)
 page=ctx.new_page();errors=[]
 page.set_default_timeout(30000)
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('request',lambda r:errors.append(r.url) if r.url.startswith('http') else None)
 page.goto((home/'Restore-H15.html').as_uri())
 page.keyboard.press("Tab");assert page.evaluate("document.activeElement.id")=="skip"
 page.keyboard.press("Enter");assert page.evaluate("document.activeElement.id")=="main"
 page.emulate_media(reduced_motion="reduce")
 # A language fragment must not autofocus the language button before the skip link.
 page.goto('about:blank')
 page.goto((home/'Restore-H15.html').as_uri()+'#fr')
 assert page.evaluate("document.documentElement.lang")=="fr-CA"
 page.keyboard.press("Tab");assert page.evaluate("document.activeElement.id")=="skip"
 page.keyboard.press("Enter");assert page.evaluate("document.activeElement.id")=="main"
 print("Accessibility PASS",flush=True)
 for width,lang in [(1360,'en'),(390,'fr'),(320,'fr')]:
  page.set_viewport_size(dict(width=width,height=850));page.click('#lang-'+lang)
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
 for k,names in w['batches'].items():
  page.click('[data-batch='+k+']')
  def item(name):return dict(name=name,mimeType='application/octet-stream',buffer=(src/'public'/name).read_bytes())
  files=[item(n) for n in names]
  def test(items,expected):
   print(k,expected,flush=True)
   page.set_input_files('#files',items)
   page.wait_for_function("()=>status==="+json.dumps(expected))
   assert page.locator('#save').count()==int(expected=='restored')
  test(files,'complete')
  test(files[1:],'restored')
  with page.expect_download() as e:page.click('#save')
  assert e.value.suggested_filename==names[0] and e.value.path().read_bytes()==files[0]['buffer']
  for variant in [files[0]['buffer'][:-1],bytes(len(files[0]['buffer']))]:
   test([{**files[0],'buffer':variant}]+files[1:],'restored')
  test(files[2:],'multiple')
  test(files+[files[-1]],'unknown')
  test(files+[dict(name='unexpected',mimeType='text/plain',buffer=b'')],'unknown')
  print(k,'PASS',flush=True)
 assert not errors,errors
 print('PASS offline EN FR · 21 input tests · 3 exact downloaded files')
 b.close()

"""Local-only verification of QR payloads and the fail-closed file path."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys,re
engine,app,decoder=map(Path,sys.argv[1:])
pin=re.search(rb"const anchorPin='([a-f0-9]{64})'",app.read_bytes())[1].decode()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=engine)
 for language,width in [('fr',390),('en',1120)]:
  p=b.new_page(offline=True,viewport={'width':width,'height':900},locale=language)
  p.goto(app.resolve().as_uri())
  assert p.locator('#go').is_visible() and not p.locator('#send').count()
  p.add_script_tag(content=decoder.read_text())
  refs=p.evaluate("""()=>Array.from(document.querySelectorAll('canvas'),q=>jsQR(q.getContext('2d').getImageData(0,0,q.width,q.height).data,q.width,q.height).data)""")
  assert refs[1:]==[f'https://localhost:{x}/CRYPTOGENESIS/?net='+pin for x in (8875,8873)]
  print(language,width,'live invitation QR x2 decoded, exact pin')
  p.screenshot(path=language+'.png')
  p.close()
 b.close()

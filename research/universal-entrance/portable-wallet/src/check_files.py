from pathlib import Path
from playwright.sync_api import sync_playwright
from tempfile import TemporaryDirectory
import sys
chrome,checker,app=map(Path,sys.argv[1:])
with sync_playwright() as pw, TemporaryDirectory() as d:
 bad=Path(d)/'wrong.html'
 data=bytearray(app.read_bytes());data[len(data)//2]^=1
 bad.write_bytes(data)
 b=pw.chromium.launch(executable_path=chrome)
 page=b.new_page(offline=True,locale='en')
 page.goto(checker.resolve().as_uri())
 for path,needle in [(app,'Exact match'),(bad,'Different file')]:
  page.set_input_files('#file',path.resolve())
  page.wait_for_function("s=>document.querySelector('#status').textContent.startsWith(s)",arg=needle)
  print(needle,'PASS')
 page.click('#lang')
 assert 'différent' in page.locator('#status').text_content()
 b.close()

"""CHROMIUM=/path/to/chromium python check_portable.py output-dir app.car"""
import tempfile
import re
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

root, archive = (Path(x).resolve() for x in sys.argv[1:])
if not __debug__:
    raise RuntimeError('Assertions required')
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ['CHROMIUM'])
    print(browser.version)
    for locale, width in [('en-CA',1120),('fr-CA',390)]:
        for kind in ['Entrance','Check']:
            ctx = browser.new_context(locale=locale,offline=True,
                                      viewport={'width':width,'height':840})
            p = ctx.new_page()
            p.set_default_timeout(30000)
            errors = []
            p.on('pageerror',lambda e: errors.append(str(e)))
            p.on('request',lambda r: errors.append(r.url) if r.url.startswith('http') else None)
            p.on('console',lambda m: print(m.text[:200]) if m.type=='error' else None)
            start = time.monotonic()
            p.goto((root/(kind+'-TEST-UNSIGNED.html')).as_uri())
            p.locator('#title').wait_for()
            ready = time.monotonic()
            assert p.locator('html').get_attribute('lang')==locale[:2]
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            if kind=='Check':
                p.set_input_files('#file',archive)
            else:
                p.click('#open')
            f = p.frame_locator('iframe')
            f.locator('#verify').click()
            f.locator('#outcome').wait_for()
            assert f.locator('#block').inner_text()=='7'
            assert f.locator('#cid').text_content()=='bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue'
            print(locale,kind,'ready / receipt ms',round((ready-start)*1000),round((time.monotonic()-start)*1000))
            if kind=='Check':
                bad = bytearray(archive.read_bytes())
                bad[-1] ^= 1
                for payload in [bytes(bad),b'incomplete']:
                    with tempfile.TemporaryDirectory() as tmp:
                        path = Path(tmp)/'app.car'
                        path.write_bytes(payload)
                        p.evaluate("document.querySelector('#status').textContent=''")
                        p.set_input_files('#file',path)
                        p.locator("#status").filter(has_text=re.compile("closed|fermé")).wait_for()
                    assert p.locator('iframe').is_hidden()
            assert not errors, errors
            ctx.close()
    browser.close()

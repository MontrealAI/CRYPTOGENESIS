"""Intercept every request. No listener, real TLS, DNS or cellular credit."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys

base = Path(sys.argv[1])
origin = 'https://reader.invalid'
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium')
    for locale, width, corrupt in [('en-CA', 1200, False), ('fr-CA', 390, False), ('en-CA',390,True)]:
        page = browser.new_page(locale=locale, viewport={'width':width, 'height':844},service_workers='block')
        urls = []
        def intercept(route):
            url = route.request.url
            if not url.startswith(origin+'/'):
                return route.abort()
            path = url[len(origin):]
            urls.append(path)
            if path == '/':
                return route.fulfill(body=(base/'index.html').read_bytes(), content_type='text/html; charset=utf-8')
            if path == '/app.bin':
                data = (base/'app.bin').read_bytes()
            elif path.startswith('/ipfs/') and path.endswith('?format=raw'):
                data = (base/Path(path.split('?')[0]).name).read_bytes()
                if corrupt:
                    data = bytes([data[0]^1])+data[1:]
            else:
                return route.abort()
            route.fulfill(body=data, content_type='application/octet-stream')
        page.route('**/*',intercept)
        page.goto(origin+'/')
        page.locator('#verify').click()
        page.wait_for_selector('body[data-state=verified],body[data-state=failed]',timeout=90000)
        state = page.locator('body').get_attribute('data-state')
        print(locale,width,corrupt,state,len(urls),page.locator('#status').inner_text(),flush=True)
        assert state == ('failed' if corrupt else 'verified')
        assert corrupt or len(set(urls)) == 11
        page.close()
    browser.close()

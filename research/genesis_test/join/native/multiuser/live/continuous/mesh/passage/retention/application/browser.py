"""Fresh Chromium contexts. Block and record any unexpected subrequest."""
import sys, os
from playwright.sync_api import sync_playwright

url=sys.argv[1]
assert __debug__ and url.startswith('http://127.0.0.1:')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-background-networking'])
    for locale in ['en-CA','fr-CA']:
        context=browser.new_context(locale=locale,service_workers='block')
        failed=[]
        def route(r):
            if r.request.url.startswith(url):
                r.continue_()
            else:
                failed.append(r.request.url)
                r.abort()
        context.route('**/*',route)
        tab=context.new_page()
        tab.on('response',lambda r:failed.append(r.url) if r.status>=400 else None)
        tab.on('pageerror',lambda e:failed.append(str(e)))
        tab.goto(url)
        tab.locator('a[href="reader.html"]').first.click()
        tab.locator('#verify').click()
        tab.locator('#outcome').wait_for()
        assert tab.inner_text('#block')=='7'
        assert tab.text_content('#cid')=='bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue',tab.text_content('#cid')
        for path in (['guide/index.html','guide/docs.html'] if locale=='en-CA' else ['guide/fr.html','guide/docs-fr.html']):
            tab.goto(url+path,wait_until='networkidle')
        assert not failed,failed
        print(browser.version,locale,'verified 7, guide and docs')
        context.close()
    browser.close()

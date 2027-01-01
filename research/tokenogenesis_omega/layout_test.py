"""Offline artifact acceptance. No external URLs, credentials, or wallet."""
from pathlib import Path
import json,sys
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parent
errors=[]
with sync_playwright() as api:
    browser=api.chromium.launch(headless=True)
    n=0
    for w in [390,1280]:
        offline=browser.new_context(offline=True,viewport={'width':w,'height':930},locale="en-CA")
        page=offline.new_page()
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.goto((base/'Tokenogenesis-Omega.html').as_uri())
        for l in ['en','fr']:
            for i in range(7):
                page.locator('nav button').nth(i).click()
                if i==1:page.select_option('#sample','5')
                if i==2:page.select_option('#help','12')
                if i==3:page.select_option('#shared','1')
                if i==4:page.select_option('#scenario','adverse')
                if i==6:
                    assert '426' in page.locator('#out').inner_text()
                    page.select_option('#opsR','2')
                    page.select_option('#opsH','39')
                    page.select_option('#opsMode','advance')
                    assert '181' in page.locator('#out').inner_text()
                if i==5:
                    page.fill('#search','V03')
                    assert page.locator('summary').count()==1
                    page.locator('summary').click()
                assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
                assert not any(e in page.locator('main').inner_text() for e in ('undefined','NaN','Infinity'))
                if len(sys.argv)>1:page.screenshot(path=f'{sys.argv[1]}/screen-{w}-{l}-{i}.png',full_page=True)
                n+=1
            page.locator('#language').click()
        offline.close()
    v=browser.version
    browser.close()
assert not errors,errors
print(json.dumps(dict(status='PASS',views=n,offline=True,engine=v)))

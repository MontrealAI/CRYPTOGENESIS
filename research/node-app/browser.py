"""Offline desktop smoke test in fresh browser contexts, including an empty receiver."""
import json
from pathlib import Path
import sys
import time
from playwright.sync_api import sync_playwright

page, receiver, trial, chrome = map(Path, sys.argv[1:])
report = json.loads((trial/'report.json').read_bytes())
assert __debug__ and report['matched_transfers'] == 6
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=str(chrome), headless=True)
    print(browser.version)
    for i, row in enumerate([None, None] + report['routes']):
        context = browser.new_context(locale='fr-CA' if i % 2 else 'en-CA', offline=True,
                                      viewport=dict(width=320 if i % 2 else 1280, height=800))
        tab = context.new_page()
        errors = []
        tab.on('pageerror', lambda exc: errors.append(str(exc)))
        tab.on('request', lambda req: None if req.url.startswith('file:') else errors.append('Network request'))
        start = time.perf_counter()
        tab.goto((receiver if row else page).resolve().as_uri())
        tab.set_default_timeout(10000)
        assert tab.locator('html').get_attribute('lang') == ('fr-CA' if i % 2 else 'en')
        ready = time.perf_counter()
        if row:
            tab.locator('#verify').press('Enter')
            tab.locator('#error:not(:empty)').wait_for(state='visible')
            assert tab.locator('#result').is_hidden()
            tab.locator('#advanced summary').click()
            tab.locator('#file').set_input_files(trial/row['route']/'history.json')
        else:
            tab.locator('#verify').press('Enter')
        tab.locator('#outcome').wait_for()
        done = time.perf_counter()
        print(row['route'] if row else 'sample', 'FR' if i % 2 else 'EN',
              round((done-start)*1000), 'ms from navigation', round((done-ready)*1000), 'ms from ready')
        assert tab.locator('#block').text_content() == '7'
        assert tab.locator('#cid').text_content() == report['routes'][0]['receipt']
        assert tab.evaluate('document.activeElement.id') == 'outcome'
        assert tab.evaluate('document.documentElement.scrollWidth <= innerWidth')
        tab.locator('#preserve').press('Enter')
        assert tab.locator('#limits').is_visible()
        tab.locator('#preserve').press('Enter')
        tab.locator('#choose').focus()
        tab.select_option('#choose','11')
        assert tab.evaluate('document.activeElement.id') == 'choose'
        assert tab.locator('#block').text_content() == '11'
        tab.locator('#file').set_input_files(dict(name='damaged.json',mimeType='application/json',buffer=b'{}'))
        tab.locator('#error:not(:empty)').wait_for(state='visible')
        assert tab.locator('#block').text_content() == '11'
        tab.locator('#en' if i % 2 else '#fr').click()
        tab.reload()
        assert tab.locator('html').get_attribute('lang') == ('en' if i % 2 else 'fr-CA')
        assert not errors, errors
        context.close()
    browser.close()

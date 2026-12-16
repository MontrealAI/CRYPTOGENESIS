"""Run with Playwright in a separate interpreter. The installed environment remains offline."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent


def exercise(browser,tmp):
    home=tmp/'observer'
    local=dict(os.environ,OMEGA_HOME=str(home))
    def node(*args):
        return subprocess.check_output(['bash','node',*args],env=local,cwd=ROOT,text=True)
    command='import sys;sys.path.insert(0,".");import dashboard;dashboard.serve(None,lambda u:print(u,flush=True))'
    manager=subprocess.Popen(['env/bin/python','-IB','-c',command],cwd=ROOT,env=local,
                             stdout=subprocess.PIPE,text=True)
    try:
        url=manager.stdout.readline().strip()
        page=browser.new_page(viewport={'width':360,'height':820},locale='en-CA',is_mobile=True)
        page.set_default_timeout(90000)
        page.goto(url)
        page.wait_for_selector('#setup:visible')
        page.click("#role")
        assert "Off by default" in page.inner_text("#gs") and page.is_hidden("#gateway-on")
        assert '#' not in page.url and not home.exists()
        assert page.evaluate("async()=> (await fetch('/setup',{method:'POST'})).status")==403
        assert not home.exists()
        page.click('#lang')
        assert "par défaut" in page.inner_text("#gs")
        page.focus('#setup')
        page.keyboard.press('Enter')
        page.wait_for_selector('#start:enabled')
        page.click('#move-label')
        assert 'Premier vote certifié · #5' in page.inner_text('#steps')
        assert 'seat-d → seat-e' in page.inner_text('#evidence')
        assert 'ARCHIVE' in page.inner_text('#evidence') and page.is_hidden('#prepare')
        page.click('#problem')
        assert 'seat' not in page.inner_text('#diagnostic') and 'archive' in page.inner_text('#diagnostic')
        page.click('#more')
        assert 'seat-e' in page.inner_text('#rows') and 'seat-d' in page.inner_text('#rows')
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        page.click('#start')
        page.wait_for_selector('#stop:visible')
        page.close()
        time.sleep(6)
        assert '"writer": true' in node('status')
        p=browser.new_page(locale='en-US')
        p.goto(url)
        p.click('#stop')
        p.click('#backup')
        p.wait_for_selector('#result:visible')
        assert 'FLOOR' in p.inner_text('#pins') and '#6' in p.inner_text('#pins')
        assert len(list((home/'recovery').glob('*.sqlite')))==1
        assert '"writer": false' in node('status')
        p.close()
        print('PASS new archive, refused unapproved action, EN/FR, narrow layout, keyboard, browser close, restart controls, backup and cold restore')
    finally:
        manager.terminate()
        manager.wait()
        if home.exists():
            node('stop')


if __name__=='__main__':
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=sys.argv[1])
        exercise(browser,Path(tmp))
        browser.close()

"""Open only the installed review dashboard with sharing disabled. No remote browser."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from playwright.sync_api import sync_playwright, expect


def test(app, state):
    launch = subprocess.Popen(['sh', app/'run.sh', 'panel', state, 'off'], stdout=subprocess.DEVNULL)
    try:
        link = state/'dashboard.url'
        for _ in range(300):
            if link.exists():
                break
            assert launch.poll() is None
            time.sleep(.1)
        origin = 'http://127.0.0.1:18741/'
        url = link.read_text().strip()
        assert url.startswith(origin+'#')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM') or shutil.which('chromium'))
            for lang, title, translated, width in (
                ('en-CA', 'Help preserve the network', 'Aider à préserver le réseau', 1280),
                ('fr-CA', 'Aider à préserver le réseau', 'Help preserve the network', 375)):
                page = browser.new_page(locale=lang, viewport=dict(width=width, height=850))
                errors = []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(origin) else r.abort())
                page.goto(url)
                expect(page.locator('h1')).to_have_text(title)
                assert page.url == origin
                expect(page.locator('#phase')).to_have_text('Off' if width==1280 else 'Désactivé')
                expect(page.locator('#start')).to_be_disabled()
                expect(page.locator('#stop')).to_be_disabled()
                expect(page.locator('#pick')).to_be_hidden()
                page.locator('#select').check()
                page.locator('#height').fill('8')
                page.locator('#disk').fill('128')
                page.locator('#traffic').fill('256')
                page.locator('#lang').click()
                expect(page.locator('h1')).to_have_text(translated)
                expect(page.locator('#height')).to_have_value('8')
                expect(page.locator('#disk')).to_have_value('128')
                expect(page.locator('#traffic')).to_have_value('256')
                expect(page.locator('#start')).to_be_disabled()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                if width==375:
                    page.locator('#draft').click()
                    expect(page.locator('#error')).to_have_text('Saved locally. Sharing stays off.')
                    expect(page.locator('#phase')).to_have_text('Off')
                assert not errors
                print('Off ·', lang, width, browser.version, 'PASS')
                page.close()
            browser.close()
        import json
        assert json.loads((state/'settings.json').read_bytes())==dict(
            disk=128*2**20,traffic=256*2**20,through=8,enabled=False)
        assert not (state/'transport.key').exists()
    finally:
        launch.terminate()
        launch.wait(timeout=20)


if __name__ == '__main__':
    assert __debug__
    os.umask(0o077)
    with TemporaryDirectory() as d:
        test(Path(sys.argv[1]).resolve(), Path(d))

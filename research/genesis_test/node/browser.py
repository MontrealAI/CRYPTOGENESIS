"""Optional cross-check with the separate #197 adapter, outside the install."""
import argparse
from contextlib import ExitStack
from datetime import datetime,timezone
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from cryptogenesis import codec, wallet
from engine import keyless,read,require,validate_archive


def test(a):
    sys.path.insert(0,str(a.adapter))
    from test_edge import servers,packet
    keyless()
    root=a.sample
    validate_archive(root)
    pins=read(root/'pins.json')
    t=read(root/'head.json')['statement']['issued_at']+1
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        d=Path(tmp)
        feed=d/'feed'
        feed.mkdir()
        for name in ['profile.json']+[f'{i}.json' for i in range(1,7)]:
            (feed/name).write_bytes((root/name).read_bytes())
        for i in range(1,7):
            wallet.write_json(feed/f'block-{i}.json',read(root/f'seal-{i}.json')['native_block'])
        def select(h):
            wallet.write_json(feed/'head.json',read(root/f'{h}.json'),replace=True)
        select(3)
        stack.enter_context(patch('time.time',return_value=t))
        local,_,site,gateway,spki,leaf,_,_,restart=stack.enter_context(servers(d,feed,a.js,'0'*64))
        pw=stack.enter_context(sync_playwright())
        browser=pw.chromium.launch(executable_path=a.chromium,args=['--ignore-certificate-errors-spki-list='+spki[0]])
        stack.callback(browser.close)
        page=browser.new_page(viewport=dict(width=390,height=844),has_touch=True,is_mobile=True)
        page.clock.set_fixed_time(datetime.fromtimestamp(t,timezone.utc))
        def check(label,lang):
            tx=pins[label]
            page.goto('about:blank')
            page.goto(f'{site}/{lang}.html#{tx}')
            page.wait_for_selector('#receipt:visible',timeout=60000)
            page.click('#expand')
            require(tx in page.inner_text('#block'),'wallet receipt')
            status,raw=packet(gateway,leaf,'/proof/'+tx)
            require(status==200 and raw==(root/f'{label}.json').read_bytes(),'proof bytes')
            print(label,page.inner_text('#result'),hashlib.sha256(raw).hexdigest(),flush=True)
        check('before','index')
        select(6)
        check('change','fr')
        require('3' in page.inner_text('#trust'),'lost prior floor')
        check('after','fr')
        restart()
        check('before','index')
        check('after','fr')
        require('6' in page.inner_text('#trust'),'lost newer floor')
        print('PASS same browser storage, return from h3 to h6, cold worker readback · local only')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    for arg in ('adapter','sample','js'):
        parser.add_argument(arg,type=Path)
    parser.add_argument('chromium')
    test(parser.parse_args())
